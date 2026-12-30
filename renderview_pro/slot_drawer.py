"""Viewer-local Slots overlay; never resizes Blender regions or native sidebars."""
import bpy
import blf
import gpu
from math import sin,cos,pi
from time import monotonic
from gpu_extras.batch import batch_for_shader

from . import slots, pixel_inspector, levels

_handle = None
_in_viewer = None
_images = {}
_textures = {}
_scroll = 0
_pointer = None
_drag = None
_error_reported = False
_hover_since = 0
_photo_shader = None
_last_preview_click = None


def clear():
    global _scroll, _pointer, _drag, _last_preview_click
    _textures.clear()
    for image in _images.values():
        try:
            bpy.data.images.remove(image)
        except ReferenceError:
            pass
    _images.clear()
    _scroll, _pointer, _drag = 0, None, None
    _last_preview_click = None


def deactivate():
    global _pointer,_drag,_last_preview_click
    _pointer,_drag=None,None
    _last_preview_click = None


def prepare():
    if slots._store is None or bpy.app.background:
        return
    for entry in slots._store.data['slots']:
        key = entry['id']
        if key not in _images:
            path = slots._store.thumb(entry)
            if not path.is_file():
                continue
            try:
                image = bpy.data.images.load(str(path),check_existing=False)
                image.name = 'RenderView PRO slot thumbnail'
                # These PNGs already contain the display conversion. Treat
                # their encoded values as UI colors rather than scene data.
                image.colorspace_settings.name = 'Non-Color'
                _images[key] = image
            except RuntimeError:
                continue


def _inside(rect,x,y):
    return rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]


def _dimensions(entry):
    try:
        width,height = entry['metadata']['Dimensions'].replace('×','x').split('x')
        width,height = int(width),int(height)
        if width>0 and height>0:
            return width,height
    except (KeyError,ValueError,TypeError):
        pass
    return 256,160


def layout(context,area,region):
    global _scroll
    scale = max(1,context.preferences.system.ui_scale)
    right = region.width-8*scale
    # Coexist with a deliberately opened native inspector without changing it.
    for other in area.regions:
        if (other.type=='UI' and area.spaces.active.show_region_ui and other.width>30
                and region.x < other.x < region.x+region.width):
            right = min(right,other.x-region.x-8*scale)
    # Keep at least 55% of the available canvas visible. The saved preference
    # survives a smaller window; only its effective width is constrained here.
    maximum_width = max(1,min(600*scale,(right-8*scale)*(.35 if levels._shown else .45)))
    minimum_width = min(180*scale,maximum_width)
    width = max(minimum_width,min(slots.drawer_width*scale,maximum_width))
    left = max(0,right-width)
    bottom = (pixel_inspector.footer_height(context,area) if context.window_manager.renderview_pro_inspector.show_readout else pixel_inspector.canvas_bottom(context,area)) + 6*scale
    top = region.height-6*scale
    content_top = top-64*scale
    content_bottom = bottom+6*scale
    cards=[]
    total=0
    entries=slots._store.data['slots'] if slots._store else []
    for index in range(8):
        entry=entries[index] if index<len(entries) else None
        if entry:
            w,h=_dimensions(entry)
            height=max(90*scale,(width-20*scale)*h/w)
        else:
            height=52*scale
        cards.append({'entry':entry,'index':index,'height':height})
        total+=height+8*scale
    maximum=max(0,total-max(1,content_top-content_bottom))
    _scroll=max(0,min(_scroll,maximum))
    cursor=content_top+_scroll
    hits=[]
    for card in cards:
        rect=(left+8*scale,cursor-card['height'],right-12*scale,cursor)
        card['rect']=rect
        card['buttons']=[]
        entry=card['entry']
        if entry:
            button_width=(rect[2]-rect[0])/3
            for i,(action,text) in enumerate((('INFO',''),('LOCK',''),('REMOVE','×'))):
                button=(rect[0]+i*button_width,rect[1],rect[0]+(i+1)*button_width,rect[1]+25*scale)
                if button[1]>=content_bottom and button[3]<=content_top:
                    card['buttons'].append({'rect':button,'action':action,'text':text})
            reference=(rect[2]-28*scale,rect[3]-25*scale,rect[2]-3*scale,rect[3]-3*scale)
            if reference[1]>=content_bottom and reference[3]<=content_top:
                card['buttons'].append({'rect':reference,'action':'REFERENCE','text':'B'})
        cursor=rect[1]-8*scale
        if rect[3]>content_bottom and rect[1]<content_top:
            hits.append(card)
    return {'scale':scale,'width_limits':(minimum_width/scale,maximum_width/scale),
            'grip':(left-4*scale,bottom,left+7*scale,top),
            'bounds':(left,bottom,right,top),'content':(left,content_bottom,right,content_top),
            'cards':hits,'max_scroll':maximum,'header_close':(right-30*scale,top-29*scale,right-5*scale,top-4*scale),
            'current':(left+8*scale,top-58*scale,right-8*scale,top-32*scale),
            'scrollbar':(right-8*scale,content_bottom,right-3*scale,content_top)}


