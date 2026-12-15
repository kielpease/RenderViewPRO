"""Exercise the Open Image operator with real and malformed fixtures."""
import sys
import traceback
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import pixel_inspector, pixel_values


def test():
    viewer.register()
    assert not bpy.context.window_manager.renderview_pro_inspector.show_readout
    menu_modes = {}

    def menu_operator(identifier, *, text=None):
        mode = SimpleNamespace()
        menu_modes[text or identifier] = mode
        return mode

    viewer.RENDERVIEWPRO_MT_save.draw(
        SimpleNamespace(layout=SimpleNamespace(operator=menu_operator, separator=lambda: None)), bpy.context,
    )
    assert menu_modes['Save Original'].original is True
    assert menu_modes['Save As'].original is False
    assert 'renderview_pro.copy_image' in menu_modes
    assert bpy.ops.renderview_pro.open() == {'FINISHED'}
    window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
    hwnd = viewer._viewer_size.handle
    if sys.platform == 'win32':
        assert hwnd is not None
        assert viewer.window_size._title(hwnd) == viewer.window_size.VIEWER_TITLE
    area = viewer._viewer_area(window)
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=window, area=area):
        for name, floating in (('transparent-patches.png', False), ('hdr-patches.exr', True)):
            assert bpy.ops.renderview_pro.open_image(filepath=str(ROOT / 'tests/images' / name)) == {'FINISHED'}
            image, reason = pixel_inspector.source_image(area.spaces.active)
            assert image is not None, reason
            assert tuple(image.size) == (64, 64)
            assert image.is_float == floating
            assert pixel_values.read_pixel(image, 0, 63)[3] == 0
            if floating:
                assert pixel_values.read_pixel(image, 63, 63)[0] > 3
            with bpy.context.temp_override(region=region):
                assert bpy.ops.renderview_pro.copy_image.poll()
                assert bpy.ops.image.clipboard_copy.poll()
        image_count = len(bpy.data.images)
        try:
            result = bpy.ops.renderview_pro.open_image(filepath=str(ROOT / 'tests/images/invalid-image.png'))
        except RuntimeError as error:
            assert 'Could not open image' in str(error), error
        else:
            assert result == {'CANCELLED'}
        assert area.spaces.active.image == image
        assert len(bpy.data.images) == image_count
        with TemporaryDirectory(dir=ROOT / 'dist') as directory:
            original = Path(directory) / 'original.exr'
            assert bpy.ops.renderview_pro.save_image(filepath=str(original), original=True) == {'FINISHED'}
            assert original.read_bytes() == (ROOT / 'tests/images/hdr-patches.exr').read_bytes()
            for suffix in ('.png', '.exr'):
                path = Path(directory) / ('converted' + suffix)
                assert bpy.ops.renderview_pro.save_image(
                    filepath=str(path), original=menu_modes['Save As'].original,
                ) == {'FINISHED'}
                exported = bpy.data.images.load(str(path))
                assert tuple(exported.size) == (64, 64)
                assert pixel_values.read_pixel(exported, 0, 63)[3] == 0
                if suffix == '.exr':
                    assert pixel_values.read_pixel(exported, 63, 63)[0] > 3
                bpy.data.images.remove(exported)
                before = path.read_bytes()
                try:
                    result = bpy.ops.renderview_pro.save_image(filepath=str(path), original=False)
                except RuntimeError as error:
                    assert 'Destination already exists' in str(error)
                else:
                    assert result == {'CANCELLED'}
                assert path.read_bytes() == before
            # Choosing PNG from Save Original converts an EXR instead of
            # requiring users to know the difference between a name and a format.
            path = Path(directory) / 'original-converted'
            assert bpy.ops.renderview_pro.save_image(
                filepath=str(path), original=True, file_format='PNG',
            ) == {'FINISHED'}
            png = path.with_suffix('.png')
            assert png.read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
            exported = bpy.data.images.load(str(png))
            assert tuple(exported.size) == (64,64)
            assert pixel_values.read_pixel(exported,0,63)[3] == 0
            bpy.data.images.remove(exported)
            # The chosen dropdown format controls the extension, even if the
            # filename still has the other supported suffix.
            wrong_suffix = Path(directory) / 'selected-exr.png'
            assert bpy.ops.renderview_pro.save_image(
                filepath=str(wrong_suffix), original=False, file_format='OPEN_EXR',
            ) == {'FINISHED'}
            assert not wrong_suffix.exists()
            exported = bpy.data.images.load(str(wrong_suffix.with_suffix('.exr')))
            assert pixel_values.read_pixel(exported,63,63)[0] > 3
            bpy.data.images.remove(exported)
            assert area.spaces.active.image == image
    viewer.unregister()
    if hwnd is not None:
        assert viewer.window_size._title(hwnd) != viewer.window_size.VIEWER_TITLE


def run():
    log = ROOT / 'dist/ui-open-image.log'
    try:
        test()
        log.write_text(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; image open, original byte copy, PNG alpha, EXR HDR, overwrite protection, format selection/extension sync, Original-to-PNG conversion and readout default off')
    except Exception:
        log.write_text(traceback.format_exc())
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(run, first_interval=1)
