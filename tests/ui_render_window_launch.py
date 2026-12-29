"""Settings and shortcut-bound operators share one restored native frame buffer.

Physical Ctrl+Enter is covered by the owner's manual test. Synthetic keypress
delivery across native windows is not reliable in the disposable GUI harness.
"""
from pathlib import Path
from time import monotonic
import ctypes
import json
import sys
import traceback

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import window_size
from renderview_pro.render_settings import rendering
from renderview_pro.render_settings._shared import floating, native_windows

stage = 0
deadline = monotonic() + 45
renders = []
focus_requests = []


def record(scene, *_args):
    renders.append(scene.frame_current)


def frame_buffer():
    found = [(w, viewer._viewer_area(w)) for w in bpy.context.window_manager.windows
             if viewer._viewer_area(w) is not None]
    assert len(found) == 1, len(found)
    return found[0]


def ready(count):
    return (len(renders) >= count and not rendering.busy()
            and not bpy.app.is_job_running('RENDER') and viewer._session.scene is None)


def shortcut_operator():
    bpy.context.window_manager.keyconfigs.update()
    keymap = bpy.context.window_manager.keyconfigs.user.keymaps['Screen']
    for key in ('RET', 'NUMPAD_ENTER'):
        assert any(i.active and i.idname == 'renderview_pro.start_render_queue'
                   and i.type == key and i.ctrl for i in keymap.keymap_items)
    for key, identifier in (('F12', 'render.render'), ('F11', 'render.view_show')):
        assert any(i.active and i.type == key and i.idname == identifier for i in keymap.keymap_items)
    area = next(a for a in main.screen.areas if a.type == 'VIEW_3D')
    with bpy.context.temp_override(window=main, area=area,
            region=next(r for r in area.regions if r.type == 'WINDOW')):
        assert bpy.ops.renderview_pro.start_render_queue('INVOKE_DEFAULT') == {'FINISHED'}


