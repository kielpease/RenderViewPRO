"""Non-destructive A/B wipe, sharing A's native pixel scale and pan."""
from pathlib import Path
from tempfile import TemporaryDirectory
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from . import slots,image_export,image_refs,image_info,levels_adjustments

_in_viewer=_current_source=_refresh=None
_handle=_shader=_reference=_preview=_texture=_directory=None
_key=None
_drag=False
error=''
native_views={}


def settings():
    return getattr(bpy.context.window_manager,'renderview_pro_comparison',None)


def enabled():
    value=settings()
    return bool(value and value.enabled)


def disable():
    global _drag
    if enabled():
        settings().enabled=False
    _drag=False


def clear():
    global _reference,_preview,_texture,_directory,_key,_drag
    _texture=None
    for image in (_reference,_preview):
        image_refs.remove(image)
    _reference=_preview=None
    if _directory is not None:
        _directory.cleanup()
    _directory=_key=None
    _drag=False


def _view_signature(view):
    def scalars(value):
        result=[]
        for prop in value.bl_rna.properties:
            if prop.type in {'BOOLEAN','ENUM','FLOAT','INT'}:
                item=getattr(value,prop.identifier)
                result.append((prop.identifier,tuple(item) if getattr(prop,'is_array',False) else item))
        return tuple(result)
    curve=view.curve_mapping
    points=tuple(tuple((tuple(p.location),p.handle_type) for p in c.points) for c in curve.curves) if view.use_curve_mapping else ()
    return scalars(view),scalars(curve) if view.use_curve_mapping else (),points


def prepare(context):
    global _reference,_preview,_texture,_directory,_key,error
    if not enabled() or bpy.app.is_job_running('RENDER'):
        return
    try:
        store=slots.ensure()
        entry=next((e for e in store.data['slots'] if e['id']==store.data['reference']),None)
        if entry is None or _current_source() is None:
            raise ValueError('Keep a reference B and a current image A before using Wipe')
        path=store.path(entry)
        stamp=path.stat().st_mtime_ns
        view=context.scene.view_settings
        if context.scene.display_settings.display_device!='sRGB' or view.is_hdr:
            raise ValueError('Wipe currently supports SDR sRGB; use full-image A/B for this display')
        if _current_source().colorspace_settings.is_data:
            raise ValueError('Wipe requires color images; use full-image A/B for data passes')
        if levels_adjustments.active():
            levels_adjustments.preview_for(_current_source())
            if levels_adjustments.failed(_current_source()):
                raise ValueError('Levels A preview unavailable; bypass or reduce Levels before Wipe')
        channel=context.area.spaces.active.display_channels
        key=(str(path),stamp,channel,context.scene.display_settings.display_device,
             _view_signature(view),levels_adjustments.signature())
        if key==_key and image_refs.alive(_reference) and image_refs.alive(_preview):
            return
        clear()
        _reference=bpy.data.images.load(str(path),check_existing=False)
        _reference.name='RenderView PRO Wipe B'
        _reference.use_view_as_render=entry['view_as_render']
        _reference.colorspace_settings.name=entry['color_space']
        if _reference.colorspace_settings.is_data or _current_source().colorspace_settings.is_data:
            raise ValueError('Wipe requires color images; use full-image A/B for data passes')
        _reference[image_info.INFO]=entry['metadata']
        if min(_reference.size)<=0:
            raise ValueError('Reference B is unreadable')
        adjusted_reference = levels_adjustments.preview_for(_reference)
        if levels_adjustments.failed(_reference):
            raise ValueError('Levels B preview unavailable; bypass or reduce Levels before Wipe')
        _directory=TemporaryDirectory(prefix='renderview-wipe-')
        preview_path=Path(_directory.name)/'display.png'
        neutral=None
        try:
            if channel in {'RED','GREEN','BLUE'}:
                # Native channel display extracts intensity before the view
                # transform; picking R from an AgX-converted RGB is different.
                import numpy as np
                neutral=adjusted_reference.copy()
                values=np.empty(adjusted_reference.size[0]*adjusted_reference.size[1]*4,dtype=np.float32)
                adjusted_reference.pixels.foreach_get(values)
                values=values.reshape((-1,4))
                component=values[:,{'RED':0,'GREEN':1,'BLUE':2}[channel]].copy()
                values[:,:3]=component[:,None]
                values[:,3]=1
                neutral.pixels.foreach_set(values.ravel())
            image_export.save_as(neutral or adjusted_reference,context.scene,preview_path)
        finally:
            image_refs.remove(neutral)
        _preview=bpy.data.images.load(str(preview_path),check_existing=False)
        _preview.name='RenderView PRO Wipe Display'
        _preview.colorspace_settings.name='Non-Color'
        _preview.alpha_mode='CHANNEL_PACKED'
        _key=key
        error=''
    except (OSError,ValueError,RuntimeError,KeyError,ImportError) as failure:
        error=str(failure)
        disable()
        clear()
    if _refresh:
        _refresh()


