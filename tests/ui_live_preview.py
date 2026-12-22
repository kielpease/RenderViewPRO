"""Disposable EEVEE live edits, frozen Play/Pause and image-state round trip."""
from pathlib import Path
from time import monotonic
from uuid import uuid4
import json
import sys
import traceback

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import live_preview, slots, image_info

root = ROOT / 'dist' / ('live-test-' + uuid4().hex[:8])
root.mkdir()
slots.root_path = lambda: root / 'slots'
slots._settings_path = lambda: root / 'slots-settings.json'
viewer.window_size._settings_path = lambda: root / 'window.json'
viewer._viewer_size.remember = lambda zoom=None: None
stage = 0
deadline = monotonic() + 70


def invoke():
    with bpy.context.temp_override(window=window, area=area,
            region=next(r for r in area.regions if r.type == 'WINDOW')):
        return bpy.ops.renderview_pro.live_preview()


def finished_sample():
    region = next(r for r in area.regions if r.type == 'WINDOW')
    path = str(root / f'frame-{stage}.png')
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.screen.screenshot(filepath=path)
    frame = bpy.data.images.load(path, check_existing=False)
    try:
        frame.colorspace_settings.name = 'Non-Color'
        width, height = frame.size
        values = np.empty(width * height * 4, dtype=np.float32)
        frame.pixels.foreach_get(values)
        values = values.reshape(height, width, 4)
        x, y = region.x + region.width // 2 + 40, region.y + region.height // 2 - 8
        return tuple(values[y:y + 16, x:x + 16, :3].mean(axis=(0, 1)).tolist())
    finally:
        bpy.data.images.remove(frame)


