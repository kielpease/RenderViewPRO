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
reopened_during_render = False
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
    global state, display_mode, reopened_during_render
    ctx = bpy.context
    windows = ctx.window_manager.windows
    main = windows[0]
    scene = main.scene
    log = ROOT / "dist" / "ui-shortcuts.log"
    try:
        if time.monotonic() > deadline:
            raise TimeoutError(f"{state}: {events}")
        if state == "start":
            assert bpy.ops.preferences.addon_enable(module=viewer.__name__) == {'FINISHED'}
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
                if not reopened_during_render:
                    detached = next(window for window in windows if viewer._viewer_area(window))
                    with ctx.temp_override(window=detached):
                        assert bpy.ops.wm.window_close() == {'FINISHED'}
                    assert len(windows) == 1
                    assert invoke(main, bpy.ops.renderview_pro.render) == {'FINISHED'}
                    assert len(windows) == 2
                    reopened_during_render = True
            elif 'render_complete' in events and viewer._session.scene is None:
                assert len(windows) == 2
                assert events.count('render_init') == 1, events
                assert live_samples, "No active render job observed by the timer"
                assert ctx.preferences.view.render_display_type == display_mode
                completed = viewer._session.image
                assert viewer._session.status == "Complete"
                assert scene.render.image_settings.file_format == 'PNG'
                assert completed is not None and completed.is_float
                assert tuple(completed.size) == (1024, 1024)
                assert len(completed.pixels) == 1024 * 1024 * 4
                detached = next(window for window in windows if viewer._viewer_area(window))
                area = viewer._viewer_area(detached)
                region = next(region for region in area.regions if region.type == 'WINDOW')
                with ctx.temp_override(window=detached, area=area, region=region):
                    assert bpy.ops.image.view_zoom_ratio(ratio=0.5) == {'FINISHED'}
                state = "cancel_check"
                return 0.1
        elif state == "cancel_check":
            completed = viewer._session.image
            detached = next(window for window in windows if viewer._viewer_area(window))
            area = viewer._viewer_area(detached)
            assert abs(area.spaces.active.zoom[0] - 0.5) < 0.01
            # Exercise the cancellation callback without relying on synthetic key events.
            viewer._session.start(scene)
            viewer._refresh_viewer()
            assert viewer._viewer_area(detached).spaces.active.image.name == "Render Result"
            viewer.render_session.cancel(scene)
            assert viewer._finish_render() is None
            assert viewer._session.status == "Cancelled"
            assert viewer._viewer_area(detached).spaces.active.image == completed
            state = "zoom_check"
            return 0.1
        elif state == "zoom_check":
            detached = next(window for window in windows if viewer._viewer_area(window))
            area = viewer._viewer_area(detached)
            assert abs(area.spaces.active.zoom[0] - 0.5) < 0.01, tuple(area.spaces.active.zoom)
            display_mode = next(display_modes, None)
            if display_mode is not None:
                with ctx.temp_override(window=detached):
                    assert bpy.ops.wm.window_close() == {'FINISHED'}
                assert len(windows) == 1
                events.clear()
                ctx.preferences.view.render_display_type = display_mode
                with ctx.temp_override(window=main, area=None, region=None):
                    assert bpy.ops.renderview_pro.render('INVOKE_DEFAULT') == {'FINISHED'}
                assert len(windows) == 2
                state = "render"
                return 0.02
            with ctx.temp_override(window=detached):
                assert bpy.ops.wm.window_close() == {'FINISHED'}
            assert len(windows) == 1
            preferences = viewer._preferences(ctx)
            preferences.open_for_native_render = False
            ctx.preferences.view.render_display_type = 'WINDOW'
            preferences.use_default_viewer = True
            assert ctx.preferences.view.render_display_type == 'NONE'
            events.clear()
            assert invoke(main, bpy.ops.render.render) == {'RUNNING_MODAL'}
            state = "native_render"
        elif state == "native_render" and 'render_complete' in events and viewer._session.scene is None:
            assert events.count('render_init') == 1
            assert len(windows) == 2
            assert viewer._session.status == 'Complete'
            detached = next(window for window in windows if viewer._viewer_area(window))
            with ctx.temp_override(window=detached):
                assert bpy.ops.wm.window_close() == {'FINISHED'}
            assert len(windows) == 1
            viewer._preferences(ctx).use_default_viewer = False
            assert ctx.preferences.view.render_display_type == 'WINDOW'
            assert invoke(main, bpy.ops.render.view_show) == {'FINISHED'}
            state = "view"
        elif state == "view" and len(windows) == 2:
            assert any(area.type == 'IMAGE_EDITOR' for window in windows
                       if window != main and viewer._viewer_area(window) is None
                       for area in window.screen.areas)
            viewer._preferences(ctx).use_default_viewer = True
            assert bpy.ops.preferences.addon_disable(module=viewer.__name__) == {'FINISHED'}
            assert ctx.preferences.view.render_display_type == 'WINDOW'
            log.write_text(f"PASS default viewer on native render, preference restoration, snapshot, and native View Render. {events}\n"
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
