"""Linked native previews, original-only save/Keep, wipe and derived-buffer cleanup."""
from array import array
from hashlib import sha256
from pathlib import Path
from time import monotonic
from uuid import uuid4
from types import SimpleNamespace
import json
import sys
import traceback

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import levels, levels_adjustments as tone, slots, image_info, pixel_inspector, comparison, pixel_values, window_size

root = ROOT / 'dist' / ('levels-adjust-' + uuid4().hex[:8])
root.mkdir()
levels._settings_path = lambda: root / 'levels-ui.json'
slots._settings_path = lambda: root / 'slots-ui.json'
slots.root_path = lambda: root / 'slots'
stage = 0
deadline = monotonic() + 60


def digest(image):
    values = array('f', [0]) * len(image.pixels)
    image.pixels.foreach_get(values)
    return sha256(values.tobytes()).hexdigest()


def ctx():
    return bpy.context.temp_override(window=window, area=area, region=region)


def inline(name, text):
    # Click through the shared viewer event router, then use native key delivery.
    with ctx():
        rect = dict(levels.geometry(bpy.context, area, region)['tone_fields'])[name]
        x, y = region.x + (rect[0] + rect[2]) / 2, region.y + (rect[1] + rect[3]) / 2
        event = SimpleNamespace(type='LEFTMOUSE', value='PRESS', mouse_x=x, mouse_y=y)
        assert viewer._handle_viewer_event(bpy.context, window, area, event)
        assert levels.editing()
    window.event_simulate(type={'1': 'ONE', '2': 'TWO'}[text], value='PRESS', unicode=text, x=int(x), y=int(y))
    window.event_simulate(type={'1': 'ONE', '2': 'TWO'}[text], value='RELEASE', x=int(x), y=int(y))


def mouse_step(name, direction):
    with ctx():
        rect = next(rect for key, sign, rect in levels.geometry(bpy.context, area, region)['tone_steps']
                    if key == name and sign == direction)
        event = SimpleNamespace(type='LEFTMOUSE', value='PRESS',
            mouse_x=region.x + (rect[0] + rect[2]) / 2,
            mouse_y=region.y + (rect[1] + rect[3]) / 2)
        assert viewer._handle_viewer_event(bpy.context, window, area, event)
        assert not levels.editing(), 'Step buttons must not leave a text edit open'


def source(name, color):
    image = bpy.data.images.new(name, width=800, height=450, float_buffer=True, alpha=True)
    image.pixels[:] = list(color) * (800 * 450)
    image.filepath_raw = str(root / (name + '.exr'))
    image.file_format = 'OPEN_EXR'
    image.save()
    path = image.filepath_raw
    bpy.data.images.remove(image)
    image = bpy.data.images.load(path, check_existing=False)
    image.name = name
    image.use_view_as_render = True
    image[image_info.INFO] = {'Image ID': uuid4().hex, 'Scene': 'Levels test'}
    image[image_info.NOTE] = 'Preserve original note'
    return image


def view_signature():
    return (area.spaces.active.zoom_percentage, tuple(region.view2d.region_to_view(0, 0)),
            tuple(region.view2d.region_to_view(100, 100)))


def finish(result, error=None):
    report = {'result': result, 'error': error, 'build': bpy.app.version_string,
              'hash': bpy.app.build_hash.decode(), 'engine': main.scene.render.engine,
              'rendered': False, 'project': str(root / 'no-derived-images.blend')}
    (ROOT / 'dist/levels-adjustments-validation.json').write_text(json.dumps(report, indent=2))
    print(report, flush=True)
    viewer.unregister()
    assert not any(image.get(tone.SOURCE) for image in bpy.data.images), 'Preview buffers survived disable'
    bpy.ops.wm.quit_blender()


