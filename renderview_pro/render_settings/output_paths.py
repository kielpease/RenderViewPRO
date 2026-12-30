"""Initialize render-output directories without changing explicit scene choices."""
import os
from pathlib import Path

import bpy
from bpy.app.handlers import persistent

from .scene_settings import SETTINGS
from .. import storage_paths


def user_output_root():
    return storage_paths.unsaved_images_root()


def _legacy_temp(path):
    normalized = path.replace('\\', '/').rstrip('/').casefold()
    if normalized == '/tmp':
        return True
    candidates = [Path(bpy.app.binary_path).parent / 'tmp']
    for name in ('ProgramFiles', 'ProgramFiles(x86)'):
        base = os.environ.get(name)
        if base:
            candidates.append(Path(base) / 'Blender' / 'tmp')
    return normalized in {str(p).replace('\\', '/').rstrip('/').casefold() for p in candidates}


def initialize(scene):
    """Replace only factory/blank output or our unchanged previous default."""
    settings = getattr(scene, SETTINGS)
    current = scene.render.filepath
    factory = scene.render.bl_rna.properties['filepath'].default
    previous = settings.auto_output_directory
    # Factory startup uses /tmp with native separators on Blender 5.2.5,
    # although the RNA property's declared default is //.
    factory_temp = _legacy_temp(current)
    if current.strip() and current != factory and current != previous and not factory_temp:
        if previous:
            settings.auto_output_directory = ''
        return current
    # Blender's project-relative directory follows Save As without hardcoded paths.
    target = '//' if bpy.data.filepath else str(user_output_root()) + os.sep
    if current != target:
        scene.render.filepath = target
    if previous != target:
        settings.auto_output_directory = target
    return target


def directory(scene, *, initialize_defaults=True, create=False):
    """One destination folder for Render Settings and all viewer export pickers."""
    raw = initialize(scene) if initialize_defaults else scene.render.filepath
    resolved = Path(bpy.path.abspath(raw))
    folder = resolved if raw.endswith(('/', '\\')) or resolved.is_dir() else resolved.parent
    if create:
        folder.mkdir(parents=True, exist_ok=True)
    return str(folder)


@persistent
def after_save(*_args):
    from . import rendering
    if rendering.busy() or bpy.app.is_job_running('RENDER'):
        return
    for scene in bpy.data.scenes:
        if getattr(scene, SETTINGS).auto_output_directory:
            initialize(scene)
