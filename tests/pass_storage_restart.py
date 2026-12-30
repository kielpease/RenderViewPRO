"""Two-process kept-pass persistence check on Blender 5.2.5 LTS.

Run once to create the fixture, then run again with --verify. Both invocations
are disposable factory-startup profiles; image and slot data live under dist/.
"""
from pathlib import Path
from shutil import rmtree
import sys
import traceback

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import image_info, render_passes, slots

PROJECT = ROOT / 'dist' / 'pass-storage-restart.blend'
VERIFY = '--verify' in sys.argv


def write_image(name, values):
    image = bpy.data.images.new(name, width=2, height=2, alpha=True, float_buffer=True)
    image.pixels[:] = values
    path = ROOT / 'dist' / f'{name}.exr'
    image.filepath_raw, image.file_format = str(path), 'OPEN_EXR'
    image.save()
    bpy.data.images.remove(image)
    return path


def create():
    library = PROJECT.parent / 'RenderViewPRO' / PROJECT.name
    if library.exists():
        rmtree(library)
    bpy.ops.wm.save_as_mainfile(filepath=str(PROJECT))
    combined_path = write_image('restart-combined', (0.2, 0.3, 0.4, 1) * 4)
    depth_path = write_image('restart-depth', (1, 0, 0, 1, 2, 0, 0, 1, 3, 0, 0, 1, 4, 0, 0, 1))
    combined = bpy.data.images.load(str(combined_path), check_existing=False)
    combined.use_view_as_render = True
    image_info.attach(combined, {'Type': 'Render · Combined capture', 'Project': str(PROJECT),
                                 'Scene': bpy.context.scene.name, 'Frame': '1', 'Engine': 'CYCLES'})
    viewer.register()
    viewer._session.image = combined
    viewer._session.status = 'Complete'
    capture = render_passes.PassCapture(None)
    capture.primary_layer = 'ViewLayer'
    capture.outputs = [('ViewLayer', 'Depth', 'VALUE', str(depth_path))]
    viewer._session.passes = capture
    entry, added = slots.keep(bpy.context)
    assert added and entry['pass_storage'] == 1
    assert (slots._store.pass_path(entry) / 'pass-0000.exr').is_file()
    bpy.ops.wm.save_as_mainfile(filepath=str(PROJECT))
    (ROOT / 'dist' / 'pass-storage-restart-create.log').write_text('PASS: wrote Combined, slot index, pass manifest and Depth EXR\n')
    viewer.unregister()


def verify():
    assert PROJECT.is_file(), 'Run create mode first'
    bpy.ops.wm.open_mainfile(filepath=str(PROJECT))
    viewer.register()
    store = slots.ensure()
    assert len(store.data['slots']) == 1
    entry = store.data['slots'][0]
    assert entry['pass_storage'] == 1
    slots.select(entry['id'])
    capture = slots.selected_passes()
    assert capture is not None and [(layer, name, kind) for layer, name, kind, _ in capture.outputs] == [
        ('ViewLayer', 'Depth', 'VALUE')]
    capture.select(0, slots.selected_image())
    assert capture.displayed() is not None
    restored_depth = capture.loaded[0][0]
    source_depth = bpy.data.images.load(str(ROOT / 'dist' / 'restart-depth.exr'), check_existing=False)
    try:
        source_depth.colorspace_settings.name = 'Non-Color'
        source_depth.alpha_mode = 'CHANNEL_PACKED'
        assert tuple(restored_depth.size) == tuple(source_depth.size)
        assert all(abs(left - right) < 1e-6 for left, right in zip(restored_depth.pixels[:], source_depth.pixels[:]))
    finally:
        bpy.data.images.remove(source_depth)
    slots.current()
    viewer.unregister()
    (ROOT / 'dist' / 'pass-storage-restart-verify.log').write_text(
        'PASS: new Blender process restored slot pass manifest, Depth EXR and values\n')


try:
    (verify if VERIFY else create)()
except Exception:
    (ROOT / 'dist' / ('pass-storage-restart-verify.log' if VERIFY else 'pass-storage-restart-create.log')).write_text(
        traceback.format_exc(), encoding='utf-8')
    raise
finally:
    bpy.ops.wm.quit_blender()
