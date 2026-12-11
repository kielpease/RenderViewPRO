"""Validate source and OCIO colors against Blender's native PNG export."""
from pathlib import Path
import sys
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from renderview_pro import pixel_values as pixels

scene = bpy.context.scene
scene.display_settings.display_device = 'sRGB'
image = bpy.data.images.new('Float RGBA reference', width=4, height=1, alpha=True, float_buffer=True)
image.alpha_mode = 'PREMUL'
image.use_view_as_render = True
source = (0.18,0.18,0.18,1, 0.1,0.2,0.4,0.5, 4,0.01,-0.1,1, 0,0,0,0)
image.pixels[:] = source
image.update()
original_pixels = tuple(image.pixels[:])
settings = scene.render.image_settings
settings.media_type = 'IMAGE'
settings.file_format = 'PNG'
settings.color_mode = 'RGBA'
settings.color_depth = '8'
evidence = []
for view, look, exposure, gamma in (
    ('Standard','None',0,1), ('AgX','None',0,1),
    ('AgX','AgX - Medium High Contrast',2,1), ('AgX','None',-1,1.5),
    ('Standard','None',2,0.8), ('Raw','None',2,1.5),
    ('Filmic','Medium High Contrast',0,1), ('ACES 2.0','None',1,1),
):
    scene.view_settings.view_transform = view
    scene.view_settings.look = look
    scene.view_settings.exposure = exposure
    scene.view_settings.gamma = gamma
    path = ROOT / 'dist' / f'pixel-reference-{view}-{exposure}-{gamma}.png'
    image.save_render(str(path), scene=scene)
    exported = bpy.data.images.load(str(path), check_existing=False)
    for x in range(3):
        raw = pixels.read_pixel(image, x, 0)
        display, reason = pixels.display_rgba(image, scene, raw)
        assert display is not None, reason
        actual = pixels.read_pixel(exported, x, 0)
        expected = tuple(max(0,min(1,v)) for v in display)
        delta = max(abs(a-b) for a,b in zip(actual, expected))
        assert delta < 2.5/255, (view,look,exposure,gamma,x,display,actual,delta)
    evidence.append((view,look,exposure,gamma))
    bpy.data.images.remove(exported)
assert tuple(image.pixels[:]) == original_pixels
assert pixels.read_pixel(image, 2, 0)[0] == 4
assert pixels.display_rgba(image, scene, pixels.read_pixel(image,3,0))[0] == (0,0,0,0)
assert pixels.read_pixel(image, -1, 0) is None
assert pixels.read_pixel(image, 4, 0) is None
assert pixels.hex_rgba((0, 0.5, 2, 0.5)) == '#0080FF80'
scene.view_settings.use_curve_mapping = True
assert pixels.display_rgba(image, scene, pixels.read_pixel(image,0,0))[0] is None
scene.view_settings.use_curve_mapping = False
# The 8-bit PNG buffer is encoded sRGB. With render-view disabled, display
# values must match its stored RGB despite the scene's exposure/gamma settings.
byte_image = bpy.data.images.load(str(path), check_existing=False)
assert not byte_image.is_float
raw = pixels.read_pixel(byte_image,0,0)
display, reason = pixels.display_rgba(byte_image, scene, raw)
assert display is not None, reason
assert max(abs(a-b) for a,b in zip(raw,display)) < 1/255
bpy.data.images.remove(byte_image)
image.colorspace_settings.name = 'Non-Color'
assert pixels.display_rgba(image, scene, pixels.read_pixel(image,0,0))[0] is None
print('PASS', bpy.app.version_string, bpy.app.build_hash, 'float/premultiplied HDR source; native PNG display parity', evidence)
