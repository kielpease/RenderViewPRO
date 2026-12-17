"""Native screenshot comparison, divider events, pixel source and dimensions."""
from pathlib import Path
from uuid import uuid4
from hashlib import sha256
import sys,traceback
import bpy
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots,comparison,pixel_inspector
root=ROOT/'dist'/('wipe-'+uuid4().hex[:8]);root.mkdir()
slots.root_path=lambda:root/'library'
slots._settings_path=lambda:root/'ui.json'
viewer.window_size._settings_path=lambda:root/'window.json'
stage=0
case=sys.argv[sys.argv.index('--case')+1] if '--case' in sys.argv else 'rgb'
engine=sys.argv[sys.argv.index('--engine')+1] if '--engine' in sys.argv else 'CYCLES'


def fixture(name,color,width=64,height=64):
    image=bpy.data.images.new(name,width=width,height=height,alpha=True)
    image.pixels.foreach_set(list(color)*(width*height))
    image.filepath_raw=str(root/name);image.file_format='PNG';image.save()
    bpy.data.images.remove(image)
    return root/name


def shot(name):
    path=root/(name+'.png')
    with bpy.context.temp_override(window=window,area=area):
        bpy.ops.screen.screenshot(filepath=str(path))
    image=bpy.data.images.load(str(path),check_existing=False)
    return image


def pixel(image,x,y):
    index=((int(y)+region.y)*image.size[0]+int(x)+region.x)*4
    return tuple(image.pixels[index:index+3])


