"""Shared scene/viewer destinations, configured unsaved roots, and legacy migration."""
from pathlib import Path
from types import SimpleNamespace
from time import monotonic
from uuid import uuid4
import json
import os
import sys
import traceback

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots, storage_paths, save_dialog, image_info
from renderview_pro.render_settings import output_paths
from renderview_pro.render_settings._shared import floating

root = ROOT / 'dist' / ('unified-paths-' + uuid4().hex[:8])
root.mkdir()
prefs = SimpleNamespace(unsaved_image_directory=str(root / 'unsaved-images'),
                        unsaved_slot_directory=str(root / 'unsaved-slots'))
storage_paths.preferences = lambda: prefs
slots._settings_path = lambda: root / 'slots-ui.json'
calls = []
save_dialog.choose = lambda **kw: calls.append(kw) or None
viewer._use_windows_file_dialogs = lambda context: True
stage = 0
deadline = monotonic() + 60


def save(**kw):
    with bpy.context.temp_override(window=window, area=area, region=canvas):
        assert bpy.ops.renderview_pro.save_image('INVOKE_DEFAULT', **kw) == {'CANCELLED'}
    return Path(calls[-1]['directory'])


def finish(error=None):
    report = {'result': 'FAIL' if error else 'PASS', 'error': error,
              'build': bpy.app.version_string, 'hash': bpy.app.build_hash.decode(),
              'checks': 'configured unsaved roots; current temp session retained; first-save slot migration; shared Original/As/Displayed folders; custom prefix; both picker routes; reused Settings repairs legacy absolute temp',
              'fixture': str(root)}
    (ROOT / 'dist/unified-paths-088.json').write_text(json.dumps(report, indent=2))
    print(report, flush=True)
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global stage, main, scene, window, area, canvas, project, source, source_bytes, session_root
    try:
        assert monotonic() < deadline, ('timeout', stage)
        if stage == 0:
            bpy.context.preferences.use_preferences_save = False
            bpy.context.preferences.view.use_save_prompt = False
            viewer.register()
            main, scene = bpy.context.window, bpy.context.scene
            scene.render.engine = 'CYCLES'
            source = bpy.data.images.load(str(ROOT / 'tests/images/hdr-patches.exr'))
            source_bytes = Path(source.filepath).read_bytes()
            image_info.imported(source, Path(source.filepath))
            viewer._opened_image = source
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            canvas = next(r for r in area.regions if r.type == 'WINDOW')
        elif stage == 1:
            assert save(original=True) == root / 'unsaved-images'
            assert Path(scene.render.filepath) == root / 'unsaved-images'
            with bpy.context.temp_override(window=window, area=area, region=canvas):
                slots.keep(bpy.context)
            session_root = slots._store.root
            assert session_root.parent == root / 'unsaved-slots'
            prefs.unsaved_slot_directory = str(root / 'next-session-slots')
            assert slots.ensure().root == session_root
            project = root / 'project'
            project.mkdir()
            with bpy.context.temp_override(window=main):
                bpy.ops.wm.save_as_mainfile(filepath=str(project / 'scene.blend'))
            assert scene.render.filepath == '//'
            assert slots._store.root == project / 'RenderViewPRO' / 'scene.blend'
            for kw in ({'original': True}, {'original': False}, {'displayed': True}):
                assert save(**kw).resolve() == project.resolve()
            scene.render.filepath = str(root / 'custom-output' / 'beauty_####')
            assert save(original=False) == root / 'custom-output'
            assert scene.render.filepath.endswith('beauty_####')
            # Existing Blender File View receives the same shared folder.
            viewer._use_windows_file_dialogs = lambda context: False
            with bpy.context.temp_override(window=window, area=area, region=canvas):
                assert bpy.ops.renderview_pro.save_image('INVOKE_DEFAULT', original=False) == {'RUNNING_MODAL'}
        elif stage == 2:
            browser = next(((w, a) for w in bpy.context.window_manager.windows for a in w.screen.areas
                            if a.type == 'FILE_BROWSER'), None)
            if browser is None:
                return .1
            w, a = browser
            assert Path(a.spaces.active.active_operator.filepath).parent == root / 'custom-output'
            with bpy.context.temp_override(window=w, area=a):
                bpy.ops.file.cancel()
        elif stage == 3:
            scene.render.filepath = str(Path(os.environ['ProgramFiles']) / 'Blender' / 'tmp') + '\\'
            with bpy.context.temp_override(window=window, area=area):
                bpy.ops.renderview_pro.open_render_settings('INVOKE_DEFAULT')
            assert scene.render.filepath == '//'
        elif stage == 4:
            if not floating._windows:
                return .1
            count = len(floating._windows)
            scene.render.filepath = str(Path(os.environ['ProgramFiles']) / 'Blender' / 'tmp') + '\\'
            with bpy.context.temp_override(window=window, area=area):
                bpy.ops.renderview_pro.open_render_settings('INVOKE_DEFAULT')
            assert len(floating._windows) == count
            assert scene.render.filepath == '//'
            assert Path(output_paths.directory(scene)).resolve() == project.resolve()
            assert Path(bpy.path.abspath(source.filepath)).read_bytes() == source_bytes
            finish()
            return
        stage += 1
    except Exception:
        finish(traceback.format_exc())
        return
    return .4


bpy.app.timers.register(step, first_interval=.5)
