"""Exercise the real Properties host in a disposable factory-startup profile."""
from pathlib import Path
from types import SimpleNamespace
import json
import sys
import traceback

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro.render_settings._shared import floating, ui
from renderview_pro.render_settings import ui as settings_ui

calls = []
draw_errors = []
original_draw = ui.RENDERVIEWPRO_SETTINGS_PT_window.draw


class TraceLayout:
    def __init__(self, native):
        object.__setattr__(self, 'native', native)

    def __setattr__(self, key, value):
        setattr(self.native, key, value)

    def __getattr__(self, key):
        target = getattr(self.native, key)
        if not callable(target):
            return target

        def invoke(*args, **kwargs):
            calls.append((key, args, kwargs))
            result = target(*args, **kwargs)
            return TraceLayout(result) if isinstance(result, bpy.types.UILayout) else result
        return invoke


def traced_draw(self, context):
    calls.clear()
    try:
        original_draw(SimpleNamespace(layout=TraceLayout(self.layout)), context)
    except Exception:
        draw_errors.append(traceback.format_exc())


ui.RENDERVIEWPRO_SETTINGS_PT_window.draw = traced_draw
viewer.register()
bpy.context.preferences.view.use_save_prompt = False
bpy.context.scene.render.engine = 'CYCLES'
size_items = bpy.ops.renderview_pro.settings_output_size.get_rna_type().properties['preset'].enum_items
assert size_items['FULL_HD'].name == 'Full HD 1920x1080'
assert bpy.ops.renderview_pro.open_render_settings('INVOKE_DEFAULT') == {'FINISHED'}
attempts = 0


def check():
    global attempts
    attempts += 1
    try:
        assert not draw_errors, draw_errors
        if not calls:
            assert attempts < 80, 'Properties window did not draw'
            return 0.25
        expected = [
            ('separator', (), {'factor': 4.0}),
            ('separator', (), {'type': 'LINE'}),
            ('row', (), {}),
            ('label', (), {'text': 'Blender Output Properties', 'icon': 'SCENE_DATA'}),
            ('separator', (), {'factor': 1.5}),
        ]
        assert calls[-5:] == expected, calls[-8:]
        assert calls[-6] == ('label', (), {'text': 'Changes apply directly to this scene.'})
        passes_menu = next(i for i, (key, args, _) in enumerate(calls)
                           if key == 'menu' and args[0] == settings_ui.RENDERVIEWPRO_SETTINGS_MT_passes.bl_idname)
        output_gap = next(i for i, (key, _, kwargs) in enumerate(calls)
                          if i > passes_menu and key == 'separator' and kwargs.get('factor') == 1.0)
        output_box = next(i for i, (key, _, _) in enumerate(calls)
                          if i > output_gap and key == 'box')
        assert passes_menu < output_gap < output_box
        window = next(w for w in bpy.context.window_manager.windows
                      if w.as_pointer() in floating._windows)
        entry = floating._windows[window.as_pointer()]
        source_window = next(w for w in bpy.context.window_manager.windows
                             if w.as_pointer() not in floating._windows)
        source_area = max(source_window.screen.areas, key=lambda item: item.width * item.height)
        window_count = len(bpy.context.window_manager.windows)
        handle = entry['native_handle']
        if handle:
            api = floating.native_windows._api()
            api.ShowWindow(handle, 6)  # SW_MINIMIZE
            assert api.IsIconic(handle)
        with bpy.context.temp_override(window=source_window, area=source_area):
            assert bpy.ops.renderview_pro.open_render_settings('INVOKE_DEFAULT') == {'FINISHED'}
        assert len(bpy.context.window_manager.windows) == window_count
        assert len(floating._windows) == 1
        if handle:
            assert not api.IsIconic(handle)
        area = next(a for a in window.screen.areas if a.type == 'PROPERTIES')
        with bpy.context.temp_override(window=window, area=area):
            assert area.spaces.active.context == 'OUTPUT'
            assert bpy.types.RENDER_PT_format.poll(bpy.context)
        # The Image Editor sidebar draws independently of the Properties host.
        class SidebarLayout:
            def __getattr__(self, key):
                def invoke(*args, **kwargs):
                    assert kwargs.get('text') != 'Blender Output Properties'
                    assert kwargs.get('type') != 'LINE'
                    return SidebarLayout()
                return invoke
        viewer.RENDERVIEWPRO_PT_render_settings.draw(
            SimpleNamespace(layout=SidebarLayout(), bl_label='Render Settings'), bpy.context)
        report = {'result': 'PASS', 'build': bpy.app.version_string,
                  'hash': bpy.app.build_hash.decode(), 'engine': bpy.context.scene.render.engine,
                  'checks': ['native Properties footer after all controls',
                             'Full HD preset shows 1920x1080',
                             'Render Passes has extra space before Output',
                             'LINE separator and SCENE_DATA icon accepted',
                             'native Format panel available below host', 'sidebar has no footer',
                             'repeated settings open restores and focuses the existing window']}
        (ROOT / 'dist/output-footer-validation.json').write_text(json.dumps(report, indent=2))
        print(report, flush=True)
        viewer.unregister()
        bpy.ops.wm.quit_blender()
    except Exception:
        traceback.print_exc()
        (ROOT / 'dist/output-footer-validation.json').write_text(
            json.dumps({'result': 'FAIL', 'error': traceback.format_exc()}, indent=2))
        bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(check, first_interval=0.5)
