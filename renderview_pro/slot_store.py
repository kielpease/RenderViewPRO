"""Durable, versioned kept-image index; immutable UUID image filenames."""
from contextlib import contextmanager
import json
import os
import re
from hashlib import sha256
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
        self.data = self.validate_index(json.loads(path.read_text(encoding='utf-8')))

    @staticmethod
    def validate_index(data):
        if not isinstance(data, dict):
            raise ValueError('Invalid slot index')
        if data.get('version') != 1 or not isinstance(data.get('slots'), list) or len(data['slots']) > 8:
            raise ValueError('Unsupported or invalid slot index; the library was left untouched')
        ids = set()
        for entry in data['slots']:
            if not isinstance(entry, dict) or not {'id', 'extension', 'revision', 'metadata', 'note'} <= set(entry):
                raise ValueError('Invalid slot entry')
            identity = entry['id']
            if not isinstance(identity, str):
                raise ValueError('Invalid slot identity')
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
        return data

    def _cleanup_plan(self, protected_paths=()):
        """Only canonical managed assets outside current/previous indices qualify."""
        protected = set()
        signatures = []
        for name in ('index.json', 'index.previous.json'):
            path = self.root / name
            if name == 'index.previous.json' and not path.exists():
                signatures.append(None)
                continue
            if path.is_symlink():
                raise ValueError('Cleanup refuses linked slot indices')
            raw = path.read_bytes()
            data = self.validate_index(json.loads(raw))
            protected.update(entry['id'] for entry in data['slots'])
            signatures.append(sha256(raw).hexdigest())
        candidates = []
        records = []
        canonical_root = self.root.resolve()
        for item in protected_paths:
            try:
                identity = Path(item).resolve().relative_to(canonical_root).parts[0][:36]
                if str(UUID(identity)) == identity:
                    protected.add(identity)
            except (ValueError, IndexError, OSError):
                continue
        suffixes = SUPPORTED_IMAGE_EXTENSIONS | {
            '.passes', '.thumb.png', '-selected.thumb.png', '-b.thumb.png', '-selected-b.thumb.png'}
        for path in sorted(self.root.iterdir()):
            identity = path.name[:36]
            try:
                if str(UUID(identity)) != identity:
                    continue
            except ValueError:
                continue
            if identity in protected or path.name[36:] not in suffixes:
                continue
            linked = lambda item: item.is_symlink() or getattr(item, 'is_junction', lambda: False)()
            if linked(path) or path.resolve().parent != canonical_root:
                continue
            if path.is_dir():
                if path.name[36:] != '.passes':
                    continue
                children = sorted(path.iterdir())
                if any(linked(child) or not child.is_file() or
                       (child.name != 'manifest.json' and not re.fullmatch(r'pass-\d+\.exr', child.name))
                       for child in children):
                    continue
            elif path.is_file() and path.name[36:] != '.passes':
                children = [path]
            else:
                continue
            sizes = [(child.name, child.stat().st_size, child.stat().st_mtime_ns) for child in children]
            candidates.append({'name': path.name, 'bytes': sum(item[1] for item in sizes),
                               'files': [child.name for child in children] if path.is_dir() else None})
            records.append((path.name, sizes))
        token = sha256(repr((str(canonical_root), signatures, sorted(protected), records)).encode()).hexdigest()
        return {'token': token, 'assets': candidates, 'bytes': sum(c['bytes'] for c in candidates)}

    def cleanup_plan(self, protected_paths=()):
        with self.locked():
            return self._cleanup_plan(protected_paths)

    def cleanup_recovery(self, token, protected_paths=()):
        """Confirmed cleanup never writes an index or traverses nested directories."""
        with self.locked():
            plan = self._cleanup_plan(protected_paths)
            if plan['token'] != token:
                raise ValueError('The library changed; preview cleanup again before deleting anything')
            removed, reclaimed, failures = 0, 0, []
            for item in plan['assets']:
                path = self.root / item['name']
                try:
                    if item['files'] is None:
                        path.unlink()
                    else:
                        for name in item['files']:
                            (path / name).unlink()
                        path.rmdir()
                    removed += 1
                    reclaimed += item['bytes']
                except OSError as error:
                    failures.append(f"{item['name']}: {error}")
            return {'removed': removed, 'bytes': reclaimed, 'errors': failures}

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
