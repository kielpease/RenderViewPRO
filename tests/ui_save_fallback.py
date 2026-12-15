"""Actual Blender file-browser saves with Windows preference off and OS routing."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
import sys
import time
import traceback
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer

output = ROOT / 'dist' / ('fallback-save-' + uuid4().hex[:8])
output.mkdir()
stage = case = 0
deadline = time.monotonic() + 75
cases = (('win32', 'PNG'), ('darwin', 'OPEN_EXR'), ('linux', 'PNG'), ('linux', 'OPEN_EXR'))


def invoke():
    platform, fmt = cases[case]
    # Patch only routing inputs, not the Blender file selector or exporter.
    prefs = SimpleNamespace(use_windows_save_dialog=False)
    with patch.object(viewer.sys, 'platform', platform), patch.object(viewer, '_preferences', return_value=prefs):
        assert not viewer._use_windows_file_dialogs(bpy.context)
        with bpy.context.temp_override(window=window, area=area, region=region):
            assert bpy.ops.renderview_pro.save_image('INVOKE_DEFAULT', original=True) == {'RUNNING_MODAL'}


def step():
    global stage, case, window, area, region, destination, source_bytes
    try:
        assert time.monotonic() < deadline, (stage, case)
        if stage == 0:
            viewer.register()
            viewer._viewer_size.remember = lambda zoom=None: None
            with patch.object(viewer, '_preferences', return_value=SimpleNamespace(use_windows_save_dialog=True)):
                for platform, expected in (('win32', True), ('darwin', False), ('linux', False)):
                    with patch.object(viewer.sys, 'platform', platform):
                        assert viewer._use_windows_file_dialogs(bpy.context) == expected
            bpy.context.scene.render.engine = 'CYCLES'
            bpy.context.scene.cycles.samples = 1
            bpy.context.scene.render.resolution_x = bpy.context.scene.render.resolution_y = 32
            bpy.context.scene.render.resolution_percentage = 100
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            bpy.ops.renderview_pro.render()
            stage = 1
        elif stage == 1:
            if viewer._session.status != 'Complete':
                return .1
            source_bytes = Path(viewer._session.image.filepath).read_bytes()
            invoke()
            stage = 2
        elif stage == 2:
            browser = next(((w,a) for w in bpy.context.window_manager.windows for a in w.screen.areas
                            if a.type == 'FILE_BROWSER'), None)
            if browser is None:
                return .1
            w,a = browser
            op = a.spaces.active.active_operator
            assert op.file_format == 'OPEN_EXR'
            fmt = cases[case][1]
            destination = output / (str(case) + viewer.image_export.FORMAT_EXTENSIONS[fmt])
            with bpy.context.temp_override(window=w,area=a):
                assert viewer.RENDERVIEWPRO_PT_save_format.poll(bpy.context)
                assert any(r.type == 'EXECUTE' and r.height > 60 for r in a.regions), 'Filename and Format rows must both fit'
                op.file_format = fmt
                assert op.filter_glob == '*' + viewer.image_export.FORMAT_EXTENSIONS[fmt]
                assert a.spaces.active.params.filter_glob == op.filter_glob
                assert a.spaces.active.params.filename.endswith(viewer.image_export.FORMAT_EXTENSIONS[fmt])
                op.filepath = str(destination.with_suffix('.png' if fmt == 'OPEN_EXR' else '.exr'))
                viewer.RENDERVIEWPRO_OT_save_image.check(op,bpy.context)
                assert op.filepath == str(destination)
                assert op.filter_glob == '*' + destination.suffix
                a.spaces.active.params.directory = str(output).encode()
                a.spaces.active.params.filename = destination.name
                if case == 2:
                    destination.write_bytes(b'previous disposable export')
            stage = 3
        elif stage == 3:
            w,a = next((w,a) for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type == 'FILE_BROWSER')
            with bpy.context.temp_override(window=w,area=a):
                if case == 0:
                    bpy.ops.screen.screenshot(filepath=str(ROOT / 'dist/blender-save-format-39.png'))
                if case == 3:
                    bpy.ops.file.cancel()
                else:
                    bpy.ops.file.execute()
            stage = 4
        elif stage == 4:
            if case == 3:
                assert not destination.exists()
            elif case == 2:
                assert destination.read_bytes() == b'previous disposable export'
                with bpy.context.temp_override(window=window,area=area,region=region):
                    assert bpy.ops.renderview_pro.confirm_overwrite('EXEC_DEFAULT',
                        filepath=str(destination),original=True,file_format='PNG') == {'FINISHED'}
                assert destination.read_bytes().startswith(b'\x89PNG')
            else:
                assert destination.is_file()
                if case == 1:
                    assert destination.read_bytes() == source_bytes
                else:
                    assert destination.read_bytes().startswith(b'\x89PNG')
            assert Path(viewer._session.image.filepath).read_bytes() == source_bytes
            case += 1
            if case < len(cases):
                invoke()
                stage = 2
            else:
                viewer.unregister()
                finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup Cycles on Windows; actual Blender file selectors, bottom Format panel, PNG/EXR, original byte copy, confirmed overwrite, cancellation; simulated darwin/linux routing; native Apple/Linux hardware untested\n')
                return None
        return .3
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT / 'dist' / 'ui-save-fallback.log').write_text(message,encoding='utf-8')
    bpy.ops.wm.quit_blender()

bpy.app.timers.register(step,first_interval=1)
