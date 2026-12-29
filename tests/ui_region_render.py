"""Factory-startup UI regression for a committed Combined region patch."""
import sys
import time
import traceback
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer

engine = sys.argv[sys.argv.index('--') + 1]
deadline = time.monotonic() + 120
width, height = 64, 48
bounds = (17, 5, 52, 37)


def finish(message):
    (ROOT / 'dist' / f'ui-region-{engine}.log').write_text(message, encoding='utf-8')
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def launch():
    with bpy.context.temp_override(window=window, area=area):
        assert bpy.ops.renderview_pro.render() == {'FINISHED'}


def start():
    global scene, window, area
    try:
        viewer.register()
        viewer._viewer_size.remember = lambda zoom=None: None
        scene = bpy.context.scene
        scene.render.engine = engine
        if engine == 'CYCLES':
            scene.cycles.samples = 2
        else:
            scene.eevee.taa_render_samples = 2
        scene.render.resolution_x = width
        scene.render.resolution_y = height
        scene.render.resolution_percentage = 100
        scene.render.film_transparent = True
        # Gestures below inspect a 64x48 image at 800%; reserve a canvas that
        # contains the whole frame and pan margin instead of a render-sized window.
        scene[viewer.window_size._SCENE_LAYOUT_KEY] = {
            'size': [1200, 900], 'zoom': 100, 'zoom_unit': 'PERCENT', 'position': [30, 50]}
        scene.render.border_min_x = .15
        assert bpy.ops.renderview_pro.open() == {'FINISHED'}
        window = next(win for win in bpy.context.window_manager.windows if viewer._viewer_area(win))
        area = viewer._viewer_area(window)
        launch()
        bpy.app.timers.register(after_full, first_interval=.1)
    except Exception:
        finish(traceback.format_exc())


def after_full():
    global before, kept, revision, region
    try:
        assert time.monotonic() < deadline, viewer._session.status
        if viewer._session.scene is not None:
            return .1
        assert viewer._session.status == 'Complete'
        image = viewer._session.image
        before = image.pixels[:]
        revision = image[viewer.image_info.INFO]['Image ID']
        with bpy.context.temp_override(window=window, area=area):
            assert bpy.ops.renderview_pro.keep() == {'FINISHED'}
            assert bpy.ops.renderview_pro.region() == {'FINISHED'}
        region = next(item for item in area.regions if item.type == 'WINDOW')
        with bpy.context.temp_override(window=window, area=area, region=region):
            bpy.ops.image.view_zoom_ratio(ratio=8)
        store = viewer.slots.ensure()
        kept = next(entry for entry in store.data['slots'] if entry['id'] == store.data['reference'])
        bpy.app.timers.register(drag, first_interval=.3)
    except Exception:
        finish(traceback.format_exc())


def pointer(kind, value, point):
    x, y = region.view2d.view_to_region((point[0]+.5)/width, (point[1]+.5)/height, clip=False)
    assert 0 <= x < region.width and 0 <= y < region.height, (kind, point, (x,y), (region.width,region.height))
    window.event_simulate(type=kind, value=value, x=region.x+x, y=region.y+y)


def drag():
    try:
        gesture((11, 8), (45, 36))
        bpy.app.timers.register(edit, first_interval=.3)
    except Exception:
        finish(traceback.format_exc())


def gesture(start, end, *, cancel=False):
    pointer('MOUSEMOVE', 'NOTHING', start)
    pointer('LEFTMOUSE', 'PRESS', start)
    pointer('MOUSEMOVE', 'NOTHING', end)
    if cancel:
        pointer('ESC', 'PRESS', end)
        pointer('ESC', 'RELEASE', end)
    pointer('LEFTMOUSE', 'RELEASE', end)


def edit():
    global stage, origin
    try:
        if stage == 0:
            origin = region.view2d.view_to_region(0, 0, clip=False)
            pointer('MOUSEMOVE', 'NOTHING', (30, 22))
            pointer('MIDDLEMOUSE', 'PRESS', (30, 22))
        elif stage == 1:
            pointer('MOUSEMOVE', 'NOTHING', (34, 25))
        elif stage == 2:
            pointer('MIDDLEMOUSE', 'RELEASE', (34, 25))
        elif stage == 3:
            assert region.view2d.view_to_region(0, 0, clip=False) != origin
            gesture((28, 21), (32, 18))
        elif stage == 4:
            gesture((49, 33), (52, 37))
        elif stage == 5:
            gesture((15, 20), (17, 20))
        elif stage == 6:
            gesture((30, 20), (24, 17), cancel=True)
        else:
            start_patch()
            return None
        stage += 1
        return .25
    except Exception:
        finish(traceback.format_exc())


stage = 0


def start_patch():
    global border
    try:
        assert not viewer.region_render.armed and viewer.region_render.rectangle is not None
        scene.objects['Light'].data.energy *= 10
        border = tuple(getattr(scene.render, key) for key in viewer.region_render.RegionJob.border_keys)
        launch()
        bpy.app.timers.register(after_patch, first_interval=.1)
    except Exception:
        finish(traceback.format_exc())


