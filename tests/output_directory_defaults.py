"""Actual Blender path defaults, first save/Save As, and custom-path preservation."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import os
import sys

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro.render_settings import output_paths, rendering
from renderview_pro.render_settings.output import sequence_template

bpy.context.preferences.use_preferences_save = False
viewer.register()
try:
    with TemporaryDirectory(dir=ROOT / 'dist', prefix='output-defaults-') as directory:
        root = Path(directory)
        central = root / 'user-data' / 'Blender' / 'RenderViewPRO' / 'Renders' / 'Unsaved'
        scene = bpy.context.scene
        print('Installed factory output:', repr(scene.render.filepath),
              'RNA default:', repr(scene.render.bl_rna.properties['filepath'].default))
        assert not bpy.data.filepath
        with patch.object(output_paths, 'user_output_root', return_value=central):
            target = output_paths.initialize(scene)
            assert Path(target) == central and not central.exists()
            assert output_paths.initialize(scene) == target
            folder = root / 'project-a'
            folder.mkdir()
            bpy.ops.wm.save_as_mainfile(filepath=str(folder / 'project.blend'))
            assert scene.render.filepath == '//'
            assert Path(bpy.path.abspath(scene.render.filepath)).resolve() == folder.resolve()
            scene.render.filepath = str(Path(os.environ['ProgramFiles']) / 'Blender' / 'tmp') + '\\'
            assert output_paths.initialize(scene) == '//', 'Legacy absolute install temp must migrate'
            assert Path(output_paths.directory(scene)).resolve() == folder.resolve()
            scene.render.filepath = str(Path(bpy.app.binary_path).parent / 'tmp') + '\\'
            assert output_paths.initialize(scene) == '//'
            # Native sequence naming resolves into the project folder.
            scene.render.filepath = sequence_template(scene.render.filepath, scene.render.file_extension)
            image_path = Path(scene.render.frame_path(frame=7))
            assert image_path.parent.resolve() == folder.resolve()
            assert image_path.name.startswith('render_0007')
            image = bpy.data.images.new('Output default write fixture', width=8, height=8)
            image.save_render(str(image_path), scene=scene)
            assert image_path.is_file()
            bpy.data.images.remove(image)
            scene.render.filepath = '//'
            other = root / 'project-b'
            other.mkdir()
            bpy.ops.wm.save_as_mainfile(filepath=str(other / 'renamed.blend'))
            assert scene.render.filepath == '//'
            assert Path(bpy.path.abspath(scene.render.filepath)).resolve() == other.resolve()
            custom = str(root / 'custom' / 'beauty_####')
            scene.render.filepath = custom
            assert output_paths.initialize(scene) == custom
            assert Path(output_paths.directory(scene)) == root / 'custom'
            assert not scene.renderview_pro_settings.auto_output_directory
            bpy.ops.wm.save_as_mainfile(filepath=str(folder / 'custom.blend'))
            assert scene.render.filepath == custom
            scene.render.filepath = ''
            assert output_paths.initialize(scene) == '//'
            fresh = bpy.data.scenes.new('Fresh scene')
            assert output_paths.initialize(fresh) == '//'
            bpy.data.scenes.remove(fresh)
        report = {'result': 'PASS', 'build': bpy.app.version_string,
                  'hash': bpy.app.build_hash.decode(),
                  'checks': 'unsaved central path; first save; project-relative Save As; custom path preserved; blank/fresh defaults; native sequence write'}
        (ROOT / 'dist/output-defaults-088.json').write_text(json.dumps(report, indent=2))
        print(report)
finally:
    viewer.unregister()
