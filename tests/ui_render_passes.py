"""Verify the viewer discovers and inspects captured render passes."""
import sys
import time
import traceback
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro.render_settings import rendering as settings_rendering

engine = sys.argv[sys.argv.index('--') + 1]
deadline = time.monotonic() + 120
stage = 'baseline'


def finish(message):
    (ROOT / 'dist' / f'ui-passes-{engine}.log').write_text(message, encoding='utf-8')
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def render():
    with bpy.context.temp_override(window=window, area=area, region=region):
        assert bpy.ops.renderview_pro.render() == {'FINISHED'}


def native_render():
    main = next(item for item in bpy.context.window_manager.windows if item != window)
    display = bpy.context.preferences.view
    previous = display.render_display_type
    try:
        display.render_display_type = 'NONE'
        with bpy.context.temp_override(window=main, area=None, region=None):
            assert bpy.ops.render.render('INVOKE_DEFAULT') == {'RUNNING_MODAL'}
    finally:
        display.render_display_type = previous


def settings_render():
    source = next(item for item in bpy.context.window_manager.windows if item != window)
    area = max(source.screen.areas, key=lambda item: item.width * item.height)
    with bpy.context.temp_override(window=source, area=area):
        assert bpy.ops.renderview_pro.start_render_queue() == {'FINISHED'}


def start():
    global scene, window, area, region
    try:
        viewer.register()
        viewer._viewer_size.remember = lambda zoom=None: None
        scene = bpy.context.scene
        scene.render.engine = engine
        scene.render.resolution_x = scene.render.resolution_y = 48
        scene.render.resolution_percentage = 100
        if engine == 'CYCLES':
            scene.cycles.samples = 1
        else:
            scene.eevee.taa_render_samples = 1
        assert bpy.ops.renderview_pro.open() == {'FINISHED'}
        window = next(item for item in bpy.context.window_manager.windows if viewer._viewer_area(item))
        area = viewer._viewer_area(window)
        region = next(item for item in area.regions if item.type == 'WINDOW')
        render()
        bpy.app.timers.register(check, first_interval=.1)
    except Exception:
        finish(traceback.format_exc())


