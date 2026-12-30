"""Encoder quality/lossless switches and scene-setting restoration."""
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
import sys
import bpy
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from renderview_pro import image_export
root = ROOT / 'dist' / ('quality-' + uuid4().hex[:8])
root.mkdir()
image = bpy.data.images.new('Quality fixture', width=128, height=128, alpha=True, float_buffer=True)
image.pixels[:] = [((i * 17) % 97) / 97 for i in range(128 * 128 * 4)]
settings = bpy.context.scene.render.image_settings
before = settings.quality
for lossless in (False, True):
    options = {'jpeg_quality': 95, 'webp_lossless': lossless, 'webp_quality': 65}
    path = root / ('lossless.webp' if lossless else 'lossy.webp')
    with patch.object(image_export, 'encoding_options', return_value=options):
        image_export.save_as(image, bpy.context.scene, path)
    data = path.read_bytes()
    assert (b'VP8L' in data) if lossless else (b'VP8 ' in data), 'WebP mode did not reach the native encoder'
    assert settings.quality == before
for quality in (20, 95):
    path = root / f'q{quality}.jpg'
    with patch.object(image_export, 'encoding_options', return_value={'jpeg_quality': quality}):
        image_export.save_as(image, bpy.context.scene, path)
    assert settings.quality == before
assert (root / 'q95.jpg').stat().st_size > (root / 'q20.jpg').stat().st_size
bpy.data.images.remove(image)
print('PASS: JPEG quality reaches encoder; WebP lossy/lossless RIFF modes verified; scene quality restored')
