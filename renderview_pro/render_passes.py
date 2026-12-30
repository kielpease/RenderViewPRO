"""Capture render-layer sockets as float EXRs for the viewer pass picker."""
from array import array
import json
import os
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory

import bpy

from . import image_info, image_refs

_SOCKET_TYPES = {'RGBA': 'RGBA', 'VECTOR': 'VECTOR', 'VALUE': 'FLOAT'}


class PassCapture:
    def __init__(self, scene):
        self.scene = scene
        self.tree = None
        self.directory = None
        self.outputs = []
        self.stale = []
        self.loaded = {}
        self.primary_layer = ''
        self.selected = -1
        self.unavailable_reason = ''

    def persist(self, destination):
        """Write pass EXRs and a small manifest into a staged slot directory."""
        destination = Path(destination)
        outputs = []
        stale = list(self.stale)
        for index, (layer, name, kind, source_name) in enumerate(self.outputs):
            source = Path(source_name)
            if not source.is_file():
                stale.append((layer, name, kind))
                continue
            filename = f'pass-{index:04d}.exr'
            target = destination / filename
            with source.open('rb') as input_file, target.open('xb') as output_file:
                copyfileobj(input_file, output_file)
                output_file.flush()
                os.fsync(output_file.fileno())
            outputs.append({'layer': layer, 'name': name, 'kind': kind, 'file': filename})
        if not outputs and not stale:
            return False
        manifest = {'version': 1, 'primary_layer': self.primary_layer,
                    'outputs': outputs, 'stale': [list(item) for item in sorted(set(stale))]}
        path = destination / 'manifest.json'
        with path.open('w', encoding='utf-8') as stream:
            json.dump(manifest, stream, indent=2, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        return True

    @classmethod
    def from_persisted(cls, directory):
        """Restore pass paths from a kept slot without taking ownership of files."""
        directory = Path(directory)
        manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
        if (manifest.get('version') != 1 or not isinstance(manifest.get('primary_layer'), str)
                or not isinstance(manifest.get('outputs'), list) or len(manifest['outputs']) > 1024
                or not isinstance(manifest.get('stale', []), list)):
            raise ValueError('Unsupported or invalid kept-pass manifest')
        capture = cls(None)
        capture.primary_layer = manifest['primary_layer']
        for item in manifest['outputs']:
            if (not isinstance(item, dict) or not all(isinstance(item.get(key), str)
                    for key in ('layer', 'name', 'kind', 'file'))
                    or item['kind'] not in _SOCKET_TYPES or Path(item['file']).name != item['file']
                    or Path(item['file']).suffix.lower() != '.exr'):
                raise ValueError('Invalid kept-pass record')
            path = directory / item['file']
            record = (item['layer'], item['name'], item['kind'])
            if not path.is_file():
                capture.stale.append(record)
                continue
            capture.outputs.append((*record, str(path)))
        for item in manifest.get('stale', []):
            if (not isinstance(item, list) or len(item) != 3
                    or not all(isinstance(value, str) for value in item)
                    or item[2] not in _SOCKET_TYPES):
                raise ValueError('Invalid kept-pass stale record')
            capture.stale.append(tuple(item))
        capture.stale = sorted(set(capture.stale))
        return capture

    def install(self, *, region=False):
        scene = self.scene
        editor = scene.sequence_editor
        for blocked, reason in (
            (scene.render.engine not in {'CYCLES', 'BLENDER_EEVEE'}, 'Pass capture supports Cycles and EEVEE'),
            (scene.compositing_node_group is not None, 'Pass capture is unavailable with a custom compositor'),
            (not scene.render.use_compositing, 'Enable Compositing in Output Properties'),
            (scene.render.use_multiview, 'Pass capture requires a single render view'),
            (scene.render.use_border and not region, 'Turn off Blender Render Region for a full pass capture'),
            (scene.render.use_sequencer and editor is not None and len(editor.strips),
             'Pass capture is unavailable with Sequencer output'),
        ):
            if blocked:
                self.unavailable_reason = reason
                return False
        layers = [layer for layer in scene.view_layers if layer.use]
        if not layers:
            return False
        self.primary_layer = layers[0].name
        self.tree = bpy.data.node_groups.new('RenderView PRO Pass Capture', 'CompositorNodeTree')
        # Publish the graph only after all connections and outputs are ready.
        for layer in layers:
            layer.update_render_passes()
            source = self.tree.nodes.new('CompositorNodeRLayers')
            source.scene = scene
            source.layer = layer.name
            for socket in source.outputs:
                if (socket.is_unavailable or not socket.enabled or socket.type not in _SOCKET_TYPES
                        or socket.name in {'Alpha', 'Noisy Image', 'Vector'}):
                    continue
                if layer == layers[0] and socket.name == 'Image':
                    continue
                if self.directory is None:
                    self.directory = TemporaryDirectory(prefix='renderview-passes-')
                name = 'Combined' if socket.name == 'Image' else socket.name
                prefix = f'pass-{len(self.outputs):04d}-'
                output = self.tree.nodes.new('CompositorNodeOutputFile')
                output.directory = self.directory.name
                output.file_name = prefix
                output.format.media_type = 'IMAGE'
                output.format.file_format = 'OPEN_EXR'
                output.format.color_depth = '32'
                output.format.exr_codec = 'ZIP'
                output.save_as_render = False
                output.file_output_items.new(_SOCKET_TYPES[socket.type], 'Pixels')
                self.tree.links.new(socket, output.inputs['Pixels'])
                self.outputs.append((layer.name, name, socket.type, prefix))
        if not self.outputs:
            self.detach()
            self.unavailable_reason = 'Enable a supported pass such as Depth or Normal, then render again'
            return False
        scene.compositing_node_group = self.tree
        return True

    def detach(self):
        if self.tree is not None:
            if self.scene.compositing_node_group == self.tree:
                self.scene.compositing_node_group = None
            bpy.data.node_groups.remove(self.tree)
            self.tree = None

    def complete(self):
        self.detach()
        if self.directory is None:
            return
        directory = Path(self.directory.name)
        # A socket is selectable only if Blender actually wrote its output.
        self.outputs = [(layer, name, kind, files[0])
                        for layer, name, kind, prefix in self.outputs
                        if len(files := list(directory.glob(f'{prefix}*.exr'))) == 1]

    def merge_region(self, previous, job):
        patches = {(layer, name, kind): path for layer, name, kind, path in self.outputs}
        self.outputs = []
        self.primary_layer = previous.primary_layer
        self.stale = previous.stale.copy()
        for index, (*key_parts, base_path) in enumerate(previous.outputs):
            key = tuple(key_parts)
            patch_path = patches.pop(key, None)
            if patch_path is None:
                self.stale.append(key)
                continue
            base = patch = None
            merged = Path(self.directory.name) / f'merged-{index:04d}.exr'
            try:
                base = bpy.data.images.load(str(base_path), check_existing=False)
                patch = bpy.data.images.load(str(patch_path), check_existing=False)
                if key[2] != 'RGBA':
                    for image in (base, patch):
                        image.colorspace_settings.name = 'Non-Color'
                        image.alpha_mode = 'CHANNEL_PACKED'
                job.merge_buffers(base, patch, merged)
                self.outputs.append((*key, merged))
            except (OSError, RuntimeError, ValueError) as error:
                self.stale.append(key)
                print(f'RenderView PRO could not merge pass {key[1]}: {error}')
            finally:
                image_refs.remove(patch)
                image_refs.remove(base)
        self.stale = sorted(set(self.stale).union(patches))
        self.discard_patches()

    def discard_patches(self):
        if self.directory is not None:
            for path in Path(self.directory.name).glob('pass-*.exr'):
                try:
                    path.unlink(missing_ok=True)
                except OSError as error:
                    print(f'RenderView PRO could not remove temporary patch: {error}')

    def select(self, index, combined):
        if index < 0:
            self.selected = -1
            return
        layer, name, kind, path = self.outputs[index]
        if index not in self.loaded:
            raw = bpy.data.images.load(str(path), check_existing=False)
            preview = raw
            try:
                if tuple(raw.size) != tuple(combined.size) or not raw.is_float:
                    raise ValueError('Pass buffer does not match the completed render')
                image_info.attach(raw, {**dict(combined[image_info.INFO]), 'Type': 'Render pass',
                                         'View layer': layer, 'Pass': name})
                is_cryptomatte = name.startswith('Crypto')
                raw.use_view_as_render = kind == 'RGBA' and not is_cryptomatte
                if kind != 'RGBA' or is_cryptomatte:
                    raw.colorspace_settings.name = 'Non-Color'
                if name == 'Depth' and kind == 'VALUE':
                    preview = self.depth_preview(raw)
                    preview['renderview_raw_pass'] = raw.name
                    raw['renderview_scalar_pass'] = 'Depth'
            except Exception:
                if preview != raw:
                    image_refs.remove(preview)
                image_refs.remove(raw)
                raise
            self.loaded[index] = raw, preview
        self.selected = index

    @staticmethod
    def depth_preview(raw):
        width, height = raw.size
        stride = raw.channels
        depths = array('f', [0]) * (width * height * stride)
        raw.pixels.foreach_get(depths)
        pixels = array('f', [0]) * (width * height * 4)
        shades = array('f', (1 / (1 + depth / 10) if depth >= 0 else 0.0
                             for depth in depths[::stride]))
        pixels[0::4] = pixels[1::4] = pixels[2::4] = shades
        pixels[3::4] = array('f', [1]) * (width * height)
        image = bpy.data.images.new('RenderView PRO Depth Preview', width, height, alpha=True, float_buffer=True)
        try:
            image.colorspace_settings.name = 'Non-Color'
            image.pixels.foreach_set(pixels)
            image.update()
        except Exception:
            image_refs.remove(image)
            raise
        return image

    def displayed(self):
        if self.selected in self.loaded:
            return self.loaded[self.selected][1]
        return None

    def close(self):
        self.detach()
        self.unload()
        if self.directory is not None:
            self.directory.cleanup()
            self.directory = None

    def unload(self):
        self.selected = -1
        for raw, preview in self.loaded.values():
            if preview is not raw:
                image_refs.remove(preview)
            image_refs.remove(raw)
        self.loaded.clear()
