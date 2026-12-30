"""Transaction/failure coverage for kept-image storage using disposable files."""
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
import json
import sys
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from renderview_pro.slot_store import SlotStore, FullError
from renderview_pro import render_passes, image_info

root = ROOT / 'dist' / ('slot-store-' + uuid4().hex[:8])
store = SlotStore(root)
source = ROOT / 'tests/images/hdr-patches.exr'
def thumbnails(entry):
    for state in ('','-selected','-b','-selected-b'):
        store.thumb(entry,state).write_bytes(b'disposable thumbnail')

first, added = store.keep(source,'revision-1',{'Scene':'First'},'note',thumbnails)
assert added and store.path(first).read_bytes() == source.read_bytes()
index = (root / 'index.json').read_bytes()
files = sorted(p.name for p in root.iterdir())
duplicate, added = store.keep(source,'revision-1',{},'',thumbnails)
assert not added and duplicate['id'] == first['id']
assert (root / 'index.json').read_bytes() == index
assert sorted(p.name for p in root.iterdir()) == files
with patch('renderview_pro.slot_store.uuid4',return_value=first['id']):
    try:
        store.keep(source,'colliding-revision',{},'',thumbnails)
    except ValueError:
        pass
    else:
        raise AssertionError('Colliding identity was overwritten')
assert store.path(first).read_bytes() == source.read_bytes()

for failure in ('thumbnail','index','copy'):
    index = (root / 'index.json').read_bytes()
    before = sorted(p.name for p in root.iterdir())
    try:
        if failure == 'thumbnail':
            store.keep(source,'bad',{},'',lambda e: (_ for _ in ()).throw(OSError('thumbnail failure')))
        else:
            target = 'renderview_pro.slot_store.atomic_json' if failure == 'index' else 'renderview_pro.slot_store.copyfileobj'
            with patch(target,side_effect=OSError('simulated failure')):
                store.keep(source,'bad',{},'',thumbnails)
    except OSError:
        pass
    else:
        raise AssertionError(failure)
    assert (root / 'index.json').read_bytes() == index
    assert sorted(p.name for p in root.iterdir()) == before
    assert len(SlotStore(root).data['slots']) == 1

for number in range(2,9):
    store.keep(source,f'revision-{number}',{'Scene':str(number)},'',thumbnails)
assert len(store.data['slots']) == 8
store.update(first['id'],locked=True)
index = (root / 'index.json').read_bytes()
try:
    store.keep(source,'revision-9',{},'',thumbnails)
except FullError:
    pass
else:
    raise AssertionError('Silent eviction')
assert (root / 'index.json').read_bytes() == index
new,_ = store.keep(source,'revision-9',{},'',thumbnails,replace_oldest=True)
assert first['id'] in [e['id'] for e in store.data['slots']]
assert 'revision-2' not in [e['revision'] for e in store.data['slots']]
assert store.data['reference'] == new['id']
index = (root / 'index.json').read_bytes()
try:
    store.keep(source,'stale-confirmation',{},'',thumbnails,replace_oldest=True,expected_victim=first['id'])
except FullError:
    pass
else:
    raise AssertionError('Changed eviction target was not re-confirmed')
assert (root / 'index.json').read_bytes() == index
for entry in list(store.data['slots']):
    store.update(entry['id'],locked=True)
index = (root / 'index.json').read_bytes()
try:
    store.keep(source,'revision-10',{},'',thumbnails,replace_oldest=True)
except FullError:
    pass
else:
    raise AssertionError('Evicted locked slot')
assert (root / 'index.json').read_bytes() == index
try:
    store.remove(first['id'])
except ValueError:
    pass
else:
    raise AssertionError('Removed locked slot')
store.update(new['id'],locked=False,note='persistent note',name='Renamed')
assert SlotStore(root).data['slots'][0]['note'] == 'persistent note'
store.remove(new['id'])
assert store.path(new).exists(), 'Recovery original removed'
(root / '.write-lock').write_text('other process')
try:
    store.reference(first['id'])
except OSError:
    pass
else:
    raise AssertionError('Concurrent writer ignored')
(root / '.write-lock').unlink()
previous = (root / 'index.previous.json').read_bytes()
(root / 'index.json').write_text('{broken')
try:
    SlotStore(root)
except ValueError:
    pass
else:
    raise AssertionError('Silently reset corrupt index')
assert (root / 'index.previous.json').read_bytes() == previous

pass_root = root.parent / (root.name + '-passes')
pass_store = SlotStore(pass_root)
def write_passes(directory):
    (directory / 'pass-0000.exr').write_bytes(b'disposable depth buffer')
    (directory / 'manifest.json').write_text(json.dumps({
        'version': 1, 'primary_layer': 'ViewLayer',
        'outputs': [{'layer': 'ViewLayer', 'name': 'Depth', 'kind': 'VALUE', 'file': 'pass-0000.exr'}],
        'stale': [],
    }))
    return True

