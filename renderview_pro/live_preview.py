"""Optional rendered camera viewport; never replaces a captured image."""
import bpy
import gpu
import numpy as np
from pathlib import Path
from tempfile import TemporaryDirectory
from gpu_extras.batch import batch_for_shader

from . import render_camera

_state = None
_native_header = None
_restore_image = None
_draw_handle = None


def active(window=None):
    return _state is not None and (window is None or window.as_pointer() == _state['window'])


def paused():
    return active() and _state.get('paused', False)


def toggle_pause(area):
    if paused():
        _state['paused'] = False
        _state.pop('snapshot', None)
        _state.pop('snapshot_pixels', None)
        area.spaces.active.shading.type = 'RENDERED'
    else:
        # POST_PIXEL can expose EEVEE's overlay buffer instead of the composed
        # scene. Screenshot reads the finished window without a still render.
        window = bpy.context.window
        region = next(r for r in area.regions if r.type == 'WINDOW')
        with TemporaryDirectory(prefix='renderview-preview-') as directory:
            path = str(Path(directory) / 'paused.png')
            with bpy.context.temp_override(window=window, area=area, region=region):
                bpy.ops.screen.screenshot(filepath=path)
            image = bpy.data.images.load(path, check_existing=False)
            try:
                image.colorspace_settings.name = 'Non-Color'
                width, height = image.size
                pixels = np.empty(width * height * 4, dtype=np.float32)
                image.pixels.foreach_get(pixels)
                pixels = pixels.reshape(height, width, 4)
                _state['snapshot_pixels'] = pixels[
                    region.y:region.y + region.height,
                    region.x:region.x + region.width].copy()
                _state['snapshot_size'] = (region.width, region.height)
            finally:
                bpy.data.images.remove(image)
        _state['paused'] = True
        area.spaces.active.shading.type = 'SOLID'
    area.tag_redraw()


def _draw_preview():
    context = bpy.context
    if not active(context.window) or context.area.as_pointer() != _state['area']:
        return
    region = context.region
    if 'snapshot_pixels' in _state:
        pixels = _state.pop('snapshot_pixels')
        width, height = _state['snapshot_size']
        _state['snapshot'] = gpu.types.GPUTexture(
            (width, height), format='RGBA16F',
            data=gpu.types.Buffer('FLOAT', pixels.shape, pixels))
    if not paused():
        return
    # A frozen display snapshot covers the cheap solid viewport while EEVEE
    # is stopped. Keep its aspect ratio when the user resizes the window.
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    batch = batch_for_shader(shader, 'TRI_FAN', {'pos': (
        (0, 0), (region.width, 0), (region.width, region.height), (0, region.height))})
    shader.bind()
    shader.uniform_float('color', (0, 0, 0, 1))
    batch.draw(shader)
    width, height = _state['snapshot_size']
    scale = min(region.width / width, region.height / height)
    left, bottom = (region.width - width * scale) / 2, (region.height - height * scale) / 2
    shader = gpu.shader.from_builtin('IMAGE')
    batch = batch_for_shader(shader, 'TRI_FAN', {
        'pos': ((left, bottom), (left + width * scale, bottom),
                (left + width * scale, bottom + height * scale), (left, bottom + height * scale)),
        'texCoord': ((0, 0), (1, 0), (1, 1), (0, 1))})
    shader.bind()
    shader.uniform_sampler('image', _state['snapshot'])
    batch.draw(shader)


def _camera(source):
    settings = render_camera.controls_settings(source)
    camera = settings.camera if settings is not None and settings.camera is not None else source.camera
    if camera is None or camera.type != 'CAMERA' or source.objects.get(camera.name) != camera:
        raise ValueError('Choose a render camera in this scene before opening Live EEVEE')
    return camera


def _sync(source, preview):
    # A scene copy shares child collections, objects, materials and lights.
    # Mirror changes to the source root as well, without touching the source.
    for name in ('children', 'objects'):
        origin = getattr(source.collection, name)
        target = getattr(preview.collection, name)
        for item in tuple(target):
            if origin.get(item.name) != item:
                target.unlink(item)
        for item in origin:
            if target.get(item.name) != item:
                target.link(item)
    if preview.world != source.world:
        preview.world = source.world
    camera = _camera(source)
    if preview.camera != camera:
        preview.camera = camera
    for name in ('resolution_x', 'resolution_y', 'resolution_percentage',
                 'pixel_aspect_x', 'pixel_aspect_y', 'film_transparent'):
        if getattr(preview.render, name) != getattr(source.render, name):
            setattr(preview.render, name, getattr(source.render, name))
    for name in ('view_transform', 'look', 'exposure', 'gamma'):
        if getattr(preview.view_settings, name) != getattr(source.view_settings, name):
            setattr(preview.view_settings, name, getattr(source.view_settings, name))
    if preview.display_settings.display_device != source.display_settings.display_device:
        preview.display_settings.display_device = source.display_settings.display_device
    if (preview.frame_current, preview.frame_subframe) != (source.frame_current, source.frame_subframe):
        preview.frame_set(source.frame_current, subframe=source.frame_subframe)
    return camera


