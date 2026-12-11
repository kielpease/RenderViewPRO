"""Check native shortcut bindings and invoke their operators in Blender."""
import sys
import time
import traceback
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer

events = []
live_samples = set()
display_modes = iter(('SCREEN', 'WINDOW'))
display_mode = None
state = "start"
deadline = time.monotonic() + 30


def record(stage):
    def handler(_scene):
        events.append(stage)
    return handler


for stage in ('render_init', 'render_complete', 'render_cancel'):
    getattr(bpy.app.handlers, stage).append(record(stage))


def check_bindings(window_manager):
    keymap = window_manager.keyconfigs.active.keymaps['Screen']
    for key, operator in (('F12', 'render.render'), ('F11', 'render.view_show')):
        assert any(item.active and item.type == key and item.idname == operator
                   for item in keymap.keymap_items), (key, operator)


def invoke(window, operator):
    area = next(area for area in window.screen.areas if area.type == 'VIEW_3D')
    region = next(region for region in area.regions if region.type == 'WINDOW')
    with bpy.context.temp_override(window=window, area=area, region=region):
        return operator('INVOKE_DEFAULT')

def step():
    global state, display_mode
    ctx = bpy.context
    windows = ctx.window_manager.windows
    main = windows[0]
    scene = main.scene
    log = ROOT / "dist" / "ui-shortcuts.log"
    try:
        if time.monotonic() > deadline:
            raise TimeoutError(f"{state}: {events}")
        if state == "start":
            viewer.register()
            scene.render.engine = 'CYCLES'
            scene.cycles.device = 'CPU'
            scene.cycles.samples = 32
            scene.render.resolution_x = scene.render.resolution_y = 1024
            scene.render.resolution_percentage = 100
            check_bindings(ctx.window_manager)
            display_mode = next(display_modes)
            ctx.preferences.view.render_display_type = display_mode
            assert invoke(main, bpy.ops.renderview_pro.render) == {'FINISHED'}
            assert ctx.preferences.view.render_display_type == display_mode
            state = "render"
        elif state == "render":
            if bpy.app.is_job_running('RENDER'):
                image = bpy.data.images["Render Result"]
                live_samples.add((tuple(image.size), len(image.pixels)))
            elif 'render_complete' in events:
                assert len(windows) == 2
                assert live_samples, "No active render job observed by the timer"
                assert ctx.preferences.view.render_display_type == display_mode
                display_mode = next(display_modes, None)
                if display_mode is not None:
                    events.clear()
                    ctx.preferences.view.render_display_type = display_mode
                    assert invoke(main, bpy.ops.renderview_pro.render) == {'FINISHED'}
                    return 0.02
                detached = next(window for window in windows if viewer._viewer_area(window))
                with ctx.temp_override(window=detached):
                    assert bpy.ops.wm.window_close() == {'FINISHED'}
                assert len(windows) == 1
                ctx.preferences.view.render_display_type = 'WINDOW'
                assert invoke(main, bpy.ops.render.view_show) == {'FINISHED'}
                state = "view"
        elif state == "view" and len(windows) == 2:
            assert any(area.type == 'IMAGE_EDITOR' for window in windows
                       if window != main and viewer._viewer_area(window) is None
                       for area in window.screen.areas)
            viewer.unregister()
            log.write_text(f"PASS RenderView PRO renders with SCREEN and WINDOW and preserves native View Render. {events}\n"
                           f"Live Render Result samples (size, pixel count): {sorted(live_samples)}\n",
                           encoding="utf-8")
            bpy.ops.wm.quit_blender()
            return None
    except Exception:
        log.write_text(traceback.format_exc(), encoding="utf-8")
        bpy.ops.wm.quit_blender()
        return None
    return 0.02


bpy.app.timers.register(step, first_interval=1)