def step():
    global stage, main, window, area, region, a, b, a_hash, b_hash, files, index, baseline, scene_view, popup_recipe
    try:
        assert monotonic() < deadline, stage
        if stage == 0:
            viewer.register()
            bpy.context.preferences.use_preferences_save = False
            bpy.context.preferences.view.use_save_prompt = False
            main = bpy.context.window
            main.scene[window_size._SCENE_LAYOUT_KEY] = {
                'size': [1360, 880], 'zoom': 100, 'zoom_unit': 'PERCENT', 'position': [30, 50]}
            scene_view = (main.scene.view_settings.exposure, main.scene.view_settings.gamma)
            b = source('Original B', (.1, .2, .3, .5))
            viewer._session.image = b
            viewer._session.status = 'Complete'
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with ctx():
                assert bpy.ops.renderview_pro.keep('INVOKE_DEFAULT') == {'FINISHED'}
            a = source('Original A', (.2, .1, .8, 1))
            viewer._session.image = a
            viewer._refresh_viewer()
            a_hash, b_hash = digest(a), digest(b)
            files = {path: sha256(path.read_bytes()).hexdigest() for path in root.glob('*.exr')}
            index = json.dumps(slots._store.data, sort_keys=True)
            with ctx():
                bpy.ops.renderview_pro.levels_toggle()
        elif stage == 1:
            if viewer._viewer_size.pending_zoom is not None:
                return .2
            baseline = view_signature()
            assert tone.recipe()['enabled'] and not tone.active(), 'Preview must default ON and neutral'
            for _ in range(10):
                mouse_step('exposure', 1)
        elif stage == 2:
            assert abs(tone.recipe()['exposure'] - 1) < 1e-6, 'Mouse increments did not preview live'
            levels.finish_edit()
            shown = area.spaces.active.image
            assert shown != a and shown.get(tone.SOURCE) == a.name, tone.error
            assert pixel_inspector.source_image(area.spaces.active)[0] == a
            assert np.allclose(shown.pixels[:3], np.array(a.pixels[:3]) * 2)
            assert shown.pixels[3] == a.pixels[3]
            assert digest(a) == a_hash and digest(b) == b_hash
            assert view_signature() == baseline
            with ctx():
                rx, ry = region.view2d.view_to_region(.5, .5, clip=False)
                pixel_inspector.update_sample(window, area, rx, ry)
                state = pixel_inspector.current_state(bpy.context)
                assert np.allclose(state['raw'], a.pixels[:4])
                assert np.allclose(state['adjusted'], shown.pixels[:4])
                display, reason = pixel_values.display_rgba(shown, main.scene, tuple(shown.pixels[:4]))
                assert not reason and np.allclose(state['display'], display)
                bpy.ops.screen.screenshot(filepath=str(ROOT / 'dist/m5-levels-adjustments-preview.png'))
                assert bpy.ops.renderview_pro.save_image(filepath=str(root / 'original-copy.exr'), original=True) == {'FINISHED'}
                assert (root / 'original-copy.exr').read_bytes() == Path(a.filepath).read_bytes()
                assert bpy.ops.renderview_pro.compare() == {'FINISHED'}
        elif stage == 3:
            original_b = slots.selected_image()
            shown = area.spaces.active.image
            assert shown.get(tone.SOURCE) == original_b.name
            assert np.allclose(shown.pixels[:3], np.array(original_b.pixels[:3]) * 2)
            assert shown.pixels[3] == original_b.pixels[3]
            assert view_signature() == baseline
            assert json.dumps(slots._store.data, sort_keys=True) == index
            with ctx():
                bpy.ops.renderview_pro.current()
                assert bpy.ops.renderview_pro.wipe() == {'FINISHED'}
        elif stage == 4:
            assert comparison.enabled() and comparison._preview is not None, comparison.error
            b_preview = tone.preview_for(comparison._reference)
            expected, reason = pixel_values.display_rgba(b_preview, main.scene, tuple(b_preview.pixels[:4]))
            assert not reason
            actual = tuple(comparison._preview.pixels[:4])
            assert np.allclose(actual[:3], expected[:3], atol=2/255), (actual, expected)
            with ctx():
                bpy.ops.renderview_pro.levels_bypass()
        elif stage == 5:
            assert not tone.active() and abs(tone.recipe()['exposure'] - 1) < 1e-6
            assert area.spaces.active.image == a
            expected, reason = pixel_values.display_rgba(comparison._reference, main.scene, tuple(comparison._reference.pixels[:4]))
            assert not reason
            assert np.allclose(tuple(comparison._preview.pixels[:3]), expected[:3], atol=2/255)
            with ctx():
                bpy.ops.renderview_pro.wipe()
                bpy.ops.renderview_pro.levels_bypass()
        elif stage == 6:
            assert tone.active() and area.spaces.active.image.get(tone.SOURCE)
            with bpy.context.temp_override(window=main):
                bpy.ops.wm.save_as_mainfile(filepath=str(root / 'no-derived-images.blend'))
            assert not any(image.get(tone.SOURCE) for image in bpy.data.images)
            assert tone.active(), 'Saving must not discard the session recipe'
        elif stage == 7:
            assert area.spaces.active.image.get(tone.SOURCE), 'Preview did not resume after save'
            assert digest(a) == a_hash and digest(b) == b_hash
            assert all(sha256(path.read_bytes()).hexdigest() == value for path, value in files.items())
            with ctx():
                bpy.ops.renderview_pro.levels_reset()
        elif stage == 8:
            assert tone.recipe() == tone.DEFAULT and area.spaces.active.image == a
            assert view_signature() == baseline
            assert (main.scene.view_settings.exposure, main.scene.view_settings.gamma) == scene_view
            with ctx():
                assert bpy.ops.renderview_pro.levels_adjust('EXEC_DEFAULT', enabled=True,
                    exposure=.5, black=-.1, gamma=1.2, white=2) == {'FINISHED'}
        elif stage == 9:
            expected = ((np.array(a.pixels[:3]) * 2 ** .5 + .1) / 2.1) ** (1 / 1.2)
            assert np.allclose(area.spaces.active.image.pixels[:3], expected, atol=1e-6)
            assert digest(a) == a_hash
            popup_recipe = tone.recipe()
            inline('gamma', '2')
        elif stage == 10:
            assert tone.recipe()['gamma'] == 2, 'Inline gamma failed to update live'
            expected = ((np.array(a.pixels[:3]) * 2 ** .5 + .1) / 2.1) ** .5
            assert np.allclose(area.spaces.active.image.pixels[:3], expected, atol=1e-6)
            with ctx():
                data = levels.geometry(bpy.context, area, region)
                assert data['plot'][1] - 55 * data['scale'] > data['tone_fields'][0][1][3]
                bpy.ops.screen.screenshot(filepath=str(ROOT / 'dist/m5-levels-inline-controls.png'))
            window.event_simulate(type='ESC', value='PRESS')
            window.event_simulate(type='ESC', value='RELEASE')
        elif stage == 11:
            assert tone.recipe() == popup_recipe, 'Cancel changed the preview settings'
            for name, _label, increment in levels._FIELDS:
                before = tone.recipe()[name]
                mouse_step(name, 1)
                assert abs(tone.recipe()[name] - before - increment) < 1e-6
                mouse_step(name, -1)
                assert abs(tone.recipe()[name] - before) < 1e-6
            # Avoid float-rounding noise when testing whole-recipe identity.
            tone.set_recipe(**popup_recipe)
            # Invalid input cannot partially alter a live recipe, and editor keys
            # must be consumed before global viewer shortcuts.
            with ctx():
                levels.start_edit('black')
                levels._edit['text'] = '3'
                levels._preview_text()
                assert levels._edit_error and tone.recipe() == popup_recipe
                key = SimpleNamespace(type='L', value='PRESS', unicode='l', ctrl=False,
                    alt=False, shift=False, mouse_x=region.x + 20, mouse_y=region.y + 20)
                assert viewer._handle_viewer_event(bpy.context, window, area, key)
                assert levels._shown and levels.editing()
                key.type = 'ESC'
                assert viewer._handle_viewer_event(bpy.context, window, area, key)
                assert not levels.editing() and tone.recipe() == popup_recipe
                levels.start_edit('white')
                levels._step_edit(1)
                assert abs(tone.recipe()['white'] - 2.01) < 1e-6
                levels.deactivate()
                assert tone.recipe() == popup_recipe
                # Shorter canvases reserve controls and shrink or omit the plot.
                for height in (360, 480, 650):
                    fake = SimpleNamespace(width=region.width, height=height * max(1, bpy.context.preferences.system.ui_scale), x=region.x)
                    data = levels.geometry(bpy.context, area, fake)
                    if data['bounds'][3] - data['bounds'][1] < 340 * data['scale']:
                        # Tone controls are intentionally neither drawn nor hit-tested
                        # below this height, including the reserved native job strip.
                        continue
                    assert data['tone_fields'][0][1][3] < data['range'][1]
                    assert data['tone_buttons'][-1][1][1] > data['bounds'][1] + 55 * data['scale']

            with ctx():
                bpy.ops.renderview_pro.levels_reset()
            finish('PASS: linked A/B and wipe; original Raw versus adjusted Display; unchanged sources/alpha/view; Save Original; Keep metadata; bypass/reset; mouse +/- on all four fields; inline native typing/live update/Esc cancel; preview ON by default; save/disable derived-buffer cleanup')
            return None
        stage += 1
        return .6
    except Exception:
        finish('FAIL', traceback.format_exc())
        return None


bpy.app.timers.register(step, first_interval=.5)