def _rect(rect,color,clip=None):
    x0,y0,x1,y1=rect
    if clip:
        x0,y0,x1,y1=max(x0,clip[0]),max(y0,clip[1]),min(x1,clip[2]),min(y1,clip[3])
    if x1<=x0 or y1<=y0:
        return
    shader=gpu.shader.from_builtin('UNIFORM_COLOR')
    batch=batch_for_shader(shader,'TRI_FAN',{'pos':[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]})
    shader.bind()
    shader.uniform_float('color',color)
    batch.draw(shader)


def _text(value,x,y,width,size,color=(.94,.94,.94,1)):
    value=str(value)
    blf.size(0,size)
    while value and blf.dimensions(0,value)[0]>max(0,width):
        value=value[:-1]
    blf.color(0,*color)
    blf.position(0,x,y,0)
    blf.draw(0,value)


def _arc(cx,cy,radius,start,end,scale,color):
    points=[]
    for index in range(33):
        angle=start+(end-start)*index/32
        for r in (radius,radius-1.5*scale):
            points.append((cx+cos(angle)*r,cy+sin(angle)*r))
    shader=gpu.shader.from_builtin('UNIFORM_COLOR')
    shader.bind()
    shader.uniform_float('color',color)
    batch_for_shader(shader,'TRI_STRIP',{'pos':points}).draw(shader)


def _icon(action,rect,locked,scale,color):
    cx,cy=(rect[0]+rect[2])/2,(rect[1]+rect[3])/2
    if action=='INFO':
        _arc(cx,cy,7*scale,0,2*pi,scale,color)
        _rect((cx-.8*scale,cy-4*scale,cx+.8*scale,cy+1*scale),color)
        _rect((cx-.8*scale,cy+3*scale,cx+.8*scale,cy+4.5*scale),color)
    else:
        _rect((cx-5*scale,cy-7*scale,cx+5*scale,cy+1*scale),color)
        offset=0 if locked else 4*scale
        _arc(cx+offset,cy+3*scale,4*scale,0,pi,scale,color)
        _rect((cx+(2.5 if locked else 6.5)*scale,cy+scale,cx+(4 if locked else 8)*scale,cy+3*scale),color)
        if locked:
            _rect((cx-4*scale,cy+scale,cx-2.5*scale,cy+3*scale),color)


