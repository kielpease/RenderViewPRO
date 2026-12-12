"""Verify the viewer keeps its last completed image on camera-less render failure."""
import sys
import time
import traceback
from pathlib import Path

import bpy

output = Path(__file__).resolve().parents[1] / "dist"
sys.path.insert(0, str(output.parent))
import renderview_pro as viewer

stage = "start"
deadline = time.monotonic() + 40
log = output / "render-failure-smoke.log"


def render():
    area = viewer._viewer_area(detached)
    with bpy.context.temp_override(window=detached, area=area, region=None):
        return bpy.ops.renderview_pro.render()


def step():
    global stage, detached, scene, camera, collection, snapshot, settings, view_size
    ctx = bpy.context
    try:
        assert time.monotonic() < deadline, (stage, viewer._session.status)
        if stage == "start":
            viewer.register()
            scene = ctx.scene
            scene.render.engine = 'CYCLES'
            scene.render.use_sequencer = False
            scene.render.resolution_x = 192
            scene.render.resolution_y = 128
            scene.render.resolution_percentage = 50
            scene.cycles.device = 'CPU'
            scene.cycles.samples = 2
            assert bpy.ops.renderview_pro.open() == {'FINISHED'}
            detached = next(window for window in ctx.window_manager.windows if viewer._viewer_area(window))
            settings = (ctx.preferences.view.render_display_type, scene.render.resolution_percentage,
                        scene.render.image_settings.file_format)
            assert render() == {'FINISHED'}
            stage = "initial_render"
        elif stage == "initial_render" and viewer._session.status == "Complete":
            assert tuple(viewer._session.image.size) == (96, 64)
            # Windows applies the saved native window size asynchronously.
            # Establish the baseline after the first render and UI event loop.
            view_size = detached.width, detached.height
            camera = scene.camera
            info = viewer._session.image[viewer.image_info.INFO]
            assert info['Samples'] == '2' and info['Camera'] == camera.name
            viewer._session.image[viewer.image_info.NOTE] = 'First render'
            scene.cycles.samples = 3
            scene.camera = None
            assert info['Samples'] == '2' and info['Camera'] == camera.name
            area = viewer._viewer_area(detached)
            area.spaces.active.display_channels = 'RED'
            groups = viewer.pixel_inspector.status_groups(
                area.spaces.active, viewer._session.image, viewer._session, False,
            )
            assert {'Complete', 'Red', '96 × 64', 'CYCLES', 'Frame 1'} <= set(groups)
            assert groups[1] == f'{area.spaces.active.zoom_percentage:.1f}%'
            assert camera in scene.objects[:]
            assert render() == {'FINISHED'}
            stage = "camera_fallback"
        elif stage == "camera_fallback" and viewer._session.status == "Complete":
            assert scene.camera == camera
            snapshot = viewer._session.image
            assert snapshot[viewer.image_info.INFO]['Samples'] == '3'
            assert snapshot[viewer.image_info.NOTE] == ''
            collection = camera.users_collection[0]
            collection.objects.unlink(camera)
            scene.camera = None
            assert not any(obj.type == 'CAMERA' for obj in scene.objects)
            stage = "failure"
            try:
                assert render() == {'CANCELLED'}
            except RuntimeError as error:
                camera_error = str(error)
                print("Expected camera error:", camera_error, flush=True)
        elif stage == "failure" and viewer._session.scene is None:
            assert viewer._session.status == "Render failed", viewer._session.status
            assert viewer._session.image == snapshot
            area = viewer._viewer_area(detached)
            assert area.spaces.active.image == snapshot
            assert (detached.width, detached.height) == view_size
            assert (ctx.preferences.view.render_display_type, scene.render.resolution_percentage,
                    scene.render.image_settings.file_format) == settings
            collection.objects.link(camera)
            scene.camera = camera
            assert render() == {'FINISHED'}
            stage = "recovery"
        elif stage == "recovery" and viewer._session.status == "Complete":
            assert tuple(viewer._session.image.size) == (96, 64)
            assert viewer._viewer_area(detached).spaces.active.image.name == "Render Result"
            assert (detached.width, detached.height) == view_size
            viewer.unregister()
            log.write_text("PASS Blender selects an available camera when the field is cleared. "
                           "With no camera object, render fails, retains the previous image and settings, "
                           "and recovers when the camera is restored.")
            bpy.ops.wm.quit_blender()
            return None
    except Exception:
        log.write_text(traceback.format_exc())
        bpy.ops.wm.quit_blender()
        return None
    return 0.15


bpy.app.timers.register(step, first_interval=1)
