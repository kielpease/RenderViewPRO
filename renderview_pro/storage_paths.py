"""Shared configurable folders for unsaved images and temporary slot sessions."""
import os
from pathlib import Path
from tempfile import gettempdir

import bpy


def preferences():
    addon = bpy.context.preferences.addons.get(__package__)
    return addon.preferences if addon else None


def default_unsaved_directory(kind):
    return str(Path(gettempdir()) / 'Blender' / 'RenderViewPRO' / kind) + os.sep


def _configured(name, kind):
    prefs = preferences()
    value = getattr(prefs, name, '') if prefs else ''
    value = os.path.expanduser(os.path.expandvars(value or default_unsaved_directory(kind)))
    return Path(bpy.path.abspath(value))


def unsaved_images_root():
    return _configured('unsaved_image_directory', 'Images')


def unsaved_slots_root():
    return _configured('unsaved_slot_directory', 'Slots')
