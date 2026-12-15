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
print(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; slot order, UUID original bytes, deduplication, thumbnail/copy/index failure rollback, explicit capacity replacement, locks, persistent notes/name, recovery assets, writer exclusion and corrupt-index protection')
