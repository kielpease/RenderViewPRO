"""Confirmed recovery pruning protects both indices, unknown files and races."""
from pathlib import Path
from uuid import uuid4
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from renderview_pro.slot_store import SlotStore

root = ROOT / 'dist' / ('cleanup-' + uuid4().hex[:8])
root.mkdir()
store = SlotStore(root)
source = root / 'source.exr'
source.write_bytes(b'disposable original')
def thumbnails(entry):
    store.thumb(entry).write_bytes(b'disposable thumb')
def passes(folder):
    (folder / 'manifest.json').write_text('{}')
    (folder / 'pass-0000.exr').write_bytes(b'disposable pass')
    return True

a, _ = store.keep(source, 'a', {}, '', thumbnails, write_passes=passes)
b, _ = store.keep(source, 'b', {}, '', thumbnails, write_passes=passes)
store.remove(a['id'])
assert store.cleanup_plan()['assets'] == [], 'Previous index must protect removed A'
store.update(b['id'], note='advance previous snapshot')
assert not store.cleanup_plan([store.path(a)])['assets'], 'Loaded originals must protect their whole asset bundle'
assert not store.cleanup_plan([store.pass_path(a) / 'pass-0000.exr'])['assets'], 'Loaded pass images must protect their bundle'
unknown = root / 'user-note.txt'
unknown.write_text('retain me')
# An unreferenced managed directory with unknown contents must also survive.
foreign = root / (str(uuid4()) + '.passes')
foreign.mkdir()
(foreign / 'user-note.txt').write_text('retain me too')
plan = store.cleanup_plan()
assert len(plan['assets']) == 3 and plan['bytes'] > 0
current = (root / 'index.json').read_bytes()
previous = (root / 'index.previous.json').read_bytes()
# A changed index invalidates the confirmation before deleting any file.
store.update(b['id'], name='B')
try:
    store.cleanup_recovery(plan['token'])
    raise AssertionError('Stale cleanup confirmation accepted')
except ValueError:
    assert store.path(a).exists()
plan = store.cleanup_plan()
current = (root / 'index.json').read_bytes()
previous = (root / 'index.previous.json').read_bytes()
result = store.cleanup_recovery(plan['token'])
assert result['removed'] == 3 and not result['errors']
assert not store.path(a).exists() and not store.pass_path(a).exists()
assert store.path(b).exists() and store.pass_path(b).exists()
assert unknown.exists() and foreign.exists() and source.exists()
assert (root / 'index.json').read_bytes() == current
assert (root / 'index.previous.json').read_bytes() == previous
assert not store.cleanup_plan()['assets']
# Corrupt recovery metadata blocks cleanup, preserving all assets.
(root / 'index.previous.json').write_text('{"invalid":true}')
try:
    store.cleanup_plan()
    raise AssertionError('Corrupt previous index accepted')
except ValueError:
    assert store.path(b).exists()
print('PASS: confirmed managed-only cleanup; current/previous protection; stale preview rejection; unknown files retained; indices unchanged; corrupt recovery blocks deletion')