def key(kind, target=None):
    target = target or region
    x, y = target.x + 30, target.y + min(100, target.height // 2)
    window.event_simulate(type='MOUSEMOVE',value='NOTHING',x=x,y=y)
    window.event_simulate(type=kind,value='PRESS',x=x,y=y)
    window.event_simulate(type=kind,value='RELEASE',x=x,y=y)


def step():
    global stage,window,area,region,a,b,bpixel,point,a_source,hashes,anchor,fitted_zoom
    try:
        if stage==0:
            a=fixture('A.png',(.8,.05,.1,1));b=fixture('B.png',(.05,.2,.7,.5 if case in {'transparent','white','checker'} else 1))
            hashes={p:sha256(p.read_bytes()).hexdigest() for p in (a,b)}
            viewer.register();viewer._viewer_size.remember=lambda zoom=None:None
            bpy.ops.renderview_pro.open()
            window=next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area=viewer._viewer_area(window);region=next(r for r in area.regions if r.type=='WINDOW')
            stage=1;return 1
        with bpy.context.temp_override(window=window,area=area,region=region):
            if stage==1:
                if case.startswith('cycles'):
                    scene=bpy.context.scene
                    scene.render.engine=engine;scene.cycles.samples=1
                    scene.render.resolution_x=scene.render.resolution_y=64
                    scene.render.resolution_percentage=100
                    scene.view_settings.view_transform='AgX'
                    scene.view_settings.exposure=.7
                    scene.view_settings.gamma=1.1
                    bpy.ops.renderview_pro.render()
                    stage=1.25
                    return .2
                bpy.ops.renderview_pro.open_image(filepath=str(b))
                stage=1.5
            if stage==1.25:
                if viewer._session.status=='Rendering':
                    return .2
                assert viewer._session.status=='Complete',viewer._session.status
                stage=1.5
            if stage==1.5:
                if case.startswith('agx'):
                    viewer._current_source().use_view_as_render=True
                    bpy.context.scene.view_settings.view_transform='AgX'
                    bpy.context.scene.view_settings.exposure=.7
                    bpy.context.scene.view_settings.gamma=1.1
                bpy.ops.renderview_pro.keep('EXEC_DEFAULT')
                bpy.ops.renderview_pro.open_image(filepath=str(a));a_source=viewer._current_source()
                bpy.ops.image.view_zoom_ratio(ratio=4)
                stage=1.75
            elif stage==1.75:
                bpy.ops.renderview_pro.compare()
                if case.endswith('red') or case.endswith('alpha'):
                    area.spaces.active.display_channels='RED' if case.endswith('red') else 'ALPHA'
                if case in {'white','checker'}:
                    bpy.context.window_manager.renderview_pro_background.mode=case.upper()
                stage=2
            elif stage==2:
                x0,y0=region.view2d.view_to_region(0,0,clip=False)
                x1,y1=region.view2d.view_to_region(1,1,clip=False)
                point=(x0+(x1-x0)*.75,y0+(y1-y0)*.2)
                native=shot('native-B');bpixel=pixel(native,*point);bpy.data.images.remove(native)
                bpy.ops.renderview_pro.current()
                key('W');stage=3
            elif stage==3:
                assert comparison.enabled(),comparison.error
                assert not comparison.error,comparison.error
                image=shot('wipe')
                actual=pixel(image,*point)
                bpy.data.images.remove(image)
                assert max(abs(x-y) for x,y in zip(bpixel,actual))<.015,('B native/wipe color mismatch',bpixel,actual,tuple(comparison._preview.pixels[:4]),tuple(comparison._reference.pixels[:4]))
                if case!='rgb':
                    viewer.unregister()
                    finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup {engine if case.startswith("cycles") else "PNG"} {case}; native versus wipe display {bpixel}/{actual}\n')
                    return None
                assert viewer._current_source()==a_source
                pixel_inspector.update_sample(window,area,*point)
                state=pixel_inspector.current_state(bpy.context)
                assert state.get('side')=='B' and state.get('image')==comparison._reference.as_pointer(),state
                bounds,divider,*_=comparison.geometry(region)
                y=(bounds[1]+bounds[3])/2
                for kind,value,x in (('LEFTMOUSE','PRESS',divider),('MOUSEMOVE','NOTHING',bounds[0]+(bounds[2]-bounds[0])*.25),('LEFTMOUSE','RELEASE',bounds[0]+(bounds[2]-bounds[0])*.25)):
                    window.event_simulate(type=kind,value=value,x=round(region.x+x),y=round(region.y+y))
                stage=4
            elif stage==4:
                assert abs(comparison.settings().position-.25)<.02,comparison.settings().position
                bpy.ops.renderview_pro.wipe(rotate=True)
                assert comparison.settings().orientation=='HORIZONTAL'
                bpy.ops.image.view_pan(offset=(10,0))
                stage=5
            elif stage==5:
                assert not comparison.error,comparison.error
                key('SPACE');stage=6
            elif stage==6:
                assert not comparison.enabled() and slots._selected==slots._store.data['reference']
                key('SPACE');stage=7
            elif stage==7:
                assert viewer._current_source()==a_source and slots._selected is None
                mismatched=fixture('wide-A.png',(.5,.05,.1,1),128,32)
                bpy.ops.renderview_pro.open_image(filepath=str(mismatched))
                bpy.ops.image.view_zoom_ratio(ratio=4)
                bpy.ops.renderview_pro.wipe();stage=8
            elif stage==8:
                data=comparison.geometry(region)
                assert data[2:]==((128,32),(64,64)),data
                comparison.settings().orientation='VERTICAL'
                x0,y0,x1,y1=data[0]
                sample=comparison.sample(region,x0+(x1-x0)*.9,y0+(y1-y0)*.5)
                assert sample and sample[1] is None,sample
                assert all(sha256(p.read_bytes()).hexdigest()==value for p,value in hashes.items())
                anchor=region.view2d.view_to_region(0,0,clip=False)
                bpy.ops.renderview_pro.compare()
                stage=9
            elif stage==9:
                actual=region.view2d.view_to_region(0,0,clip=False)
                assert max(abs(x-y) for x,y in zip(anchor,actual))<=1,('A/B pan origin changed',anchor,actual)
                assert area.spaces.active.zoom[0]==4
                bpy.ops.renderview_pro.current()
                stage=10
            elif stage==10:
                actual=region.view2d.view_to_region(0,0,clip=False)
                assert max(abs(x-y) for x,y in zip(anchor,actual))<=1,('B/A pan origin changed',anchor,actual)
                bpy.ops.renderview_pro.compare()
                bpy.ops.renderview_pro.current()
                bpy.ops.renderview_pro.compare()
                stage=11
            elif stage==11:
                actual=region.view2d.view_to_region(0,0,clip=False)
                assert max(abs(x-y) for x,y in zip(anchor,actual))<=1,('Rapid A/B changed pan origin',anchor,actual)
                assert area.spaces.active.zoom[0]==4
                header = next(r for r in area.regions if r.type == 'HEADER')
                key('SPACE', header)
                stage=12
            elif stage==12:
                assert slots._selected is None, 'Space over the header did not return to A'
                bpy.ops.renderview_pro.toolbar(action='SETTINGS')
                stage=13
            elif stage==13:
                x, y = region.x + region.width // 2, region.y + region.height // 2
                window.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
                window.event_simulate(type='LEFTMOUSE', value='PRESS', x=x, y=y)
                window.event_simulate(type='LEFTMOUSE', value='RELEASE', x=x, y=y)
                stage=14
            elif stage==14:
                key('SPACE')
                stage=15
            elif stage==15:
                assert slots._selected == slots._store.data['reference'], 'Space did not compare after leaving Render Settings'
                assert bpy.ops.renderview_pro.fit() == {'FINISHED'}
                stage=16
            elif stage==16:
                anchor = region.view2d.view_to_region(0, 0, clip=False)
                fitted_zoom = area.spaces.active.zoom_percentage
                key('SPACE')
                stage=17
            elif stage==17:
                assert slots._selected is None
                assert abs(area.spaces.active.zoom_percentage - fitted_zoom) < .01
                actual = region.view2d.view_to_region(0, 0, clip=False)
                assert max(abs(x-y) for x,y in zip(anchor,actual)) <= 1, ('Fit B to A', anchor, actual)
                assert bpy.ops.renderview_pro.fit() == {'FINISHED'}
                stage=18
            elif stage==18:
                bpy.ops.image.view_pan(offset=(7, -11))
                stage=19
            elif stage==19:
                anchor = region.view2d.view_to_region(0, 0, clip=False)
                fitted_zoom = area.spaces.active.zoom_percentage
                key('SPACE')
                stage=20
            elif stage==20:
                assert slots._selected == slots._store.data['reference']
                assert abs(area.spaces.active.zoom_percentage - fitted_zoom) < .01
                actual = region.view2d.view_to_region(0, 0, clip=False)
                assert max(abs(x-y) for x,y in zip(anchor,actual)) <= 1, ('Fit and pan A to B', anchor, actual)
                key('W')
                stage=21
            elif stage==21:
                assert comparison.enabled()
                assert abs(area.spaces.active.zoom_percentage - fitted_zoom) < .01
                actual = region.view2d.view_to_region(0, 0, clip=False)
                assert max(abs(x-y) for x,y in zip(anchor,actual)) <= 1, ('Entering wipe', anchor, actual)
                viewer.unregister()
                finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; case {case}; native/wipe B screenshot match {bpixel}; divider drag, horizontal, pan, W/Space/A/B, B pixel sampling, unequal dimensions, Fit A/B and shared pan through wipe, original hashes and cleanup\n')
                return None
        return .8
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT/'dist'/('ui-wipe.log' if case=='rgb' else f'ui-wipe-{case}{"-eevee" if engine=="BLENDER_EEVEE" else ""}.log')).write_text(message)
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(step,first_interval=1)