def _tooltip(data):
    if _pointer is None or _drag is not None or monotonic()-_hover_since<.6:
        return
    x,y=_pointer
    message=None
    if _inside(data['grip'],x,y):
        message='Drag to resize Slots; width is remembered'
    elif _inside(data['header_close'],x,y):
        message='Close Slots (S)'
    elif _inside(data['current'],x,y):
        message='Current Render (Home); compare with B (Space)'
    else:
        for card in data['cards']:
            for button in card['buttons']:
                if _inside(button['rect'],x,y):
                    message={'INFO':'Slot info, name, note and storage',
                             'LOCK':'Unlock slot' if card['entry'].get('locked') else 'Lock slot against removal/replacement',
                             'REMOVE':'Unlock before removing' if card['entry'].get('locked') else 'Remove slot (original stays archived)',
                             'REFERENCE':'Set reference B; compare with Current (Space)'}[button['action']]
    if message:
        scale=data['scale']
        blf.size(0,11*scale)
        width=blf.dimensions(0,message)[0]+16*scale
        right=min(data['bounds'][2],x+width)
        left=max(2,right-width)
        bottom=max(data['bounds'][1],y-34*scale)
        _rect((left,bottom,right,bottom+26*scale),(.025,.025,.025,.97))
        _text(message,left+8*scale,bottom+9*scale,right-left-12*scale,11*scale)


def _photo(entry,rect,clip):
    global _photo_shader
    key=entry['id']
    image=_images.get(key)
    if image is None:
        return False
    if key not in _textures:
        _textures[key]=gpu.texture.from_image(image)
    width,height=_dimensions(entry)
    # Crop the baked frame from both 0.0.40 and higher-resolution thumbnails.
    ratio=min(244/width,148/height)
    w,h=max(1,round(width*ratio)),max(1,round(height*ratio))
    u0,v0=(256-w)//2/256,(160-h)//2/160
    u1,v1=u0+w/256,v0+h/160
    x0,y0,x1,y1=rect
    ratio=min((x1-x0)/width,(y1-y0)/height)
    pw,ph=width*ratio,height*ratio
    x0,x1=(x0+x1-pw)/2,(x0+x1+pw)/2
    y0,y1=(y0+y1-ph)/2,(y0+y1+ph)/2
    cy0,cy1=max(y0,clip[1]),min(y1,clip[3])
    if cy1<=cy0:
        return True
    cv0=v0+(v1-v0)*(cy0-y0)/(y1-y0)
    cv1=v0+(v1-v0)*(cy1-y0)/(y1-y0)
    if _photo_shader is None:
        info=gpu.types.GPUShaderCreateInfo()
        info.vertex_in(0,'VEC2','pos')
        info.vertex_in(1,'VEC2','texCoord')
        interface=gpu.types.GPUStageInterfaceInfo('slot_photo_uv')
        interface.smooth('VEC2','uv')
        info.vertex_out(interface)
        info.push_constant('MAT4','ModelViewProjectionMatrix')
        info.push_constant('VEC2','strip_edges')
        info.sampler(0,'FLOAT_2D','image')
        info.fragment_out(0,'VEC4','fragColor')
        info.vertex_source('void main(){uv=texCoord;gl_Position=ModelViewProjectionMatrix*vec4(pos,0,1);}')
        # Bake translucent strips into the thumbnail RGB. Its opaque alpha
        # prevents Blender's final overlay pass showing the main image here.
        info.fragment_source('vec3 linear(vec3 c){return mix(c/12.92,pow(max((c+0.055)/1.055,vec3(0)),vec3(2.4)),greaterThan(c,vec3(.04045)));} vec3 display(vec3 c){return mix(c*12.92,1.055*pow(max(c,vec3(0)),vec3(1.0/2.4))-.055,greaterThan(c,vec3(.0031308)));} void main(){vec3 c=linear(texture(image,uv).rgb); if(gl_FragCoord.y<strip_edges.x || gl_FragCoord.y>strip_edges.y)c*=0.52;fragColor=vec4(pow(max(display(c),vec3(0)),vec3(2.2)),1);}')
        _photo_shader=gpu.shader.create_from_info(info)
    shader=_photo_shader
    batch=batch_for_shader(shader,'TRI_FAN',{
        'pos':[(x0,cy0),(x1,cy0),(x1,cy1),(x0,cy1)],
        'texCoord':[(u0,cv0),(u1,cv0),(u1,cv1),(u0,cv1)]})
    shader.bind()
    shader.uniform_sampler('image',_textures[key])
    shader.uniform_float('ModelViewProjectionMatrix',gpu.matrix.get_projection_matrix() @ gpu.matrix.get_model_view_matrix())
    scale=max(1,bpy.context.preferences.system.ui_scale)
    viewport=gpu.state.viewport_get()
    shader.uniform_float('strip_edges',(viewport[1]+rect[1]+25*scale,viewport[1]+rect[3]-25*scale))
    batch.draw(shader)
    return True


