"""Keep main-window sidebar state and viewer geometry stable across Slots toggles."""
from pathlib import Path
from uuid import uuid4
import sys
import time
import traceback
import bpy

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots,pixel_inspector
root=ROOT/'dist'/('slots-layout-'+uuid4().hex[:8])
slots.root_path=lambda:root
slots._settings_path=lambda:root.parent/(root.name+'-ui.json')
viewer.window_size._settings_path=lambda:root.parent/(root.name+'-window.json')
stage=0
deadline=time.monotonic()+55


def signature(area):
    ui=next(r for r in area.regions if r.type=='UI')
    return {'sidebar':area.spaces.active.show_region_ui,'width':ui.width,'height':ui.height,
            'v0':tuple(ui.view2d.region_to_view(0,0)), 'v1':tuple(ui.view2d.region_to_view(100,100)),
            'scale':bpy.context.preferences.system.ui_scale}


def viewer_geometry():
    header=next(r for r in area.regions if r.type=='HEADER')
    return {'region':(region.x,region.y,region.width,region.height),
            'header':(header.x,header.y,header.width,header.height),
            'header_view':tuple(header.view2d.region_to_view(0,0)),
            'footer':pixel_inspector.footer_height(bpy.context,area),
            'image_view':tuple(region.view2d.region_to_view(0,0))}


def step():
    global stage,original,source,baseline,window,area,region,geometry
    try:
        assert time.monotonic()<deadline,stage
        if stage==0:
            if '--no-overlap' in sys.argv:
                bpy.context.preferences.system.use_region_overlap=False
            original=bpy.context.window
            source=next(a for a in original.screen.areas if a.type=='VIEW_3D')
            source.spaces.active.show_region_ui=True
            source.tag_redraw()
            stage=1
            return 1
        if stage==1:
            baseline=signature(source)
            assert baseline['width']>100,baseline
            viewer.register()
            viewer._viewer_size.remember=lambda zoom=None:None
            with bpy.context.temp_override(window=original,area=source):
                bpy.ops.renderview_pro.open()
            window=next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area=viewer._viewer_area(window)
            region=next(r for r in area.regions if r.type=='WINDOW')
            stage=1.5
            return 1
        if stage==1.5:
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.renderview_pro.open_image(filepath=str(ROOT/'tests/images/transparent-patches.png'))
                bpy.ops.renderview_pro.keep('EXEC_DEFAULT')
            stage=2
            return 1
        if stage==2:
            assert signature(source)==baseline,('Viewer opening changed main sidebar',baseline,signature(source))
            geometry=viewer_geometry()
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.renderview_pro.slots_toggle()
            stage=3
            return 1
        if stage==3:
            assert signature(source)==baseline,('Slots opening changed main sidebar',baseline,signature(source))
            assert viewer_geometry()==geometry,('Slots changed viewer geometry',geometry,viewer_geometry())
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.renderview_pro.slots_toggle()
            stage=4
            return 1
        if stage==4:
            assert signature(source)==baseline,('Slots closing changed main sidebar',baseline,signature(source))
            assert viewer_geometry()==geometry,('Slots closing moved viewer',geometry,viewer_geometry())
            viewer.unregister()
            assert signature(source)==baseline
            finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup PNG fixture, no render; main VIEW_3D N-panel visibility/width/zoom and global scale unchanged; viewer header/canvas/footer geometry unchanged across Slots open/close\n')
            return None
        return .3
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    name='ui-slot-layout-no-overlap.log' if '--no-overlap' in sys.argv else 'ui-slot-layout.log'
    (ROOT/'dist'/name).write_text(message,encoding='utf-8')
    bpy.ops.wm.quit_blender()

bpy.app.timers.register(step,first_interval=1)
