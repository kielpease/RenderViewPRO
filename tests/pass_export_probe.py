"""Probe explicit EXR pass export in a disposable Blender scene."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.exr_header import exr_parts

scene = bpy.context.scene
scene.render.engine = sys.argv[-1] if '--' in sys.argv else 'CYCLES'
scene.render.resolution_x = scene.render.resolution_y = 64
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.cycles.device = 'CPU'
scene.cycles.samples = 1
scene.view_layers[0].use_pass_z = True
second = scene.view_layers.new("Second Layer")
second.use_pass_z = True
tree = bpy.data.node_groups.new("M0 Pass Export", 'CompositorNodeTree')
scene.compositing_node_group = tree
scene.render.use_compositing = True

with TemporaryDirectory() as directory:
    for layer, label in ((scene.view_layers[0], "primary"), (second, "secondary")):
        source = tree.nodes.new('CompositorNodeRLayers')
        source.layer = layer.name
        for socket, kind, name in (('Image', 'RGBA', 'combined'), ('Depth', 'FLOAT', 'depth')):
            output = tree.nodes.new('CompositorNodeOutputFile')
            output.directory = directory
            output.file_name = f"{label}_{name}"
            output.format.file_format = 'OPEN_EXR_MULTILAYER'
            output.format.color_depth = '32'
            output.file_output_items.new(kind, name)
            tree.links.new(source.outputs[socket], output.inputs[name])
    assert bpy.ops.render.render() == {'FINISHED'}
    for label in ("primary", "secondary"):
        for name in ("combined", "depth"):
            files = list(Path(directory).glob(f"{label}_{name}*.exr"))
            assert len(files) == 1, (label, name, list(Path(directory).iterdir()))
            parts = exr_parts(files[0])
            channels = [channel for _, part in parts for channel in part]
            expected = {'R', 'G', 'B', 'A'} if name == "combined" else {'V'}
            actual = {channel.rsplit('.', 1)[-1] for channel, _ in channels}
            assert actual == expected and all(kind == 2 for _, kind in channels), parts
            print("PASS", label, name, parts, flush=True)
