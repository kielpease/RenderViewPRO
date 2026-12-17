"""Run with Blender Toolbar's repository path after -- to test Viewport Focus."""
import sys
from pathlib import Path
from time import monotonic
import traceback

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), sys.argv[sys.argv.index('--') + 1]]
import renderview_pro as viewer
from blender_toolbar.actions import viewport_focus

deadline = monotonic() + 30
stage = 0


def viewer_window():
    return next(window for window in bpy.context.window_manager.windows if viewer._viewer_area(window))


def open_viewer():
    with bpy.context.temp_override(window=main, area=None, region=None):
        assert bpy.ops.renderview_pro.open() == {'FINISHED'}
    window = viewer_window()
    assert window.parent is None and window.screen.is_temporary
    return window


def toggle_focus():
    area = next(area for area in main.screen.areas if area.type == 'VIEW_3D')
    region = next(region for region in area.regions if region.type == 'WINDOW')
    with bpy.context.temp_override(window=main, area=area, region=region):
        assert bpy.ops.blender_toolbar.viewport_focus('INVOKE_DEFAULT') == {'FINISHED'}


def finish(result):
    (ROOT / 'dist' / 'ui-workspace-isolation.log').write_text(result, encoding='utf-8')
    viewport_focus.cleanup()
    bpy.utils.unregister_class(viewport_focus.BLENDERTOOLBAR_OT_viewport_focus)
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global stage, main, source, detached, screen
    try:
        assert monotonic() < deadline, (stage, viewport_focus.status())
        if stage == 0:
            viewer.register()
            bpy.utils.register_class(viewport_focus.BLENDERTOOLBAR_OT_viewport_focus)
            main = bpy.context.window
            source = main.workspace
            area = next(area for area in main.screen.areas if area.type == 'VIEW_3D')
            with bpy.context.temp_override(window=main, area=area):
                assert bpy.ops.screen.area_split(direction='VERTICAL', factor=.5) == {'FINISHED'}
        elif stage == 1:
            detached = open_viewer()
            screen = detached.screen
            toggle_focus()
        elif stage == 2:
            if not main.workspace.get(viewport_focus.MARKER) or viewport_focus.transition_pending(main):
                return .1
            assert len(viewport_focus._viewports(main.screen)) == 1
            assert detached == viewer_window() and detached.screen == screen
            with bpy.context.temp_override(window=detached):
                assert bpy.ops.wm.window_close() == {'FINISHED'}
            detached = open_viewer()
            area = viewer._viewer_area(detached)
            area.spaces.active.zoom_percentage = 75
            toggle_focus()
        elif stage == 3:
            if main.workspace != source or viewer._viewer_area(detached) is None:
                return .1
            assert len(viewport_focus._viewports(main.screen)) == 2
            assert detached == viewer_window()
            assert viewer._viewer_area(detached).spaces.active.image == viewer._display_image()
            assert len(bpy.context.window_manager.windows) == 2
            finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}: Toolbar Viewport Focus expands and '
                   'restores the viewport layout while RenderView PRO stays a single Image Editor, '
                   'including a viewer opened inside the focused workspace.')
            return None
        stage += 1
        return .4
    except Exception:
        finish(traceback.format_exc())


bpy.app.timers.register(step, first_interval=1)

