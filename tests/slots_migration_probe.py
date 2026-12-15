"""Unsaved-library migration, rollback and project-path isolation."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
import sys
import bpy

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
target = output / 'project' / 'scene.blend'
target.parent.mkdir()
bpy.ops.wm.save_as_mainfile(filepath=str(target))
with patch('renderview_pro.slots.copyfileobj',side_effect=OSError('simulated migration copy failure')):
    assert slots.ensure() is temporary
assert 'simulated migration' in slots.error
destination = target.parent / 'RenderViewPRO' / target.name
assert not (destination / 'index.json').exists()
assert not list(destination.glob('*.exr'))
assert temporary.path(entry).read_bytes() == original
slots._project = None  # retry after the underlying storage error is resolved
store = slots.ensure()
assert store is not temporary and store.root == destination
assert store.data['slots'][0]['id'] == entry['id']
assert store.path(entry).read_bytes() == original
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