def finish(result, error=None):
    if error and live_preview.active():
        window = next(w for w in bpy.context.window_manager.windows if live_preview.active(w))
        area = next(a for a in window.screen.areas if a.type == 'VIEW_3D')
        with bpy.context.temp_override(window=window, area=area):
            bpy.ops.screen.screenshot(filepath=str(ROOT / 'dist/live-preview-debug.png'))
            print('LIVE DIAGNOSTICS', area.width, area.height, len(window.scene.objects),
                  area.spaces.active.region_3d.view_matrix[:], flush=True)
    report = dict(result=result, error=error, build=bpy.app.version_string,
                  hash=bpy.app.build_hash.decode(), source_engine='BLENDER_EEVEE', preview_engine='BLENDER_EEVEE')
    (ROOT / 'dist/live-preview-validation.json').write_text(json.dumps(report, indent=2))
    print(report, flush=True)
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global stage, main, source, window, area, original_camera, camera, cube, diffuse, light
    global image, image_pixels, selected, store, red, green, dark, lit
    try:
        assert monotonic() < deadline, ('timeout', stage)
        if stage in {1, 2, 3, 4, 5, 10, 11, 12}:
            sample = finished_sample()
        if stage == 0:
            viewer.register()
            bpy.context.preferences.view.use_save_prompt = False
            main, source = bpy.context.window, bpy.context.scene
            source.render.engine = 'BLENDER_EEVEE'
            source.render.resolution_x = source.render.resolution_y = 128
            original_camera = source.camera
            camera = original_camera.copy()
            camera.data = original_camera.data.copy()
            source.collection.objects.link(camera)
            getattr(source, 'renderview_pro_settings').camera = camera
            cube = source.objects['Cube']
            material = bpy.data.materials.new('Live update test')
            material.use_nodes = True
            material.node_tree.nodes.clear()
            diffuse = material.node_tree.nodes.new('ShaderNodeBsdfDiffuse')
            diffuse.inputs['Color'].default_value = (1, 0, 0, 1)
            output = material.node_tree.nodes.new('ShaderNodeOutputMaterial')
            material.node_tree.links.new(diffuse.outputs[0], output.inputs['Surface'])
            cube.data.materials.clear()
            cube.data.materials.append(material)
            source.world.color = (0, 0, 0)
            source.world.use_nodes = True
            source.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0
            light = source.objects['Light'].data
            light.energy = 1500
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            image = bpy.data.images.new('Preserved A', width=16, height=16, float_buffer=True)
            image.pixels[:] = [0.4, 0.2, 0.1, 1] * 256
            image.filepath_raw = str(root / 'original.png')
            image.file_format = 'PNG'
            image.save()
            image[image_info.INFO] = {'Image ID': uuid4().hex, 'Scene': source.name}
            viewer._session.image = image
            viewer._refresh_viewer()
            with bpy.context.temp_override(window=window, area=area):
                assert bpy.ops.renderview_pro.keep('INVOKE_DEFAULT') == {'FINISHED'}
            slots.select(slots._store.data['reference'])
            selected = slots._selected
            store = json.dumps(slots._store.data, sort_keys=True)
            image_pixels = list(image.pixels[:])
            assert invoke() == {'RUNNING_MODAL'}
        elif stage == 1:
            assert area.type == 'VIEW_3D'
            assert window.parent is None and window.screen.is_temporary
            assert window.scene.render.engine == 'BLENDER_EEVEE'
            assert source.render.engine == 'BLENDER_EEVEE' and source.camera == original_camera
            assert area.spaces.active.camera == camera
            with bpy.context.temp_override(window=window, area=area,
                    region=next(r for r in area.regions if r.type == 'WINDOW')):
                bpy.ops.screen.screenshot(filepath=str(ROOT / 'dist/live-preview-header.png'))
            red = sample
            assert red[0] > red[1] + 0.02, red
            diffuse.inputs['Color'].default_value = (0, 1, 0, 1)
        elif stage == 2:
            green = sample
            assert green[1] > green[0] + 0.02, (red, green)
            light.energy = 0
        elif stage == 3:
            dark = sample
            assert sum(dark) < sum(green) - .05, (green, dark)
            light.energy = 1500
        elif stage == 4:
            lit = sample
            assert sum(lit) > sum(dark) + .05, (lit, dark)
            cube.location.x = 20
        elif stage == 5:
            assert sum(sample) < sum(lit) - .05, (sample, lit)
            cube.location.x = 0
            stage = 9
            return 3.0
        elif stage == 9:
            with bpy.context.temp_override(window=window, area=area):
                assert bpy.ops.renderview_pro.preview_pause() == {'FINISHED'}
            assert live_preview.paused() and area.spaces.active.shading.type == 'SOLID'
        elif stage == 10:
            frozen = sample
            assert frozen[1] > frozen[0] + .02, frozen
            live_preview._state['test_frozen'] = frozen
            diffuse.inputs['Color'].default_value = (1, 0, 0, 1)
            cube.location.x = 20
        elif stage == 11:
            assert np.allclose(sample, live_preview._state['test_frozen'], atol=.005), sample
            with bpy.context.temp_override(window=window, area=area):
                assert bpy.ops.renderview_pro.preview_pause() == {'FINISHED'}
        elif stage == 12:
            assert not live_preview.paused() and area.spaces.active.shading.type == 'RENDERED'
            assert not window.screen.is_animation_playing
            assert sum(sample) < .02, sample
            cube.location.x = 0
            assert invoke() == {'FINISHED'}
            assert area.type == 'IMAGE_EDITOR' and window.scene == source
            assert slots._selected == selected and json.dumps(slots._store.data, sort_keys=True) == store
            assert list(image.pixels[:]) == image_pixels
            assert viewer._session.image == image
            assert not any(s.name.startswith('RenderView PRO Live Preview') for s in bpy.data.scenes)
            assert invoke() == {'RUNNING_MODAL'}
            with bpy.context.temp_override(window=window, area=area):
                assert bpy.ops.renderview_pro.capture_live_preview() == {'FINISHED'}
            captured = viewer._current_source()
            assert area.type == 'IMAGE_EDITOR' and captured is not None
            assert captured.size[1] < area.height, captured.size
            with bpy.context.temp_override(window=window, area=area,
                    region=next(r for r in area.regions if r.type == 'WINDOW')):
                bpy.ops.screen.screenshot(filepath=str(ROOT / 'dist/live-preview-exit-header.png'))
            assert captured.get(image_info.INFO, {}).get('Type') == 'Live EEVEE viewport capture'
            assert Path(bpy.path.abspath(captured.filepath)).is_file()
            with bpy.context.temp_override(window=window, area=area):
                assert bpy.ops.renderview_pro.keep('EXEC_DEFAULT') == {'FINISHED'}
            selected = slots._selected
            store = json.dumps(slots._store.data, sort_keys=True)
            # Repeated transitions preserve the native image editor's view and B.
            area.spaces.active.zoom_percentage = 75
            assert invoke() == {'RUNNING_MODAL'}
            stage = 6
            return .7
        elif stage == 6:
            assert invoke() == {'FINISHED'}
            assert abs(area.spaces.active.zoom_percentage - 75) < .1
            assert slots._selected == selected
            # Saving automatically leaves live mode and omits its temporary scene.
            assert invoke() == {'RUNNING_MODAL'}
            with bpy.context.temp_override(window=main):
                bpy.ops.wm.save_as_mainfile(filepath=str(root / 'disposable.blend'))
            assert not live_preview.active() and window.scene == source
            assert len(bpy.data.scenes) == 1
            assert invoke() == {'RUNNING_MODAL'}
        elif stage == 7:
            # Switching the source scene back to Cycles exits live mode and restores the image toolbar.
            source.render.engine = 'CYCLES'
            live_preview.tick()
            assert not live_preview.active() and area.type == 'IMAGE_EDITOR'
            assert window.scene == source and viewer._viewer_area(window) == area
            assert not live_preview.supports_engine(source)
            source.render.engine = 'BLENDER_EEVEE'
            assert live_preview.supports_engine(source)
            source.render.engine = 'CYCLES'
            assert sum(callback is viewer._draw_image_header
                       for callback in bpy.types.IMAGE_HT_header.draw._draw_funcs) == 1
            # Closing the restored viewer cleans up without changing the main window.
            with bpy.context.temp_override(window=window, area=area):
                bpy.ops.wm.window_close()
        elif stage == 8:
            assert not live_preview.active() and len(bpy.data.scenes) == 1
            assert main.scene == source and source.render.engine == 'CYCLES'
            finish('PASS: live material/light/object updates; frozen Pause and Space resume; camera lock; A/B and slots; repeat toggle; save and close cleanup')
            return None
        stage += 1
        return 10.0 if stage == 1 else (3.0 if stage <= 5 or stage >= 9 else .7)
    except Exception:
        finish('FAIL', traceback.format_exc())
        return None


bpy.app.timers.register(step, first_interval=1)
