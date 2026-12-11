"""Read actual viewer framebuffer in a disposable factory-startup scene."""
import sys
import traceback
from pathlib import Path
import bpy
import gpu

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer

samples = {}
phase = 0
capture = None
fixture = None
original_pixels = None
theme_before = None
modes = ['CHECKER', 'BLACK', 'WHITE', 'GRAY', 'CUSTOM']


def theme_values():
    t = bpy.context.preferences.themes[0]
    return (tuple(t.image_editor.space.back), tuple(t.user_interface.transparent_checker_primary), tuple(t.user_interface.transparent_checker_secondary))


def read():
    if not viewer._in_viewer(bpy.context):
        return
    region = bpy.context.region
    fb = gpu.state.active_framebuffer_get()
    vx, vy, _vw, _vh = gpu.state.viewport_get()
    points = {'clear': (0.25, 0.25), 'opaque': (0.75, 0.25), 'half': (0.25, 0.75)}
    values = {}
    for label, point in points.items():
        x, y = region.view2d.view_to_region(*point, clip=False)
        values[label] = fb.read_color(vx+x, vy+y, 1, 1, 4, 0, 'FLOAT').to_list()[0][0]
    values['canvas'] = fb.read_color(vx+10, vy+10, 1, 1, 4, 0, 'FLOAT').to_list()[0][0]
    samples[bpy.context.window_manager.renderview_pro_background.mode] = values


def start():
    global capture, fixture, original_pixels, theme_before, window, area
    try:
        theme_before = theme_values()
        viewer.register()
        bpy.ops.renderview_pro.open()
        window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
        area = viewer._viewer_area(window)
        fixture = bpy.data.images.new('Background alpha fixture', width=256, height=256, alpha=True, float_buffer=True)
        fixture.alpha_mode = 'PREMUL'
        pixels = []
        for y in range(256):
            for x in range(256):
                alpha = 0.5 if y >= 128 else (0 if x < 128 else 1)
                pixels.extend((0.2*alpha, 0.4*alpha, 0.8*alpha, alpha))
        fixture.pixels[:] = pixels
        fixture.update()
        original_pixels = tuple(fixture.pixels[:])
        print('FIXTURE', original_pixels[4*200:4*201], flush=True)
        area.spaces.active.image = fixture
        region = next(r for r in area.regions if r.type == 'WINDOW')
        with bpy.context.temp_override(window=window, area=area, region=region):
            bpy.ops.image.view_zoom_ratio(ratio=1)
        capture = bpy.types.SpaceImageEditor.draw_handler_add(read, (), 'WINDOW', 'POST_PIXEL')
        settings = bpy.context.window_manager.renderview_pro_background
        assert settings.mode == 'BLACK'
        settings.color = (0.25, 0.5, 0.75)
        settings.mode = modes[0]
        area.tag_redraw()
        bpy.app.timers.register(step, first_interval=1)
    except Exception:
        finish(traceback.format_exc())


def near(actual, expected):
    assert all(abs(a-b) < 0.015 for a, b in zip(actual[:3], expected)), (actual, expected)


def step():
    global phase
    try:
        assert modes[phase] in samples, (phase, samples)
        # POST_PIXEL reads only the overlay framebuffer. Check the final composed
        # image through Blender's screenshot operator, after the redraw finishes.
        with bpy.context.temp_override(window=window):
            path = ROOT / 'dist' / f'background-{modes[phase].lower()}.png'
            bpy.ops.screen.screenshot(filepath=str(path))
        screenshot = bpy.data.images.load(str(path), check_existing=False)
        data = screenshot.pixels[:]
        width = screenshot.size[0]
        region = next(r for r in area.regions if r.type == 'WINDOW')
        points = {'clear': (0.25,0.25), 'opaque': (0.75,0.25), 'half': (0.25,0.75)}
        result = {}
        for label, uv in points.items():
            x, y = region.view2d.view_to_region(*uv, clip=False)
            index = ((region.y+y)*width+region.x+x)*4
            result[label] = data[index:index+4]
        index = ((region.y+10)*width+region.x+10)*4
        result['canvas'] = data[index:index+4]
        samples[modes[phase]] = result
        bpy.data.images.remove(screenshot)
        phase += 1
        if phase < len(modes):
            bpy.context.window_manager.renderview_pro_background.mode = modes[phase]
            area.tag_redraw()
            return 1
        print('SAMPLES', samples, flush=True)
        assert max(samples['CHECKER']['opaque'][:3]) > 0.1
        for mode, color in [('BLACK', (0,0,0)), ('WHITE', (1,1,1)), ('GRAY', (0.5,0.5,0.5)), ('CUSTOM', (0.25,0.5,0.75))]:
            near(samples[mode]['clear'], color)
            near(samples[mode]['canvas'], samples['CHECKER']['canvas'])
            near(samples[mode]['opaque'], samples['CHECKER']['opaque'])
        def linear(value):
            return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        near([linear(samples['WHITE']['half'][i]) - linear(samples['BLACK']['half'][i]) for i in range(3)], (0.5,0.5,0.5))
        assert tuple(fixture.pixels[:]) == original_pixels
        assert theme_values() == theme_before
        finish('PASS ' + bpy.app.version_string + ' ' + repr(bpy.app.build_hash) + '; generated float RGBA fixture; render-only black/white/gray/custom, unchanged outer canvas, opaque parity, half alpha, unchanged source/theme and cleanup\n')
    except Exception:
        print('SAMPLES', samples, flush=True)
        finish(traceback.format_exc())


def finish(message):
    if capture is not None:
        bpy.types.SpaceImageEditor.draw_handler_remove(capture, 'WINDOW')
    if hasattr(bpy.types.WindowManager, 'renderview_pro_background'):
        viewer.unregister()
        assert viewer.background._handle is None
    (ROOT / 'dist' / 'ui-backgrounds.log').write_text(message, encoding='utf-8')
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(start, first_interval=1)