def finish(result, error=None):
    report = {'result': result, 'error': error, 'build': bpy.app.version_string,
              'hash': bpy.app.build_hash.decode(), 'engine': 'BLENDER_EEVEE',
              'render_count': len(renders)}
    (ROOT / 'dist/render-window-launch.json').write_text(json.dumps(report, indent=2))
    print(report, flush=True)
    bpy.app.handlers.render_init.remove(record)
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global stage, main, main_handle, scene, panel, window, area, handle, identity, saved
    try:
        assert monotonic() < deadline, (stage, renders, rendering.status())
        if stage == 0:
            viewer.register()
            original_focus = viewer._viewer_size.focus

            def request_focus():
                focus_requests.append(viewer._viewer_size.handle)
                original_focus()

            viewer._viewer_size.focus = request_focus
            bpy.context.preferences.use_preferences_save = False
            bpy.context.preferences.view.use_save_prompt = False
            bpy.context.preferences.view.render_display_type = 'NONE'
            main, scene = bpy.context.window, bpy.context.scene
            main_handle, = window_size.window_handles()
            scene.render.engine = 'BLENDER_EEVEE'
            scene.render.resolution_x, scene.render.resolution_y = 640, 480
            scene.render.resolution_percentage = 50
            scene.eevee.taa_render_samples = 1
            bpy.app.handlers.render_init.append(record)
            assert bpy.ops.renderview_pro.open_render_settings('INVOKE_DEFAULT') == {'FINISHED'}
        elif stage == 1:
            panel = next((w for w in bpy.context.window_manager.windows
                          if w.as_pointer() in floating._windows
                          and 'owner' in floating._windows[w.as_pointer()]), None)
            if panel is None:
                return .2
            with bpy.context.temp_override(window=panel, area=panel.screen.areas[0]):
                assert bpy.ops.renderview_pro.start_render_queue() == {'FINISHED'}
        elif stage == 2:
            if not ready(1) or viewer._viewer_size.pending_zoom is not None:
                return .2
            window, area = frame_buffer()
            handle = viewer._viewer_size.handle
            identity = window.as_pointer()
            assert handle is not None and not window_size._user32.IsZoomed(handle)
            assert abs(area.spaces.active.zoom_percentage - 100) < .1
            assert viewer._viewer_size.pending_default_frame is None
            canvas = next(r for r in area.regions if r.type == 'WINDOW')
            assert 320 <= canvas.width <= 640 and 240 <= canvas.height <= 480, (canvas.width, canvas.height)
            assert bpy.context.preferences.view.render_display_type == 'NONE'
            # Place and zoom the frame exactly, then let native geometry settle.
            window_size._user32.SetWindowPos(handle, None, 120, 90, 740, 520, 0x14)
            with bpy.context.temp_override(window=window, area=area,
                    region=next(r for r in area.regions if r.type == 'WINDOW')):
                assert viewer._set_zoom(window, area, .5)
        elif stage == 3:
            viewer._remember_view(bpy.context)
            saved = dict(scene[window_size._SCENE_LAYOUT_KEY])
            assert list(saved['position']) == [120, 90], saved
            assert abs(saved['zoom'] - 50) < .1, saved
            assert saved['zoom_unit'] == 'PERCENT'
            window_size._user32.ShowWindow(handle, 6)  # Minimize before keyboard render.
            shortcut_operator()
        elif stage == 4:
            if not ready(2):
                return .2
            window, area = frame_buffer()
            assert window.as_pointer() == identity
            assert not window_size._user32.IsIconic(handle)
            api = native_windows._api()
            api.GetForegroundWindow.restype = ctypes.wintypes.HWND
            # Windows may reject foreground stealing from a timer-driven test
            # while the user works in another app. Assert our request and native
            # unminimization; interactive foreground focus is owner-verified.
            assert handle in focus_requests, 'Existing viewer did not request foreground focus'
            print('WINDOWS_FOREGROUND_GRANTED', api.GetForegroundWindow() == handle, flush=True)
            assert window_size._position(handle) == (120, 90)
            assert window_size._size(handle) == (740, 520)
            assert abs(area.spaces.active.zoom_percentage - 50) < .1
            with bpy.context.temp_override(window=window, area=area):
                bpy.ops.wm.window_close()
        elif stage == 5:
            shortcut_operator()
        elif stage == 6:
            if not ready(3) or viewer._viewer_size.pending_zoom is not None:
                return .2
            window, area = frame_buffer()
            handle = viewer._viewer_size.handle
            assert window_size._position(handle) == (120, 90)
            assert window_size._size(handle) == (740, 520)
            assert abs(area.spaces.active.zoom_percentage - 50) < .1
            identity = window.as_pointer()
            # The viewer Render operator is also a public Toolbar entry point.
            with bpy.context.temp_override(window=main, area=next(a for a in main.screen.areas if a.type == 'VIEW_3D')):
                assert bpy.ops.renderview_pro.render() == {'FINISHED'}
        elif stage == 7:
            if not ready(4):
                return .2
            assert frame_buffer()[0].as_pointer() == identity
            assert abs(area.spaces.active.zoom_percentage - 50) < .1
            # Scene settings remain independent; a fresh large frame stays 1:1
            # even when the normal window must fit within the monitor work area.
            second = scene.copy()
            second.name = 'Fresh large render'
            second.pop(window_size._SCENE_LAYOUT_KEY, None)
            second.render.resolution_x, second.render.resolution_y = 4096, 2160
            second.render.resolution_percentage = 100
            main.scene = second
            with bpy.context.temp_override(window=main, area=None, region=None):
                assert bpy.ops.renderview_pro.open() == {'FINISHED'}
        elif stage == 8:
            if viewer._viewer_size.pending_default_frame is not None or viewer._viewer_size.pending_zoom is not None:
                return .2
            window, area = frame_buffer()
            assert window.scene == main.scene
            assert abs(area.spaces.active.zoom_percentage - 100) < .1
            assert not window_size._user32.IsZoomed(handle)
            assert abs(scene[window_size._SCENE_LAYOUT_KEY]['zoom'] - 50) < .1
            finish('PASS: Settings auto-open; shortcut-bound operator focus/reuse and reopen; saved position/size/50% zoom; viewer render; render-sized 100% defaults and independent scenes; physical Ctrl+Enter verified separately by owner')
            return None
        stage += 1
        print('RENDER_WINDOW_STAGE', stage, len(renders), flush=True)
        return .4
    except Exception:
        finish('FAIL', traceback.format_exc())
        return None


bpy.app.timers.register(step, first_interval=.5)
