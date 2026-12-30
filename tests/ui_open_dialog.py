"""Actual Blender Open selectors and native Open operator routing.

--native opens Windows Open for a manual PNG selection (or --cancel).
"""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
import time
import traceback
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import save_dialog

stage = case = 0
deadline = time.monotonic() + 90
native = '--native' in sys.argv
names = ('transparent-patches.png', 'hdr-patches.exr', None)


def invoke_blender():
    with patch.object(viewer, '_preferences', return_value=SimpleNamespace(use_windows_save_dialog=False)):
        with patch.object(viewer, '_use_windows_file_dialogs', return_value=False):
            with bpy.context.temp_override(window=window,area=area,region=region):
                assert bpy.ops.renderview_pro.open_image('INVOKE_DEFAULT', approved=True) == {'RUNNING_MODAL'}


def native_checks():
    with bpy.context.temp_override(window=window,area=area,region=region):
        if native:
            real = save_dialog.choose_open
            def choose(**kwargs):
                kwargs['directory'] = str(ROOT / 'tests/images')
                return real(**kwargs)
            before = area.spaces.active.image
            with patch.object(save_dialog,'choose_open',side_effect=choose):
                result = bpy.ops.renderview_pro.open_image('INVOKE_DEFAULT')
            if '--cancel' in sys.argv:
                assert result == {'CANCELLED'} and area.spaces.active.image == before
            else:
                assert result == {'FINISHED'}
                selected_name = Path(area.spaces.active.image.filepath).name
                assert selected_name in names[:2], selected_name
                assert tuple(area.spaces.active.image.size) == (64,64)
            return
        for name in names:
            before = area.spaces.active.image
            selected = str(ROOT / 'tests/images' / name) if name else None
            with patch.object(save_dialog,'choose_open',return_value=selected) as dialog:
                with patch.object(viewer, '_use_windows_file_dialogs', return_value=True):
                    result = bpy.ops.renderview_pro.open_image('INVOKE_DEFAULT', approved=True)
                assert dialog.call_args.kwargs['owner'] == viewer._viewer_size.handle
            if name:
                assert result == {'FINISHED'}
                assert Path(area.spaces.active.image.filepath).name == name
            else:
                assert result == {'CANCELLED'} and area.spaces.active.image == before, result
        before = area.spaces.active.image
        with patch.object(save_dialog,'choose_open',side_effect=OSError('simulated dialog failure')):
            with patch.object(viewer, '_use_windows_file_dialogs', return_value=True):
                try:
                    result = bpy.ops.renderview_pro.open_image('INVOKE_DEFAULT', approved=True)
                except RuntimeError as error:
                    assert 'simulated dialog failure' in str(error)
                else:
                    assert result == {'CANCELLED'}
        assert area.spaces.active.image == before


def step():
    global stage, case, window, area, region, before
    try:
        assert time.monotonic() < deadline, (stage,case)
        if stage == 0:
            viewer.register()
            viewer._viewer_size.remember = lambda zoom=None: None
            scene = bpy.context.scene
            scene.render.engine = 'CYCLES'
            scene.cycles.samples = 1
            scene.render.resolution_x = scene.render.resolution_y = 32
            scene.render.resolution_percentage = 100
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            bpy.ops.renderview_pro.render()
            stage = 1
        elif stage == 1:
            if viewer._session.status != 'Complete':
                return .1
            native_checks()
            if native:
                viewer.unregister()
                finish('PASS actual Windows Open; cancel=' + str('--cancel' in sys.argv))
                return None
            before = area.spaces.active.image
            invoke_blender()
            stage = 2
        elif stage == 2:
            browser = next(((w,a) for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type == 'FILE_BROWSER'),None)
            if browser is None:
                return .1
            w,a = browser
            op = a.spaces.active.active_operator
            with bpy.context.temp_override(window=w,area=a):
                assert viewer.RENDERVIEWPRO_PT_save_format.poll(bpy.context)
                assert any(r.type == 'EXECUTE' and r.height > 60 for r in a.regions), 'Filename and File Type rows must both fit'
                for fmt,pattern in (('PNG','*.png'),('OPEN_EXR','*.exr'),
                                    ('JPEG','*.jpg;*.jpeg'),('WEBP','*.webp'),
                                    ('TIFF','*.tif;*.tiff'),
                                    ('ALL','*.png;*.exr;*.jpg;*.jpeg;*.webp;*.tif;*.tiff')):
                    previous_path = op.filepath
                    op.file_filter = fmt
                    assert op.filter_glob == pattern and op.filepath == previous_path
                    assert a.spaces.active.params.filter_glob == pattern
                a.spaces.active.params.directory = str(ROOT / 'tests/images').encode()
                a.spaces.active.params.filename = names[case] or ''
            stage = 3
        elif stage == 3:
            w,a = next((w,a) for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type == 'FILE_BROWSER')
            with bpy.context.temp_override(window=w,area=a):
                if case == 0:
                    bpy.ops.screen.screenshot(filepath=str(ROOT / 'dist/blender-open-format-39.png'))
                if names[case]:
                    bpy.ops.file.execute()
                else:
                    bpy.ops.file.cancel()
            stage = 4
        elif stage == 4:
            if names[case]:
                assert Path(area.spaces.active.image.filepath).name == names[case]
                assert tuple(area.spaces.active.image.size) == (64,64)
            else:
                assert area.spaces.active.image == before
            before = area.spaces.active.image
            case += 1
            if case < len(names):
                invoke_blender()
                stage = 2
            else:
                viewer.unregister()
                finish('PASS actual Blender Open PNG/EXR/cancel; bottom File Type selector; shared preference; mocked Windows Open selection/cancel/error; previous image preserved')
                return None
        return .3
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    name = ('ui-windows-open-cancel.log' if '--cancel' in sys.argv else 'ui-windows-open.log') if native else 'ui-open-dialog.log'
    (ROOT / 'dist' / name).write_text(f'Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup Cycles on Windows\n' + message,encoding='utf-8')
    bpy.ops.wm.quit_blender()

bpy.app.timers.register(step,first_interval=1)
