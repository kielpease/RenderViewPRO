"""Save Displayed: real encoders, A/B/wipe, originals and dialog routing."""
from hashlib import sha256
from pathlib import Path
from time import monotonic
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
import json
import sys
import traceback

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import levels, levels_adjustments as tone, slots, image_info, pixel_values, open_guard, comparison
from renderview_pro import save_dialog

root = ROOT / 'dist' / ('save-displayed-' + uuid4().hex[:8])
root.mkdir()
levels._settings_path = lambda: root / 'levels.json'
slots._settings_path = lambda: root / 'slots.json'
slots.root_path = lambda: root / 'slots'
stage = 0
deadline = monotonic() + 60


def source(name, factor):
    image = bpy.data.images.new(name, width=64, height=64, alpha=True, float_buffer=True)
    data = np.ones((64, 64, 4), dtype=np.float32)
    # EXR's stored RGB is associated with alpha. Keep half-alpha colors
    # premultiplied and zero-alpha RGB at zero so the reference is valid.
    for x, color in enumerate(((.18, .05, .02, 1), (.05, .125, .2, .5), (2, 1, .5, 1), (0, 0, 0, 0))):
        data[:, x * 16:(x + 1) * 16] = color
    data[:, :, :3] *= factor
    image.colorspace_settings.name = 'Linear Rec.709'
    image.pixels.foreach_set(data.ravel())
    path = root / (name + '.exr')
    image.filepath_raw, image.file_format = str(path), 'OPEN_EXR'
    image.save()
    bpy.data.images.remove(image)
    image = bpy.data.images.load(str(path))
    image.use_view_as_render = True
    image[image_info.INFO] = {'Image ID': uuid4().hex}
    image[image_info.NOTE] = 'Original note'
    return image


def ctx():
    return bpy.context.temp_override(window=window, area=area, region=region)


def cancelled(**kwargs):
    try:
        result = bpy.ops.renderview_pro.save_image(**kwargs)
        assert result == {'CANCELLED'}
        return ''
    except RuntimeError as error:
        return str(error)


def inspect_export(path, original):
    exported = bpy.data.images.load(str(path), check_existing=False)
    try:
        assert tuple(exported.size) == tuple(original.size)
        for x in (8, 24, 40, 56):
            raw = pixel_values.read_pixel(original, x, 32)
            expected = tone.adjusted_pixel(original, raw)
            got = pixel_values.read_pixel(exported, x, 32)
            if path.suffix == '.exr':
                assert exported.is_float and np.allclose(got, expected, atol=1e-6), (got, expected)
            else:
                if raw[3] == 0:
                    assert got[3] == (1 if path.suffix in {'.jpg', '.jpeg'} else 0)
                    continue
                display, reason = pixel_values.display_rgba(tone.preview_for(original), window.scene, expected)
                assert not reason, reason
                if path.suffix in {'.jpg', '.jpeg'}:
                    assert got[3] == 1
                else:
                    assert abs(got[3] - display[3]) <= 1 / 255
                if raw[3] == 1:
                    # Blender loads 16-bit files into float buffers (scene-linear)
                    # and 8-bit files into byte buffers (encoded sRGB).
                    if exported.is_float:
                        import PyOpenColorIO as ocio
                        encoded = ocio.GetCurrentConfig().getProcessor(
                            'scene_linear', 'sRGB').getDefaultCPUProcessor().applyRGB(got[:3])
                    else:
                        encoded = got[:3]
                    tolerance = .08 if path.suffix in {'.jpg', '.jpeg'} else .03 if path.suffix == '.webp' else 2 / 255
                    assert np.allclose(encoded, np.clip(display[:3], 0, 1), atol=tolerance), (got, encoded, display)
    finally:
        bpy.data.images.remove(exported)


