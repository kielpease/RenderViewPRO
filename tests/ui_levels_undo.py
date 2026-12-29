"""Scene Undo must recover Levels previews without restoring orphan derived IDs."""
from array import array
from hashlib import sha256
from pathlib import Path
from time import monotonic
import json
import sys
import traceback

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import levels_adjustments as tone, pixel_inspector

stage = 0
deadline = monotonic() + 30


def digest(image):
    values = array('f', [0]) * len(image.pixels)
    image.pixels.foreach_get(values)
    return sha256(values.tobytes()).hexdigest()


def step():
    global stage, main, window, area, before, original_x
    try:
        assert monotonic() < deadline, stage
        if stage == 0:
            project = Path(json.loads((ROOT / 'dist/levels-adjustments-validation.json').read_text())['project']).resolve()
            assert project.is_relative_to((ROOT / 'dist').resolve())
            bpy.context.preferences.use_preferences_save = False
            bpy.context.preferences.view.use_save_prompt = False
            bpy.ops.wm.open_mainfile(filepath=str(project), load_ui=False)
            main = next(w for w in bpy.context.window_manager.windows if not w.screen.is_temporary)
            source_area = next(a for a in main.screen.areas if a.type == 'VIEW_3D')
            with bpy.context.temp_override(window=main, area=source_area):
                viewer.register()
                viewer._session.image = bpy.data.images['Original A']
                viewer._session.status = 'Complete'
                before = digest(viewer._session.image)
                bpy.ops.renderview_pro.open()
            tone.set_recipe(enabled=True, exposure=1)
        elif stage == 1:
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            assert area.spaces.active.image.get(tone.SOURCE)
            source_area = next(a for a in main.screen.areas if a.type == 'VIEW_3D')
            with bpy.context.temp_override(window=main, area=source_area):
                bpy.ops.ed.undo_push(message='Before Levels scene move')
                original_x = main.scene.objects['Cube'].location.x
                main.scene.objects['Cube'].location.x += 1
                bpy.ops.ed.undo_push(message='After Levels scene move')
        elif stage == 2:
            source_area = next(a for a in main.screen.areas if a.type == 'VIEW_3D')
            with bpy.context.temp_override(window=main, area=source_area):
                assert bpy.ops.ed.undo() == {'FINISHED'}
        elif stage == 3:
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            source, reason = pixel_inspector.source_image(area.spaces.active)
            assert source is not None, reason
            assert digest(source) == before
            assert tone.active() and area.spaces.active.image.get(tone.SOURCE)
            assert abs(main.scene.objects['Cube'].location.x - original_x) < 1e-6
            derived = {image.as_pointer() for image in bpy.data.images if image.get(tone.SOURCE)}
            cached = {image.as_pointer() for image in tone._cache.values()}
            assert derived == cached, 'Undo restored untracked Levels image IDs'
            report = {'result': 'PASS', 'build': bpy.app.version_string,
                      'hash': bpy.app.build_hash.decode(), 'checks': 'actual scene Undo, original checksum, active recipe and derived-ID cleanup'}
            (ROOT / 'dist/levels-undo-validation.json').write_text(json.dumps(report, indent=2))
            print(report, flush=True)
            viewer.unregister()
            bpy.ops.wm.quit_blender()
            return None
        stage += 1
        return .5
    except Exception:
        report = {'result': 'FAIL', 'error': traceback.format_exc()}
        (ROOT / 'dist/levels-undo-validation.json').write_text(json.dumps(report, indent=2))
        print(report, flush=True)
        bpy.ops.wm.quit_blender()
        return None


bpy.app.timers.register(step, first_interval=.5, persistent=True)
