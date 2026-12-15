"""Explicit overwrite and failure preservation using only disposable files."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
import sys
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from renderview_pro import image_export

output = ROOT / 'dist' / ('overwrite-' + uuid4().hex[:8])
output.mkdir()
source = ROOT / 'tests/images/hdr-patches.exr'
target = output / 'original.exr'
old = b'previous file contents'
target.write_bytes(old)
try:
    image_export.copy_new(source,target)
except FileExistsError:
    pass
else:
    raise AssertionError('Unapproved overwrite succeeded')
assert target.read_bytes() == old
image_export.copy_new(source,target,overwrite=True)
assert target.read_bytes() == source.read_bytes()
image_export.copy_new(target,target,overwrite=True)
assert target.read_bytes() == source.read_bytes()
target.write_bytes(old)
for operation in ('copyfileobj','os.replace'):
    with patch('renderview_pro.image_export.' + operation,side_effect=OSError('simulated write failure')):
        try:
            image_export.copy_new(source,target,overwrite=True)
        except OSError:
            pass
        else:
            raise AssertionError('Simulated failure not reported')
    assert target.read_bytes() == old
    assert not list(output.glob('.*.tmp'))

image = bpy.data.images.load(str(source))
png = output / 'converted.png'
png.write_bytes(old)
scene = bpy.context.scene
try:
    image_export.save_as(image,scene,png)
except FileExistsError:
    pass
else:
    raise AssertionError('Unapproved conversion overwrite succeeded')
assert png.read_bytes() == old
image_export.save_as(image,scene,png,overwrite=True)
assert png.read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
loaded = bpy.data.images.load(str(png))
assert tuple(loaded.size) == (64,64)
assert loaded.pixels[(63*64)*4+3] == 0
bpy.data.images.remove(loaded)
previous = png.read_bytes()
def fail_encode(*args,**kwargs):
    raise RuntimeError('simulated encoder failure')
keys = ('media_type','file_format','color_mode','color_depth','use_exr_interleave')
settings_before = tuple(getattr(scene.render.image_settings,k) for k in keys)
try:
    image_export.save_as(SimpleNamespace(use_view_as_render=True,save_render=fail_encode),scene,png,overwrite=True)
except RuntimeError:
    pass
else:
    raise AssertionError('Encoder failure not reported')
assert png.read_bytes() == previous
assert tuple(getattr(scene.render.image_settings,k) for k in keys) == settings_before
assert not list(output.glob('.*.tmp'))
print(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; explicit EXR/PNG replacement, same-path original copy, no unapproved overwrite, copy/replace/encoding failure preserves old file, alpha and scene settings retained')
