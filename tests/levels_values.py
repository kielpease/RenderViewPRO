"""Levels formula, signed/HDR/alpha behavior, OCIO byte input and untouched source."""
from pathlib import Path
import sys

import bpy
import numpy as np
import PyOpenColorIO as ocio

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from renderview_pro import levels_adjustments as tone

settings = {**tone.DEFAULT, 'enabled': True, 'exposure': 1, 'black': .25, 'white': 1.25, 'gamma': 2}
rgba = np.array([[.25, 1, -.25, .5], [4, .5, .1, 0]], dtype=np.float32)
original = rgba.copy()
result = tone.transform(rgba, settings)
expected_rgb = np.sign(rgba[:, :3] * 2 - .25) * np.sqrt(np.abs(rgba[:, :3] * 2 - .25))
assert np.allclose(result[:, :3], expected_rgb)
assert np.array_equal(result[:, 3], rgba[:, 3]) and np.array_equal(rgba, original)
assert result[1, 0] > 1 and result[0, 2] < 0
assert np.array_equal(tone.transform(rgba, tone.DEFAULT), rgba)

premul = np.array([[.1, .2, .3, .5], [4, 2, 1, 0]], dtype=np.float32)
copy = premul.copy()
result = tone.transform(premul, {**tone.DEFAULT, 'exposure': 1}, premultiplied=True)
assert np.allclose(result[0], [.2, .4, .6, .5])
assert np.array_equal(result[1], premul[1]) and np.array_equal(premul, copy)

single = np.array([[.5, .5, .5, 1]], dtype=np.float32)
copy = single.copy()
processor = ocio.GetCurrentConfig().getProcessor('sRGB', 'scene_linear').getDefaultCPUProcessor()
result = tone.transform(single, {**tone.DEFAULT, 'exposure': 1}, to_linear=processor)
assert np.allclose(result[0, :3], np.array(processor.applyRGB([.5, .5, .5])) * 2, atol=1e-6)
assert np.array_equal(single, copy), 'OCIO mutated the input array'

# Gamma is continuous at 1.0; brighten 0..1 and compress values above 1.
ramp = np.array([[v, v, v, 1] for v in (.01, .1, .5, 1, 2, 8)], dtype=np.float32)
g105 = tone.transform(ramp, {**tone.DEFAULT, 'gamma': 1.05})
g110 = tone.transform(ramp, {**tone.DEFAULT, 'gamma': 1.1})
assert np.all(g105[:3, :3] > ramp[:3, :3])
assert np.all(g110[:3, :3] > g105[:3, :3])
assert np.all(g105[4:, :3] < ramp[4:, :3])
# Increasing Black and White both darken 0..1, with different endpoints.
black = tone.transform(ramp, {**tone.DEFAULT, 'black': .01})
white = tone.transform(ramp, {**tone.DEFAULT, 'white': 1.01})
assert np.all(black[:3, :3] < ramp[:3, :3]) and np.all(white[:3, :3] < ramp[:3, :3])
assert np.array_equal(black[3, :3], ramp[3, :3])  # White stays anchored at 1.
assert np.all(white[3, :3] < 1) and not np.allclose(black, white)

for invalid in ({'white': 0}, {'gamma': 0}, {'exposure': 33}, {'black': float('nan')}):
    previous = tone.recipe()
    try:
        tone.set_recipe(**invalid)
        raise AssertionError('Invalid recipe accepted')
    except ValueError:
        assert tone.recipe() == previous

image = bpy.data.images.new('Levels source reference', width=2, height=1, float_buffer=True)
try:
    image.pixels[:] = [.25, .5, 2, 1, .1, .2, .3, .5]
    before = list(image.pixels[:])
    tone.set_recipe(enabled=True, exposure=1)
    preview = tone.preview_for(image)
    assert preview != image and preview.get(tone.SOURCE) == image.name
    assert np.allclose(list(preview.pixels[:])[:3], [.5, 1, 4])
    assert list(image.pixels[:]) == before
    assert preview.pixels[7] == image.pixels[7]
    # A returned preview cannot be evicted while constructing another source.
    extra = []
    try:
        for index in range(3):
            item = bpy.data.images.new(f'Cache source {index}', width=1, height=1, float_buffer=True)
            item.pixels[:] = [.2, .3, .4, 1]
            extra.append(item)
            derived = tone.preview_for(item)
            assert derived != item and derived.pixels[0] > .2
    finally:
        for item in extra:
            bpy.data.images.remove(item)
    # Real material users must pin a stale preview even when its recipe changes.
    tone.set_recipe(exposure=1)
    pinned = tone.preview_for(image)
    material = bpy.data.materials.new('Disposable preview user')
    material.use_nodes = True
    texture = material.node_tree.nodes.new('ShaderNodeTexImage')
    texture.image = pinned
    tone.set_recipe(exposure=2)
    tone.preview_for(image)
    assert pinned.name in bpy.data.images, 'Pruning removed an actual datablock user'
    texture.image = None
    tone.prune()
    bpy.data.materials.remove(material)
    tone.set_recipe(exposure=1)
    tone.set_recipe(enabled=False)
    assert tone.preview_for(image) == image and tone.recipe()['exposure'] == 1
    tone.reset()
    assert tone.recipe() == tone.DEFAULT and tone.preview_for(image) == image
    tone.set_recipe(enabled=True, exposure=32, gamma=.01)
    assert tone.preview_for(image) == image and tone.failed(image)
    assert list(image.pixels[:]) == before
    assert tone.preview_for(image) == image, 'Failed previews must stay cached until settings/source change'
    tone.reset()
    image.colorspace_settings.name = 'Non-Color'
    tone.set_recipe(enabled=True, exposure=1)
    assert tone.preview_for(image) == image, 'Data images must be bypassed'
finally:
    tone.reset()
    tone.clear()
    bpy.data.images.remove(image)

print(f'PASS Blender {bpy.app.version_string}: Levels formula/order, signed HDR, alpha, OCIO conversion, atomic validation and untouched originals')
