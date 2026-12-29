"""Verify real native/custom header routing and callback restoration in Blender."""
import sys
import traceback
from pathlib import Path
from types import SimpleNamespace

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer


class Layout:
    def __init__(self, calls):
        self.calls = calls

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            return Layout(self.calls)
        return call


def draw_calls(window, area):
    calls = []
    region = next(r for r in area.regions if r.type == 'HEADER')
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.types.IMAGE_HT_header.draw(SimpleNamespace(layout=Layout(calls)), bpy.context)
    return calls


def sentinel(_self, _context):
    pass


def late_sentinel(_self, _context):
    pass


def start():
    global original, window, area, native, initial
    try:
        original = bpy.context.window
        initial = getattr(bpy.types.IMAGE_HT_header.draw, '_draw_funcs', [bpy.types.IMAGE_HT_header.draw])[:]
        bpy.types.IMAGE_HT_header.prepend(sentinel)
        viewer.register()
        bpy.types.IMAGE_HT_header.append(late_sentinel)
        native = viewer._native_header_draw
        assert native is not None
        bpy.ops.renderview_pro.open()
        window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
        area = viewer._viewer_area(window)
        assert not area.spaces.active.show_gizmo_navigate
        calls = draw_calls(window, area)
        for method, _, keywords in calls:
            if 'icon' in keywords:
                icons = bpy.types.UILayout.bl_rna.functions[method].parameters['icon'].enum_items
                assert keywords['icon'] in icons, (method, keywords['icon'])
        assert any(name == 'operator' and args[0] == 'renderview_pro.render' for name, args, kw in calls)
        actions = [args[0] for name, args, _ in calls if name in {'operator', 'menu'}]
        assert actions.index('renderview_pro.clear_current') < actions.index('renderview_pro.keep')
        assert actions.index('renderview_pro.open_image') < actions.index('renderview_pro.toolbar')
        assert actions.index('renderview_pro.toolbar') < actions.index('renderview_pro.copy_image')
        assert actions.index('renderview_pro.copy_image') < actions.index('renderview_pro.channel')
        assert actions.index('renderview_pro.channel') < actions.index('renderview_pro.fit')
        assert any(name == 'operator' and kw.get('icon') == 'FULLSCREEN_ENTER'
                   for name, _, kw in calls)
        assert any(name == 'prop' and kw.get('icon') == 'EYEDROPPER' for name, _, kw in calls)
        inspector_index = next(i for i, (name, args, kw) in enumerate(calls)
                               if name == 'prop' and args[1] == 'show_readout')
        assert calls[inspector_index + 1][1][0] == 'renderview_pro.levels_toggle'
        assert actions.index('renderview_pro.levels_toggle') > actions.index('renderview_pro.fit')
        assert 'Open Render Settings' in bpy.ops.renderview_pro.open_render_settings.get_rna_type().description
        assert actions.count('renderview_pro.toolbar') >= 3  # Zoom, resize-to-image, and Render Info.
        assert any(args and args[0] == 'renderview_pro.toolbar' and kw.get('icon') == 'TRIA_DOWN'
                   for _, args, kw in calls)
        assert all(viewer._toolbar_icons[name].icon_id for name in ('save', 'fit','alpha'))
        assert not any(name=='popover' for name,args,kw in calls)
        assert any(name == 'prop' and args[1] == 'mode' for name, args, kw in calls)
        assert not any(name in {'template_ID', 'template_header', 'template_image_layers'} for name, args, kw in calls)
        assert not any(name == 'menu' and args[0].startswith('IMAGE_MT_') for name, args, kw in calls)
        main_area = next(a for a in original.screen.areas if a.type == 'VIEW_3D')
        main_area.type = 'IMAGE_EDITOR'
        normal = draw_calls(original, main_area)
        assert any(name == 'template_ID' for name, args, kw in normal)
        assert any(name == 'template_header' for name, args, kw in normal)
        assert sentinel in bpy.types.IMAGE_HT_header.draw._draw_funcs
        assert late_sentinel in bpy.types.IMAGE_HT_header.draw._draw_funcs
        area.tag_redraw()
        scene = window.scene
        scene.render.engine = 'CYCLES'
        scene.cycles.samples = 1
        scene.render.resolution_percentage = 4
        with bpy.context.temp_override(window=window, area=area):
            assert bpy.ops.renderview_pro.render() == {'FINISHED'}
        bpy.app.timers.register(finish, first_interval=1)
    except Exception:
        fail()


def finish():
    try:
        if viewer._session.scene is not None:
            return .1
        assert viewer._session.status == 'Complete'
        calls = draw_calls(window, area)
        actions = [args[0] for name, args, _ in calls if name in {'operator', 'menu'}]
        pass_index = next(index for index, (name, _, kw) in enumerate(calls)
                          if name == 'popover' and kw.get('panel') == 'RENDERVIEWPRO_PT_render_passes')
        assert any(name == 'operator' and args[0] == 'renderview_pro.channel' for name, args, _ in calls[:pass_index])
        assert any(name == 'operator' and args[0] == 'renderview_pro.fit' for name, args, _ in calls[pass_index:])
        if viewer._viewer_size.handle is not None:
            with bpy.context.temp_override(window=window, area=area):
                assert bpy.ops.renderview_pro.fit() == {'FINISHED'}
            with bpy.context.temp_override(window=window, area=area):
                assert bpy.ops.renderview_pro.toolbar(action='RESIZE') == {'FINISHED'}
            viewer._remember_view(bpy.context)
            assert '_renderview_pro_viewer_layout' in window.scene
            assert window.scene['_renderview_pro_viewer_layout']['size']
            title = viewer.window_size._title(viewer._viewer_size.handle)
            assert 'Camera: Camera | Frame: 1 | Complete | Time:' in title, title
            assert not any(name == 'label' and 'Complete' in kw.get('text', '') for name, _, kw in calls)
        with bpy.context.temp_override(window=window):
            bpy.ops.screen.screenshot(filepath=str(ROOT / 'dist' / 'viewer-header.png'))
        viewer.unregister()
        assert area.spaces.active.show_gizmo_navigate
        callbacks = bpy.types.IMAGE_HT_header.draw._draw_funcs
        assert native in callbacks and viewer._draw_image_header not in callbacks
        assert any(name == 'template_ID' for name, args, kw in draw_calls(window, area))
        bpy.types.IMAGE_HT_header.remove(sentinel)
        bpy.types.IMAGE_HT_header.remove(late_sentinel)
        assert callbacks == initial
        # Enable/disable a second time to catch duplicate callback installation.
        viewer.register()
        viewer.unregister()
        assert callbacks == initial
        (ROOT / 'dist' / 'ui-header.log').write_text(
            f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; Cycles; grouped controls and Windows title; normal editor unchanged; existing/late third-party hooks retained; native header restored; repeat enable/disable\n', encoding='utf-8')
        bpy.ops.wm.quit_blender()
    except Exception:
        fail()


def fail():
    (ROOT / 'dist' / 'ui-header.log').write_text(traceback.format_exc(), encoding='utf-8')
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(start, first_interval=1)