def _changed(_self,context):
    global _drag
    if enabled():
        slots.current()
        for window in context.window_manager.windows:
            area=_in_viewer(window) if _in_viewer else None
            if area is not None:
                with context.temp_override(window=window,area=area):
                    prepare(bpy.context)
                break
    else:
        _drag=False
    if context.window_manager:
        for window in context.window_manager.windows:
            area=_in_viewer(window) if _in_viewer else None
            if area:
                area.tag_redraw()


class RENDERVIEWPRO_Comparison(bpy.types.PropertyGroup):
    enabled:bpy.props.BoolProperty(name='Wipe',default=False,update=_changed,description='Compare A and B across a draggable divider (W)')
    orientation:bpy.props.EnumProperty(name='Direction',items=(('VERTICAL','Vertical','A left, B right'),('HORIZONTAL','Horizontal','A below, B above')),default='VERTICAL',update=_changed)
    position:bpy.props.FloatProperty(name='Divider',default=.5,min=0,max=1,subtype='FACTOR')


def geometry(region):
    a=_current_source()
    if a is None or not image_refs.alive(_reference):
        return None
    x0,y0=region.view2d.view_to_region(0,0,clip=False)
    x1,y1=region.view2d.view_to_region(1,1,clip=False)
    aw,ah=a.size
    if x1<=x0 or y1<=y0 or min(aw,ah)<=0:
        return None
    value=settings()
    divider=x0+(x1-x0)*value.position if value.orientation=='VERTICAL' else y0+(y1-y0)*value.position
    return (x0,y0,x1,y1),divider,(aw,ah),tuple(_reference.size)


def sample(region,x,y):
    if not enabled():
        return None
    data=geometry(region)
    if data is None:
        return None
    bounds,divider,adim,bdim=data
    on_b=x>=divider if settings().orientation=='VERTICAL' else y>=divider
    if not on_b:
        return None
    u,v=region.view2d.region_to_view(x,y)
    position=(int(u*adim[0]),int(v*adim[1]))
    if not (0<=u<1 and 0<=v<1 and 0<=position[0]<bdim[0] and 0<=position[1]<bdim[1]):
        return (_reference,None,'B: no pixel here (different image dimensions)')
    return (_reference,position,'')