def draw():
    global _error_reported
    context=bpy.context
    if not slots._shown or _in_viewer is None or not _in_viewer(context):
        return
    area,region=context.area,context.region
    previous_blend=gpu.state.blend_get()
    try:
        data=layout(context,area,region)
        scale=data['scale']
        left,bottom,right,top=data['bounds']
        clip=data['content']
        gpu.state.blend_set('ALPHA')
        _rect(data['bounds'],(.055,.055,.055,.92))
        _text('Slots',left+10*scale,top-21*scale,right-left-50*scale,13*scale)
        close=data['header_close']
        _text('×',close[0]+6*scale,close[1]+5*scale,close[2]-close[0],16*scale)
        _rect(data['current'],(.2,.39,.64,.65) if slots._selected is None else (.2,.2,.2,.7))
        current=data['current']
        _text('A  ·  Current Render  ·  Home',current[0]+7*scale,current[1]+8*scale,current[2]-current[0]-10*scale,11*scale)
        for card in data['cards']:
            entry=card['entry']
            x0,y0,x1,y1=card['rect']
            _rect(card['rect'],(.11,.11,.11,1),clip)
            if entry:
                loaded=_photo(entry,card['rect'],clip)
                if not loaded and clip[1]<y0+card['height']/2<clip[3]:
                    _text('Preview unavailable',x0+8*scale,y0+card['height']/2,x1-x0-16*scale,11*scale)
                selected=entry['id']==slots._selected
                border=(.19,.47,.95,1) if selected else (.28,.28,.28,.9)
                thick=(3 if selected else 1)*scale
                for edge in ((x0,y0,x1,y0+thick),(x0,y1-thick,x1,y1),(x0,y0,x0+thick,y1),(x1-thick,y0,x1,y1)):
                    _rect(edge,border,clip)
                label=(x0+thick,y1-25*scale,x1-thick,y1-thick)
                if label[1]>=clip[1] and label[3]<=clip[3]:
                    if not loaded:
                        _rect(label,(.055,.055,.055,1))
                    _text(f'{card["index"]+1:02d}  {entry["name"]}',x0+8*scale,y1-17*scale,x1-x0-42*scale,11*scale)
                for button in card['buttons']:
                    rect=button['rect']
                    hover=_pointer is not None and _inside(rect,*_pointer)
                    disabled=button['action']=='REMOVE' and entry.get('locked')
                    reference=button['action']=='REFERENCE' and entry['id']==slots._store.data['reference']
                    if reference or (hover and not disabled):
                        _rect(rect,(.06,.5,.16,1) if reference else (.13,.24,.4,1))
                    if button['action'] in {'INFO','LOCK'}:
                        _icon(button['action'],rect,entry.get('locked'),scale,(.95,.95,.95,1))
                        continue
                    blf.size(0,11*scale)
                    tw=blf.dimensions(0,button['text'])[0]
                    _text(button['text'],(rect[0]+rect[2]-tw)/2,rect[1]+8*scale,rect[2]-rect[0],11*scale,
                          (.5,.5,.5,1) if disabled else (.95,.95,.95,1))
            elif y0>=clip[1] and y1<=clip[3]:
                _text(f'{card["index"]+1:02d}  Empty',x0+10*scale,y0+card['height']/2-4*scale,x1-x0-20*scale,11*scale,(.6,.6,.6,1))
        if data['max_scroll']>0:
            bar=data['scrollbar']
            _rect(bar,(.2,.2,.2,.7))
            span=bar[3]-bar[1]
            thumb_height=max(24*scale,span*span/(span+data['max_scroll']))
            thumb_top=bar[3]-(span-thumb_height)*_scroll/data['max_scroll']
            _rect((bar[0],thumb_top-thumb_height,bar[2],thumb_top),(.55,.55,.55,.9))
        # Highlight a generous resize target without stealing image clicks.
        hover=_drag=='WIDTH' or (_pointer is not None and _inside(data['grip'],*_pointer))
        _rect((left,bottom,left+4*scale,top),(.3,.6,.95,.95) if hover else (.4,.4,.4,.8))
        middle=(bottom+top)/2
        for offset in (-8,0,8):
            _rect((left,middle+(offset-2)*scale,left+4*scale,middle+(offset+2)*scale),(.8,.8,.8,1))
        if slots.error:
            _text(slots.error,left+8*scale,bottom+9*scale,right-left-16*scale,10*scale,(1,.6,.3,1))
        _tooltip(data)
    except Exception as failure:
        if not _error_reported:
            print(f'RenderView PRO Slots drawing failed: {failure}')
            _error_reported=True
    finally:
        gpu.state.blend_set(previous_blend)


