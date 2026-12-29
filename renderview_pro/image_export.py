"""Export images with exclusive creation or explicitly approved atomic replacement."""
from contextlib import contextmanager
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory, mkstemp
import os

import bpy

FORMAT_EXTENSIONS = {'PNG': '.png', 'OPEN_EXR': '.exr'}


def export_path(filepath, file_format):
    """Keep the filename consistent with the explicitly selected format."""
    path = Path(filepath)
    extension = FORMAT_EXTENSIONS[file_format]
    if path.suffix.lower() == extension:
        return path
    if path.suffix.lower() in FORMAT_EXTENSIONS.values():
        return path.with_suffix(extension)
    return path.with_name(path.name + extension)


@contextmanager
def image_format(scene, suffix, *, follow_scene=False):
    settings = scene.render.image_settings
    keys = ('media_type', 'file_format', 'color_mode', 'color_depth', 'use_exr_interleave', 'exr_codec', 'color_management')
    previous = [getattr(settings, key) for key in keys]
    try:
        if follow_scene:
            settings.color_management = 'FOLLOW_SCENE'
        settings.media_type = 'IMAGE'
        settings.file_format = 'PNG' if suffix == '.png' else 'OPEN_EXR'
        settings.color_mode = 'RGBA'
        settings.color_depth = '8' if suffix == '.png' else '32'
        settings.use_exr_interleave = False
        if suffix == '.exr':
            settings.exr_codec = 'ZIP'
        yield
    finally:
        for key, value in zip(keys, previous):
            setattr(settings, key, value)


def copy_new(source, destination, *, overwrite=False):
    if overwrite:
        # Stage beside the destination so replacement stays on one filesystem.
        # Close both handles before replacing (including source == destination).
        handle, name = mkstemp(prefix=f'.{destination.name}.', suffix='.tmp', dir=destination.parent)
        staged = Path(name)
        try:
            with os.fdopen(handle, 'wb') as output, source.open('rb') as input_file:
                copyfileobj(input_file, output)
                output.flush()
                os.fsync(output.fileno())
            os.replace(staged, destination)
        finally:
            staged.unlink(missing_ok=True)
        return
    with source.open('rb') as input_file:
        output = destination.open('xb')
        try:
            with output:
                copyfileobj(input_file, output)
        except OSError:
            destination.unlink(missing_ok=True)
            raise


def save_as(image, scene, destination, *, overwrite=False, render_view=None, follow_scene=False):
    suffix = destination.suffix.lower()
    if suffix not in {'.png', '.exr'}:
        raise ValueError("Use a .png or .exr extension")
    if destination.exists() and not overwrite:
        raise FileExistsError("Destination already exists")
    # File imports use the standard display transform; captured renders
    # use the active scene view when exporting to PNG.
    temporary_scene = None
    try:
        if not (image.use_view_as_render if render_view is None else render_view):
            temporary_scene = bpy.data.scenes.new("RenderView PRO Export")
            temporary_scene.view_settings.view_transform = 'Standard'
            temporary_scene.view_settings.look = 'None'
            scene = temporary_scene
        with TemporaryDirectory(prefix="renderview-export-") as directory:
            encoded = Path(directory) / f"export{suffix}"
            with image_format(scene, suffix, follow_scene=follow_scene):
                image.save_render(str(encoded), scene=scene)
            copy_new(encoded, destination, overwrite=overwrite)
    finally:
        if temporary_scene is not None:
            bpy.data.scenes.remove(temporary_scene)


def save_displayed(image, scene, destination, *, overwrite=False):
    """Export full active RGBA + Levels, independently of UI/channel/wipe overlays.

    PNG: 8-bit SDR sRGB with scene view baked. EXR: 32-bit adjusted scene-linear
    HDR, without a baked view transform. Preserve straight/associated alpha using
    Blender's encoders. Never replace any loaded original or a kept-slot file.
    """
    from . import levels_adjustments as tone, pixel_values, slots
    if image.colorspace_settings.is_data or image.get('renderview_raw_pass') or image.get('renderview_scalar_pass'):
        raise ValueError('Save Displayed requires a color image; use Save Original for data passes')
    destination = destination.resolve()
    protected = [Path(bpy.path.abspath(item.filepath, library=item.library))
                 for item in bpy.data.images if item.source == 'FILE' and item.filepath and not item.get(tone.SOURCE)]
    if slots._store is not None:
        protected.extend(slots._store.path(entry) for entry in slots._store.data['slots'])
    for path in protected:
        if (destination == path.resolve() or
                (destination.exists() and path.exists() and destination.samefile(path))):
            raise ValueError('Save Displayed needs a new output path; source and kept originals are protected')
    if destination.suffix.lower() == '.png':
        if scene.display_settings.display_device != 'sRGB' or (pixel_values.uses_render_view(image) and scene.view_settings.is_hdr):
            raise ValueError('Save Displayed PNG currently supports SDR sRGB; use EXR for linear HDR pixels')
    adjusted = tone.preview_for(image)
    if tone.failed(image):
        raise ValueError(tone.error or 'Levels preview is unavailable; bypass or reduce Levels before exporting')
    if tone.active() and not tone.supported(image):
        raise ValueError('Levels is unavailable for this source; bypass Levels before exporting')
    save_as(adjusted, scene, destination, overwrite=overwrite,
            render_view=pixel_values.uses_render_view(image), follow_scene=True)
