"""Factory-startup pixel readout, source matching, navigation and cleanup."""
import sys
import time
import traceback
from pathlib import Path
from types import SimpleNamespace

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import pixel_inspector as inspector
from renderview_pro import pixel_values

engine = sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'CYCLES'
stage = 0
deadline = time.monotonic() + 60


def bindings():
    keymap = bpy.context.window_manager.keyconfigs.active.keymaps['Image']
    return [(i.idname, i.type, i.value, i.shift, i.ctrl, i.alt) for i in keymap.keymap_items if i.idname in {'image.sample','image.view_pan'}]


def sample(x, y):
    image = inspector.source_image(area.spaces.active)[0]
    assert image is not None
    region = next(r for r in area.regions if r.type == 'WINDOW')
    rx, ry = region.view2d.view_to_region((x+0.5)/image.size[0], (y+0.5)/image.size[1], clip=False)
    mapped = inspector.pixel_position(region, rx, ry, *image.size)
    assert mapped == (x,y), (mapped,(x,y),(rx,ry),tuple(image.size),tuple(area.spaces.active.zoom))
    inspector.update_sample(window, area, rx, ry)
    inspector._instances[window.as_pointer()]['pointer'] = (region.x+rx, region.y+ry)
    state = inspector._states[window.as_pointer()]
    assert state.get('position') == (x,y), (state, (rx,ry), (region.width,region.height),inspector.footer_height(bpy.context))
    expected = pixel_values.read_pixel(image,x,y)
    assert state['raw'] == expected, (state, expected)
    return state.copy()


