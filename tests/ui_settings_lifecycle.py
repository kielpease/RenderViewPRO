"""Open and close this independent tool in a disposable factory GUI."""
from pathlib import Path
import importlib
import sys
import traceback
import bpy

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = 'renderview_pro'
sys.path.insert(0, str(ROOT))
bpy.context.preferences.use_preferences_save = False
module = importlib.import_module(PACKAGE)
module.register()
host = importlib.import_module(PACKAGE + '.render_settings._shared.floating')
source = bpy.context.window
area = next(a for a in source.screen.areas if a.type == 'VIEW_3D')
region = next(r for r in area.regions if r.type == 'WINDOW')
source_screen = source.screen.as_pointer()
region_toggle_preference = bpy.context.preferences.apps.show_regions_visibility_toggle
source_areas = [(a.as_pointer(), a.type) for a in source.screen.areas]
phase = 0


def tick():
    global phase
    try:
        with bpy.context.temp_override(window=source, area=area, region=region):
            if phase == 0:
                assert bpy.ops.renderview_pro.open_render_settings('INVOKE_DEFAULT') == {'FINISHED'}
            elif phase == 1:
                assert len(host._windows) == 1
                entry = next(iter(host._windows.values()))
                assert 'owner' in entry
                panel = next(w for w in bpy.context.window_manager.windows if w.as_pointer() in host._windows)
                assert source.screen.as_pointer() == source_screen
                assert [(a.as_pointer(), a.type) for a in source.screen.areas] == source_areas
                assert panel.screen.show_fullscreen
                assert all(r.width <= 1 and r.height <= 1 for r in panel.screen.areas[0].regions if r.type in {'HEADER', 'FOOTER', 'UI'})
                if entry.get('native_handle'):
                    native = importlib.import_module(PACKAGE + '.render_settings._shared.native_windows')
                    assert native.window_title(entry['native_handle']) == entry['owner'].bl_label
                    native.set_title(entry['native_handle'], 'Text Editor')
            elif phase == 2:
                panel = next(w for w in bpy.context.window_manager.windows if w.as_pointer() in host._windows)
                entry = host._windows[panel.as_pointer()]
                if entry.get('native_handle'):
                    native = importlib.import_module(PACKAGE + '.render_settings._shared.native_windows')
                    assert native.window_title(entry['native_handle']) == entry['owner'].bl_label
                with bpy.context.temp_override(window=panel, area=panel.screen.areas[0]):
                    bpy.ops.wm.window_close()
            elif phase == 3:
                assert not host._windows and not host._canvases
                assert len(bpy.context.window_manager.windows) == 1
                assert source.screen.as_pointer() == source_screen
                assert bpy.context.preferences.apps.show_regions_visibility_toggle == region_toggle_preference
                module.unregister()
                assert 'blender_toolbar' not in sys.modules
                print('INDEPENDENT_GUI_PASSED', PACKAGE, bpy.app.version_string, flush=True)
                bpy.ops.wm.quit_blender()
                return None
        phase += 1
        return 2
    except Exception:
        traceback.print_exc()
        bpy.ops.wm.quit_blender()
        return None


bpy.app.timers.register(tick, first_interval=3)
