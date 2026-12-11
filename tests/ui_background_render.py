"""Native Render Result backdrop and export checks, factory-startup GUI."""
import sys
import traceback
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer

engine = sys.argv[sys.argv.index('--') + 1]
stage = 0
snapshot = None


def export(name):
    path = ROOT / 'dist' / f'background-{engine}-{name}.exr'
    bpy.data.images['Render Result'].save_render(str(path), scene=bpy.context.scene)
    image = bpy.data.images.load(str(path), check_existing=False)
    pixels = tuple(image.pixels[:])
    bpy.data.images.remove(image)
    return pixels


def step():
    global stage, window, area, snapshot
    try:
        if stage == 0:
            viewer.register()
            viewer._native_enabled = False
            scene = bpy.context.scene
            scene.render.engine = engine
            scene.render.resolution_x = 128
            scene.render.resolution_y = 128
            scene.render.resolution_percentage = 100
            scene.render.film_transparent = True
            scene.render.image_settings.file_format = 'OPEN_EXR'
            scene.render.image_settings.color_mode = 'RGBA'
            scene.render.image_settings.color_depth = '32'
            if engine == 'CYCLES':
                scene.cycles.samples = 1
            bpy.ops.render.render()
            snapshot = export('before')
            assert min(snapshot[3::4]) == 0 and max(snapshot[3::4]) == 1
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            bpy.context.window_manager.renderview_pro_background.mode = 'BLACK'
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with bpy.context.temp_override(window=window, area=area, region=region):
                bpy.ops.image.view_zoom_ratio(ratio=2)
            # Prevent a saved zoom from changing the fixture framing.
            viewer._viewer_size.pending_zoom = None
        else:
            mode = 'BLACK' if stage == 1 else 'WHITE'
            path = ROOT / 'dist' / f'background-{engine}-{mode}.png'
            with bpy.context.temp_override(window=window):
                bpy.ops.screen.screenshot(filepath=str(path))
            image = bpy.data.images.load(str(path), check_existing=False)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            x, y = region.view2d.view_to_region(0.05, 0.05, clip=False)
            index = ((region.y+y)*image.size[0]+region.x+x)*4
            pixel = tuple(image.pixels[index:index+3])
            bpy.data.images.remove(image)
            expected = 0 if mode == 'BLACK' else 1
            assert all(abs(c-expected) < 0.015 for c in pixel), (engine, mode, pixel)
            if stage == 1:
                bpy.context.window_manager.renderview_pro_background.mode = 'WHITE'
            else:
                assert export('after') == snapshot
                viewer.unregister()
                finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; {engine}; native Render Result transparent corner on black/white; exported float RGBA pixels identical\n')
                return None
        stage += 1
        area.tag_redraw()
        return 1
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT / 'dist' / f'ui-background-{engine}.log').write_text(message, encoding='utf-8')
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(step, first_interval=1)
