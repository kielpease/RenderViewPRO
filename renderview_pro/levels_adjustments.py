"""Linked A/B, scene-linear Levels previews; original buffers are never edited."""
from collections import OrderedDict
from math import isfinite
from types import SimpleNamespace

import bpy
import numpy as np

from . import image_info, image_refs, pixel_values

SOURCE = 'renderview_levels_source'
DEFAULT = {'enabled': True, 'exposure': 0.0, 'black': 0.0, 'gamma': 1.0, 'white': 1.0}
_recipe = DEFAULT.copy()
_cache = OrderedDict()
_retired = []
_failures = OrderedDict()
error = ''


def recipe():
    return _recipe.copy()


def signature():
    return tuple(_recipe[name] for name in DEFAULT)


def active():
    return _recipe['enabled'] and any(_recipe[key] != DEFAULT[key]
                                     for key in ('exposure', 'black', 'gamma', 'white'))


def set_recipe(**changes):
    """Validate atomically. One shared session recipe applies to A and B."""
    global _recipe, error
    if set(changes) - set(DEFAULT):
        raise ValueError('Unknown Levels setting')
    candidate = {**_recipe, **changes}
    for name in ('exposure', 'black', 'gamma', 'white'):
        candidate[name] = float(candidate[name])
        if not isfinite(candidate[name]):
            raise ValueError('Levels values must be finite')
    if not -32 <= candidate['exposure'] <= 32:
        raise ValueError('Exposure must be between -32 and 32 EV')
    if not .01 <= candidate['gamma'] <= 10:
        raise ValueError('Gamma must be between 0.01 and 10')
    if candidate['white'] - candidate['black'] < 1e-6:
        raise ValueError('White point must be greater than black point')
    candidate['enabled'] = bool(candidate['enabled'])
    _recipe = candidate
    error = ''
    _failures.clear()


def reset():
    global _recipe, error
    _recipe = DEFAULT.copy()
    error = ''
    _failures.clear()


def _image_key(image):
    return (image.as_pointer(), image.name, tuple(image.size), image.channels,
            image.is_dirty, image.alpha_mode, image.colorspace_settings.name,
            image.use_view_as_render, image.get(image_info.INFO, {}).get('Image ID', ''), signature())


def failed(image):
    return image is not None and _image_key(image) in _failures


def supported(image):
    return (image is not None and image.type != 'RENDER_RESULT'
            and image.channels in {1, 3, 4} and image.source in {'FILE', 'GENERATED'}
            and not image.colorspace_settings.is_data
            and not image.get('renderview_raw_pass') and not image.get('renderview_scalar_pass'))


def transform(rgba, settings, *, premultiplied=False, to_linear=None):
    """Linear RGB: exposure -> black/white remap -> signed power(1/gamma).

    No 0..1 clamp; retain signed/HDR values. Alpha is unchanged. PREMUL RGB is
    unpremultiplied for alpha > 0 and repremultiplied afterward. At nonpositive
    alpha, RGB is kept exactly as stored because straight RGB is undefined.
    Byte buffers are converted from their input space before the Levels math;
    Blender float buffers are already scene-linear. Non-finite input components
    are preserved. Overflow caused by finite inputs rejects the preview.
    """
    original = np.asarray(rgba, dtype=np.float32)
    output = original.copy()
    rgb = np.array(original[:, :3], dtype=np.float32, order='C', copy=True)
    alpha = original[:, 3:4]
    visible = np.isfinite(alpha[:, 0]) & (alpha[:, 0] > 0)
    if premultiplied:
        rgb[visible] /= alpha[visible]
    if to_linear is not None:
        to_linear.applyRGB(rgb)
    rgb = rgb.astype(np.float64)
    finite = np.isfinite(rgb)
    with np.errstate(over='ignore', invalid='ignore'):
        normalized = (rgb * 2.0 ** settings['exposure'] - settings['black']) / (settings['white'] - settings['black'])
        result = np.sign(normalized) * np.abs(normalized) ** (1.0 / settings['gamma'])
        if premultiplied:
            result[visible] *= alpha[visible]
            result[~visible] = original[~visible, :3]
    checked = finite & visible[:, None] if premultiplied else finite
    if np.any(checked & (~np.isfinite(result) | (np.abs(result) > np.finfo(np.float32).max))):
        raise ValueError('Levels result exceeds float range; reduce the adjustment')
    output[:, :3] = np.where(finite, result, rgb).astype(np.float32)
    if premultiplied:
        output[~visible, :3] = original[~visible, :3]
    return output


def _processor(image):
    if image.is_float:
        return None
    import PyOpenColorIO as ocio
    return ocio.GetCurrentConfig().getProcessor(
        image.colorspace_settings.name, 'scene_linear').getDefaultCPUProcessor()


