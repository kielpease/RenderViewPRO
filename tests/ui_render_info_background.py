"""Regression: native render-info text over a transparent, zoomed render."""
import sys
import traceback
import time
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer

phase = 0
modes = ('CHECKER', 'BLACK', 'WHITE')
samples = {}
deadline = time.monotonic() + 60
engine = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else 'CYCLES'


def start():
    global window, area
    try:
        viewer.register()
        viewer._viewer_size.remember = lambda zoom=None: None
        scene = bpy.context.scene
        scene.render.engine = engine
        if engine == 'CYCLES':
            scene.cycles.samples = 1
        scene.render.resolution_x = 128
        scene.render.resolution_y = 128
        scene.render.resolution_percentage = 100
        scene.render.film_transparent = True
        for obj in tuple(scene.objects):
            if obj.type == 'MESH':
                bpy.data.objects.remove(obj, do_unlink=True)
        bpy.ops.renderview_pro.open()
        window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
        area = viewer._viewer_area(window)
        assert bpy.ops.renderview_pro.render() == {'FINISHED'}
        bpy.app.timers.register(ready, first_interval=0.1)
    except Exception:
        finish(traceback.format_exc())


def ready():
    try:
        assert time.monotonic() < deadline, viewer._session.status
        if viewer._session.status != 'Complete':
            return 0.1
        region = next(r for r in area.regions if r.type == 'WINDOW')
        with bpy.context.temp_override(window=window, area=area, region=region):
            bpy.ops.image.view_zoom_ratio(ratio=16)
        viewer._viewer_size.pending_zoom = None
        bpy.context.window_manager.renderview_pro_background.mode = modes[0]
        area.tag_redraw()
        bpy.app.timers.register(step, first_interval=1)
    except Exception:
        finish(traceback.format_exc())


def step():
    global phase
    try:
        mode = modes[phase]
        path = ROOT / 'dist' / f'render-info-{engine}-{mode.lower()}.png'
        with bpy.context.temp_override(window=window):
            bpy.ops.screen.screenshot(filepath=str(path))
        image = bpy.data.images.load(str(path), check_existing=False)
        data = image.pixels[:]
        width = image.size[0]
        r = next(r for r in area.regions if r.type == 'WINDOW')
        samples[mode] = {'strip': [], 'body': []}
        for label, y in (('strip', r.height-10), ('body', r.height-40)):
            for x in range(r.width//2, min(r.width//2+80, r.width-100)):
                offset = ((r.y+y)*width+r.x+x)*4
                samples[mode][label].append(tuple(data[offset:offset+3]))
        # Capture the native text block for a glyph visibility regression check.
        samples[mode]['text'] = [tuple(data[((r.y+y)*width+r.x+x)*4:((r.y+y)*width+r.x+x)*4+3]) for y in range(r.height-24, r.height) for x in range(15, min(400,r.width))]
        bpy.data.images.remove(image)
        phase += 1
        if phase < len(modes):
            bpy.context.window_manager.renderview_pro_background.mode = modes[phase]
            area.tag_redraw()
            return 1
        for mode in ('BLACK', 'WHITE'):
            strip = samples[mode]['strip']
            low, high = min(p[0] for p in strip), max(p[0] for p in strip)
            assert high-low < 0.015, (mode, 'checker remains behind render info', low, high)
        assert max(max(p) for p in samples['BLACK']['text']) > 0.8, 'Native render-info text disappeared'
        assert max(max(p) for p in samples['BLACK']['strip']) < 0.015
        assert min(min(p) for p in samples['WHITE']['strip']) > 0.5
        finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; {engine} transparent Render Result zoomed 16x; no checker behind native render-info strip; text retained\n')
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT / 'dist' / f'ui-render-info-{engine}.log').write_text(message, encoding='utf-8')
    if viewer._native_header_draw is not None:
        viewer.unregister()
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(start, first_interval=1)