def after_patch():
    global committed, changed_pixels
    try:
        assert time.monotonic() < deadline, viewer._session.status
        if viewer._session.scene is not None:
            return .1
        assert viewer._session.status == 'Complete', viewer._session.status
        image = viewer._session.image
        assert viewer._display_image() == image
        assert tuple(image.size) == (width, height)
        info = image[viewer.image_info.INFO]
        assert info['Base revision'] == revision and info['Image ID'] != revision
        assert info['Region (x0, y0, x1, y1)'] == ', '.join(map(str, bounds)), (
            info['Region (x0, y0, x1, y1)'], viewer.region_render.rectangle, window.width, window.height)
        assert tuple(getattr(scene.render, key) for key in viewer.region_render.RegionJob.border_keys) == border
        after = image.pixels[:]
        kept_image = bpy.data.images.load(str(viewer.slots.ensure().path(kept)), check_existing=False)
        assert kept_image.pixels[:] == before, 'Kept pixels changed'
        x0, y0, x1, y1 = bounds
        changed = 0
        for y in range(height):
            for x in range(width):
                i = (y * width + x) * 4
                different = before[i:i+4] != after[i:i+4]
                if x0 <= x < x1 and y0 <= y < y1:
                    changed += different
                else:
                    assert not different, (x, y, before[i:i+4], after[i:i+4])
        assert changed
        changed_pixels = changed
        committed = image
        check_cancel()
        check_toggle()
    except Exception:
        finish(traceback.format_exc())


def check_cancel():
    # Exercise the add-on's rollback after Blender reports cancellation.
    session = viewer._session
    job = viewer.region_render.RegionJob(scene, committed, session.base_signature,
                                         viewer.region_render.rectangle)
    session.start(scene, job)
    job.apply()
    viewer.render_session.cancel(scene)
    viewer._finish_render()
    assert session.status == 'Cancelled'
    assert viewer._display_image() == committed
    assert tuple(getattr(scene.render, key) for key in job.border_keys) == border


def check_toggle():
    saved = viewer.region_render.rectangle
    with bpy.context.temp_override(window=window, area=area):
        assert bpy.ops.renderview_pro.region() == {'FINISHED'}
        assert not viewer.region_render.enabled
        assert viewer.region_render.rectangle == saved
        assert bpy.ops.renderview_pro.region() == {'FINISHED'}
        assert viewer.region_render.enabled
        assert viewer.region_render.rectangle == saved
        assert bpy.ops.renderview_pro.region() == {'FINISHED'}
    assert viewer._display_image() == committed
    launch()
    assert viewer._session.scene is not None and viewer._session.region_job is None
    bpy.app.timers.register(after_full_toggle, first_interval=.1)


def after_full_toggle():
    try:
        assert time.monotonic() < deadline, viewer._session.status
        if viewer._session.scene is not None:
            return .1
        assert viewer._session.status == 'Complete' and viewer._session.result_valid
        assert 'Base revision' not in viewer._session.image[viewer.image_info.INFO]
        clear_frame()
    except Exception:
        finish(traceback.format_exc())


def clear_frame():
    global cleared_revision
    committed = viewer._display_image()
    rectangle = viewer.region_render.rectangle
    store = viewer.slots.ensure()
    assert viewer.open_guard.needed()
    expected = viewer.open_guard.revision()
    with bpy.context.temp_override(window=window, area=area, region=region):
        assert bpy.ops.renderview_pro.region() == {'FINISHED'}
        assert bpy.ops.renderview_pro.open_choice(action='CANCEL', clear_after=True, expected=expected) == {'FINISHED'}
        assert viewer._display_image() == committed
        action = 'DISCARD' if engine == 'CYCLES' else 'KEEP'
        assert bpy.ops.renderview_pro.open_choice(action=action, clear_after=True, expected=expected) == {'FINISHED'}
    assert viewer.region_render.enabled and viewer.region_render.rectangle == rectangle
    blank = viewer._display_image()
    assert tuple(blank.size) == (width, height) and not any(blank.pixels[:])
    assert store.data['reference'] == kept['id']
    assert not viewer.open_guard.needed()
    cleared_revision = blank[viewer.image_info.INFO]['Image ID']
    # A transparent base can be deliberately reused after reframing.
    scene.camera.location.x += .1
    launch()
    bpy.app.timers.register(after_clear_patch, first_interval=.1)


def after_clear_patch():
    try:
        assert time.monotonic() < deadline, viewer._session.status
        if viewer._session.scene is not None:
            return .1
        assert viewer._session.status == 'Complete'
        image = viewer._display_image()
        assert image[viewer.image_info.INFO]['Base revision'] == cleared_revision
        x0, y0, x1, y1 = bounds
        pixels = image.pixels[:]
        populated = 0
        for y in range(height):
            for x in range(width):
                i = (y * width + x) * 4
                if x0 <= x < x1 and y0 <= y < y1:
                    populated += pixels[i+3] > 0
                else:
                    assert pixels[i:i+4] == (0., 0., 0., 0.)
        assert populated
        store = viewer.slots.ensure()
        assert store.data['reference'] == kept['id']
        kept_image = bpy.data.images.load(str(store.path(kept)), check_existing=False)
        assert kept_image.pixels[:] == before
        report_success()
    except Exception:
        finish(traceback.format_exc())


def report_success():
    finish(f'PASS {bpy.app.version_string} {bpy.app.build_hash!r} {engine}: '
           f'Drew, moved and resized a zoomed and panned region, then cancelled a drag. '
           f'{changed_pixels} pixels changed inside the final bounds. Outside RGBA and kept B match exactly. '
           'Cancellation callback restored A and border settings. Toggle allowed a full render. '
           'Clear retained the rectangle and B, and the next patch left exact transparent RGBA outside it.')


bpy.app.timers.register(start, first_interval=1)

