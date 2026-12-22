"""Verify saved legacy scene-data migration without a retired installation."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro.render_settings.scene_settings import migrate

scene = bpy.context.scene
scene['blender_render_controls'] = {
    'mode': 1, 'frames': '1-4,8', 'separator': 1,
    'camera': scene.camera, 'use_material_override': True,
    'override_material': bpy.data.materials.new('Legacy override'),
}
scene.render.image_settings.file_format = 'OPEN_EXR'
(ROOT / 'dist').mkdir(exist_ok=True)
with TemporaryDirectory(dir=ROOT / 'dist') as directory:
    path = str(Path(directory) / 'legacy-settings.blend')
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False)
    viewer.register()
    scene = bpy.context.scene
    assert not hasattr(bpy.types.Scene, 'blender_render_controls')
    assert 'blender_render_controls' not in sys.modules
    migrated = migrate(scene)
    assert migrated.mode == 'CUSTOM' and migrated.frames == '1-4,8'
    assert migrated.separator == 'DOT' and migrated.camera == scene.camera
    assert migrated.use_material_override
    assert migrated.override_material.name == 'Legacy override'
    assert scene.render.image_settings.file_format == 'OPEN_EXR'
    migrated.frames = '20-24'
    assert migrate(scene).frames == '20-24'
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False)
    assert migrate(bpy.context.scene).frames == '20-24'
    viewer.unregister()
    assert not hasattr(bpy.types.Scene, 'renderview_pro_settings')
print('LEGACY_DATA_MIGRATION_PASSED', bpy.app.version_string, bpy.app.build_hash.decode())
