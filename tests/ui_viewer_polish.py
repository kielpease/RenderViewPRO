"""0.0.85: paired panel focus and render-only bottom job strip."""
from pathlib import Path
from types import SimpleNamespace
from time import monotonic
import json
import sys
import traceback
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import window_size, window_focus, slots, levels
from renderview_pro.render_settings._shared import native_windows, floating

stage = 0
deadline = monotonic() + 90
root = ROOT / 'dist/viewer-polish-085'
root.mkdir(exist_ok=True)
slots._settings_path = lambda: root / 'slots.json'
slots.root_path = lambda: root / 'slots'
levels._settings_path = lambda: root / 'levels.json'
observed = []


def finish(error=None):
    report = {'result': 'FAIL' if error else 'PASS', 'error': error,
              'build': bpy.app.version_string, 'hash': bpy.app.build_hash.decode(),
              'checks': observed}
    (ROOT / 'dist/viewer-polish-085.json').write_text(json.dumps(report, indent=2))
    print(report, flush=True)
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global stage, main, scene, main_handle, window, area, header, status, header_geometry, seen_job
    try:
        assert monotonic() < deadline, ('timeout', stage)
        api = native_windows._api()
        if stage == 0:
            bpy.context.preferences.use_preferences_save = False
            bpy.context.preferences.view.use_save_prompt = False
            viewer.register()
            main = bpy.context.window
            scene = main.scene
            main_handle, = window_size.window_handles()
            scene.render.engine = 'CYCLES'
            scene.cycles.device = 'CPU'
            scene.cycles.samples = 128
            scene.render.resolution_x = 640
            scene.render.resolution_y = 480
            scene.render.resolution_percentage = 100
            scene[window_size._SCENE_LAYOUT_KEY] = {'size': [1350, 900], 'position': [30, 40], 'zoom': 100, 'zoom_unit': 'PERCENT'}
            viewer._session.image = bpy.data.images.new('Toolbar fixture', width=640, height=480)
            viewer._session.status = 'Complete'
            bpy.ops.renderview_pro.open()
        elif stage == 1:
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            header = next(r for r in area.regions if r.type == 'HEADER')
            status = next(r for r in area.regions if r.type == 'TOOL_HEADER')
            (root / 'geometry.json').write_text(json.dumps({'regions': [(r.type, r.y, r.height, r.alignment) for r in area.regions], 'show_tool': area.spaces.active.show_region_tool_header, 'zoom_pending': viewer._viewer_size.pending_zoom}))
            if status.height > 1 or viewer._viewer_size.pending_zoom is not None:
                return .2
            assert not area.spaces.active.show_region_tool_header
            assert viewer.pixel_inspector.canvas_bottom(bpy.context, area) == 0
            header_geometry = (header.x, header.y, header.width, header.height)
            observed.append('idle job strip hidden; no reserved bottom space')
            canvas = next(r for r in area.regions if r.type == 'WINDOW')
            event = SimpleNamespace(type='D', value='PRESS', ctrl=False, alt=False, oskey=False,
                                    mouse_x=canvas.x+20, mouse_y=canvas.y+20)
            with bpy.context.temp_override(window=window, area=area, region=canvas):
                assert viewer._handle_viewer_event(bpy.context, window, area, event) is True
                event.type = 'LEFTMOUSE'
                assert viewer._handle_viewer_event(bpy.context, window, area, event) is True
                event.type, event.value = 'D', 'RELEASE'
                assert viewer._handle_viewer_event(bpy.context, window, area, event) is True
            assert not viewer._annotation_keys
            observed.append('D and D+click intercepted only by viewer event path')
            with bpy.context.temp_override(window=window, area=area):
                bpy.ops.renderview_pro.open_render_settings('INVOKE_DEFAULT')
        elif stage == 2:
            handles = [e.get('native_handle') for e in floating._windows.values() if e.get('native_handle')]
            if not handles:
                return .2
            selected = handles[0]
            api.GetWindow.argtypes = (native_windows.wintypes.HWND, native_windows.wintypes.UINT)
            api.GetWindow.restype = native_windows.wintypes.HWND
            before = (window_size._position(main_handle), window_size._size(main_handle), bool(api.IsIconic(main_handle)))
            api.BringWindowToTop(selected)
            assert window_focus.raise_group(selected, viewer._viewer_size.handle) == [viewer._viewer_size.handle]
            assert api.GetWindow(selected, 2) == viewer._viewer_size.handle
            api.BringWindowToTop(viewer._viewer_size.handle)
            assert window_focus.raise_group(viewer._viewer_size.handle, viewer._viewer_size.handle) == [selected]
            assert api.GetWindow(viewer._viewer_size.handle, 2) == selected
            assert window_focus.raise_group(main_handle, viewer._viewer_size.handle) == []
            after = (window_size._position(main_handle), window_size._size(main_handle), bool(api.IsIconic(main_handle)))
            assert before == after, (before, after)
            observed.append('viewer/settings raise together in both directions; scene geometry/state untouched')
            with bpy.context.temp_override(window=window, area=area,
                    region=next(r for r in area.regions if r.type == 'WINDOW')):
                bpy.ops.renderview_pro.render('INVOKE_DEFAULT')
            seen_job = False
        elif stage == 3:
            if bpy.app.is_job_running('RENDER'):
                assert header.height == header_geometry[3] and abs(header.x-header_geometry[0]) <= 3 and abs(header.y-header_geometry[1]) <= 3 and abs(header.width-header_geometry[2]) <= 6, (header_geometry, (header.x, header.y, header.width, header.height))
                if not area.spaces.active.show_region_tool_header or status.height <= 1 or status.alignment != 'BOTTOM':
                    return .05  # Monitor and native region layout settle on subsequent UI ticks.
                assert status.y < header.y and status.height > 1
                seen_job = True
                with bpy.context.temp_override(window=window, area=area):
                    bpy.ops.screen.screenshot(filepath=str(root / 'rendering.png'))
                return .3
            assert seen_job, 'Actual render was too short to inspect'
            assert header.height == header_geometry[3] and abs(header.x-header_geometry[0]) <= 3 and abs(header.y-header_geometry[1]) <= 3 and abs(header.width-header_geometry[2]) <= 6, (header_geometry, (header.x, header.y, header.width, header.height))
            if area.spaces.active.show_region_tool_header or status.height > 1:
                return .1
            assert viewer.pixel_inspector.canvas_bottom(bpy.context, area) == 0
            with bpy.context.temp_override(window=window, area=area):
                bpy.context.window_manager.renderview_pro_inspector.show_readout = True
                data = levels.geometry(bpy.context, area, next(r for r in area.regions if r.type == 'WINDOW'))
                assert data['bounds'][1] == viewer.pixel_inspector.footer_height(bpy.context, area) + 6 * data['scale']
                bpy.ops.screen.screenshot(filepath=str(root / 'complete.png'))
            observed.append('actual Cycles progress at bottom while rendering; strip fully disappears on completion; overlays reclaim bottom')
            if '--check-cancel' not in sys.argv:
                finish()
                return
            scene.cycles.samples = 2048
            scene.cycles.use_adaptive_sampling = False
            with bpy.context.temp_override(window=window, area=area,
                    region=next(r for r in area.regions if r.type == 'WINDOW')):
                bpy.ops.renderview_pro.render('INVOKE_DEFAULT')
        elif stage == 4:
            if not bpy.app.is_job_running('RENDER'):
                return .1
            # Native widget's X in this build/theme, scaled by actual row height.
            x, y = status.x + round(status.height * 10.1), status.y + status.height // 2
            with bpy.context.temp_override(window=window, area=area):
                bpy.ops.screen.screenshot(filepath=str(root / 'cancel-before.png'))
            api.PostMessageW.argtypes = (native_windows.wintypes.HWND, native_windows.wintypes.UINT,
                                        native_windows.wintypes.WPARAM, native_windows.wintypes.LPARAM)
            point = x | ((window.height - 1 - y) << 16)
            api.PostMessageW(viewer._viewer_size.handle, 0x0200, 0, point)
            api.PostMessageW(viewer._viewer_size.handle, 0x0201, 1, point)
            api.PostMessageW(viewer._viewer_size.handle, 0x0202, 0, point)
        elif stage == 5:
            if bpy.app.is_job_running('RENDER') or viewer._session.scene is not None:
                return .1
            assert viewer._session.status == 'Cancelled', viewer._session.status
            observed.append('bottom native X cancels an actual Cycles render')
            finish()
            return
        stage += 1
    except Exception:
        finish(traceback.format_exc())
        return
    return .4


bpy.app.timers.register(step, first_interval=.5)
