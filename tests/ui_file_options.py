"""Exercise anchored file popovers and native dismissal in an isolated viewer."""
from pathlib import Path
from time import monotonic
import json
import sys
import traceback
import numpy as np
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer

root = ROOT / 'dist/file-options-086'
root.mkdir(exist_ok=True)
captured = {}
stage = 0
deadline = monotonic() + 30


def observe(cls, name):
    original = cls.draw
    def draw(self, context):
        original(self, context)
        captured[name] = context.region_popup or context.region
    cls.draw = draw


observe(viewer.RENDERVIEWPRO_PT_open_options, 'open')
observe(viewer.RENDERVIEWPRO_PT_save_options, 'save')


def click(x, y):
    window.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    def press():
        window.event_simulate(type='LEFTMOUSE', value='PRESS', x=x, y=y)
        def release():
            window.event_simulate(type='LEFTMOUSE', value='RELEASE', x=x, y=y)
        bpy.app.timers.register(release, first_interval=.05)
    bpy.app.timers.register(press, first_interval=.1)


def shot(name):
    path = root / (name + '.png')
    with bpy.context.temp_override(window=window, area=area):
        bpy.ops.screen.screenshot(filepath=str(path))
    image = bpy.data.images.load(str(path), check_existing=False)
    pixels = np.asarray(image.pixels[:], dtype=np.float32).reshape(image.size[1], image.size[0], 4)
    bpy.data.images.remove(image)
    return pixels


def popup(name):
    region = captured[name]
    assert region.type == 'TEMPORARY', region.type
    bounds = region.x, region.y, region.width, region.height
    assert region.y + region.height <= header.y + 8, (name, bounds, header.y)
    assert region.height > header.height * 2, bounds
    return bounds


def dismissed(name, bounds):
    pixels = shot(name)
    x, y, w, h = bounds
    before = baseline[y+8:y+h-8, x+8:x+w-8, :3]
    after = pixels[y+8:y+h-8, x+8:x+w-8, :3]
    assert before.size and np.mean(np.abs(before-after)) < .005, (name, float(np.mean(np.abs(before-after))))


def finish(error=None):
    if error and stage > 0:
        shot('failure')
    report = {'result': 'FAIL' if error else 'PASS', 'error': error,
              'build': bpy.app.version_string, 'hash': bpy.app.build_hash.decode(),
              'checks': 'Open/Save anchored below header; same-arrow toggle; Escape/outside dismissal'}
    (ROOT / 'dist/file-options-086.json').write_text(json.dumps(report, indent=2))
    print(report, flush=True)
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global stage, window, area, header, baseline, open_point, save_point, bounds
    try:
        assert monotonic() < deadline, ('timeout', stage)
        if stage == 0:
            bpy.context.preferences.use_preferences_save = False
            bpy.context.preferences.view.use_save_prompt = False
            viewer.register()
            scene = bpy.context.scene
            scene.render.engine = 'CYCLES'  # Keep optional Live button out of this coordinate fixture.
            scene[viewer.window_size._SCENE_LAYOUT_KEY] = {'size': [1200, 800], 'position': [30, 50], 'zoom': 100, 'zoom_unit': 'PERCENT'}
            viewer._session.image = bpy.data.images.new('File options fixture', width=64, height=64)
            viewer._session.status = 'Complete'
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
        elif stage == 1:
            if viewer._viewer_size.pending_zoom is not None:
                return .1
            header = next(r for r in area.regions if r.type == 'HEADER')
            open_point = (header.x + round(header.height*4.05), header.y + header.height//2)
            save_point = (header.x + round(header.height*5.70), header.y + header.height//2)
            baseline = shot('idle')
            click(*open_point)
        elif stage == 2:
            assert 'open' in captured, 'Open arrow did not open its popover'
            bounds = popup('open')
            shot('open')
            click(*open_point)
        elif stage == 3:
            dismissed('open-toggled-closed', bounds)
            with bpy.context.temp_override(window=window, area=area, region=header):
                (root / 'input.json').write_text(json.dumps({'open': open_point, 'save': save_point,
                    'header': [header.x, header.y, header.height],
                    'save_enabled': viewer.RENDERVIEWPRO_OT_save_image.poll(bpy.context),
                    'save_panel': viewer.RENDERVIEWPRO_PT_save_options.poll(bpy.context)}))
            click(*save_point)
        elif stage == 4:
            assert 'save' in captured, 'Save arrow did not open its popover'
            bounds = popup('save')
            shot('save')
            click(*save_point)
        elif stage == 5:
            dismissed('save-toggled-closed', bounds)
            click(*save_point)
        elif stage == 6:
            bounds = popup('save')
            window.event_simulate(type='ESC', value='PRESS')
            window.event_simulate(type='ESC', value='RELEASE')
        elif stage == 7:
            dismissed('save-escape-closed', bounds)
            click(*save_point)
        elif stage == 8:
            bounds = popup('save')
            click(area.width-80, 80)
        else:
            dismissed('save-outside-closed', bounds)
            finish()
            return
        stage += 1
    except Exception:
        finish(traceback.format_exc())
        return
    return .6


bpy.app.timers.register(step, first_interval=.5)
