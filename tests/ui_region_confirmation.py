"""Verify confirmation when the camera moves or the frame changes."""
from pathlib import Path
import sys
from time import monotonic
import traceback

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer

deadline = monotonic() + 30
stage = 'open'


def finish(result):
    (ROOT / 'dist' / 'ui-region-confirmation.log').write_text(result, encoding='utf-8')
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global stage, scene, window, area, region, before
    try:
        session = viewer._session
        assert monotonic() < deadline, (stage, session.status)
        if stage == 'open':
            viewer.register()
            scene = bpy.context.scene
            scene.render.engine = 'CYCLES'
            scene.cycles.samples = 1
            scene.render.resolution_x = scene.render.resolution_y = 48
            scene.render.resolution_percentage = 100
            assert bpy.ops.renderview_pro.open() == {'FINISHED'}
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with bpy.context.temp_override(window=window, area=area, region=region):
                assert bpy.ops.renderview_pro.render() == {'FINISHED'}
            stage = 'baseline'
        elif stage == 'baseline' and session.scene is None:
            assert session.status == 'Complete'
            before = session.image.pixels[:]
            with bpy.context.temp_override(window=window, area=area, region=region):
                bpy.ops.renderview_pro.region()
                viewer.region_render.rectangle = (.25, .25, .75, .75)
                scene.frame_set(2)
                scene.camera.location.x += 1
                bpy.context.view_layer.update()
                assert bpy.ops.renderview_pro.render() == {'RUNNING_MODAL'}
                assert session.scene is None
            stage = 'cancel'
        elif stage == 'cancel':
            window.event_simulate(type='ESC', value='PRESS')
            window.event_simulate(type='ESC', value='RELEASE')
            stage = 'approve'
        elif stage == 'approve':
            assert session.scene is None and session.image.pixels[:] == before
            assert not scene.render.use_border
            try:
                viewer.region_render.RegionJob(scene, session.image, session.base_signature,
                                               viewer.region_render.rectangle)
            except viewer.region_render.ConfirmRegion as request:
                assert 'Frame changed from 1 to 2.' in request.changes
                assert any('moved' in change for change in request.changes)
                with bpy.context.temp_override(window=window, area=area, region=region):
                    assert bpy.ops.renderview_pro.confirm_region(approval=request.token) == {'FINISHED'}
            else:
                raise AssertionError('Expected a confirmation')
            stage = 'patch'
        elif stage == 'patch' and session.scene is None:
            assert session.status == 'Complete'
            assert 'Camera / frame override' in session.image[viewer.image_info.INFO]
            after = session.image.pixels[:]
            changed = 0
            for y in range(48):
                for x in range(48):
                    i = (y * 48 + x) * 4
                    different = before[i:i+4] != after[i:i+4]
                    if 12 <= x < 36 and 12 <= y < 36:
                        changed += different
                    else:
                        assert not different
            assert changed
            scene.render.resolution_percentage = 50
            try:
                viewer.region_render.RegionJob(scene, session.image, session.base_signature,
                                               viewer.region_render.rectangle)
            except ValueError:
                pass
            else:
                raise AssertionError('Expected incompatible resolution rejection')
            finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r} Cycles. '
                   'Dialog cancellation preserved A. Frame and camera changes required confirmation. '
                   'Approval merged only inside the region. Incompatible resolution remained blocked.')
            return None
        return .3
    except Exception:
        finish(traceback.format_exc())


bpy.app.timers.register(step, first_interval=1)
