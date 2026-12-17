import sys
import traceback
from pathlib import Path
import bpy

out=Path(__file__).resolve().parents[1] / "dist"
sys.path.insert(0,str(out.parent))
import renderview_pro as viewer
stage=0

def step():
    global stage, detached, area, region, origin, point, keymap, sampler, zoom, moved, fit_zoom
    ctx=bpy.context
    try:
        if stage==0:
            viewer.register()
            bpy.ops.renderview_pro.open()
            detached=next(w for w in ctx.window_manager.windows if viewer._viewer_area(w))
            area=viewer._viewer_area(detached)
            region=next(r for r in area.regions if r.type=='WINDOW')
            with ctx.temp_override(window=detached,area=area,region=region):
                bpy.ops.renderview_pro.open_image(filepath=str(out.parent/'tests/images/hdr-patches.exr'))
                bpy.ops.image.view_zoom_ratio(ratio=4)
            keymap=ctx.window_manager.keyconfigs.addon.keymaps['Image']
            sampler=keymap.keymap_items.new('image.sample','MIDDLEMOUSE','PRESS',head=True)
        elif stage==1:
            origin=region.view2d.view_to_region(0,0,clip=False)
            point=(region.x+region.width//2,region.y+region.height//2)
            detached.event_simulate(type='MOUSEMOVE',value='NOTHING',x=point[0],y=point[1])
        elif stage==2:
            detached.event_simulate(type='MIDDLEMOUSE',value='PRESS',x=point[0],y=point[1])
        elif stage==3:
            detached.event_simulate(type='MOUSEMOVE',value='NOTHING',x=point[0]+67,y=point[1]+41)
        elif stage==4:
            detached.event_simulate(type='MIDDLEMOUSE',value='RELEASE',x=point[0]+67,y=point[1]+41)
        elif stage==5:
            moved=region.view2d.view_to_region(0,0,clip=False)
            assert abs(moved[0]-origin[0])>20 and abs(moved[1]-origin[1])>20,(origin,moved)
            assert any(i.idname=='image.sample' and i.type=='MIDDLEMOUSE' and i.active for i in ctx.window_manager.keyconfigs.user.keymaps['Image'].keymap_items)
            zoom=area.spaces.active.zoom_percentage
            detached.event_simulate(type='WHEELUPMOUSE',value='PRESS',x=point[0],y=point[1])
        elif stage==6:
            assert area.spaces.active.zoom_percentage > zoom
            with ctx.temp_override(window=detached,area=area,region=region):
                assert bpy.ops.renderview_pro.fit() == {'FINISHED'}
        elif stage==7:
            fit_zoom=area.spaces.active.zoom_percentage
            with ctx.temp_override(window=detached,area=area,region=region):
                bpy.ops.image.view_zoom_ratio(ratio=1)
        elif stage==8:
            assert abs(area.spaces.active.zoom_percentage - fit_zoom) > 1
            for value in ('PRESS', 'RELEASE', 'PRESS', 'RELEASE'):
                detached.event_simulate(type='LEFTMOUSE',value=value,x=point[0],y=point[1])
        elif stage==9:
            assert abs(area.spaces.active.zoom_percentage - fit_zoom) < .1
            assert not ctx.window_manager.renderview_pro_inspector.show_readout
            x,y=region.view2d.view_to_region(.5,.5,clip=False)
            point=(region.x+x,region.y+y)
            detached.event_simulate(type='RIGHTMOUSE',value='PRESS',x=point[0],y=point[1])
        elif stage==10:
            assert viewer.pixel_inspector.readout_visible(ctx, detached)
            assert 'raw' in viewer.pixel_inspector._states[detached.as_pointer()]
            detached.event_simulate(type='RIGHTMOUSE',value='RELEASE',x=point[0],y=point[1])
        else:
            assert not viewer.pixel_inspector.readout_visible(ctx, detached)
            keymap.keymap_items.remove(sampler)
            (out/'viewer-mmb.log').write_text(f'PASS MMB pan with conflicting native sampler, wheel zoom, two-click Fit and temporary right-button pixel readout on Blender {bpy.app.version_string} {bpy.app.build_hash!r}: {origin} to {moved}')
            viewer.unregister()
            bpy.ops.wm.quit_blender()
            return None
        stage+=1
        return .25
    except Exception:
        (out/'viewer-mmb.log').write_text(traceback.format_exc())
        bpy.ops.wm.quit_blender()
        return None

bpy.app.timers.register(step,first_interval=1)