def draw():
    global _shader,_texture,error
    context=bpy.context
    if not _in_viewer or _in_viewer(context.window)!=context.area:
        return
    space=context.space_data
    if space.image is not None:
        native_views[context.window.as_pointer()]=(space.image.as_pointer(),space.zoom_percentage,
            (context.region.width,context.region.height),context.region.view2d.view_to_region(0,0,clip=False))
    if not enabled() or _preview is None:
        return
    data=geometry(context.region)
    if data is None:
        return
    from . import pixel_inspector,slot_drawer,background
    bounds,divider,adim,bdim=data
    x0,y0,x1,y1=bounds
    scale=max(1,context.preferences.system.ui_scale)
    bottom=pixel_inspector.footer_height(context,context.area) if context.window_manager.renderview_pro_inspector.show_readout else pixel_inspector.canvas_bottom(context)
    left,right=max(0,x0),min(context.region.width,x1)
    low,top=max(bottom,y0),min(context.region.height,y1)
    if right<=left or top<=low:
        return
    value=settings()
    if value.orientation=='VERTICAL':
        left=max(left,divider)
    else:
        low=max(low,divider)
    previous=gpu.state.blend_get()
    try:
        if _shader is None:
            info=gpu.types.GPUShaderCreateInfo()
            info.vertex_in(0,'VEC2','pos')
            info.push_constant('VEC4','bounds')
            info.push_constant('VEC2','image_ratio')
            info.push_constant('VEC2','viewport_origin')
            info.push_constant('VEC3','canvas')
            info.push_constant('VEC3','checker1')
            info.push_constant('VEC3','checker2')
            info.push_constant('FLOAT','checker_size')
            info.push_constant('INT','channel')
            info.push_constant('INT','checker')
            info.sampler(0,'FLOAT_2D','image')
            info.fragment_out(0,'VEC4','fragColor')
            info.vertex_source('void main(){gl_Position=vec4(pos,0,1);}')
            info.fragment_source('''
vec3 srgb_linear(vec3 c){return mix(c/12.92,pow(max((c+0.055)/1.055,vec3(0)),vec3(2.4)),greaterThan(c,vec3(0.04045)));}
vec3 srgb_display(vec3 c){return mix(c*12.92,1.055*pow(max(c,vec3(0)),vec3(1.0/2.4))-0.055,greaterThan(c,vec3(0.0031308)));}
void main(){
 vec2 p=gl_FragCoord.xy-viewport_origin;
 vec2 uv=(p-bounds.xy)/(bounds.zw-bounds.xy)*image_ratio;
 vec3 bg=canvas;
 if(checker==1)bg=(mod(floor(p.x/checker_size)+floor(p.y/checker_size),2.0)==0)?checker1:checker2;
 vec4 c=vec4(0);
 if(all(greaterThanEqual(uv,vec2(0))) && all(lessThan(uv,vec2(1))))c=texture(image,uv);
 if(channel>0){float v=channel==1?c.r:channel==2?c.g:channel==3?c.b:c.a;c=vec4(vec3(v),1);}
 vec3 result=mix(srgb_linear(bg),srgb_linear(c.rgb),c.a);
 // Image Editor POST_PIXEL overlays are composited using its legacy UI
 // transfer. Verify this against native screenshots on each supported build.
 fragColor=vec4(pow(max(srgb_display(result),vec3(0)),vec3(2.2)),1);
}''')
            _shader=gpu.shader.create_from_info(info)
        if _texture is None:
            _texture=gpu.texture.from_image(_preview)
        if right>left and top>low:
            shader=_shader
            shader.bind()
            shader.uniform_float('bounds',bounds)
            shader.uniform_float('image_ratio',(adim[0]/bdim[0],adim[1]/bdim[1]))
            shader.uniform_float('viewport_origin',gpu.state.viewport_get()[:2])
            bg=context.window_manager.renderview_pro_background
            canvas={'BLACK':(0,0,0),'WHITE':(1,1,1),'GRAY':(.5,.5,.5)}.get(bg.mode,bg.color)
            theme=context.preferences.themes[0].user_interface
            shader.uniform_float('canvas',canvas)
            shader.uniform_float('checker1',theme.transparent_checker_primary)
            shader.uniform_float('checker2',theme.transparent_checker_secondary)
            shader.uniform_float('checker_size',theme.transparent_checker_size*context.preferences.system.pixel_size)
            shader.uniform_int('checker',int(bg.mode=='CHECKER'))
            shader.uniform_int('channel',{'RED':1,'GREEN':2,'BLUE':3,'ALPHA':4}.get(context.space_data.display_channels,0))
            shader.uniform_sampler('image',_texture)
            gpu.state.blend_set('NONE')
            positions=[(2*x/context.region.width-1,2*y/context.region.height-1) for x,y in ((left,low),(right,low),(right,top),(left,top))]
            batch_for_shader(shader,'TRI_FAN',{'pos':positions}).draw(shader)
        gpu.state.blend_set('ALPHA')
        if value.orientation=='VERTICAL':
            if 0<=divider<context.region.width:
                slot_drawer._rect((divider-scale,bottom,divider+scale,context.region.height),(.9,.9,.9,1))
                mid=(bottom+context.region.height)/2
                slot_drawer._rect((divider-5*scale,mid-15*scale,divider+5*scale,mid+15*scale),(.3,.3,.3,1))
                for offset in (-6, 0, 6):
                    slot_drawer._rect((divider-2.5*scale,mid+(offset-.8)*scale,divider+2.5*scale,mid+(offset+.8)*scale),(.82,.82,.82,1))
        elif bottom<=divider<context.region.height:
            slot_drawer._rect((0,divider-scale,context.region.width,divider+scale),(.9,.9,.9,1))
            mid=context.region.width/2
            slot_drawer._rect((mid-15*scale,divider-5*scale,mid+15*scale,divider+5*scale),(.3,.3,.3,1))
            for offset in (-6, 0, 6):
                slot_drawer._rect((mid+(offset-.8)*scale,divider-2.5*scale,mid+(offset+.8)*scale,divider+2.5*scale),(.82,.82,.82,1))
        label_top=min(context.region.height-25*scale,y1-25*scale)
        labels=(('A',max(8,x0+8),label_top if value.orientation=='VERTICAL' else max(bottom+32*scale,y0+8)),
                ('B',max(8,min(context.region.width-32*scale,x1-32*scale)) if value.orientation=='VERTICAL' else max(8,x0+8),label_top))
        for label,x,y in labels:
            slot_drawer._rect((x,y,x+22*scale,y+20*scale),(.06,.06,.06,1))
            slot_drawer._text(label,x+5*scale,y+5*scale,20*scale,12*scale)
        if adim!=bdim:
            slot_drawer._rect((8,bottom+4,context.region.width-8,bottom+28*scale),(.08,.08,.08,1))
            slot_drawer._text(f'A {adim[0]} x {adim[1]} | B {bdim[0]} x {bdim[1]} | 1:1 pixels, lower-left aligned; B clipped/empty outside A frame',14,bottom+12,context.region.width-30,10*scale)
    except (RuntimeError,ValueError) as failure:
        error=str(failure)
    finally:
        gpu.state.blend_set(previous)


