"""Metadata for the image currently available in the viewer."""
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import bpy

INFO = 'renderview_info'
NOTE = 'renderview_note'


def render_info(scene):
    engine = scene.render.engine
    view = scene.view_settings
    samples, device = 'Unavailable', 'Unavailable'
    if engine == 'CYCLES':
        samples, device = str(scene.cycles.samples), scene.cycles.device
    elif engine == 'BLENDER_EEVEE':
        samples, device = str(scene.eevee.taa_render_samples), 'GPU'
    return {
        'Type': 'Render · Combined capture',
        'Project': bpy.data.filepath or 'Unsaved project',
        'Scene': scene.name,
        'Frame': str(scene.frame_current),
        'Camera': scene.camera.name if scene.camera else 'Unavailable',
        'Engine': engine,
        'Device': device,
        'Samples': samples,
        'Enabled layers': ', '.join(layer.name for layer in scene.view_layers if layer.use) or 'Unavailable',
        'Started': datetime.now().astimezone().isoformat(timespec='seconds'),
        'Color management': f'{scene.display_settings.display_device} / {view.view_transform} / {view.look}',
        'Exposure / Gamma': f'{view.exposure:g} EV / {view.gamma:g}',
        'Blender': bpy.app.version_string,
    }


def attach(image, fields):
    width, height = image.size
    image[INFO] = {
        **fields,
        'Dimensions': f'{width} × {height}',
        'Precision': 'Float' if image.is_float else '8-bit',
        'Alpha': image.alpha_mode,
        'Image ID': str(uuid4()),
    }
    image[NOTE] = ''


def imported(image, path):
    attach(image, {
        'Type': 'Opened image',
        'Source': str(path),
        'Format': Path(path).suffix.upper().lstrip('.'),
        'Color space': image.colorspace_settings.name,
    })
