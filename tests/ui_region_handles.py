"""Wipe grip screenshots and native region edge/corner/move gestures."""
from hashlib import sha256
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
from renderview_pro import comparison, levels, pixel_inspector, region_render as rr, slots, window_size
root = ROOT / 'dist' / ('region-handles-' + uuid4().hex[:8])
root.mkdir()
levels._settings_path = lambda: root / 'levels.json'
slots._settings_path = lambda: root / 'slots.json'
slots.root_path = lambda: root / 'slots'
stage = 0
deadline = monotonic() + 60


def ctx():
    return bpy.context.temp_override(window=window, area=area, region=region)


def source(name, color):
    image = bpy.data.images.new(name, width=512, height=384, alpha=True, float_buffer=True)
    image.pixels[:] = list(color) * (512 * 384)
    image.filepath_raw, image.file_format = str(root / (name + '.exr')), 'OPEN_EXR'
    image.save()
    path = image.filepath_raw
    bpy.data.images.remove(image)
    image = bpy.data.images.load(path)
    image[viewer.image_info.INFO] = {'Image ID': uuid4().hex}
    return image


def pointer(kind, value, point):
    x, y = region.view2d.view_to_region(*point, clip=False)
    window.event_simulate(type=kind, value=value, x=region.x+x, y=region.y+y)


def gesture(start, end, cancel=False):
    pointer('MOUSEMOVE', 'NOTHING', start)
    pointer('LEFTMOUSE', 'PRESS', start)
    pointer('MOUSEMOVE', 'NOTHING', end)
    if cancel:
        pointer('ESC', 'PRESS', end)
    pointer('LEFTMOUSE', 'RELEASE', end)


def same(expected):
    assert np.allclose(rr.rectangle, expected, atol=2/384), (rr.rectangle, expected)
    assert rr.drag_start is None and not rr.armed


def screenshot(name):
    with ctx():
        path = root / (name + '.png')
        bpy.ops.screen.screenshot(filepath=str(path))
    return bpy.data.images.load(str(path), check_existing=False)


def color(image, x, y):
    offset = ((round(y)+region.y)*image.size[0]+round(x)+region.x)*4
    return np.asarray(image.pixels[offset:offset+3])


def grip(vertical):
    data = comparison.geometry(region)
    divider = data[1]
    footer = pixel_inspector.footer_height(bpy.context, area) if bpy.context.window_manager.renderview_pro_inspector.show_readout else 0
    mid = (footer+region.height)/2 if vertical else region.width/2
    scale = max(1, bpy.context.preferences.system.ui_scale)
    shot = screenshot('wipe-vertical' if vertical else 'wipe-horizontal')
    try:
        for offset in (-6, 0, 6):
            mark = color(shot, divider, mid+offset*scale) if vertical else color(shot, mid+offset*scale, divider)
            body = color(shot, divider+4*scale, mid+offset*scale) if vertical else color(shot, mid+offset*scale, divider+4*scale)
            assert min(mark-body) > .1, (vertical, offset, mark, body)
    finally:
        bpy.data.images.remove(shot)


