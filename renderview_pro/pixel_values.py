"""Read source pixels and calculate explicitly labeled, uncomposited SDR colors."""
from colorsys import rgb_to_hsv
from functools import lru_cache
from math import isfinite


def read_pixel(image, x, y):
    width, height = image.size
    if not (0 <= x < width and 0 <= y < height):
        return None
    channels = image.channels
    offset = (y * width + x) * channels
    values = tuple(image.pixels[offset:offset + channels])
    if channels == 1:
        return (values[0], values[0], values[0], 1.0)
    if channels == 3:
        return (*values, 1.0)
    return values if channels == 4 else None


@lru_cache(maxsize=16)
def _processor(config_id, input_space, display, view, look, exposure, gamma):
    import PyOpenColorIO as ocio
    config = ocio.GetCurrentConfig()
    pipeline = ocio.LegacyViewingPipeline()
    pipeline.setDisplayViewTransform(ocio.DisplayViewTransform(src=input_space, display=display, view=view))
    pipeline.setLooksOverride('' if look == 'None' else look)
    pipeline.setLooksOverrideEnabled(True)
    pipeline.setLinearCC(ocio.MatrixTransform.Scale([2.0 ** exposure] * 3 + [1.0]))
    pipeline.setDisplayCC(ocio.ExponentTransform(value=[1.0 / gamma] * 3 + [1.0]))
    return pipeline.getProcessor(config).getDefaultCPUProcessor()


def uses_render_view(image):
    # Match Blender's Image Editor: GENERATED buffers ignore View as Render.
    return image.use_view_as_render and getattr(image, 'source', 'FILE') != 'GENERATED'


def display_rgba(image, scene, raw, render_view=None):
    """Return straight display RGBA, or an explicit unsupported-setting reason.

    Raw is the unchanged Blender image buffer: float buffers are scene linear;
    byte buffers are encoded in the image's input color space. No background,
    channel-isolation preview, or UI overlays enter this calculation.
    """
    if image.colorspace_settings.is_data:
        return None, 'Data image: display color and HEX are not applicable'
    if not all(isfinite(v) for v in raw):
        return None, 'Non-finite source values'
    use_render = uses_render_view(image) if render_view is None else render_view
    view = scene.view_settings
    if use_render and (view.use_curve_mapping or view.use_white_balance):
        return None, 'Display unavailable with custom curves or white balance; use native sampler'
    if scene.display_settings.display_device != 'sRGB' or (use_render and view.is_hdr):
        return None, 'Display/HEX currently verified for SDR sRGB only; use native sampler'
    rgb, alpha = raw[:3], raw[3]
    if image.alpha_mode in {'NONE', 'CHANNEL_PACKED'}:
        alpha = 1.0
    elif image.alpha_mode == 'PREMUL':
        if alpha == 0:
            if any(rgb):
                return None, 'Straight RGB is undefined at zero premultiplied alpha'
            return (0.0, 0.0, 0.0, 0.0), ''
        rgb = tuple(v / alpha for v in rgb)
    try:
        import PyOpenColorIO as ocio
        config = ocio.GetCurrentConfig()
        # Match Blender's sampler: float image buffers are already scene linear.
        if not image.is_float:
            rgb = config.getProcessor(image.colorspace_settings.name, 'scene_linear').getDefaultCPUProcessor().applyRGB(rgb)
        processor = _processor(config.getCacheID(), 'scene_linear', scene.display_settings.display_device,
            view.view_transform if use_render else 'Standard', view.look if use_render else 'None',
            view.exposure if use_render else 0.0, view.gamma if use_render else 1.0)
        result = tuple(processor.applyRGB(rgb))
        if not all(isfinite(v) for v in result):
            return None, 'Non-finite display values'
        return (*result, alpha), ''
    except (ImportError, RuntimeError, ValueError) as error:
        return None, f'Display conversion unavailable: {error}'


def hex_rgba(display):
    """SDR sRGB #RRGGBBAA; clipping/quantization applies only to this readout."""
    if display is None:
        return None
    return '#' + ''.join(f'{int(max(0.0, min(1.0, v)) * 255 + 0.5):02X}' for v in display)


def format_rgba(values):
    return '  '.join(f'{channel}: {value:.5g}' for channel, value in zip('RGBA', values))


def swatch_rgb(display):
    return tuple(max(0.0, min(1.0, value)) for value in display[:3])


def format_hsv(display):
    hue, saturation, value = rgb_to_hsv(*swatch_rgb(display))
    return f'H: {hue * 360:.1f}°  S: {saturation:.1%}  V: {value:.1%}'
