"""Recheck new client-header dark rows during hover; OS title frame is excluded."""
from pathlib import Path
from uuid import uuid4
import json
import sys
import traceback
import bpy
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import levels, slots, window_size
root = ROOT / 'dist' / ('header-hover-' + uuid4().hex[:8])
root.mkdir()
levels._settings_path = lambda: root / 'levels.json'
slots._settings_path = lambda: root / 'slots.json'
slots.root_path = lambda: root / 'slots'
stage = 0


def rows(name):
    with bpy.context.temp_override(window=window, area=area):
        path = root / (name + '.png')
        bpy.ops.screen.screenshot(filepath=str(path))
    image = bpy.data.images.load(str(path))
    pixels = np.asarray(image.pixels[:], dtype=np.float32).reshape(image.size[1], image.size[0], 4)
    sample = pixels[header.y + header.height - 5:header.y + header.height,
                    header.x + 3:header.x + header.width - 3, :3]
    dark = np.mean(np.all(sample < .035, axis=2), axis=1)
    bpy.data.images.remove(image)
    return dark


def finish(error=None):
    report = {'result': 'FAIL' if error else 'PASS', 'error': error, 'build': bpy.app.version_string,
              'scope': 'client header only; native OS title frame and other monitor/DPI setups require owner review'}
    (ROOT / 'dist/header-hover-validation.json').write_text(json.dumps(report, indent=2))
    print(report, flush=True)
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global stage, window, area, header, baseline
    try:
        if stage == 0:
            bpy.context.preferences.use_preferences_save = False
            bpy.context.preferences.view.use_save_prompt = False
            viewer.register()
            bpy.context.scene[window_size._SCENE_LAYOUT_KEY] = {'size':[1200,900],'zoom':100,'zoom_unit':'PERCENT','position':[30,50]}
            viewer._session.image = bpy.data.images.new('Header hover fixture', width=64, height=64)
            viewer._session.status = 'Complete'
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            header = next(r for r in area.regions if r.type == 'HEADER')
        elif stage == 1:
            if viewer._viewer_size.pending_zoom is not None:
                return .2
            baseline = rows('before')
        elif stage < 7:
            for i in range(10):
                window.event_simulate(type='MOUSEMOVE', value='NOTHING',
                    x=header.x + 30 + ((i * 83 + stage * 97) % max(1, header.width - 60)),
                    y=header.y + header.height - 2)
        else:
            after = rows('after')
            assert not np.any((after > .95) & (baseline < .90)), (baseline.tolist(), after.tolist())
            finish()
            return None
        stage += 1
        return .35
    except Exception:
        finish(traceback.format_exc())
        return None


bpy.app.timers.register(step, first_interval=.5)
