"""Export viewer images without replacing existing files."""
from contextlib import contextmanager
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory

import bpy


@contextmanager
def image_format(scene, suffix):
    settings = scene.render.image_settings
    keys = ('media_type', 'file_format', 'color_mode', 'color_depth', 'use_exr_interleave')
    previous = [getattr(settings, key) for key in keys]
    try:
        settings.media_type = 'IMAGE'
        settings.file_format = 'PNG' if suffix == '.png' else 'OPEN_EXR'
        settings.color_mode = 'RGBA'
        settings.color_depth = '8' if suffix == '.png' else '32'
        settings.use_exr_interleave = False
        yield
    finally:
        for key, value in zip(keys, previous):
            setattr(settings, key, value)


def copy_new(source, destination):
    with source.open('rb') as input_file:
        output = destination.open('xb')
        try:
            with output:
                copyfileobj(input_file, output)
        except OSError:
            destination.unlink(missing_ok=True)
            raise


def save_as(image, scene, destination):
    suffix = destination.suffix.lower()
    if suffix not in {'.png', '.exr'}:
        raise ValueError("Use a .png or .exr extension")
    if destination.exists():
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
            copy_new(encoded, destination)
    finally:
        if temporary_scene is not None:
            bpy.data.scenes.remove(temporary_scene)
