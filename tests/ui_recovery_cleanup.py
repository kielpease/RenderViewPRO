"""Exercise cleanup confirmation cancellation and explicit execution in Blender."""
from pathlib import Path
from uuid import uuid4
import json
import sys
import traceback
import bpy
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots, levels
from renderview_pro.slot_store import SlotStore
root = ROOT / 'dist' / ('cleanup-ui-' + uuid4().hex[:8])
root.mkdir()
slots.root_path = lambda: root / 'library'
slots._settings_path = lambda: root / 'slots-ui.json'
levels._settings_path = lambda: root / 'levels-ui.json'
stage = 0


def finish(error=None):
    print({'result': 'FAIL' if error else 'PASS', 'error': error,
           'checks': 'cleanup dialog cancel preserves files; confirmed operator removes older assets only'}, flush=True)
    (ROOT / 'dist/cleanup-ui-validation.json').write_text(json.dumps({'result': 'FAIL' if error else 'PASS', 'error': error}))
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global stage, window, a, b, library
    try:
        if stage == 0:
            bpy.context.preferences.use_preferences_save = False
            bpy.context.preferences.view.use_save_prompt = False
            viewer.register()
            window = bpy.context.window
            store = SlotStore(root / 'library')
            source = root / 'fixture.exr'
            source.write_bytes(b'disposable')
            a, _ = store.keep(source, 'a', {}, '', lambda e: None)
            b, _ = store.keep(source, 'b', {}, '', lambda e: None)
            store.remove(a['id'])
            store.update(b['id'], note='advance recovery')
            slots._store = store
            library = str(store.root.resolve())
            assert bpy.ops.renderview_pro.cleanup_recovery('INVOKE_DEFAULT') == {'RUNNING_MODAL'}
        elif stage == 1:
            window.event_simulate(type='ESC', value='PRESS')
            window.event_simulate(type='ESC', value='RELEASE')
        elif stage == 2:
            assert slots._store.path(a).exists(), 'Cancel deleted an asset'
            plan = slots._store.cleanup_plan(slots._cleanup_protected_paths())
            assert bpy.ops.renderview_pro.cleanup_recovery('EXEC_DEFAULT', library=library, token=plan['token']) == {'FINISHED'}
            assert not slots._store.path(a).exists() and slots._store.path(b).exists()
            finish()
            return None
        stage += 1
        return .5
    except Exception:
        finish(traceback.format_exc())
        return None


bpy.app.timers.register(step, first_interval=.5)
