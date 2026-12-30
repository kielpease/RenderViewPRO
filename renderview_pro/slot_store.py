"""Durable, versioned kept-image index; immutable UUID image filenames."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from shutil import copyfileobj, rmtree
from tempfile import mkdtemp, mkstemp
from uuid import UUID, uuid4

SUPPORTED_IMAGE_EXTENSIONS = {'.png', '.exr', '.jpg', '.jpeg', '.webp', '.tif', '.tiff'}


class FullError(ValueError):
    pass


def atomic_json(path, value):
    handle, temporary = mkstemp(prefix='.index-', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(handle, 'w', encoding='utf-8') as stream:
            json.dump(value, stream, indent=2, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


class SlotStore:
    def __init__(self, root):
        self.root = Path(root)
        self.data = {'version': 1, 'slots': [], 'reference': None}
        self.load()

    @contextmanager
    def locked(self):
        self.root.mkdir(parents=True, exist_ok=True)
        lock = self.root / '.write-lock'
        try:
            handle = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError as error:
            raise OSError('The slot library is being written by another Blender instance') from error
        try:
            os.close(handle)
            self.load()
            yield
        finally:
            lock.unlink(missing_ok=True)

    def load(self):
        path = self.root / 'index.json'
        if not path.exists():
            return
        data = json.loads(path.read_text(encoding='utf-8'))
        if data.get('version') != 1 or not isinstance(data.get('slots'), list) or len(data['slots']) > 8:
            raise ValueError('Unsupported or invalid slot index; the library was left untouched')
        ids = set()
        for entry in data['slots']:
            identity = entry['id']
            if str(UUID(identity)) != identity or identity in ids:
                raise ValueError('Invalid slot identity')
            ids.add(identity)
            if entry['extension'] not in SUPPORTED_IMAGE_EXTENSIONS or not isinstance(entry['revision'], str):
                raise ValueError('Invalid slot image')
            if not isinstance(entry['metadata'], dict) or not isinstance(entry['note'], str):
                raise ValueError('Invalid slot metadata')
            if (not isinstance(entry.get('name'),str) or not isinstance(entry.get('color_space'),str)
                    or not isinstance(entry.get('view_as_render'),bool)
                    or not isinstance(entry.get('locked'),bool)
                    or entry.get('pass_storage', 0) not in {0, 1}
                    or any(not isinstance(k,str) or not isinstance(v,str) for k,v in entry['metadata'].items())):
                raise ValueError('Invalid slot fields')
        if data.get('reference') is not None and data['reference'] not in ids:
            raise ValueError('Invalid reference slot')
        self.data = data

    def path(self, entry):
        return self.root / (entry['id'] + entry['extension'])

    def thumb(self, entry, state=''):
        return self.root / (entry['id'] + state + '.thumb.png')

    def pass_path(self, entry):
        return self.root / (entry['id'] + '.passes')

    def commit(self, data):
        # Keep a previous valid index for manual recovery. Never silently reset
        # a corrupt index or delete original assets during a slot transaction.
        if (self.root / 'index.json').exists():
            atomic_json(self.root / 'index.previous.json', self.data)
        atomic_json(self.root / 'index.json', data)
        self.data = data

    def keep(self, source, revision, metadata, note, make_thumbnails, *, replace_oldest=False,
             expected_victim=None, assign_reference=True, write_passes=None):
        source = Path(source)
        extension = source.suffix.lower()
        if extension not in SUPPORTED_IMAGE_EXTENSIONS or not source.is_file():
            raise ValueError('Keep requires an available supported image original')
        with self.locked():
            for entry in self.data['slots']:
                if entry['revision'] == revision:
                    return entry, False
            entries = self.data['slots']
            if len(entries) == 8:
                if not replace_oldest:
                    raise FullError('All eight slots are occupied')
                victim = next((e for e in reversed(entries) if not e.get('locked', False)), None)
                if victim is None:
                    raise FullError('All eight slots are locked')
                if expected_victim is not None and victim['id'] != expected_victim:
                    raise FullError('Slots changed while confirming; try Keep again')
                entries = [e for e in entries if e['id'] != victim['id']]
            reference=self.data['reference']
            if not assign_reference and reference and not any(e['id']==reference for e in entries):
                raise FullError('Cannot replace reference B while preserving it')
            entry = {'id': str(uuid4()), 'revision': revision, 'extension': extension,
                     'metadata': {k:v for k,v in metadata.items() if not k.startswith('_')}, 'note': note, 'locked': False,
                     'name': metadata.get('Scene') or metadata.get('Source', source.stem).replace('\\', '/').split('/')[-1],
                     'view_as_render': bool(metadata.get('_view_as_render', False)),
                     'color_space': metadata.get('_color_space', 'sRGB'), 'pass_storage': 0}
            target = self.path(entry)
            stored_passes = self.pass_path(entry)
            created = [target] + [self.thumb(entry,s) for s in ('','-selected','-b','-selected-b')]
            if any(path.exists() for path in created) or stored_passes.exists():
                raise ValueError('Slot asset identity already exists; no files were changed')
            owns_target = False
            owns_passes = False
            pass_stage = None
            try:
                with source.open('rb') as inp, target.open('xb') as out:
                    owns_target = True
                    copyfileobj(inp, out)
                    out.flush()
                    os.fsync(out.fileno())
                make_thumbnails(entry)
                if write_passes is not None:
                    pass_stage = Path(mkdtemp(prefix='.passes-', dir=self.root))
                    entry['pass_storage'] = 1 if write_passes(pass_stage) else 0
                    if entry['pass_storage']:
                        os.replace(pass_stage, stored_passes)
                        pass_stage = None
                        owns_passes = True
                self.commit({'version': 1, 'slots': [entry, *entries], 'reference': entry['id'] if assign_reference else reference})
            except Exception:
                if owns_target:
                    for path in created:
                        path.unlink(missing_ok=True)
                if pass_stage is not None:
                    rmtree(pass_stage, ignore_errors=True)
                if owns_passes:
                    rmtree(stored_passes, ignore_errors=True)
                raise
            return entry, True

    def update(self, identity, **changes):
        if not set(changes) <= {'note', 'name', 'locked'}:
            raise ValueError('Unsupported slot change')
        with self.locked():
            entries = [dict(e) for e in self.data['slots']]
            entry = next((e for e in entries if e['id'] == identity),None)
            if entry is None:
                raise ValueError('Slot is no longer available')
            entry.update(changes)
            self.commit({**self.data, 'slots': entries})

    def reference(self, identity):
        with self.locked():
            if not any(e['id'] == identity for e in self.data['slots']):
                raise ValueError('Slot is no longer available')
            self.commit({**self.data, 'reference': identity})

    def remove(self, identity):
        with self.locked():
            entry = next((e for e in self.data['slots'] if e['id'] == identity),None)
            if entry is None:
                raise ValueError('Slot is no longer available')
            if entry.get('locked'):
                raise ValueError('Unlock this slot before removing it')
            entries = [e for e in self.data['slots'] if e['id'] != identity]
            reference = self.data['reference']
            if reference == identity:
                reference = entries[0]['id'] if entries else None
            self.commit({**self.data, 'slots': entries, 'reference': reference})
            # Retain immutable assets for previous-index recovery. Storage
            # cleanup is deliberately separate from removing a visible slot.