def finish(error=None):
    report = {'result': 'FAIL' if error else 'PASS', 'error': error,
              'build': bpy.app.version_string, 'hash': bpy.app.build_hash.decode(),
              'engine': bpy.context.scene.render.engine, 'rendered': False, 'fixtures': str(root)}
    (ROOT / 'dist/save-displayed-validation.json').write_text(json.dumps(report, indent=2))
    print(report, flush=True)
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global stage, window, area, region, a, b, original_hashes, files, index, recipe
    try:
        assert monotonic() < deadline, 'Save Displayed check timed out'
        if stage == 0:
            bpy.context.preferences.use_preferences_save = False
            bpy.context.preferences.view.use_save_prompt = False
            viewer.register()
            b = source('B', .5)
            viewer._session.image = b
            viewer._session.status = 'Complete'
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with ctx():
                bpy.ops.renderview_pro.keep('INVOKE_DEFAULT')
            a = source('A', 1)
            viewer._session.image = a
            viewer._refresh_viewer()
            view = window.scene.view_settings
            view.view_transform, view.look, view.exposure, view.gamma = 'AgX', 'None', .4, 1.08
            # Save Displayed must follow the viewer, even if Output overrides it.
            window.scene.render.image_settings.color_management = 'OVERRIDE'
            original_hashes = [sha256(bytes(np.asarray(i.pixels[:], dtype=np.float32))).hexdigest() for i in (a,b)]
            files = {p: p.read_bytes() for p in root.glob('*.exr')}
            index = json.dumps(slots._store.data, sort_keys=True)
            tone.set_recipe(exposure=.5, black=-.01, gamma=1.2, white=1.1)
            recipe = tone.recipe()
            with ctx():
                bpy.ops.renderview_pro.wipe()
        elif stage == 1:
            assert comparison.enabled() and comparison._preview is not None
            with ctx():
                # Full RGBA is exported, rather than the R inspection view or wipe.
                area.spaces.active.display_channels = 'RED'
                for ext in ('.png', '.exr', '.jpg', '.webp', '.tif'):
                    path = root / ('displayed-A' + ext)
                    assert bpy.ops.renderview_pro.save_image(filepath=str(path), displayed=True) == {'FINISHED'}
                    inspect_export(path, a)
                assert window.scene.render.image_settings.color_management == 'OVERRIDE'
                assert not open_guard.saved_once(a), 'A preview export must not mark the original preserved'
                for item in (a, b):
                    assert 'protected' in cancelled(filepath=item.filepath, displayed=True, overwrite=True)
                kept = slots._store.path(slots._store.data['slots'][0])
                before = kept.read_bytes()
                assert 'protected' in cancelled(filepath=str(kept), displayed=True, overwrite=True)
                assert kept.read_bytes() == before
                path = root / 'displayed-A.png'
                before = path.read_bytes()
                assert 'exists' in cancelled(filepath=str(path), displayed=True)
                assert path.read_bytes() == before
                assert bpy.ops.renderview_pro.confirm_overwrite('EXEC_DEFAULT', filepath=str(path), displayed=True, file_format='PNG') == {'FINISHED'}
                # Windows chooser routing and cancellation use the existing preference.
                with patch.object(viewer, '_use_windows_file_dialogs', return_value=True):
                    with patch.object(save_dialog, 'choose', return_value=None) as chooser:
                        assert bpy.ops.renderview_pro.save_image('INVOKE_DEFAULT', displayed=True) == {'CANCELLED'}
                        assert chooser.call_args.kwargs['displayed']
                        assert 'Save Displayed' in chooser.call_args.kwargs['title']
                    path = root / 'windows-displayed.png'
                    with patch.object(save_dialog, 'choose', return_value=(str(path), 'PNG')):
                        assert bpy.ops.renderview_pro.save_image('INVOKE_DEFAULT', displayed=True) == {'FINISHED'}
                    inspect_export(path, a)
                # Ordinary Save Original still copies byte-identical source data.
                assert bpy.ops.renderview_pro.save_image(filepath=str(root / 'original-copy.exr'), original=True) == {'FINISHED'}
                assert (root / 'original-copy.exr').read_bytes() == Path(a.filepath).read_bytes()
                bpy.ops.renderview_pro.wipe()
                bpy.ops.renderview_pro.compare()
        elif stage == 2:
            with ctx():
                selected = slots.selected_image()
                assert selected is not None
                path = root / 'displayed-B.exr'
                assert bpy.ops.renderview_pro.save_image(filepath=str(path), displayed=True) == {'FINISHED'}
                inspect_export(path, selected)
                tone.set_recipe(enabled=False)
                path = root / 'bypass.exr'
                assert bpy.ops.renderview_pro.save_image(filepath=str(path), displayed=True) == {'FINISHED'}
                loaded = bpy.data.images.load(str(path))
                assert np.allclose(loaded.pixels[:], selected.pixels[:], atol=1e-6)
                bpy.data.images.remove(loaded)
                tone.set_recipe(**recipe)
                # Failed Levels must not silently export an unadjusted image.
                tone.set_recipe(exposure=32, gamma=.01)
                assert 'Levels' in cancelled(filepath=str(root / 'failed.exr'), displayed=True)
                assert not (root / 'failed.exr').exists()
                tone.set_recipe(**recipe)
            assert [sha256(bytes(np.asarray(i.pixels[:], dtype=np.float32))).hexdigest() for i in (a,b)] == original_hashes
            assert all(path.read_bytes() == data for path, data in files.items())
            assert json.dumps(slots._store.data, sort_keys=True) == index
            assert tone.recipe() == recipe
            finish()
            return None
        stage += 1
        return .8
    except Exception:
        finish(traceback.format_exc())
        return None


bpy.app.timers.register(step, first_interval=.5)