pass_entry, added = pass_store.keep(source, 'pass-revision', {'Scene': 'Pass test'}, '', thumbnails,
                                    write_passes=write_passes)
assert added and pass_entry['pass_storage'] == 1
assert (pass_store.pass_path(pass_entry) / 'pass-0000.exr').read_bytes() == b'disposable depth buffer'
assert SlotStore(pass_root).data['slots'][0]['pass_storage'] == 1
pass_index = (pass_root / 'index.json').read_bytes()
def fail_passes(directory):
    (directory / 'partial.exr').write_bytes(b'partial')
    raise OSError('simulated pass-copy failure')
try:
    pass_store.keep(source, 'failed-pass-revision', {}, '', thumbnails, write_passes=fail_passes)
except OSError:
    pass
else:
    raise AssertionError('Pass storage failure was ignored')
assert (pass_root / 'index.json').read_bytes() == pass_index
assert len(pass_store.data['slots']) == 1
assert not list(pass_root.glob('.passes-*'))
assert [path.name for path in pass_root.glob('*.passes')] == [pass_store.pass_path(pass_entry).name]
pass_store.remove(pass_entry['id'])
assert (pass_store.pass_path(pass_entry) / 'pass-0000.exr').is_file(), 'Removing the visible slot deleted its recovery pass asset'

pass_image = bpy.data.images.new('Disposable Depth', width=2, height=2, alpha=True, float_buffer=True)
pass_image.pixels[:] = (1, 0, 0, 1, 2, 0, 0, 1, 3, 0, 0, 1, 4, 0, 0, 1)
pass_source = pass_root / 'depth.exr'
pass_image.filepath_raw, pass_image.file_format = str(pass_source), 'OPEN_EXR'
pass_image.save()
capture = render_passes.PassCapture(None)
capture.primary_layer = 'ViewLayer'
capture.outputs = [('ViewLayer', 'Depth', 'VALUE', str(pass_source))]
persisted = pass_root / 'roundtrip.passes'
persisted.mkdir()
assert capture.persist(persisted)
restored = render_passes.PassCapture.from_persisted(persisted)
combined = bpy.data.images.load(str(pass_source), check_existing=False)
image_info.attach(combined, {'Type': 'test render', 'Scene': 'Pass test'})
restored.select(0, combined)
assert restored.outputs[0][:3] == ('ViewLayer', 'Depth', 'VALUE')
assert tuple(restored.loaded[0][0].size) == (2, 2)
assert restored.displayed() is not restored.loaded[0][0]
restored.close()
assert (persisted / 'pass-0000.exr').is_file(), 'Closing the pass viewer deleted persisted slot data'
bpy.data.images.remove(combined)
bpy.data.images.remove(pass_image)
missing = persisted / 'pass-0000.exr'
missing.unlink()
recovered = render_passes.PassCapture.from_persisted(persisted)
assert not recovered.outputs and recovered.stale == [('ViewLayer', 'Depth', 'VALUE')]
recovered.close()
# At capacity, replacement removes the victim from the visible index but keeps
# its immutable assets for index recovery. The replacement pass bundle remains
# independently readable; report total fixture bytes for storage-cost tracking.
capacity_root = root.parent / (root.name + '-capacity-passes')
capacity_store = SlotStore(capacity_root)
capacity_entries = []
def capacity_thumbnails(entry):
    for state in ('', '-selected', '-b', '-selected-b'):
        capacity_store.thumb(entry, state).write_bytes(b'disposable thumbnail')
for number in range(8):
    entry, added = capacity_store.keep(
        source, f'capacity-{number}', {'Scene': f'Capacity {number}'}, '', capacity_thumbnails,
        write_passes=write_passes)
    assert added and entry['pass_storage'] == 1
    capacity_entries.append(entry)
victim = capacity_entries[0]
assert capacity_store.data['slots'][-1]['id'] == victim['id']
replacement, added = capacity_store.keep(
    source, 'capacity-replacement', {'Scene': 'Replacement'}, '', capacity_thumbnails,
    replace_oldest=True, expected_victim=victim['id'], write_passes=write_passes)
assert added and replacement['pass_storage'] == 1
assert len(capacity_store.data['slots']) == 8
assert victim['id'] not in {item['id'] for item in capacity_store.data['slots']}
assert capacity_store.pass_path(victim).joinpath('pass-0000.exr').is_file()
restored_replacement = render_passes.PassCapture.from_persisted(capacity_store.pass_path(replacement))
assert restored_replacement.outputs[0][1] == 'Depth'
restored_replacement.close()
retained_bytes = sum(path.stat().st_size for path in capacity_root.rglob('*') if path.is_file())
print(f'CAPACITY_STORAGE_BYTES={retained_bytes}')
print(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; slot order, UUID original bytes, deduplication, thumbnail/copy/index failure rollback, explicit capacity replacement, locks, persistent notes/name, recovery assets, writer exclusion and corrupt-index protection; auxiliary pass sidecar commit, partial-write rollback, capacity replacement and storage bytes')
