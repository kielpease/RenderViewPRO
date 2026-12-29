"""Native M5 panel docking, hotkey, resize/collapse and unchanged image geometry."""
from hashlib import sha256
from array import array
from pathlib import Path
from time import monotonic
from types import SimpleNamespace
import json
import sys
import traceback
from uuid import uuid4

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import levels, slots, slot_drawer, window_size

root = ROOT / 'dist' / ('m5-levels-' + uuid4().hex[:8])
root.mkdir()
levels._settings_path = lambda: root / 'levels-ui.json'
slots._settings_path = lambda: root / 'slots-ui.json'
stage = 0
deadline = monotonic() + 35


def context():
    return bpy.context.temp_override(window=window, area=area, region=region)


def geometry():
    with context():
        return levels.geometry(bpy.context, area, region)


def signature():
    return (area.spaces.active.zoom_percentage, region.width, region.height,
            tuple(region.view2d.region_to_view(0, 0)),
            tuple(region.view2d.region_to_view(100, 100)))


def digest():
    values = array('f', [0]) * len(image.pixels)
    image.pixels.foreach_get(values)
    return sha256(values.tobytes()).hexdigest()


def event(kind, x, y, value='PRESS'):
    item = SimpleNamespace(type=kind, value=value, mouse_x=region.x + x,
                           mouse_y=region.y + y, is_repeat=False,
                           ctrl=False, shift=False, alt=False, oskey=False)
    with context():
        return viewer._handle_viewer_event(bpy.context, window, area, item)


