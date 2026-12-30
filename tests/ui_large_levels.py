"""UHD EXR preview latency, bounded histogram/cache and owned-buffer cleanup."""
from pathlib import Path
from time import monotonic, perf_counter
from uuid import uuid4
import ctypes
from ctypes import wintypes
import gc
import hashlib
import json
import sys
import traceback
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import levels, levels_adjustments as tone, slots, window_size
root = ROOT / 'dist' / ('large-levels-' + uuid4().hex[:8])
root.mkdir()
levels._settings_path = lambda: root / 'levels.json'
slots._settings_path = lambda: root / 'slots.json'
slots.root_path = lambda: root / 'slots'
stage = 0
deadline = monotonic() + 180
latencies = []
SIZE = (384, 216) if '--small' in sys.argv else (3840, 2160)


def memory():
    class Counters(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('faults', wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ('peak_ws', 'ws', 'peak_paged', 'paged', 'peak_nonpaged', 'nonpaged', 'pagefile', 'peak_pagefile')]
    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    kernel = ctypes.WinDLL('kernel32')
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi = ctypes.WinDLL('psapi')
    psapi.GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD)
    assert psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb)
    return {'working_mib': round(counters.ws / 1048576, 1), 'peak_mib': round(counters.peak_ws / 1048576, 1)}


def signature():
    return (area.spaces.active.zoom_percentage, region.view2d.view_to_region(0, 0, clip=False))


def finish(error=None):
    report = {'result': 'FAIL' if error else 'PASS', 'error': error, 'resolution': SIZE,
              'edit_latency_seconds': latencies, 'memory': memory(), 'build': bpy.app.version_string,
              'hash': bpy.app.build_hash.decode(), 'engine': 'image fixture', 'fixtures': str(root),
              'cache': [{'name': p.name, 'users': p.users, 'fake': p.use_fake_user,
                         'id_users': [(u.bl_rna.identifier, u.name) for u in bpy.data.user_map(subset={p}).get(p, ())],
                         'references': [(s.name, a.type, space.type) for s in bpy.data.screens
                                        for a in s.areas for space in a.spaces
                                        if space.type == 'IMAGE_EDITOR' and space.image == p]}
                        for p in tone._cache.values()]}
    (ROOT / 'dist/large-levels-validation.json').write_text(json.dumps(report, indent=2))
    print(report, flush=True)
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global stage, window, area, region, source, started, baseline, file_hash
    try:
        assert monotonic() < deadline, 'Large image check timed out'
        if stage == 0:
            bpy.context.preferences.use_preferences_save = False
            bpy.context.preferences.view.use_save_prompt = False
            viewer.register()
            bpy.context.scene[window_size._SCENE_LAYOUT_KEY] = {
                'size': [1200, 900], 'zoom': 25, 'zoom_unit': 'PERCENT', 'position': [30, 50]}
            image = bpy.data.images.new('UHD fixture', width=SIZE[0], height=SIZE[1], float_buffer=True)
            data = np.ones((SIZE[1], SIZE[0], 4), dtype=np.float32)
            data[:, :, 0] = np.linspace(.01, 4, SIZE[0])
            data[:, :, 1] = np.linspace(.01, 2, SIZE[1])[:, None]
            data[:, :, 2] = .25
            image.pixels.foreach_set(data.ravel())
            del data
            image.colorspace_settings.name = 'Linear Rec.709'
            image.filepath_raw, image.file_format = str(root / 'uhd.exr'), 'OPEN_EXR'
            image.save()
            bpy.data.images.remove(image)
            source = bpy.data.images.load(str(root / 'uhd.exr'))
            source.use_view_as_render = True
            file_hash = hashlib.sha256((root / 'uhd.exr').read_bytes()).hexdigest()
            viewer._session.image, viewer._session.status = source, 'Complete'
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            levels._shown = True
        elif stage == 1:
            if viewer._viewer_size.pending_zoom is not None or levels._histogram is None:
                return .25
            baseline = signature()
            started = perf_counter()
            tone.set_recipe(exposure=.1)
        elif stage in (2, 3, 4):
            shown = area.spaces.active.image
            matching = [v for key, v in tone._cache.items() if key[-1] == tone.signature()]
            if shown not in matching:
                return .2
            latencies.append(round(perf_counter() - started, 3))
            assert len(tone._cache) <= 2
            assert levels._histogram['samples'] <= 262144
            current = signature()
            assert current[0] == baseline[0] and max(abs(a-b) for a,b in zip(current[1],baseline[1])) <= 1
            if stage < 4:
                started = perf_counter()
                tone.set_recipe(exposure=round(tone.recipe()['exposure'] + .1, 1))
        elif stage == 5:
            assert hashlib.sha256((root / 'uhd.exr').read_bytes()).hexdigest() == file_hash
            tone.reset()
            viewer._clear_levels_previews()
            levels.clear_histogram()
            area.spaces.active.image = None
            viewer._session.image = None
            bpy.data.images.remove(source)
            gc.collect()
            assert not any(i.get(tone.SOURCE) for i in bpy.data.images)
            assert not tone._cache and levels._samples is None
            finish()
            return None
        stage += 1
        return .25
    except Exception:
        finish(traceback.format_exc())
        return None


bpy.app.timers.register(step, first_interval=.5)