def _show_slot_menu(context, entry):
    identity = entry['id']
    locked = entry.get('locked', False)

    def draw(menu, _context):
        layout = menu.layout
        layout.operator_context = 'INVOKE_DEFAULT'
        layout.operator('renderview_pro.slot_select', text='Preview Slot').identity = identity
        for action, text, icon in (
            ('REFERENCE', 'Set as B', 'CHECKMARK'),
            ('INFO', 'Slot Info', 'INFO'),
            ('LOCK', 'Unlock Slot' if locked else 'Lock Slot', 'UNLOCKED' if locked else 'LOCKED'),
            ('REMOVE', 'Remove Slot', 'X'),
        ):
            row = layout.row()
            row.enabled = action != 'REMOVE' or not locked
            operator = row.operator('renderview_pro.slot_action', text=text, icon=icon)
            operator.identity = identity
            operator.action = action

    context.window_manager.popup_menu(draw, title=entry['name'])


def handle_event(context,window,area,event):
    global _scroll,_pointer,_drag,_hover_since,_last_preview_click
    if not slots._shown or context.window!=window or getattr(context,'region_popup',None) is not None:
        return False
    region=next((r for r in area.regions if r.type=='WINDOW'),None)
    if region is None:
        return False
    x,y=event.mouse_x-region.x,event.mouse_y-region.y
    data=layout(context,area,region)
    scale=data['scale']
    grip=_inside(data['grip'],x,y)
    inside=_inside(data['bounds'],x,y) or grip
    if event.type=='WINDEACTIVATE':
        _last_preview_click = None
        deactivate()
        area.tag_redraw()
        return False
    if _drag is not None:
        if event.type in {'MOUSEMOVE','INBETWEEN_MOUSEMOVE'}:
            if _drag=='WIDTH':
                low,high=data['width_limits']
                slots.drawer_width=max(low,min(high,(data['bounds'][2]-x)/scale))
            else:
                bar=data['scrollbar']
                _scroll=max(0,min(data['max_scroll'],data['max_scroll']*(bar[3]-y)/max(1,bar[3]-bar[1])))
            area.tag_redraw()
            return 'RESIZE' if _drag=='WIDTH' else True
        if event.type=='LEFTMOUSE' and event.value=='RELEASE':
            if _drag=='WIDTH':
                try:
                    slots.save_settings()
                except OSError as failure:
                    slots.error=f'Could not remember Slots width: {failure}'
            _drag=None
            area.tag_redraw()
            return True
    if event.type in {'MOUSEMOVE','INBETWEEN_MOUSEMOVE'}:
        previous=_pointer
        _pointer=(x,y) if inside else None
        if previous!=_pointer:
            _hover_since=monotonic()
            area.tag_redraw()
        return 'RESIZE' if grip else inside
    if event.type=='TIMER' and (_drag=='WIDTH' or grip):
        area.tag_redraw()
        return 'RESIZE'
    if event.type=='TIMER' and inside and _pointer is not None:
        if monotonic()-_hover_since>=.6:
            area.tag_redraw()
        return True
    if not inside:
        if event.type in {'LEFTMOUSE','RIGHTMOUSE'} and event.value=='PRESS':
            _last_preview_click = None
        return False
    if event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:
        _scroll+=(-1 if event.type=='WHEELUPMOUSE' else 1)*55*scale
        _scroll=max(0,min(data['max_scroll'],_scroll))
        area.tag_redraw()
        return True
    if event.type == 'RIGHTMOUSE' and event.value == 'PRESS':
        _last_preview_click = None
        card = next((card for card in data['cards'] if card['entry'] is not None
                     and _inside(card['rect'], x, y) and _inside(data['content'], x, y)), None)
        if card is not None:
            with context.temp_override(window=window, area=area, region=region):
                _show_slot_menu(context, card['entry'])
            area.tag_redraw()
        return True
    if event.type=='LEFTMOUSE' and event.value in {'PRESS','DOUBLE_CLICK'}:
        previous_click, _last_preview_click = _last_preview_click, None
        _hover_since=monotonic()
        if grip:
            _drag='WIDTH'
            return 'RESIZE'
        if data['max_scroll']>0 and _inside(data['scrollbar'],x,y):
            _drag='SCROLL'
            return True
        with context.temp_override(window=window,area=area,region=region):
            try:
                if _inside(data['header_close'],x,y):
                    bpy.ops.renderview_pro.slots_toggle('EXEC_DEFAULT')
                elif _inside(data['current'],x,y):
                    bpy.ops.renderview_pro.current('EXEC_DEFAULT')
                else:
                    for card in data['cards']:
                        if card['entry'] is None or not _inside(card['rect'],x,y) or not _inside(data['content'],x,y):
                            continue
                        entry=card['entry']
                        button=next((b for b in card['buttons'] if _inside(b['rect'],x,y)),None)
                        if button is not None:
                            if button['action']!='REMOVE' or not entry.get('locked'):
                                bpy.ops.renderview_pro.slot_action('INVOKE_DEFAULT',identity=entry['id'],action=button['action'])
                        else:
                            now = monotonic()
                            interval = context.preferences.inputs.mouse_double_click_time / 1000
                            if (previous_click is not None and previous_click[0] == entry['id']
                                    and now - previous_click[1] <= interval
                                    and max(abs(x-previous_click[2]),abs(y-previous_click[3])) <= 5*scale):
                                bpy.ops.renderview_pro.slot_action('EXEC_DEFAULT',identity=entry['id'],action='REFERENCE')
                            else:
                                bpy.ops.renderview_pro.slot_select('EXEC_DEFAULT',identity=entry['id'])
                                _last_preview_click = (entry['id'], now, x, y)
                        break
            except RuntimeError:
                pass  # Operators already show their own actionable error.
        area.tag_redraw()
        return True
    return event.type in {'LEFTMOUSE','RIGHTMOUSE','MIDDLEMOUSE'}


def register(in_viewer):
    global _handle,_in_viewer,_error_reported
    _in_viewer=in_viewer
    _error_reported=False
    if not bpy.app.background:
        _handle=bpy.types.SpaceImageEditor.draw_handler_add(draw,(),'WINDOW','POST_PIXEL')


def unregister():
    global _handle,_in_viewer,_photo_shader
    if _handle is not None:
        bpy.types.SpaceImageEditor.draw_handler_remove(_handle,'WINDOW')
        _handle=None
    clear()
    _photo_shader=None
    _in_viewer=None
