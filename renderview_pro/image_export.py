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
def image_format(scene, suffix):
    settings = scene.render.image_settings
    keys = ('media_type', 'file_format', 'color_mode', 'color_depth', 'use_exr_interleave', 'exr_codec')
    previous = [getattr(settings, key) for key in keys]
    try:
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


def save_as(image, scene, destination, *, overwrite=False):
    suffix = destination.suffix.lower()
    if suffix not in {'.png', '.exr'}:
        raise ValueError("Use a .png or .exr extension")
    if destination.exists() and not overwrite:
        raise FileExistsError("Destination already exists")
    # File imports use the standard display transform; captured renders
    # use the active scene view when exporting to PNG.
    temporary_scene = None
    try:
        if not image.use_view_as_render:
            temporary_scene = bpy.data.scenes.new("RenderView PRO Export")
            temporary_scene.view_settings.view_transform = 'Standard'
            temporary_scene.view_settings.look = 'None'
            scene = temporary_scene
        with TemporaryDirectory(prefix="renderview-export-") as directory:
            encoded = Path(directory) / f"export{suffix}"
            with image_format(scene, suffix):
                image.save_render(str(encoded), scene=scene)
            copy_new(encoded, destination, overwrite=overwrite)
    finally:
        if temporary_scene is not None:
            bpy.data.scenes.remove(temporary_scene)