def center(rect):
    return ((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2)


def finish(result, error=None):
    report = {'result': result, 'error': error, 'build': bpy.app.version_string,
              'hash': bpy.app.build_hash.decode(), 'engine': main.scene.render.engine,
              'rendered': False}
    (ROOT / 'dist/levels-panel-validation.json').write_text(json.dumps(report, indent=2))
    print(report, flush=True)
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global stage, main, window, area, region, image, before, pixels, baseline, saved_width
    try:
        assert monotonic() < deadline, stage
        if stage == 0:
            viewer.register()
            bpy.context.preferences.use_preferences_save = False
            bpy.context.preferences.view.use_save_prompt = False
            main = bpy.context.window
            assert not levels._shown, 'Fresh profile must start hidden'
            assert not bpy.ops.renderview_pro.levels_toggle.poll(), '3D viewport must keep its L key'
            main.scene[window_size._SCENE_LAYOUT_KEY] = {
                'size': [1360, 880], 'zoom': 100.0, 'zoom_unit': 'PERCENT', 'position': [30, 50]}
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            image = bpy.data.images.new('Levels unchanged pixel fixture', width=800, height=450, float_buffer=True)
            image.pixels[:] = [0.15, 0.3, 0.55, 1] * (800 * 450)
            viewer._session.image = image
            viewer._refresh_viewer()
        elif stage == 1:
            if viewer._viewer_size.pending_zoom is not None:
                return .2
            baseline = signature()
            pixels = tuple(image.pixels[0:4])
            before = digest()
            icons = bpy.types.UILayout.bl_rna.functions['operator'].parameters['icon'].enum_items
            assert 'SEQ_HISTOGRAM' in icons
            bpy.context.window_manager.keyconfigs.update()
            window.event_simulate(type='L', value='PRESS', x=region.x + 100, y=region.y + 100)
            window.event_simulate(type='L', value='RELEASE', x=region.x + 100, y=region.y + 100)
        elif stage == 2:
            assert levels._shown, 'Canvas L did not show Levels'
            assert levels._histogram is not None, levels._message
            assert levels._histogram['indices'] == (0, 1, 2)
            assert levels._histogram['peak'] > 0
            assert signature() == baseline, 'Showing Levels moved/rescaled the image'
            with context():
                bpy.ops.renderview_pro.slots_toggle()
                data = geometry()
                drawer = slot_drawer.layout(bpy.context, area, region)
                assert data['bounds'][2] < drawer['bounds'][0]
                assert data['bounds'][1] == drawer['bounds'][1]
                assert data['bounds'][0] >= region.width * .35
                inspector = bpy.context.window_manager.renderview_pro_inspector
                inspector.show_readout = True
                assert geometry()['bounds'][1] == slot_drawer.layout(bpy.context, area, region)['bounds'][1]
                inspector.show_readout = False
            left, bottom, right, top = data['bounds']
            assert event('LEFTMOUSE', left, (bottom + top) / 2) == 'RESIZE'
            assert event('MOUSEMOVE', left - 40, (bottom + top) / 2) == 'RESIZE'
            event('LEFTMOUSE', left - 40, (bottom + top) / 2, 'RELEASE')
            saved_width = levels._width
            low, high = data['width_limits']
            expected = max(low, min(high, (right - left + 40) / data['scale']))
            assert abs(saved_width - expected) < .1, (saved_width, expected)
            assert not levels.error, levels.error
            assert json.loads(levels._settings_path().read_text())['width'] == saved_width
            # Escape cancels a subsequent drag and preserves saved width.
            current = geometry()['bounds']
            event('LEFTMOUSE', current[0], (bottom + top) / 2)
            event('MOUSEMOVE', current[0] + 25, (bottom + top) / 2)
            event('ESC', current[0] + 25, (bottom + top) / 2)
            assert levels._width == saved_width
            event('LEFTMOUSE', *center(geometry()['fold']))
            assert levels._collapsed
            assert geometry()['bounds'][3] - geometry()['bounds'][1] <= 34 * data['scale'] + .1
            event('LEFTMOUSE', *center(geometry()['fold']))
            assert not levels._collapsed
            with context():
                bpy.ops.renderview_pro.slots_toggle()
                assert levels._shown and not slots._shown
                bpy.ops.renderview_pro.slots_toggle()
            assert signature() == baseline, 'Dock changes moved/rescaled the image'
        elif stage == 3:
            with context():
                bpy.ops.screen.screenshot(filepath=str(ROOT / 'dist/m5-levels-preview.png'))
            displayed_channel = area.spaces.active.display_channels
            red = next(rect for name, rect in geometry()['channels'] if name == 'R')
            event('LEFTMOUSE', *center(red))
            levels.tick(viewer._viewer_area)
            assert levels._histogram['indices'] == (0,)
            assert area.spaces.active.display_channels == displayed_channel
            event('LEFTMOUSE', *center(geometry()['range']))
            levels.tick(viewer._viewer_area)
            assert not levels._auto_range and levels._histogram['range'] == (0, 1)
            alpha = next(rect for name, rect in geometry()['channels'] if name == 'A')
            event('LEFTMOUSE', *center(alpha))
            levels.tick(viewer._viewer_area)
            assert levels._histogram['indices'] == (3,)
            event('LEFTMOUSE', *center(geometry()['refresh']))
            assert levels._source_key is None
            levels.tick(viewer._viewer_area)
            assert levels._histogram['indices'] == (3,)
            levels.set_histogram_view('RGB', True)
            levels.tick(viewer._viewer_area)
            # Hide through the actual header L path, then restore the same width.
            header = next(r for r in area.regions if r.type == 'HEADER')
            key = SimpleNamespace(type='L', value='PRESS', is_repeat=False,
                                  mouse_x=header.x + 100, mouse_y=header.y + 10,
                                  ctrl=False, shift=False, alt=False, oskey=False)
            with context():
                assert viewer._handle_viewer_home(bpy.context, window, area, key)
            assert not levels._shown
            with context():
                bpy.ops.renderview_pro.levels_toggle()
            levels._width = 200
            levels._shown = False
            levels.load_settings()
            assert levels._shown and levels._width == saved_width
            with context():
                narrow = SimpleNamespace(x=region.x, y=region.y, width=420, height=region.height)
                compact = levels.geometry(bpy.context, area, narrow)
                compact_slots = slot_drawer.layout(bpy.context, area, narrow)
                assert 0 <= compact['bounds'][0] < compact['bounds'][2] < compact_slots['bounds'][0]
            assert levels._width == saved_width, 'Narrow geometry overwrote saved preference'
            assert signature() == baseline
            assert tuple(image.pixels[0:4]) == pixels
            assert digest() == before
            with context():
                key.mouse_x = region.x + 100
                key.mouse_y = region.y + 100
                assert viewer._handle_viewer_home(bpy.context, main, main.screen.areas[0], key) is False
        elif stage == 4:
            # Source changes follow the image actually selected by the viewer.
            second = bpy.data.images.new('HDR source switch', width=2, height=1, float_buffer=True)
            second.pixels[:] = [4, .5, .25, 1, 100, 100, 100, 0]
            area.spaces.active.image = second
        elif stage == 5:
            assert levels._histogram['range'] == (0, 4), levels._histogram
            assert levels._histogram['visible'] == 1
            area.spaces.active.image = image
        elif stage == 6:
            assert levels._total_pixels == 800 * 450
            assert levels._histogram['range'] == (0, 1)
            assert digest() == before
            finish('PASS: native L; toolbar panel geometry; resize/collapse/persistence/footer; RGB/R/A/range/refresh controls; HDR source switching; unchanged pixels/zoom/view coordinates')
            return None
        stage += 1
        return .6
    except Exception:
        finish('FAIL', traceback.format_exc())
        return None


bpy.app.timers.register(step, first_interval=.5)