def check():
    global stage, baseline, depth, custom_tree, originals, merged_depth
    try:
        session = viewer._session
        assert time.monotonic() < deadline, (stage, session.status)
        if stage.startswith('settings_') and settings_rendering.busy():
            return .1
        if session.scene is not None:
            return .1
        assert session.status == 'Complete', session.status
        assert scene.compositing_node_group is (custom_tree if stage == 'compositor' else None)
        if stage == 'baseline':
            baseline = session.image.pixels[:]
            scene.view_layers[0].use_pass_z = True
            native_render()
            stage = 'depth'
        elif stage == 'depth':
            assert session.image.pixels[:] == baseline, 'Pass capture altered Combined'
            names = [(layer, name) for layer, name, _, _ in session.passes.outputs]
            assert (scene.view_layers[0].name, 'Depth') in names, names
            assert all(name != 'Normal' for _, name in names)
            with bpy.context.temp_override(window=window, area=area, region=region):
                assert bpy.ops.renderview_pro.render_pass(index=names.index((scene.view_layers[0].name, 'Depth'))) == {'FINISHED'}
            raw, reason = viewer.pixel_inspector.source_image(area.spaces.active)
            preview = viewer._display_image()
            assert raw and not reason and raw != preview
            depth = viewer.pixel_values.read_pixel(raw, 24, 24)[0]
            shade = viewer.pixel_values.read_pixel(preview, 24, 24)[0]
            assert 1 < depth < 30, depth
            assert abs(shade - 1 / (1 + depth / 10)) < 1e-6
            raw_pass = raw[viewer.image_info.INFO]
            assert raw_pass['Pass'] == 'Depth' and raw_pass['View layer'] == scene.view_layers[0].name
            scene.view_layers[0].use_pass_normal = True
            scene.view_layers[0].use_pass_diffuse_color = True
            render()
            stage = 'region_base'
        elif stage == 'region_base':
            originals = {name: read_pass(path) for _, name, _, path in session.passes.outputs}
            assert {'Depth', 'Normal'} <= originals.keys()
            with bpy.context.temp_override(window=window, area=area, region=region):
                assert bpy.ops.renderview_pro.region() == {'FINISHED'}
            viewer.region_render.rectangle = (.25, .25, .75, .75)
            scene.objects['Cube'].rotation_euler.z += .4
            scene.objects['Cube'].location.z += .25
            scene.objects['Cube'].active_material.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (.1, .3, .5, 1)
            render()
            stage = 'region'
        elif stage == 'region':
            assert not session.passes.stale, session.passes.stale
            for _, name, _, path in session.passes.outputs:
                if name in originals:
                    assert_patch(originals[name], read_pass(path))
            assert {'Depth', 'Normal'} <= {name for _, name, _, _ in session.passes.outputs}
            scene.view_layers[0].use_pass_normal = False
            render()
            stage = 'stale'
        elif stage == 'stale':
            assert len(session.passes.stale) == 1 and session.passes.stale[0][:2] == (
                scene.view_layers[0].name, 'Normal'), (session.passes.stale, session.passes.outputs)
            assert 'Depth' in {name for _, name, _, _ in session.passes.outputs}
            merged_depth = next(read_pass(path) for _, name, _, path in session.passes.outputs if name == 'Depth')
            with bpy.context.temp_override(window=window, area=area, region=region):
                assert bpy.ops.renderview_pro.region() == {'FINISHED'}
            layer = scene.view_layers.new('Second.Layer')
            layer.use_pass_normal = True
            render()
            stage = 'layers'
        elif stage == 'layers':
            names = [(layer, name) for layer, name, _, _ in session.passes.outputs]
            full_depth = next(read_pass(path) for _, name, _, path in session.passes.outputs if name == 'Depth')
            for x, y in ((22, 22), (25, 25), (28, 28)):
                i = (y * 48 + x) * 4
                assert abs(merged_depth[i] - full_depth[i]) < 1e-3, (x, y, merged_depth[i], full_depth[i])
            assert ('Second.Layer', 'Combined') in names and ('Second.Layer', 'Normal') in names, names
            assert ('Second.Layer', 'Depth') not in names
            with bpy.context.temp_override(window=window, area=area, region=region):
                assert bpy.ops.renderview_pro.render_pass(index=names.index(('Second.Layer', 'Normal'))) == {'FINISHED'}
            normal, _ = viewer.pixel_inspector.source_image(area.spaces.active)
            assert normal.colorspace_settings.is_data and normal[viewer.image_info.INFO]['View layer'] == 'Second.Layer'
            with bpy.context.temp_override(window=window, area=area, region=region):
                assert bpy.ops.renderview_pro.keep() == {'FINISHED'}
            entry = viewer.slots._store.data['slots'][0]
            assert entry['pass_storage'] == 1
            pass_dir = viewer.slots._store.pass_path(entry)
            assert (pass_dir / 'manifest.json').is_file()
            assert len(list(pass_dir.glob('pass-*.exr'))) == len(session.passes.outputs)
            viewer.slots.select(entry['id'])
            kept_passes = viewer.slots.selected_passes()
            assert kept_passes is not None and len(kept_passes.outputs) == len(session.passes.outputs)
            kept_depth = next(index for index, (_, name, _, _) in enumerate(kept_passes.outputs) if name == 'Depth')
            with bpy.context.temp_override(window=window, area=area, region=region):
                assert bpy.ops.renderview_pro.render_pass(index=kept_depth) == {'FINISHED'}
            kept_raw, _reason = viewer.pixel_inspector.source_image(area.spaces.active)
            assert kept_raw is not None and kept_raw[viewer.image_info.INFO]['Pass'] == 'Depth'
            assert tuple(viewer._display_image().size) == tuple(viewer.slots.selected_image().size)
            viewer.slots.current()
            assert viewer.slots.selected_image() is None and viewer._active_pass_capture() is session.passes
            viewer.slots.select(entry['id'])
            reloaded_passes = viewer.slots.selected_passes()
            assert reloaded_passes is not None and reloaded_passes is not kept_passes
            assert all(Path(path).is_file() for _, _, _, path in reloaded_passes.outputs)
            viewer.slots.current()
            if engine == 'CYCLES':
                scene.view_layers[0].use_pass_cryptomatte_object = True
                scene.view_layers[0].use_pass_cryptomatte_material = True
                settings_render()
                stage = 'settings_crypto_enabled'
            else:
                scene.view_layers[0].use_pass_mist = True
                settings_render()
                stage = 'settings_pass_enabled'
        elif stage == 'settings_crypto_enabled':
            crypto = [(layer, name) for layer, name, _, _ in session.passes.outputs if name.startswith('CryptoObject')]
            assert crypto, [(layer, name) for layer, name, _, _ in session.passes.outputs]
            assert any(name.startswith('CryptoMaterial') for _, name, _, _ in session.passes.outputs)
            assert all(Path(path).is_file() for layer, name, _, path in session.passes.outputs if name.startswith('CryptoObject'))
            crypto_index = next(index for index, (_, name, _, _) in enumerate(session.passes.outputs)
                                if name.startswith('CryptoObject'))
            with bpy.context.temp_override(window=window, area=area, region=region):
                assert bpy.ops.renderview_pro.render_pass(index=crypto_index) == {'FINISHED'}
            crypto_image, _ = viewer.pixel_inspector.source_image(area.spaces.active)
            assert crypto_image.colorspace_settings.is_data
            scene.view_layers[0].use_pass_cryptomatte_object = False
            scene.view_layers[0].use_pass_cryptomatte_material = False
            render()
            stage = 'crypto_disabled'
        elif stage == 'settings_pass_enabled':
            assert 'Mist' in {name for _, name, _, _ in session.passes.outputs}
            scene.view_layers[0].use_pass_mist = False
            render()
            stage = 'settings_pass_disabled'
        elif stage == 'settings_pass_disabled':
            assert 'Mist' not in {name for _, name, _, _ in session.passes.outputs}
            setup_custom_compositor()
            render()
            stage = 'compositor'
        elif stage == 'crypto_disabled':
            assert not any(name.startswith('CryptoObject') for _, name, _, _ in session.passes.outputs)
            setup_custom_compositor()
            render()
            stage = 'compositor'
        else:
            assert session.passes is None and len(custom_tree.nodes) == 2 and len(custom_tree.links) == 1
            finish(f'PASS {bpy.app.version_string} {bpy.app.build_hash!r} {engine}: '
                   f'unchanged Combined, raw Depth {depth:.6g} and mapped preview, actual layer/Normal selection, '
                   'Depth and Normal changed inside the region and matched exactly outside, '
                   'disabled Normal marked stale, pass catalog refresh after pass edits, '
                   'Keep persisted auxiliary pass EXRs and manifest, slot selection reloaded and displayed Depth, '
                   'Cryptomatte Object/Material capture and raw selection where Cycles supports it, '
                   'user compositor untouched.')
            return None
        return .1
    except Exception:
        finish(traceback.format_exc())


def read_pass(path):
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        assert tuple(image.size) == (48, 48) and image.channels == 4
        return image.pixels[:]
    finally:
        bpy.data.images.remove(image)


def assert_patch(before, after):
    changes = 0
    for y in range(48):
        for x in range(48):
            i = (y * 48 + x) * 4
            if 12 <= x < 36 and 12 <= y < 36:
                changes += before[i:i+4] != after[i:i+4]
            else:
                assert before[i:i+4] == after[i:i+4], (x, y, before[i:i+4], after[i:i+4])
    assert changes > 0


def setup_custom_compositor():
    global custom_tree
    custom_tree = bpy.data.node_groups.new('User Compositor', 'CompositorNodeTree')
    scene.compositing_node_group = custom_tree
    custom_tree.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    source = custom_tree.nodes.new('CompositorNodeRLayers')
    out = custom_tree.nodes.new('NodeGroupOutput')
    custom_tree.links.new(source.outputs['Image'], out.inputs['Image'])


bpy.app.timers.register(start, first_interval=1)
