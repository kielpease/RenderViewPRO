"""Reference histogram counts, HDR range, alpha/non-finite rules and sample cap."""
from pathlib import Path
import sys

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from renderview_pro import histogram

values = np.array([
    [0, .5, 1, 1], [1, 0, .5, 1], [-.25, 4, 2, 1],
    [100, 100, 100, 0], [np.nan, np.inf, .25, 1],
], dtype=np.float32)
original = values.copy()
rgb = histogram.calculate(values, bins=4)
assert rgb['range'] == (-.25, 4.0)
assert tuple(int(c.sum()) for c in rgb['counts']) == (3, 3, 4)
assert rgb['visible'] == 4 and rgb['samples'] == 5
assert rgb['below'] == rgb['above'] == 0

red = histogram.calculate(values, 'R', False, bins=4)
assert red['range'] == (0, 1)
assert red['counts'][0].tolist() == [1, 0, 0, 1]
assert red['below'] == 1 and red['above'] == 0
green = histogram.calculate(values, 'G', False, bins=4)
assert green['counts'][0].tolist() == [1, 0, 1, 0]
assert green['above'] == 1
alpha = histogram.calculate(values, 'A', bins=4)
assert alpha['range'] == (0, 1) and alpha['counts'][0].tolist() == [1, 0, 0, 4]
assert np.array_equal(values, original, equal_nan=True)

transparent = np.array([[4, 3, 2, 0]], dtype=np.float32)
assert histogram.calculate(transparent)['peak'] == 0
assert histogram.calculate(transparent, 'A')['peak'] == 1

image = bpy.data.images.new('Histogram reference buffer', width=32, height=12, float_buffer=True)
try:
    pixels = np.tile(np.array([.25, .5, 2, 1], dtype=np.float32), (32 * 12, 1))
    image.pixels.foreach_set(pixels.ravel())
    sampled, total = histogram.read_samples(image, limit=16)
    assert total == 384 and 0 < len(sampled) <= 16
    assert np.all(sampled == pixels[0])
    full, total = histogram.read_samples(image, limit=512)
    assert np.array_equal(full, pixels)
    assert histogram.calculate(sampled)['range'] == (0, 2)
    assert histogram.calculate(full, 'B', False)['above'] == total
finally:
    bpy.data.images.remove(image)

print(f'PASS Blender {bpy.app.version_string}: reference RGB/channel/alpha/HDR/non-finite counts and bounded native buffer sampling')