def handle_event(context,window,area,event):
    global _drag
    if not enabled() or context.window!=window or getattr(context,'region_popup',None) is not None:
        return False
    region=next((r for r in area.regions if r.type=='WINDOW'),None)
    data=geometry(region) if region else None
    if data is None:
        return False
    bounds,divider,_a,_b=data
    x,y=event.mouse_x-region.x,event.mouse_y-region.y
    vertical=settings().orientation=='VERTICAL'
    scale=max(1,context.preferences.system.ui_scale)
    if event.type=='WINDEACTIVATE':
        _drag=False
        return False
    if _drag and event.type in {'MOUSEMOVE','INBETWEEN_MOUSEMOVE'}:
        extent=bounds[2]-bounds[0] if vertical else bounds[3]-bounds[1]
        settings().position=max(0,min(1,((x-bounds[0]) if vertical else (y-bounds[1]))/extent))
        area.tag_redraw()
        return True
    if _drag and event.type=='LEFTMOUSE' and event.value=='RELEASE':
        _drag=False
        return True
    from . import pixel_inspector
    bottom=pixel_inspector.footer_height(context,area) if context.window_manager.renderview_pro_inspector.show_readout else pixel_inspector.canvas_bottom(context,area)
    over=abs((x if vertical else y)-divider)<7*scale and 0<x<region.width and bottom<y<region.height
    if over and event.type=='LEFTMOUSE' and event.value=='PRESS':
        _drag=True
        return True
    return False


class RENDERVIEWPRO_OT_wipe(bpy.types.Operator):
    bl_idname='renderview_pro.wipe'
    bl_label='A/B Wipe'
    bl_description='Toggle draggable A/B wipe (W); Space or A/B returns to full-image comparison'
    rotate:bpy.props.BoolProperty(default=False,options={'SKIP_SAVE'})

    @classmethod
    def description(cls,context,properties):
        return 'Switch between vertical and horizontal wipe' if properties.rotate else 'Toggle draggable A/B wipe (W); Space or A/B shows full images'

    @classmethod
    def poll(cls,context):
        return slots.RENDERVIEWPRO_OT_slot_select.poll(context)

    def execute(self,context):
        if self.rotate:
            settings().orientation='HORIZONTAL' if settings().orientation=='VERTICAL' else 'VERTICAL'
        else:
            settings().enabled=not enabled()
        if error and not enabled():
            self.report({'WARNING'},error)
        context.area.tag_redraw()
        return {'FINISHED'}


def register(area_for_window,current_source,refresh):
    global _in_viewer,_current_source,_refresh,_handle
    _in_viewer,_current_source,_refresh=area_for_window,current_source,refresh
    for cls in (RENDERVIEWPRO_Comparison,RENDERVIEWPRO_OT_wipe):
        bpy.utils.register_class(cls)
    bpy.types.WindowManager.renderview_pro_comparison=bpy.props.PointerProperty(type=RENDERVIEWPRO_Comparison)
    if not bpy.app.background:
        _handle=bpy.types.SpaceImageEditor.draw_handler_add(draw,(),'WINDOW','POST_PIXEL')


def unregister():
    global _handle,_shader
    clear()
    native_views.clear()
    if _handle is not None:
        bpy.types.SpaceImageEditor.draw_handler_remove(_handle,'WINDOW')
        _handle=None
    _shader=None
    del bpy.types.WindowManager.renderview_pro_comparison
    for cls in (RENDERVIEWPRO_OT_wipe,RENDERVIEWPRO_Comparison):
        bpy.utils.unregister_class(cls)
