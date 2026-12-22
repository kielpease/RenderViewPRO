"""Exercise real output menus and source-bound presets in both native engines."""

import importlib
import json
from pathlib import Path
import sys
from time import monotonic
import traceback
from types import SimpleNamespace

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
package = importlib.import_module('renderview_pro')
package.register()
from renderview_pro.render_settings import ui
from renderview_pro.render_settings._shared import floating

bpy.context.preferences.use_preferences_save = False
source = bpy.context.window
scene = source.scene
source.view_layer = scene.view_layers.new('Output Controls Source')
layer = source.view_layer
other_layer = next(v for v in scene.view_layers if v != layer)
other_scene = bpy.data.scenes.new('Unrelated output settings')
other_size = (other_scene.render.resolution_x, other_scene.render.resolution_y)
report = {'passed': False, 'blender': bpy.app.version_string, 'checks': [], 'menus': []}

# The product uses UILayout.operator_menu_enum, not a wm operator. Exercise the
# same preset operator's enum through a test-owned menu in the real UI.
class TEST_MT_size_presets(bpy.types.Menu):
    bl_idname = 'RENDERVIEWPRO_TEST_MT_size_presets'
    bl_label = 'Size Presets Regression'

    def draw(self, context):
        self.layout.operator_enum('renderview_pro.settings_output_size', 'preset')


bpy.utils.register_class(TEST_MT_size_presets)
menu_properties = []
original_pass_draw = ui.RENDERVIEWPRO_SETTINGS_MT_passes.draw


class TraceLayout:
    def __init__(self, layout):
        self.layout = layout

    def __getattr__(self, name):
        return getattr(self.layout, name)

    def prop(self, owner, name, **kwargs):
        menu_properties.append((owner.as_pointer(), name))
        assert owner.bl_rna.properties[name].type == 'BOOLEAN', name
        return self.layout.prop(owner, name, **kwargs)


def traced_pass_draw(self, context):
    return original_pass_draw(SimpleNamespace(layout=TraceLayout(self.layout)), context)


ui.RENDERVIEWPRO_SETTINGS_MT_passes.draw = traced_pass_draw


def override(window):
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    return bpy.context.temp_override(window=window, area=area,
        region=next(r for r in area.regions if r.type == 'WINDOW'))


def wait(predicate):
    deadline = monotonic() + 10
    while not predicate():
        assert monotonic() < deadline, report
        yield


def scenario():
    for engine in ('CYCLES', 'BLENDER_EEVEE'):
        print('OUTPUT_ENGINE', engine, flush=True)
        scene.render.engine = engine
        menu_properties.clear()
        with override(source):
            assert bpy.ops.renderview_pro.open_render_settings('INVOKE_DEFAULT') == {'FINISHED'}
        yield from wait(lambda: bool(floating._windows) and all('owner' in e for e in floating._windows.values()))
        panel = next(w for w in bpy.context.window_manager.windows if w.as_pointer() in floating._windows)
        assert panel.scene == scene and panel.view_layer == layer
        # Draw the real pass and size-preset menus in each engine.
        for menu in (ui.RENDERVIEWPRO_SETTINGS_MT_passes,):
            with override(panel):
                bpy.ops.wm.call_menu('INVOKE_DEFAULT', name=menu.bl_idname)
            for _ in range(3):
                yield
            report['menus'].append((menu.bl_idname, scene.name, layer.name))
            panel.event_simulate(type='ESC', value='PRESS')
            panel.event_simulate(type='ESC', value='RELEASE')
            for _ in range(3):
                yield
        with override(panel):
            bpy.ops.wm.call_menu('INVOKE_DEFAULT', name=TEST_MT_size_presets.bl_idname)
        for _ in range(3):
            yield
        panel.event_simulate(type='ESC', value='PRESS')
        panel.event_simulate(type='ESC', value='RELEASE')
        for _ in range(3):
            yield
        assert {(layer.as_pointer(), name) for name in ('use_pass_z', 'use_pass_normal', 'use_pass_cryptomatte_object')} <= set(menu_properties), menu_properties
        assert not any(owner == other_layer.as_pointer() for owner, _ in menu_properties)
        with override(panel):
            before = layer.use_pass_normal
            unrelated = other_layer.use_pass_normal
            assert bpy.ops.wm.context_toggle(data_path='view_layer.use_pass_normal') == {'FINISHED'}
            assert layer.use_pass_normal != before and other_layer.use_pass_normal == unrelated
            scene.render.resolution_percentage = 37
            for key, (width, height) in ui._SIZE_PRESETS.items():
                assert bpy.ops.renderview_pro.settings_output_size(preset=key) == {'FINISHED'}
                assert (scene.render.resolution_x, scene.render.resolution_y) == (width, height)
                assert scene.render.resolution_percentage == 37
                assert (other_scene.render.resolution_x, other_scene.render.resolution_y) == other_size
        floating.close_all()
        yield from wait(lambda: len(bpy.context.window_manager.windows) == 1)
        report['checks'].append(engine + ': menus draw; source-only pass edits; all presets retain percentage and unrelated scene')
    ui.RENDERVIEWPRO_SETTINGS_MT_passes.draw = original_pass_draw
    bpy.utils.unregister_class(TEST_MT_size_presets)
    package.unregister()
    assert not floating._windows and not bpy.app.timers.is_registered(floating._maintain)
    report['passed'] = True


steps = scenario()


def tick():
    try:
        next(steps)
        return .2
    except StopIteration:
        pass
    except Exception:
        report['error'] = traceback.format_exc()
        print(report['error'], flush=True)
    (ROOT / 'dist').mkdir(exist_ok=True)
    (ROOT / 'dist/primary-output-controls-verification.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('OUTPUT_CONTROLS_RESULT', json.dumps(report), flush=True)
    bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(tick, first_interval=2)
