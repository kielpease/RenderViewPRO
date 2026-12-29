"""Verify viewer window size and zoom are stored independently per scene."""
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from renderview_pro.window_size import ViewerSize, _SCENE_LAYOUT_KEY

first = bpy.context.scene
first.pop(_SCENE_LAYOUT_KEY, None)
first.render.resolution_x = 1280
first.render.resolution_y = 720
first.render.resolution_percentage = 50
layout = ViewerSize()
assert layout.use_scene(first)
assert layout.pending_zoom == 100.0
assert layout.pending_default_frame == (640, 360)

second = bpy.data.scenes.new('Scene with saved viewer layout')
second[_SCENE_LAYOUT_KEY] = {'size': [1440, 920], 'position': [120, 80], 'zoom': 66.7}
assert layout.use_scene(second)
assert layout.settings == {'size': [1440, 920], 'position': [120, 80], 'zoom': 66.7}
assert layout.pending_zoom == 66.7
assert layout.pending_default_frame is None

assert layout.use_scene(first)
assert layout.pending_zoom == 100.0
assert layout.pending_default_frame == (640, 360)

second[_SCENE_LAYOUT_KEY] = {'size': [640, 480], 'zoom': 0.5}
assert layout.use_scene(second)
assert layout.pending_zoom == 50.0
layout.use_scene(first)
second[_SCENE_LAYOUT_KEY] = {'size': [640, 480], 'zoom': 1.0, 'zoom_unit': 'PERCENT'}
assert layout.use_scene(second)
assert layout.pending_zoom == 1.0

bpy.data.scenes.remove(second)
print(f'PASS Blender {bpy.app.version_string} per-scene viewer layout defaults and restoration')
