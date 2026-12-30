"""Factory-startup encoder and path checks for the M6 format slice.

Run with Blender 5.2.5 LTS in background; outputs stay under dist/.
"""
import struct
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bpy
import renderview_pro as viewer
from renderview_pro import image_export


OUT = ROOT / 'dist' / 'm6-export-formats'
OUT.mkdir(parents=True, exist_ok=True)
LOG = ROOT / 'dist' / 'm6-export-formats.log'


def png_depth(path):
    data = path.read_bytes()
    assert data[:8] == b'\x89PNG\r\n\x1a\n'
    assert data[12:16] == b'IHDR'
    return data[24]


def tiff_depths(path):
    data = path.read_bytes()
    endian = '<' if data[:2] == b'II' else '>' if data[:2] == b'MM' else None
    assert endian is not None
    ifd = struct.unpack_from(endian + 'I', data, 4)[0]
    count = struct.unpack_from(endian + 'H', data, ifd)[0]
    for index in range(count):
        start = ifd + 2 + index * 12
        tag, kind, n = struct.unpack_from(endian + 'HHI', data, start)
        if tag == 258:
            value = data[start + 8:start + 12]
            if kind == 3 and n <= 2:
                return list(struct.unpack_from(endian + 'H' * n, value))
            offset = struct.unpack(endian + 'I', value)[0]
            return list(struct.unpack_from(endian + 'H' * n, data, offset))
    raise AssertionError('TIFF BitsPerSample tag is missing')


def run():
    assert bpy.app.version_string.startswith('5.2.5')
    assert image_export.FORMAT_DEPTHS == {
        'PNG': '16', 'OPEN_EXR': '32', 'JPEG': '8', 'WEBP': '8', 'TIFF': '16'}
    assert image_export.format_for_path('scene.JPEG') == 'JPEG'
    assert image_export.format_for_path('scene.TIFF') == 'TIFF'
    assert image_export.export_path('image.jpeg', 'JPEG').name == 'image.jpeg'
    assert image_export.export_path('image.tiff', 'TIFF').name == 'image.tiff'
    assert image_export.export_path('image.png', 'TIFF').name == 'image.tif'
    assert image_export.FORMAT_GLOBS['JPEG'] == '*.jpg;*.jpeg'
    assert image_export.FORMAT_GLOBS['TIFF'] == '*.tif;*.tiff'

    scene = bpy.context.scene
    image = bpy.data.images.new('M6 format fixture', width=2, height=1, alpha=True, float_buffer=True)
    image.pixels[:] = (0.2, 0.4, 0.7, 0.5, 1.2, 0.1, 0.05, 1.0)
    image.use_view_as_render = False
    image.pack()
    before = tuple(scene.render.image_settings.file_format for _ in (0,))
    for format_id, suffix in image_export.FORMAT_EXTENSIONS.items():
        target = OUT / f'fixture{suffix}'
        target.unlink(missing_ok=True)
        image_export.save_as(image, scene, target)
        assert target.is_file() and target.stat().st_size > 32, format_id
        reopened = bpy.data.images.load(str(target), check_existing=False)
        _first_pixel = reopened.pixels[0]
        assert reopened.has_data and tuple(reopened.size) == (2, 1), (format_id, reopened.has_data, tuple(reopened.size), target.stat().st_size)
        if format_id == 'JPEG':
            assert reopened.channels == 4 and all(reopened.pixels[i] == 1.0 for i in (3, 7))
        if format_id == 'PNG':
            assert png_depth(target) == 16, f'PNG bit depth was {png_depth(target)}'
        if format_id == 'TIFF':
            assert tiff_depths(target) == [16, 16, 16, 16], tiff_depths(target)
        if format_id == 'OPEN_EXR':
            assert reopened.is_float
        bpy.data.images.remove(reopened)
    assert tuple(scene.render.image_settings.file_format for _ in (0,)) == before
    viewer.register()
    try:
        open_types = {item.identifier for item in bpy.ops.renderview_pro.open_image.get_rna_type().properties['file_filter'].enum_items}
        save_types = {item.identifier for item in bpy.ops.renderview_pro.save_image.get_rna_type().properties['file_format'].enum_items}
        assert open_types == {'ALL', 'PNG', 'OPEN_EXR', 'JPEG', 'WEBP', 'TIFF'}
        assert save_types == {'PNG', 'OPEN_EXR', 'JPEG', 'WEBP', 'TIFF'}
    finally:
        viewer.unregister()
    LOG.write_text('PASS: suffixes, aliases, PNG16, TIFF16 RGBA, EXR float, JPEG RGB/opaque alpha, WebP and settings restoration\n', encoding='utf-8')


try:
    run()
except Exception:
    LOG.write_text(traceback.format_exc(), encoding='utf-8')
    raise