def finish(error=None):
    report = {'result': 'FAIL' if error else 'PASS', 'error': error,
              'build': bpy.app.version_string, 'hash': bpy.app.build_hash.decode(),
              'engine': window.scene.render.engine, 'rendered': False, 'fixtures': str(root),
              'checks': 'three wipe grip marks in both orientations; native edge/corner/move/clamp/Esc gestures; cursor restore; original safety'}
    (ROOT / 'dist/region-handles-validation.json').write_text(json.dumps(report, indent=2))
    print(report, flush=True)
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global stage, window, area, region, a, b, hashes, files, index
    try:
        assert monotonic() < deadline, stage
        if stage == 0:
            bpy.context.preferences.use_preferences_save = False
            bpy.context.preferences.view.use_save_prompt = False
            viewer.register()
            bpy.context.scene[window_size._SCENE_LAYOUT_KEY] = {'size':[1200,900], 'zoom':100, 'zoom_unit':'PERCENT','position':[30,50]}
            b = source('B', (.1,.3,.5,1))
            viewer._session.image, viewer._session.status = b, 'Complete'
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with ctx():
                bpy.ops.renderview_pro.keep('INVOKE_DEFAULT')
            a = source('A', (.4,.1,.1,1))
            viewer._session.image = a
            viewer._refresh_viewer()
            hashes = [sha256(bytes(np.asarray(i.pixels[:],dtype=np.float32))).hexdigest() for i in (a,b)]
            files = {p:p.read_bytes() for p in root.glob('*.exr')}
            index = json.dumps(slots._store.data, sort_keys=True)
        elif stage == 1:
            if viewer._viewer_size.pending_zoom is not None:
                return .2
            with ctx():
                bpy.ops.renderview_pro.wipe()
        elif stage == 2:
            with ctx():
                grip(True)
            gesture((.5,.5), (.6,.5))
        elif stage == 3:
            assert abs(comparison.settings().position-.6) < .01
            with ctx():
                bpy.ops.renderview_pro.wipe(rotate=True)
        elif stage == 4:
            with ctx():
                grip(False)
            gesture((.5,.6), (.5,.65))
        elif stage == 5:
            assert abs(comparison.settings().position-.65) < .01
            with ctx():
                bpy.ops.renderview_pro.wipe()
                bpy.ops.renderview_pro.region()
            rr.rectangle = (.25,.25,.75,.75)
            area.tag_redraw()
            scale = max(1, bpy.context.preferences.system.ui_scale)
            pointer('MOUSEMOVE', 'NOTHING', (.25-7*scale/512, .5))
        elif stage == 6:
            tracker = pixel_inspector._instances[window.as_pointer()]
            assert tracker.get('cursor_shape') == 'MOVE_X', tracker.get('cursor_shape')
            shot = screenshot('region-midpoint-handles')
            try:
                left,bottom,right,top = rr.screen_bounds(region,rr.rectangle)
                scale = max(1,bpy.context.preferences.system.ui_scale)
                for x,y in ((left+2*scale,(bottom+top)/2+4*scale), (right-2*scale,(bottom+top)/2+4*scale),
                            ((left+right)/2+4*scale,bottom+2*scale), ((left+right)/2+4*scale,top-2*scale)):
                    rgb = color(shot,x,y)
                    assert rgb[0] > .9 and rgb[1] > .6, rgb
            finally:
                bpy.data.images.remove(shot)
            gesture((.25,.5), (.30,.5))
        elif stage == 7:
            same((.3,.25,.75,.75))
            gesture((.75,.5), (.8,.5))
        elif stage == 8:
            same((.3,.25,.8,.75))
            pointer('MOUSEMOVE','NOTHING',(.5,.75))
        elif stage == 9:
            assert pixel_inspector._instances[window.as_pointer()].get('cursor_shape') == 'MOVE_Y'
            gesture((.5,.75),(.5,.85))
        elif stage == 10:
            same((.3,.25,.8,.85))
            gesture((.5,.25),(.5,.2))
        elif stage == 11:
            same((.3,.2,.8,.85))
            gesture((.8,.85),(.82,.87))
        elif stage == 12:
            same((.3,.2,.82,.87))
            gesture((.5,.5),(.55,.55))
        elif stage == 13:
            same((.35,.25,.87,.92))
            gesture((.35,.5),(.1,.5),cancel=True)
        elif stage == 14:
            same((.35,.25,.87,.92))
            gesture((.87,.5),(1.2,.5))
        elif stage == 15:
            same((.35,.25,1,.92))
            pointer('MOUSEMOVE','NOTHING',(.35,.25))
        elif stage == 16:
            assert pixel_inspector._instances[window.as_pointer()].get('cursor_shape') == 'CROSSHAIR'
            pointer('MOUSEMOVE','NOTHING',(.1,.1))
        elif stage == 17:
            assert pixel_inspector._instances[window.as_pointer()].get('cursor_shape') is None
            assert [sha256(bytes(np.asarray(i.pixels[:],dtype=np.float32))).hexdigest() for i in (a,b)] == hashes
            assert all(p.read_bytes()==data for p,data in files.items())
            assert json.dumps(slots._store.data,sort_keys=True)==index
            finish()
            return None
        stage += 1
        return .5
    except Exception:
        finish(traceback.format_exc())
        return None


bpy.app.timers.register(step,first_interval=.5)
