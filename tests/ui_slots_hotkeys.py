"""Dispatch real Blender events for viewer-scoped K, S and Home bindings."""
from pathlib import Path
from uuid import uuid4
import sys
import time
import traceback
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots

root = ROOT / 'dist' / ('slots-keys-' + uuid4().hex[:8])
slots.root_path = lambda: root
slots._settings_path = lambda: root.parent / (root.name+'-ui.json')
viewer.window_size._settings_path = lambda: root.parent / (root.name+'-window.json')
stage = 0
deadline = time.monotonic()+40


def key(value):
    window.event_simulate(type='MOUSEMOVE',value='NOTHING',x=region.x+50,y=region.y+100)
    window.event_simulate(type=value,value='PRESS',x=region.x+50,y=region.y+100)
    window.event_simulate(type=value,value='RELEASE',x=region.x+50,y=region.y+100)


def step():
    global stage,window,area,region,current,reference_path,missing_path
    try:
        assert time.monotonic()<deadline,stage
        if stage == 0:
            viewer.register()
            viewer._viewer_size.remember = lambda zoom=None: None
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            region = next(r for r in area.regions if r.type=='WINDOW')
            with bpy.context.temp_override(window=window,area=area,region=region):
                assert bpy.ops.renderview_pro.open_image(filepath=str(ROOT/'tests/images/transparent-patches.png')) == {'FINISHED'}
            current = viewer._opened_image
            stage = 1
        elif stage == 1:
            key('K')
            stage = 2
        elif stage == 2:
            assert len(slots._store.data['slots'])==1, 'K was not dispatched to Keep'
            key('K')
            stage = 3
        elif stage == 3:
            assert len(slots._store.data['slots'])==1, 'Repeated K duplicated the revision'
            key('S')
            stage = 4
        elif stage == 4:
            assert slots.visible(area), 'S was not dispatched to Slots'
            entry = slots._store.data['slots'][0]
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.renderview_pro.slot_select(identity=entry['id'])
            assert slots._image is not None
            key('HOME')
            stage = 5
        elif stage == 5:
            assert slots._image is None and area.spaces.active.image==current, (
                'Home did not restore current',slots._image,area.spaces.active.image,current,
                [(kc.name,km.name,i.idname) for kc in bpy.context.window_manager.keyconfigs for km in kc.keymaps for i in km.keymap_items if i.type=='HOME' and km.space_type=='IMAGE_EDITOR'])
            key('SPACE')
            stage=5.1
        elif stage == 5.1:
            assert slots._selected==slots._store.data['reference'],'Space did not select B'
            assert viewer._opened_image==current
            assert not window.screen.is_animation_playing,'Space started Blender playback'
            key('SPACE')
            stage=5.2
        elif stage == 5.2:
            assert slots._image is None and area.spaces.active.image==current,'Space did not return to Current'
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.renderview_pro.open_image(filepath=str(ROOT/'tests/images/hdr-patches.exr'))
                current=viewer._opened_image
                bpy.ops.renderview_pro.keep('EXEC_DEFAULT')
                unrelated,reference=slots._store.data['slots']
                bpy.ops.renderview_pro.slot_action(identity=reference['id'],action='REFERENCE')
                bpy.ops.renderview_pro.slot_select(identity=unrelated['id'])
            key('SPACE')
            stage=5.3
        elif stage == 5.3:
            assert slots._selected is None and area.spaces.active.image==current,'Unrelated slot did not return to Current first'
            key('SPACE')
            stage=5.4
        elif stage == 5.4:
            assert slots._selected==slots._store.data['reference']
            key('SPACE')
            stage=5.5
        elif stage == 5.5:
            assert slots._selected is None
            entry=next(e for e in slots._store.data['slots'] if e['id']==slots._store.data['reference'])
            reference_path=slots._store.path(entry)
            missing_path=reference_path.with_suffix('.missing-test')
            reference_path.rename(missing_path)
            key('SPACE')
            stage=5.6
        elif stage == 5.6:
            assert slots._selected is None and area.spaces.active.image==current,'Missing B replaced Current'
            missing_path.rename(reference_path)
            for entry in list(slots._store.data['slots']):
                slots._store.remove(entry['id'])
            key('SPACE')
            stage=5.7
        elif stage == 5.7:
            assert slots._selected is None and area.spaces.active.image==current
            assert not window.screen.is_animation_playing
            key('S')
            stage = 6
        elif stage == 6:
            assert not slots.visible(area)
            viewer.unregister()
            assert not any(i.idname in {'renderview_pro.keep','renderview_pro.current','renderview_pro.slots_toggle','renderview_pro.compare'}
                           for km in bpy.context.window_manager.keyconfigs.addon.keymaps for i in km.keymap_items)
            finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup; native K/repeated K/S/Home/Space Current-B-Current, unrelated slot returns Current, missing B and unassigned B preserve Current, no playback; PNG/EXR fixtures, no render; scoped bindings and cleanup\n')
            return None
        return .5
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT/'dist/ui-slots-hotkeys.log').write_text(message,encoding='utf-8')
    bpy.ops.wm.quit_blender()

bpy.app.timers.register(step,first_interval=1)