def start(window, area):
    global _state
    if active():
        return
    source = window.scene
    _camera(source)
    preview = source.copy()
    preview.name = 'RenderView PRO Live EEVEE (temporary)'
    _state = dict(window=window.as_pointer(), area=area.as_pointer(), source=source,
                  preview=preview, layer=window.view_layer.name)
    try:
        preview.render.engine = 'BLENDER_EEVEE'
        camera = _sync(source, preview)
        window.scene = preview
        window.view_layer = preview.view_layers.get(_state['layer']) or preview.view_layers[0]
        area.type = 'VIEW_3D'
        space = area.spaces.active
        space.show_region_ui = False
        space.show_region_toolbar = False
        space.show_region_tool_header = False
        space.overlay.show_overlays = False
        space.show_gizmo = False
        space.use_local_camera = True
        space.camera = camera
        space.lock_camera = False
        space.region_3d.view_perspective = 'CAMERA'
        space.region_3d.view_camera_zoom = 0
        space.region_3d.view_camera_offset = (0, 0)
        space.shading.use_scene_world_render = True
        space.shading.use_scene_lights_render = True
        space.shading.type = 'RENDERED'
        area.tag_redraw()
    except Exception:
        stop()
        raise


def stop():
    global _state
    state, _state = _state, None
    if state is None:
        return
    window = next((w for w in bpy.context.window_manager.windows
                   if w.as_pointer() == state['window']), None)
    source, preview = state['source'], state['preview']
    if window is not None:
        window.scene = source
        window.view_layer = source.view_layers.get(state['layer']) or source.view_layers[0]
        area = next((a for a in window.screen.areas if a.as_pointer() == state['area']), None)
        if area is not None:
            area.type = 'IMAGE_EDITOR'
            _restore_image(window, area)
            area.tag_redraw()
    bpy.data.scenes.remove(preview)


def tick():
    if not active():
        return
    window = next((w for w in bpy.context.window_manager.windows
                   if w.as_pointer() == _state['window']), None)
    area = next((a for a in window.screen.areas if a.as_pointer() == _state['area']), None) if window else None
    if area is None or area.type != 'VIEW_3D' or window.scene != _state['preview']:
        stop()
        return
    try:
        if paused():
            return
        camera = _sync(_state['source'], _state['preview'])
        if area.spaces.active.camera != camera:
            area.spaces.active.camera = camera
        if area.spaces.active.region_3d.view_perspective != 'CAMERA':
            area.spaces.active.region_3d.view_perspective = 'CAMERA'
    except (ValueError, ReferenceError) as error:
        print(f'RenderView PRO Live EEVEE stopped: {error}')
        stop()


def _draw_header(self, context):
    if not active(context.window) or context.area.as_pointer() != _state['area']:
        _native_header(self, context)
        return
    row = self.layout.row(align=True)
    row.operator('renderview_pro.live_preview', text='Image Viewer', icon='IMAGE_DATA')
    row.operator('renderview_pro.preview_pause', text='Play' if paused() else 'Pause',
                 icon='PLAY' if paused() else 'PAUSE')
    row.label(text='EEVEE Paused' if paused() else 'Live EEVEE Preview', icon='SHADING_RENDERED')
    camera = context.space_data.camera
    row.label(text=f'Camera: {camera.name if camera else "Unavailable"}')
    self.layout.label(text='Preview only • Return to Image Viewer for A/B, Keep and Save')


def register(restore_image):
    global _native_header, _restore_image, _draw_handle
    _restore_image = restore_image
    header = bpy.types.VIEW3D_HT_header
    header.append(_draw_header)
    header.remove(_draw_header)
    for index, callback in enumerate(header.draw._draw_funcs):
        if (getattr(callback, '__module__', '') == 'bl_ui.space_view3d'
                and getattr(callback, '__qualname__', '') == 'VIEW3D_HT_header.draw'):
            _native_header = callback
            header.draw._draw_funcs[index] = _draw_header
            _draw_handle = bpy.types.SpaceView3D.draw_handler_add(_draw_preview, (), 'WINDOW', 'POST_PIXEL')
            return
    raise RuntimeError('RenderView PRO could not locate the native 3D View header')


def unregister():
    global _native_header, _restore_image, _draw_handle
    stop()
    if _draw_handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_draw_handle, 'WINDOW')
        _draw_handle = None
    callbacks = getattr(bpy.types.VIEW3D_HT_header.draw, '_draw_funcs', ())
    if _native_header is not None and _draw_header in callbacks:
        callbacks[callbacks.index(_draw_header)] = _native_header
    _native_header = _restore_image = None