def adjusted_pixel(image, raw):
    if not active() or not supported(image):
        return None
    values = transform(np.asarray([raw], dtype=np.float32), _recipe,
                       premultiplied=image.alpha_mode == 'PREMUL', to_linear=_processor(image))
    return tuple(float(v) for v in values[0])


def inspect_pixel(image, scene, raw, render_view=None):
    """Original Raw stays untouched; Display follows the adjusted float preview."""
    try:
        if failed(image):
            display, reason = pixel_values.display_rgba(image, scene, raw, render_view)
            return display, _failures[_image_key(image)] or reason, None
        adjusted = adjusted_pixel(image, raw)
        context = image
        if adjusted is not None:
            context = SimpleNamespace(is_float=True, alpha_mode=image.alpha_mode,
                                      use_view_as_render=pixel_values.uses_render_view(image),
                                      colorspace_settings=image.colorspace_settings)
        display, reason = pixel_values.display_rgba(context, scene, adjusted or raw, render_view)
        return display, reason, adjusted
    except (RuntimeError, ValueError, ImportError) as failure:
        return None, f'Levels display unavailable: {failure}', None


def clear():
    # Undo/file loading can restore derived IDs without restoring Python caches.
    previews = {image.as_pointer(): image for image in [*_cache.values(), *_retired]
                if image_refs.alive(image)}
    previews.update({image.as_pointer(): image for image in bpy.data.images if image.get(SOURCE)})
    for preview in previews.values():
        image_refs.remove(preview)
    _cache.clear()
    _retired.clear()
    _failures.clear()


def invalidate():
    _retired.extend(_cache.values())
    _cache.clear()
    _failures.clear()


def prune(protected=None):
    """Retain at most two unused source previews; never unlink one being shown."""
    displayed = {space.image.as_pointer()
                 for screen in bpy.data.screens for area in screen.areas for space in area.spaces
                 if space.type == 'IMAGE_EDITOR' and space.image is not None}
    def unreferenced(preview):
        # Image Editor can leave a users==1 count after switching away even
        # though neither a space nor another ID references this owned preview.
        # Preserve explicit fake users, actual datablock users and all spaces.
        return not preview.use_fake_user and (
            not preview.users or not bpy.data.user_map(subset={preview}).get(preview))
    for key, preview in list(_cache.items()):
        if not image_refs.alive(preview):
            _cache.pop(key, None)
            continue
        if preview == protected or preview.as_pointer() in displayed:
            continue
        if ((len(_cache) > 2 or key[-1] != signature()
             or bpy.data.images.get(preview.get(SOURCE, '')) is None) and unreferenced(preview)):
            _cache.pop(key)
            image_refs.remove(preview)
    for preview in _retired[:]:
        if (not image_refs.alive(preview) or
                (preview.as_pointer() not in displayed and preview != protected and unreferenced(preview))):
            _retired.remove(preview)
            image_refs.remove(preview)


def preview_for(image):
    global error
    if not active() or not supported(image):
        return image
    key = _image_key(image)
    if key in _failures:
        error = _failures[key]
        return image
    if key in _cache and image_refs.alive(_cache[key]):
        _cache.move_to_end(key)
        error = ''
        return _cache[key]
    preview = None
    try:
        width, height = image.size
        if min(width, height) <= 0:
            return image
        values = np.empty(width * height * image.channels, dtype=np.float32)
        image.pixels.foreach_get(values)
        values = values.reshape(-1, image.channels)
        if image.channels == 4:
            rgba = values
        else:
            rgba = np.ones((width * height, 4), dtype=np.float32)
            if image.channels == 1:
                rgba[:, :3] = values
            else:
                rgba[:, :image.channels] = values
        del values
        processor = _processor(image)
        for offset in range(0, len(rgba), 65536):
            rgba[offset:offset + 65536] = transform(
                rgba[offset:offset + 65536], _recipe,
                premultiplied=image.alpha_mode == 'PREMUL', to_linear=processor)
        preview = bpy.data.images.new('RenderView PRO Levels Preview', width=width, height=height,
                                      alpha=True, float_buffer=True)
        import PyOpenColorIO as ocio
        preview.colorspace_settings.name = ocio.GetCurrentConfig().getColorSpace('scene_linear').getName()
        preview.alpha_mode = image.alpha_mode
        preview.pixels.foreach_set(rgba.ravel())
        use_render = pixel_values.uses_render_view(image)
        if use_render:
            # Blender excludes GENERATED images from its render-view transform.
            # pack() retains the float buffer and converts it to an in-memory
            # FILE image (EXR). Direct source assignment would discard pixels.
            preview.pack()
        preview.use_view_as_render = use_render
        preview[SOURCE] = image.name
        _cache[key] = preview
        prune(protected=preview)
        error = ''
        return preview
    except (MemoryError, RuntimeError, ValueError, ImportError) as failure:
        image_refs.remove(preview)
        error = f'Levels preview unavailable: {failure}'
        _failures[key] = error
        while len(_failures) > 8:
            _failures.popitem(last=False)
        return image
