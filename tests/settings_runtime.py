"""Run with Blender --background --factory-startup --python-exit-code 1."""
from pathlib import Path
import importlib
import sys
import bpy

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = 'renderview_pro'
sys.path.insert(0, str(ROOT))
module = importlib.import_module(PACKAGE)
assert Path(module.__file__).resolve().parent == ROOT / PACKAGE
for _ in range(3):
    module.register()
    assert bpy.ops.renderview_pro.open_render_settings.get_rna_type()
    module.unregister()
    host = importlib.import_module(PACKAGE + '.render_settings._shared.floating')
    assert not host._windows and not host._canvases
    assert not bpy.app.timers.is_registered(host._maintain)
    assert host.on_load not in bpy.app.handlers.load_pre
    assert host.after_history not in bpy.app.handlers.undo_post
assert 'blender_toolbar' not in sys.modules
module.register()
rna = bpy.ops.renderview_pro.open_render_settings.get_rna_type()
assert rna.name == 'Render Settings'
assert {'CYCLES', 'BLENDER_EEVEE'} <= {item.identifier for item in rna.properties['engine'].enum_items}
settings = bpy.context.scene.renderview_pro_settings
assert settings.mode == 'SINGLE'
assert settings.separator == 'UNDERSCORE'
assert bpy.context.scene.render.image_settings.file_format == 'PNG'
settings.mode, settings.frames = 'CUSTOM', '1-4,5,8'
settings.separator = 'DOT'
bpy.context.scene.render.image_settings.file_format = 'OPEN_EXR'
settings.camera = bpy.context.scene.camera
camera_name = settings.camera.name
destination = ROOT / 'dist' / 'primary-scene-settings-test.blend'
destination.parent.mkdir(exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(destination))
settings.mode = 'ALL'
bpy.ops.wm.open_mainfile(filepath=str(destination), load_ui=False)
settings = bpy.context.scene.renderview_pro_settings
assert settings.mode == 'CUSTOM' and settings.frames == '1-4,5,8'
assert settings.camera.name == camera_name
assert settings.separator == 'DOT'
assert bpy.context.scene.render.image_settings.file_format == 'OPEN_EXR'
assert bpy.ops.renderview_pro.settings_use_png() == {'FINISHED'}
assert bpy.context.scene.render.image_settings.file_format == 'PNG'
output = importlib.import_module(PACKAGE + '.render_settings.output')
render = bpy.context.scene.render
for path, separator, expected in (('//shot.png', '_', 'shot_0007.png'),
        ('//shot_####.png', '.', 'shot.0007.png'),
        ('//shot_##_beauty.png', '_', 'shot_07_beauty.png'),
        ('//shot_', '', 'shot0007.png')):
    render.filepath = output.sequence_template(path, render.file_extension, separator)
    assert render.frame_path(frame=7).endswith(expected), render.frame_path(frame=7)
module.unregister()
assert not hasattr(bpy.types.Scene, 'renderview_pro_settings')
print('INDEPENDENT_RUNTIME_PASSED', PACKAGE, bpy.app.version_string)
