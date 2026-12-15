"""Undo/redo must not leave removed Image RNA references in the viewer."""
from pathlib import Path
from uuid import uuid4
import sys
import traceback
import bpy

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots
root=ROOT/'dist'/('undo-'+uuid4().hex[:8])
slots.root_path=lambda:root
slots._settings_path=lambda:root.parent/(root.name+'-ui.json')
viewer.window_size._settings_path=lambda:root.parent/(root.name+'-window.json')
stage=0
render='--render' in sys.argv
wipe='--wipe' in sys.argv


def step():
    global stage,source,source_area,window,area,region,revision
    try:
        if stage==0:
            source=bpy.context.window
            source_area=next(a for a in source.screen.areas if a.type=='VIEW_3D')
            bpy.ops.ed.undo_push(message='Before viewer')
            bpy.data.objects['Cube'].location.x=2
            bpy.ops.ed.undo_push(message='Move cube')
            viewer.register()
            viewer._viewer_size.remember=lambda zoom=None:None
            bpy.ops.renderview_pro.open()
            window=next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area=viewer._viewer_area(window)
            region=next(r for r in area.regions if r.type=='WINDOW')
            stage=1
            return 1
        if stage==1:
            with bpy.context.temp_override(window=window,area=area,region=region):
                if render:
                    scene=bpy.context.scene
                    scene.render.engine='CYCLES'
                    scene.cycles.samples=1
                    scene.render.resolution_x=64
                    scene.render.resolution_y=64
                    scene.render.resolution_percentage=100
                    bpy.ops.renderview_pro.render()
                    stage=1.25
                    return 1
                bpy.ops.renderview_pro.open_image(filepath=str(ROOT/'tests/images/transparent-patches.png'))
            stage=1.5
        if stage==1.25:
            if viewer._session.status=='Rendering':
                return .2
            assert viewer._session.status=='Complete',viewer._session.status
            stage=1.5
        if stage==1.5:
            with bpy.context.temp_override(window=window,area=area,region=region):
                image=viewer._current_source()
                image[viewer.image_info.NOTE]='Retain current note'
                revision=image[viewer.image_info.INFO]['Image ID']
                bpy.ops.renderview_pro.keep('EXEC_DEFAULT')
                bpy.ops.renderview_pro.slots_toggle()
                bpy.context.window_manager.renderview_pro_inspector.show_readout=True
                if wipe:
                    bpy.ops.renderview_pro.wipe()
                    assert viewer.comparison.enabled(),viewer.comparison.error
            window.event_simulate(type='MOUSEMOVE',value='NOTHING',x=region.x+50,y=region.y+100)
            window.event_simulate(type='Z',value='PRESS',ctrl=True,x=region.x+50,y=region.y+100)
            window.event_simulate(type='Z',value='RELEASE',ctrl=True,x=region.x+50,y=region.y+100)
            stage=2
        elif stage==2:
            assert bpy.data.objects['Cube'].location.x==2,'Viewer Ctrl+Z undid the main scene'
            assert viewer._display_image() is not None
            with bpy.context.temp_override(window=source,area=source_area):
                bpy.ops.ed.undo()
            stage=3
        elif stage==3:
            assert bpy.data.objects['Cube'].location.x==0,'Main scene Undo was blocked'
            image=viewer._current_source()
            assert image and image[viewer.image_info.INFO]['Image ID']==revision
            assert image[viewer.image_info.NOTE]=='Retain current note'
            if wipe:
                assert viewer.comparison.enabled(),viewer.comparison.error
            area=viewer._viewer_area(window)
            assert area and area.spaces.active.image
            region=next(r for r in area.regions if r.type=='WINDOW')
            window.event_simulate(type='MOUSEMOVE',value='NOTHING',x=region.x+50,y=region.y+100)
            window.event_simulate(type='SPACE',value='PRESS',x=region.x+50,y=region.y+100)
            window.event_simulate(type='SPACE',value='RELEASE',x=region.x+50,y=region.y+100)
            stage=3.5
        elif stage==3.5:
            assert slots._selected==slots._store.data['reference'],'Space tracker did not survive Undo'
            with bpy.context.temp_override(window=source,area=source_area):
                bpy.ops.ed.redo()
            stage=4
        elif stage==4:
            assert bpy.data.objects['Cube'].location.x==2
            assert slots.selected_image() and slots._selected==slots._store.data['reference']
            assert viewer._current_source()[viewer.image_info.INFO]['Image ID']==revision
            area=viewer._viewer_area(window)
            with bpy.context.temp_override(window=window,area=area):
                bpy.ops.wm.window_close()
            with bpy.context.temp_override(window=source,area=source_area):
                bpy.ops.renderview_pro.open()
            stage=5
        elif stage==5:
            assert any(viewer._viewer_area(w) for w in bpy.context.window_manager.windows)
            assert viewer._display_image().has_data
            viewer.unregister()
            finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup {"CYCLES" if render else "PNG, no render"}; viewer Ctrl+Z scoped, main Undo/Redo restored current/notes/selected slot, drawer caches, close/reopen and cleanup\n')
            return None
        return 1
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT/'dist'/('ui-undo-cycles.log' if render else 'ui-undo.log')).write_text(message)
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(step,first_interval=1)
