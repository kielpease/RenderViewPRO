"""Reopen only the disposable Levels fixture and verify derived assets were excluded."""
from pathlib import Path
import json
import sys

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from renderview_pro import levels_adjustments as tone

report = json.loads((ROOT / 'dist/levels-adjustments-validation.json').read_text())
assert report['result'].startswith('PASS'), 'Run the native Levels check first'
project = Path(report['project']).resolve()
assert project.is_relative_to((ROOT / 'dist').resolve()), 'Only disposable test projects may be opened'
bpy.context.preferences.use_preferences_save = False
bpy.ops.wm.open_mainfile(filepath=str(project), load_ui=False)
assert not any(image.get(tone.SOURCE) for image in bpy.data.images)
assert not any(image.name.startswith('RenderView PRO Levels Preview') for image in bpy.data.images)
assert bpy.data.images.get('Original A') and bpy.data.images.get('Original B')
assert tone.recipe() == tone.DEFAULT
print(f'PASS Blender {bpy.app.version_string}: saved project reopens with originals and no derived Levels assets/session recipe')