def step():
    global stage, window, area, fixture, data_fixture, original_pixels, native_bindings, cleanup_timer, shown_path
    try:
        assert time.monotonic() < deadline, (stage, viewer._session.status)
        if stage == 0:
            native_bindings = bindings()
            assert any(b[0]=='image.sample' for b in native_bindings)
            viewer.register()
            assert not bpy.context.window_manager.renderview_pro_inspector.show_readout
            bpy.context.window_manager.renderview_pro_inspector.show_readout = True
            viewer._viewer_size.remember = lambda zoom=None: None
            scene = bpy.context.scene
            scene.render.engine = engine
            scene.render.resolution_x = 64
            scene.render.resolution_y = 48
            scene.render.resolution_percentage = 100
            scene.render.film_transparent = True
            if engine == 'CYCLES':
                scene.cycles.samples = 1
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            assert bpy.ops.renderview_pro.render() == {'FINISHED'}
            assert inspector.source_image(area.spaces.active)[0] is None
            stage = 1
        elif stage == 1:
            if viewer._session.status != 'Complete':
                return 0.1
            print('IMAGE USER', area.spaces.active.image_user.multilayer_layer, area.spaces.active.image_user.multilayer_pass, flush=True)
            assert inspector.source_image(area.spaces.active)[0] == viewer._session.image, inspector.source_image(area.spaces.active)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.image.view_zoom_ratio(ratio=4)
                assert bpy.ops.image.sample.poll()
                assert bpy.ops.image.view_pan.poll()
            viewer._viewer_size.pending_zoom = None
            stage = 2
        elif stage == 2:
            state = sample(32,24)
            assert state['display'] is not None, state
            result = area.spaces.active.image
            slot = result.render_slots.active_index
            result.render_slots.active_index = (slot+1) % len(result.render_slots)
            assert inspector.source_image(area.spaces.active)[0] is None
            result.render_slots.active_index = slot
            viewer._session.result_valid = False
            assert inspector.source_image(area.spaces.active)[0] is None
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with bpy.context.temp_override(window=window,area=area,region=region):
                assert 'raw' not in inspector.current_state(bpy.context)
            viewer._session.result_valid = True
            fixture = bpy.data.images.new('Pixel inspector HDR fixture', width=4,height=4,alpha=True,float_buffer=True)
            fixture.alpha_mode = 'PREMUL'
            fixture.use_view_as_render = True
            fixture.pixels[:] = [v for y in range(4) for x in range(4) for v in (x*0.5,y*0.125,0.25,0.5)]
            fixture.update()
            original_pixels = tuple(fixture.pixels[:])
            area.spaces.active.image = fixture
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.image.view_zoom_ratio(ratio=64)
            stage = 3
        elif stage == 3:
            state = sample(3,2)
            assert state['raw'] == (1.5,0.25,0.25,0.5)
            assert state['format'] == 'float/HDR'
            for mode in ('WHITE','GRAY','BLACK'):
                bpy.context.window_manager.renderview_pro_background.mode = mode
                area.spaces.active.display_channels = 'ALPHA'
                assert sample(3,2)['display'] == state['display']
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.image.view_pan(offset=(37,-21))
                bpy.ops.image.view_zoom_ratio(ratio=32)
            stage = 4
        elif stage == 4:
            sample(3,2)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            assert inspector.pixel_position(region, -100000,-100000,4,4) is None
            inspector.update_sample(window,area,-100000,-100000)
            assert inspector._states[window.as_pointer()]['last']
            data_fixture = bpy.data.images.new('Data pass reference', width=4,height=4,alpha=True,float_buffer=True)
            data_fixture.colorspace_settings.name = 'Non-Color'
            data_fixture.pixels[:] = original_pixels
            data_fixture.update()
            area.spaces.active.image = data_fixture
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.image.view_all(fit_view=True)
                bpy.ops.image.view_zoom_ratio(ratio=64)
            stage = 5
        elif stage == 5:
            assert sample(3,2)['display'] is None
            area.spaces.active.image = fixture
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.image.view_all(fit_view=True)
                bpy.ops.image.view_zoom_ratio(ratio=64)
            tracker = inspector._instances[window.as_pointer()]
            fake = SimpleNamespace(key=window.as_pointer(),window=window,pointer=None,timer=tracker['timer'])
            for event_type in ('ESC','F12','RIGHTMOUSE','MIDDLEMOUSE','LEFTMOUSE','WHEELUPMOUSE'):
                assert inspector.RENDERVIEWPRO_OT_inspect.modal(fake,bpy.context,SimpleNamespace(type=event_type,value='PRESS')) == {'PASS_THROUGH'}
            region = next(r for r in area.regions if r.type == 'WINDOW')
            native = next(item for item in bpy.context.window_manager.keyconfigs.user.keymaps['Image'].keymap_items
                          if item.idname == 'image.sample' and item.active)
            click = SimpleNamespace(type=native.type, value='PRESS', mouse_x=region.x + region.width // 2,
                                    mouse_y=region.y + region.height // 2)
            assert inspector.RENDERVIEWPRO_OT_inspect.modal(fake, bpy.context, click) == {'RUNNING_MODAL'}
            click.type = 'MIDDLEMOUSE'
            assert inspector.RENDERVIEWPRO_OT_inspect.modal(fake, bpy.context, click) == {'PASS_THROUGH'}
            area.spaces.active.display_channels = 'COLOR_ALPHA'
            area.spaces.active.show_region_ui = True
            stage = 6
        elif stage == 6:
            sample(3,2)
            next(r for r in area.regions if r.type == 'UI').active_panel_category = 'RenderView PRO'
            stage = 7
        elif stage == 7:
            assert inspector._states[window.as_pointer()].get('position') == (3,2)
            shown_path = ROOT / 'dist' / f'pixel-inspector-{engine}.png'
            with bpy.context.temp_override(window=window):
                bpy.ops.screen.screenshot(filepath=str(shown_path))
            assert pixel_values.format_rgba((1,2,3,4)) == 'R: 1  G: 2  B: 3  A: 4'
            assert pixel_values.format_hsv((0, 0.5, 1, 0.25)) == 'H: 210.0°  S: 100.0%  V: 100.0%'
            bpy.context.window_manager.renderview_pro_inspector.show_readout = False
            stage = 70
        elif stage == 70:
            hidden_path = ROOT / 'dist' / f'pixel-inspector-hidden-{engine}.png'
            with bpy.context.temp_override(window=window):
                bpy.ops.screen.screenshot(filepath=str(hidden_path))
            region = next(r for r in area.regions if r.type == 'WINDOW')
            def sample_bar(path):
                image = bpy.data.images.load(str(path),check_existing=False)
                index = ((region.y+inspector.footer_height(bpy.context)//2)*image.size[0]+region.x+region.width//2)*4
                value = image.pixels[index]
                bpy.data.images.remove(image)
                return value/12.92 if value <= 0.04045 else ((value+0.055)/1.055)**2.4
            shown, hidden = sample_bar(shown_path), sample_bar(hidden_path)
            assert hidden > 0.01, ('Reference canvas must be non-black',hidden)
            assert abs(shown/hidden - 0.5) < 0.08, ('Expected 50% transparent black backing',shown,hidden,shown/hidden)
            bpy.context.window_manager.renderview_pro_inspector.show_readout = True
            stage = 71
        elif stage == 71:
            with bpy.context.temp_override(window=window):
                bpy.ops.screen.screenshot(filepath=str(ROOT / 'dist' / f'pixel-inspector-display-{engine}.png'))
            assert tuple(fixture.pixels[:]) == original_pixels
            viewer.unregister()
            assert not inspector._instances and not inspector._states and inspector._handle is None
            assert bindings() == native_bindings
            # Deliver real timer events after disable, while the editor remains
            # open, to catch dangling modal handlers and removed operator RNA.
            cleanup_timer = bpy.context.window_manager.event_timer_add(0.05,window=window)
            stage = 8
        elif stage == 8:
            bpy.context.window_manager.event_timer_remove(cleanup_timer)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with bpy.context.temp_override(window=window,area=area,region=region):
                assert bpy.ops.image.sample.poll()
            finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; {engine}; completed capture, stale/slot guards, HDR source, zoom/pan coordinates, data-pass exclusion, channel/background independence, labeled channels, footer toggle, 50% transparency screenshot check, pass-through events, cleanup and native bindings\n')
            return None
        area.tag_redraw()
        return 0.5
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT / 'dist' / f'ui-pixel-inspector-{engine}.log').write_text(message,encoding='utf-8')
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(step,first_interval=1)
