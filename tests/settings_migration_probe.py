"""Verify migration from a saved standalone Render Controls scene."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy

ROOT = Path(__file__).resolve().parents[1]
legacy_checkout = Path(sys.argv[sys.argv.index('--') + 1])
sys.path[:0] = [str(ROOT), str(legacy_checkout)]

import blender_render_controls as legacy
import renderview_pro as viewer
from renderview_pro.render_settings.scene_settings import migrate

legacy.register()
scene = bpy.context.scene
settings = scene.blender_render_controls
settings.mode = 'CUSTOM'
settings.frames = '1-4,8'
settings.separator = 'DOT'
settings.camera = scene.camera
settings.use_material_override = True
settings.override_material = bpy.data.materials.new('Legacy override')
scene.render.image_settings.file_format = 'OPEN_EXR'

with TemporaryDirectory(dir=ROOT / 'dist') as directory:
    path = str(Path(directory) / 'legacy-settings.blend')
    bpy.ops.wm.save_as_mainfile(filepath=path)
    viewer.register()
    assert bpy.ops.blender_render_controls.open.get_rna_type()
    assert bpy.ops.renderview_pro.open_render_settings.get_rna_type()
    legacy.unregister()
    bpy.ops.wm.open_mainfile(filepath=path)
    scene = bpy.context.scene
    assert not hasattr(bpy.types.Scene, 'blender_render_controls')
    migrated = migrate(scene)
    assert migrated.mode == 'CUSTOM'
    assert migrated.frames == '1-4,8'
    assert migrated.separator == 'DOT'
    assert migrated.camera == scene.camera
    assert migrated.use_material_override
    assert migrated.override_material.name == 'Legacy override'
    assert scene.render.image_settings.file_format == 'OPEN_EXR'
    migrated.frames = '20-24'
    assert migrate(scene).frames == '20-24'
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    assert migrate(bpy.context.scene).frames == '20-24'
    viewer.unregister()
    assert not hasattr(bpy.types.Scene, 'renderview_pro_settings')

print(f'PASS legacy data migration without provider, preservation and coexistence on Blender '
      f'{bpy.app.version_string} {bpy.app.build_hash!r}')
