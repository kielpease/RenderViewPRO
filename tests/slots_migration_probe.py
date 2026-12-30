"""Unsaved-library migration, rollback and project-path isolation."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
import sys
import bpy
import json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots, image_info

output = ROOT / 'dist' / ('slots-migration-' + uuid4().hex[:8])
output.mkdir()
slots._settings_path = lambda: output / 'ui.json'
viewer.register()
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
image = bpy.data.images.load(str(ROOT / 'tests/images/hdr-patches.exr'))
image_info.imported(image,Path(image.filepath))
viewer._opened_image = image
image[image_info.NOTE] = 'unsaved note'
original = Path(image.filepath).read_bytes()
entry,added = slots.keep(bpy.context)
assert added
temporary = slots._store
assert slots._temporary is not None
pass_dir = temporary.pass_path(entry)
pass_dir.mkdir()
(pass_dir / 'pass-0000.exr').write_bytes(b'disposable pass asset')
(pass_dir / 'manifest.json').write_text(json.dumps({'version':1,'primary_layer':'ViewLayer',
    'outputs':[{'layer':'ViewLayer','name':'Depth','kind':'VALUE','file':'pass-0000.exr'}],'stale':[]}))
entry['pass_storage'] = 1
temporary.commit(temporary.data)
target = output / 'project' / 'scene.blend'
target.parent.mkdir()
bpy.ops.wm.save_as_mainfile(filepath=str(target))
copy_original = slots.copyfileobj
def fail_on_pass(input_file, output_file):
    if '.passes' in str(input_file.name):
        raise OSError('simulated migration pass-copy failure')
    return copy_original(input_file, output_file)
with patch('renderview_pro.slots.copyfileobj',side_effect=fail_on_pass):
    assert slots.ensure() is temporary
assert 'simulated migration pass-copy' in slots.error
destination = target.parent / 'RenderViewPRO' / target.name
assert not (destination / 'index.json').exists()
assert not list(destination.glob('*.exr'))
assert not list(destination.glob('*.passes'))
assert temporary.path(entry).read_bytes() == original
assert (temporary.pass_path(entry) / 'pass-0000.exr').read_bytes() == b'disposable pass asset'
slots._project = None  # retry after the underlying storage error is resolved
store = slots.ensure()
assert store is not temporary and store.root == destination
assert store.data['slots'][0]['id'] == entry['id']
assert store.path(entry).read_bytes() == original
assert (store.pass_path(entry) / 'pass-0000.exr').read_bytes() == b'disposable pass asset'
assert store.data['slots'][0]['note'] == 'unsaved note'
assert (destination / 'index.json').exists()
with patch.object(slots,'_preferences',return_value=SimpleNamespace(slot_storage_directory=str(output / 'override'))):
    first = slots.root_path()
    alternate = output / 'other-project' / 'scene.blend'
    alternate.parent.mkdir()
    bpy.ops.wm.save_as_mainfile(filepath=str(alternate))
    second = slots.root_path()
    assert first != second, 'Same-name projects share an override library'
viewer.unregister()
assert (destination / 'index.json').exists(), 'Disabling removed durable slots'
print(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup; unsaved original/notes, failed migration retains source and rolls back destination, retry commits all assets, first-save project storage, same-name project isolation and disable preservation; EXR fixture, no render')
