"""Save operator integration; --native opens Windows dialogs for manual UI checks."""
from pathlib import Path
from unittest.mock import patch
import sys
import time
import traceback
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import save_dialog

output = ROOT / 'dist' / 'native-save-check'
output.mkdir(exist_ok=True)
old = b'previous disposable export'
native = '--native' in sys.argv
stage = 0
deadline = time.monotonic() + 60


def test():
    viewer.register()
    viewer._viewer_size.remember = lambda zoom=None: None
    assert not bpy.context.window_manager.renderview_pro_inspector.show_readout
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 1
    scene.render.resolution_x = scene.render.resolution_y = 32
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    bpy.ops.renderview_pro.open()
    bpy.ops.renderview_pro.render()


def saves():
    window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
    area = viewer._viewer_area(window)
    region = next(r for r in area.regions if r.type == 'WINDOW')
    source = Path(viewer._session.image.filepath)
    source_bytes = source.read_bytes()
    scene_image = viewer._session.image
    explicit_stem = viewer._default_save_stem(scene_image, window.scene,
                                               project_path=r'C:\renders\TempScene01.blend')
    assert explicit_stem == bpy.path.clean_name('TempScene01'), (explicit_stem, scene_image.get(viewer.image_info.INFO))
    suggested_stem = viewer._default_save_stem(scene_image, window.scene)
    with bpy.context.temp_override(window=window, area=area, region=region):
        if native:
            real = viewer.save_dialog.choose
            def choose(**kwargs):
                kwargs.update(filename=str(output / 'native.png'), directory=str(output))
                return real(**kwargs)
            (output / 'native.png').write_bytes(old)
            with patch.object(viewer.save_dialog, 'choose', side_effect=choose):
                result = bpy.ops.renderview_pro.save_image('INVOKE_DEFAULT')
            if '--cancel' in sys.argv:
                assert result == {'CANCELLED'}
                assert (output / 'native.png').read_bytes() == old
            else:
                assert result == {'FINISHED'}
                assert (output / 'native.png').read_bytes().startswith(b'\x89PNG')
        else:
            for original, fmt in ((True,'OPEN_EXR'),(True,'PNG'),(False,'PNG'),(False,'OPEN_EXR')):
                suffix = viewer.image_export.FORMAT_EXTENSIONS[fmt]
                target = output / (str(original) + suffix)
                target.write_bytes(old)
                with patch.object(viewer.save_dialog, 'choose', return_value=None) as dialog:
                    assert bpy.ops.renderview_pro.save_image('INVOKE_DEFAULT',original=original) == {'CANCELLED'}
                    assert dialog.call_args.kwargs['file_format'] == ('OPEN_EXR' if original else 'PNG')
                    assert dialog.call_args.kwargs['owner'] == viewer._viewer_size.handle
                    expected_ext = viewer.image_export.FORMAT_EXTENSIONS[dialog.call_args.kwargs['file_format']]
                    expected_suffix = '' if original else '-copy'
                    expected = f"{suggested_stem}{expected_suffix}{expected_ext}"
                    assert Path(dialog.call_args.kwargs['filename']).name == expected
                assert target.read_bytes() == old
                with patch.object(viewer.save_dialog, 'choose', return_value=(str(target),fmt)):
                    assert bpy.ops.renderview_pro.save_image('INVOKE_DEFAULT',original=original) == {'FINISHED'}
                if original and fmt == 'OPEN_EXR':
                    assert target.read_bytes() == source_bytes
                loaded = bpy.data.images.load(str(target), check_existing=False)
                assert tuple(loaded.size) == (32,32)
                bpy.data.images.remove(loaded)
    assert source.read_bytes() == source_bytes
    viewer.unregister()


def step():
    global stage
    try:
        assert time.monotonic() < deadline, 'Timed out waiting for render'
        if stage == 0:
            test()
            stage = 1
            return .2
        if viewer._session.status != 'Complete':
            return .2
        saves()
        coverage = ('actual Windows dialog cancellation; existing file preserved' if '--cancel' in sys.argv
                    else 'actual Windows dialog PNG replacement') if native else 'blend-name save defaults; PNG/EXR conversion; original byte copy; mocked dialog cancellation; source preservation'
        message = f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup Cycles; {coverage}\n'
    except Exception:
        message = traceback.format_exc()
    name = ('ui-native-save-cancel.log' if '--cancel' in sys.argv else 'ui-native-save.log') if native else 'ui-save-dialog.log'
    (ROOT / 'dist' / name).write_text(message, encoding='utf-8')
    bpy.ops.wm.quit_blender()

bpy.app.timers.register(step, first_interval=1)
