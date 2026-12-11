"""Run in factory startup Blender without --background."""
import bpy
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer


def test():
    context = bpy.context
    windows = context.window_manager.windows
    original = windows[0]
    initial_count = len(windows)
    initial_display = context.preferences.view.render_display_type
    viewer.register()
    with context.temp_override(window=original):
        assert bpy.ops.renderview_pro.open() == {'FINISHED'}
        assert len(windows) == initial_count + 1
        assert bpy.ops.renderview_pro.open() == {'FINISHED'}
        assert len(windows) == initial_count + 1
    original_area = next(iter(original.screen.areas))
    with context.temp_override(window=original, area=original_area):
        assert not bpy.ops.renderview_pro.fit.poll()
    window = next(window for window in windows if viewer._viewer_area(window))
    area = viewer._viewer_area(window)
    region = next(region for region in area.regions if region.type == 'WINDOW')
    with context.temp_override(window=window, area=area, region=region):
        assert area.spaces.active.image.name == "Render Result"
        assert bpy.ops.renderview_pro.fit.poll()
        print("Fit with empty Render Result:", bpy.ops.renderview_pro.fit())
        assert bpy.ops.wm.window_close() == {'FINISHED'}
    assert len(windows) == initial_count
    with context.temp_override(window=original):
        assert bpy.ops.renderview_pro.open() == {'FINISHED'}
    assert len(windows) == initial_count + 1
    viewer.unregister()
    assert viewer._viewer is None
    assert not hasattr(bpy.types, "RENDERVIEWPRO_MT_render")
    assert context.preferences.view.render_display_type == initial_display
    addon = context.window_manager.keyconfigs.addon
    assert all(item.idname != 'renderview_pro.fit'
               for item in addon.keymaps['Image'].keymap_items)


def run():
    log = ROOT / "dist" / "ui-smoke.log"
    try:
        test()
        log.write_text("PASS detach, reuse, close/reopen, Fit poll and unregister\n", encoding="utf-8")
    except Exception:
        log.write_text(traceback.format_exc(), encoding="utf-8")
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(run, first_interval=1)
