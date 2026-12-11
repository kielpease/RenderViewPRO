"""Run with --background --factory-startup --python-exit-code 1."""
import bpy
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from tests.exr_header import exr_parts

assert bpy.app.background
viewer.register()
assert not bpy.ops.renderview_pro.open.poll()
viewer.unregister()
scene = bpy.context.scene
scene.render.resolution_x = 64
scene.render.resolution_y = 48
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.cycles.samples = 1
scene.cycles.device = 'CPU'
scene.view_layers[0].use_pass_z = True
scene.view_layers.new("Second Layer")
scene.render.image_settings.file_format = 'OPEN_EXR'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.image_settings.color_depth = '32'
engine = sys.argv[-1] if '--' in sys.argv else 'CYCLES'
scene.render.engine = engine
events = []
BORDER_X = (0.20, 0.78)
BORDER_Y = (0.19, 0.81)


def record(stage):
    def handler(_scene):
        image = bpy.data.images.get("Render Result")
        events.append((stage, tuple(image.size), len(image.pixels)))
    return handler


for stage in ('render_init', 'render_pre', 'render_post', 'render_complete', 'render_cancel'):
    getattr(bpy.app.handlers, stage).append(record(stage))

with TemporaryDirectory() as directory:
    windows = len(bpy.context.window_manager.windows)
    left, right = (int(value * scene.render.resolution_x) for value in BORDER_X)
    bottom, top = (int(value * scene.render.resolution_y) for value in BORDER_Y)
    buffers = {}
    for name, border, crop, expected in (
        ("full", False, False, (64, 48)),
        ("border", True, False, (64, 48)),
        ("crop", True, True, (right - left, top - bottom)),
    ):
        render = scene.render
        render.use_border = border
        render.use_crop_to_border = crop
        render.border_min_x, render.border_max_x = BORDER_X
        render.border_min_y, render.border_max_y = BORDER_Y
        assert bpy.ops.render.render() == {'FINISHED'}
        result = bpy.data.images["Render Result"]
        output = str(Path(directory) / (name + ".exr"))
        result.save_render(output, scene=scene)
        image = bpy.data.images.load(output)
        assert tuple(image.size) == expected
        assert image.is_float and image.channels == 4
        alpha = image.pixels[3::4]
        assert min(alpha) == 0 and max(alpha) == 1
        buffers[name] = tuple(image.pixels)
        print("M0", name, expected, "float RGBA alpha", (min(alpha), max(alpha)), flush=True)
        bpy.data.images.remove(image)
    assert len(bpy.context.window_manager.windows) == windows
    width = scene.render.resolution_x
    border_pixels = buffers["border"]
    embedded_crop = tuple(
        value for y in range(bottom, top)
        for value in border_pixels[4 * (y * width + left):4 * (y * width + right)]
    )
    max_delta = max(abs(a - b) for a, b in zip(embedded_crop, buffers["crop"], strict=True))
    assert max_delta == 0, max_delta
    assert all(
        border_pixels[4 * (y * width + x) + 3] == 0
        for y in range(scene.render.resolution_y) for x in range(width)
        if not (left <= x < right and bottom <= y < top)
    )
    print("M0 crop placement, bottom-left origin", (left, bottom), "RGBA delta", max_delta, flush=True)

    def export_pixels(name):
        path = str(Path(directory) / name)
        result.save_render(path, scene=scene)
        exported = bpy.data.images.load(path)
        pixels = tuple(exported.pixels)
        bpy.data.images.remove(exported)
        return pixels

    scene.view_settings.exposure = 2
    assert export_pixels("exposed.exr") == buffers["crop"]
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.color_depth = '8'
    exposed_png = export_pixels("exposed.png")
    scene.view_settings.exposure = 0
    base_png = export_pixels("base.png")
    assert exposed_png != base_png
    assert exposed_png[3::4] == base_png[3::4]
    print("M0 exposure changes PNG RGB and leaves PNG alpha and float EXR intact", flush=True)

    scene.render.image_settings.file_format = 'OPEN_EXR'
    scene.render.image_settings.color_depth = '32'
    scene.render.image_settings.use_exr_interleave = True
    output = Path(directory) / "layers.exr"
    result.save_render(str(output), scene=scene)
    print("M0 save_render EXR interleave parts", exr_parts(output), flush=True)
    scene.render.image_settings.use_exr_interleave = False
    output = Path(directory) / "direct.exr"
    scene.render.filepath = str(output)
    assert bpy.ops.render.render(write_still=True) == {'FINISHED'}
    print("M0 write_still EXR parts", exr_parts(output), flush=True)

print("M0 RESULT", json.dumps({"version": bpy.app.version_string, "engine": engine, "events": events}), flush=True)
