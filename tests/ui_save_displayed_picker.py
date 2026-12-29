"""Exercise Save Displayed in the actual Blender file picker, including cancel."""
from pathlib import Path
from time import monotonic
from unittest.mock import patch
from uuid import uuid4
import json
import sys
import traceback

import bpy
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import levels, levels_adjustments as tone, slots
root = ROOT / 'dist' / ('displayed-picker-' + uuid4().hex[:8])
root.mkdir()
levels._settings_path = lambda: root / 'levels.json'
slots._settings_path = lambda: root / 'slots.json'
slots.root_path = lambda: root / 'slots'
stage, case = 0, 0
deadline = monotonic() + 45


def invoke():
    with bpy.context.temp_override(window=window, area=area, region=region):
        with patch.object(viewer, '_use_windows_file_dialogs', return_value=False):
            assert bpy.ops.renderview_pro.save_image('INVOKE_DEFAULT', displayed=True) == {'RUNNING_MODAL'}


def finish(error=None):
    report = {'result': 'FAIL' if error else 'PASS', 'error': error,
              'build': bpy.app.version_string, 'hash': bpy.app.build_hash.decode(),
              'checks': 'Blender picker PNG/EXR execution, format footer and cancellation'}
    (ROOT / 'dist/save-displayed-picker-validation.json').write_text(json.dumps(report, indent=2))
    print(report, flush=True)
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global stage, case, window, area, region, target
    try:
        assert monotonic() < deadline, 'Picker check timed out'
        if stage == 0:
            bpy.context.preferences.use_preferences_save = False
            bpy.context.preferences.view.use_save_prompt = False
            viewer.register()
            image = bpy.data.images.new('Picker fixture', width=16, height=16, float_buffer=True)
            image.pixels[:] = [.1, .2, .3, 1] * 256
            viewer._session.image = image
            viewer._session.status = 'Complete'
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            tone.set_recipe(exposure=1)
            invoke()
            stage = 1
        elif stage == 1:
            pair = next(((w, a) for w in bpy.context.window_manager.windows
                         for a in w.screen.areas if a.type == 'FILE_BROWSER'), None)
            if pair is None:
                return .2
            w, a = pair
            op = a.spaces.active.active_operator
            assert op.displayed and not op.original
            fmt = 'OPEN_EXR' if case == 1 else 'PNG'
            target = root / (f'output-{case}' + ('.exr' if case == 1 else '.png'))
            with bpy.context.temp_override(window=w, area=a):
                assert viewer.RENDERVIEWPRO_PT_save_format.poll(bpy.context)
                assert any(r.type == 'EXECUTE' and r.height > 100 for r in a.regions), 'Format/policy footer must fit'
                op.file_format = fmt
                a.spaces.active.params.directory = str(root).encode()
                a.spaces.active.params.filename = target.name
            stage = 2
        elif stage == 2:
            w, a = next((w,a) for w in bpy.context.window_manager.windows
                        for a in w.screen.areas if a.type == 'FILE_BROWSER')
            with bpy.context.temp_override(window=w, area=a):
                if case == 0:
                    bpy.ops.screen.screenshot(filepath=str(ROOT / 'dist/save-displayed-picker.png'))
                if case == 2:
                    bpy.ops.file.cancel()
                else:
                    bpy.ops.file.execute()
            stage = 3
        elif stage == 3:
            if case == 2:
                assert not target.exists()
                finish()
                return None
            assert target.exists()
            data = target.read_bytes()
            assert data.startswith(b'\x89PNG') if case == 0 else data.startswith(b'v/1\x01')
            case += 1
            invoke()
            stage = 1
        return .6
    except Exception:
        finish(traceback.format_exc())
        return None


bpy.app.timers.register(step, first_interval=.5)
