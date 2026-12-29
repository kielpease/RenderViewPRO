"""Actual screenshot continuity at the original/Levels preview boundary."""
from pathlib import Path
from time import monotonic
from uuid import uuid4
import json
import sys
import traceback

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import levels, levels_adjustments as tone, pixel_values, slots, window_size

root = ROOT / 'dist' / ('levels-display-' + uuid4().hex[:8])
root.mkdir()
levels._settings_path = lambda: root / 'levels.json'
slots._settings_path = lambda: root / 'slots.json'
slots.root_path = lambda: root / 'slots'
RAMPS = (.01, .1, .18, .5, .9, 1, 2, 8)
CASES = (('FILE', True, 'AgX', 'None', .7, 1.15),
         ('FILE', True, 'Filmic', 'Low Contrast', .4, 1.08),
         ('FILE', False, 'Filmic', 'Low Contrast', .4, 1.08),
         ('GENERATED', True, 'Filmic', 'Low Contrast', .4, 1.08))
GAMMAS = (1, 1.000001, 1.05, 1.1)
case_index, gamma_index = 0, 0
initialized = False
results = []
current = []
deadline = monotonic() + 90


def setup_case():
    global source, original, view_state
    kind, render, view, look, exposure, gamma = CASES[case_index]
    tone.reset()
    view_settings = window.scene.view_settings
    view_settings.view_transform = view
    view_settings.look = look
    view_settings.exposure, view_settings.gamma = exposure, gamma
    view_state = (view_settings.view_transform, view_settings.look,
                  view_settings.exposure, view_settings.gamma)
    source = bpy.data.images.new('Original ramp', width=512, height=256,
                                 alpha=True, float_buffer=True)
    data = np.ones((256, 512, 4), dtype=np.float32)
    for i, value in enumerate(RAMPS):
        data[:, i * 64:(i + 1) * 64, :3] = value
    source.colorspace_settings.name = 'Linear Rec.709'
    source.pixels.foreach_set(data.ravel())
    if kind == 'FILE':
        path = root / f'original-{case_index}.exr'
        source.filepath_raw, source.file_format = str(path), 'OPEN_EXR'
        source.save()
        bpy.data.images.remove(source)
        source = bpy.data.images.load(str(path))
    source.use_view_as_render = render
    original = np.asarray(source.pixels[:], dtype=np.float32)
    viewer._session.image = source
    viewer._session.status = 'Complete'
    viewer._refresh_viewer()


def screenshot():
    with bpy.context.temp_override(window=window, area=area, region=region):
        path = root / f'case-{case_index}-gamma-{gamma_index}.png'
        bpy.ops.screen.screenshot(filepath=str(path))
    screen = bpy.data.images.load(str(path))
    try:
        colors = []
        for i in range(len(RAMPS)):
            x, y = region.view2d.view_to_region((i + .5) / 8, .5, clip=False)
            offset = ((y + region.y) * screen.size[0] + x + region.x) * 4
            colors.append(tuple(screen.pixels[offset:offset + 4]))
        return np.asarray(colors)
    finally:
        bpy.data.images.remove(screen)


def finish(error=None):
    report = {'result': 'FAIL' if error else 'PASS', 'error': error,
              'build': bpy.app.version_string, 'hash': bpy.app.build_hash.decode(),
              'engine': window.scene.render.engine, 'rendered': False,
              'cases': results, 'fixtures': str(root)}
    (ROOT / 'dist/levels-display-validation.json').write_text(json.dumps(report, indent=2))
    print(report, flush=True)
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global initialized, window, area, region, case_index, gamma_index, current
    try:
        assert monotonic() < deadline, 'Display test timed out'
        if not initialized:
            bpy.context.preferences.use_preferences_save = False
            bpy.context.preferences.view.use_save_prompt = False
            viewer.register()
            bpy.context.scene[window_size._SCENE_LAYOUT_KEY] = {
                'size': [1100, 750], 'zoom': 100, 'zoom_unit': 'PERCENT', 'position': [30, 50]}
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            levels._shown = False
            setup_case()
            initialized = True
            return .7
        if viewer._viewer_size.pending_zoom is not None:
            return .2
        shown = area.spaces.active.image
        assert np.array_equal(np.asarray(source.pixels[:]), original), 'Original changed'
        assert (window.scene.view_settings.view_transform, window.scene.view_settings.look,
                window.scene.view_settings.exposure, window.scene.view_settings.gamma) == view_state
        colors = screenshot()
        if gamma_index == 0:
            assert shown == source
            current = [colors]
        else:
            assert shown != source and shown.get(tone.SOURCE) == source.name
            assert shown.use_view_as_render == pixel_values.uses_render_view(source)
            if pixel_values.uses_render_view(source):
                assert shown.source == 'FILE' and shown.is_float and shown.packed_file
            else:
                assert shown.source == 'GENERATED' and not shown.packed_file
            current.append(colors)
        gamma_index += 1
        if gamma_index < len(GAMMAS):
            tone.set_recipe(gamma=GAMMAS[gamma_index])
        else:
            tolerance = 2.5 / 255
            assert np.max(np.abs(current[0] - current[1])) <= tolerance, 'First adjustment lost display settings'
            assert np.all(current[2][:4, :3] >= current[0][:4, :3] - tolerance), 'Gamma 1.05 darkened midtones'
            assert np.all(current[3][:4, :3] >= current[2][:4, :3] - tolerance), 'Gamma increase darkened midtones'
            assert np.all(current[2][6:, :3] <= current[0][6:, :3] + tolerance), 'Gamma HDR compression reversed'
            results.append({'case': CASES[case_index], 'max_neutral_delta': float(np.max(np.abs(current[0] - current[1]))),
                            'display_gray': [[round(float(v), 5) for v in frame[:, 0]] for frame in current]})
            case_index += 1
            gamma_index = 0
            if case_index == len(CASES):
                finish()
                return None
            setup_case()
        area.tag_redraw()
        return .7
    except Exception:
        finish(traceback.format_exc())
        return None


bpy.app.timers.register(step, first_interval=.5)
