"""Saving/loading with a fullscreen popup must preserve the normal source workspace."""

from pathlib import Path
import importlib
import json
import sys
import traceback
import bpy
import addon_utils

ROOT = Path(__file__).resolve().parents[1]
bpy.context.preferences.use_preferences_save = False
toolbar = False
sys.path.insert(0, str(ROOT))
module = importlib.import_module('renderview_pro')
module.register()
host = importlib.import_module('renderview_pro.render_settings._shared.floating')
operator = bpy.ops.renderview_pro.open_render_settings
source = bpy.context.window
source_types = sorted(a.type for a in source.screen.areas)
fixture = ROOT / ('dist/window-reload-toolbar31.blend' if toolbar else 'dist/window-reload-tool31.blend')
phase = 0


def tick():
    global phase, source
    try:
        if phase == 0:
            area = next(a for a in source.screen.areas if a.type == 'VIEW_3D')
            with bpy.context.temp_override(window=source, area=area,
                    region=next(r for r in area.regions if r.type == 'WINDOW')):
                assert operator('INVOKE_DEFAULT') == {'FINISHED'}
        elif phase == 1:
            assert len(host._windows) == 1
            panel = next(w for w in bpy.context.window_manager.windows if w.as_pointer() in host._windows)
            assert panel.screen.show_fullscreen and not source.screen.show_fullscreen
            assert panel.parent is None
            with bpy.context.temp_override(window=source):
                bpy.ops.wm.save_as_mainfile(filepath=str(fixture))
                bpy.ops.wm.open_mainfile(filepath=str(fixture))
            source = bpy.context.window_manager.windows[0]
        elif phase == 2:
            assert len(bpy.context.window_manager.windows) == 1, {
                'windows': [(w.as_pointer(), w.screen.name, w.screen.show_fullscreen,
                             [(a.type, getattr(getattr(a.spaces.active, 'text', None), 'name', None)) for a in w.screen.areas])
                            for w in bpy.context.window_manager.windows],
                'tracked': [{k: v for k, v in e.items() if k != 'owner'} for e in host._windows.values()],
                'canvases': list(host._canvases),
            }
            assert not source.screen.show_fullscreen
            assert sorted(a.type for a in source.screen.areas) == source_types
            assert not host._windows and not host._canvases
            assert not any(t.get(host.CANVAS_MARKER) for t in bpy.data.texts)
            if toolbar:
                addon_utils.disable('blender_toolbar', default_set=True)
            else:
                module.unregister()
            report = {'passed': True, 'blender': bpy.app.version_string, 'toolbar_fallback': toolbar,
                      'save_load_preserved_source_workspace': True}
            (ROOT / f'dist/window-reload-{toolbar}-31.json').write_text(json.dumps(report, indent=2))
            print('WINDOW_RELOAD_PASSED', report, flush=True)
            bpy.ops.wm.quit_blender()
            return None
        phase += 1
        return 2.5
    except Exception as error:
        traceback.print_exc()
        (ROOT / f'dist/window-reload-{toolbar}-31.json').write_text(json.dumps({'passed': False, 'error': repr(error)}))
        bpy.ops.wm.quit_blender()
        return None


bpy.app.timers.register(tick, first_interval=3, persistent=True)
