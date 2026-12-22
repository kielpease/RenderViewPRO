"""Render real tiny images in a disposable factory GUI; never user scenes."""
from pathlib import Path
import importlib
import json
import sys
import time
import traceback
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
module = importlib.import_module('renderview_pro')
module.register()
rendering = importlib.import_module('renderview_pro.render_settings.rendering')
scene = bpy.context.scene
window = bpy.context.window
scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x = scene.render.resolution_y = 8
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = str(ROOT / 'dist' / 'queue-test' / 'frame_')
Path(scene.render.filepath).parent.mkdir(parents=True, exist_ok=True)
scene.render.image_settings.color_mode = 'RGBA'
scene.render.threads_mode = 'FIXED'
scene.render.threads = 2
bpy.context.preferences.view.render_display_type = 'WINDOW'
bpy.context.preferences.view.show_splash = False
if hasattr(scene.eevee, 'taa_render_samples'):
    scene.eevee.taa_render_samples = 1
original_camera = scene.camera
second = original_camera.copy()
scene.collection.objects.link(second)
second.name = 'Other Camera'
marker = scene.timeline_markers.new('Other camera cut', frame=2)
marker.camera = second
settings = scene.renderview_pro_settings
settings.camera = original_camera
scene.frame_set(6)
scene.camera = second
original_path = scene.render.filepath
samples = []
phase = -1
deadline = time.monotonic() + 180


def record(render_scene, *_args):
    samples.append((render_scene.frame_current, render_scene.camera.name))


bpy.app.handlers.render_pre.append(record)


def restored():
    assert scene.camera == second
    assert marker.camera == second
    assert scene.frame_current == 6
    assert scene.render.filepath == original_path


def tick():
    global phase
    try:
        assert time.monotonic() < deadline, (phase, rendering.status())
        with bpy.context.temp_override(window=window):
            if phase == -1:
                area = next(a for a in window.screen.areas if a.type == 'VIEW_3D')
                with bpy.context.temp_override(area=area):
                    assert bpy.ops.renderview_pro.open_render_settings('INVOKE_DEFAULT') == {'FINISHED'}
                phase = 0
            elif phase == 0:
                host = importlib.import_module('renderview_pro.render_settings._shared.floating')
                if not host._windows or 'owner' not in next(iter(host._windows.values())):
                    return 0.2
                assert settings.mode == 'SINGLE'
                settings.mode = 'CUSTOM'
                settings.frames = '1-2,4'
                panel = next(w for w in bpy.context.window_manager.windows if w.as_pointer() in host._windows)
                with bpy.context.temp_override(window=panel, area=panel.screen.areas[0]):
                    assert bpy.ops.renderview_pro.start_render_queue() == {'FINISHED'}
                    bpy.ops.wm.window_close()
                phase = 1
            elif phase == 1:
                if rendering.busy():
                    return 0.2
                assert rendering.status() == 'Completed 3 frame(s)', rendering.status()
                assert samples == [(f, original_camera.name) for f in (1, 2, 4)], samples
                for frame in (1, 2, 4):
                    assert Path(scene.render.frame_path(frame=frame)).exists()
                restored()
                settings.mode = 'SINGLE'
                assert bpy.ops.renderview_pro.start_render_queue() == {'FINISHED'}
                phase = 2
            elif phase == 2:
                if rendering.busy():
                    return 0.2
                assert samples[-1] == (6, original_camera.name)
                restored()
                scene.render.engine = 'CYCLES'
                scene.cycles.device = 'CPU'
                scene.cycles.samples = 1
                scene.cycles.use_denoising = False
                assert bpy.ops.renderview_pro.start_render_queue() == {'FINISHED'}
                phase = 2.5
            elif phase == 2.5:
                if rendering.busy():
                    return 0.2
                assert rendering.status() == 'Completed 1 frame(s)', rendering.status()
                restored()
                scene.render.engine = 'BLENDER_EEVEE'
                settings.mode = 'ALL'
                settings.separator = 'DOT'
                scene.frame_start, scene.frame_end, scene.frame_step = 1, 5, 2
                assert bpy.ops.renderview_pro.start_render_queue() == {'FINISHED'}
                phase = 3
            elif phase == 3:
                if rendering.busy():
                    return 0.2
                assert samples[-3:] == [(f, original_camera.name) for f in (1, 3, 5)]
                for frame in (1, 3, 5):
                    assert Path(original_path.rstrip('_') + f'.{frame:04}.png').exists()
                restored()
                # Stop pending frames without interrupting Blender's active render job.
                settings.mode = 'CUSTOM'
                settings.separator = 'NONE'
                settings.frames = '10-12'
                assert bpy.ops.renderview_pro.start_render_queue() == {'FINISHED'}
                phase = 4
            elif phase == 4:
                if not any(frame == 10 for frame, camera in samples):
                    return 0.1
                bpy.ops.renderview_pro.stop_render_queue()
                phase = 5
            elif phase == 5:
                if rendering.busy():
                    return 0.2
                assert not any(frame in (11, 12) for frame, camera in samples), samples
                assert Path(original_path.rstrip('_') + '0010.png').exists()
                restored()
                settings.frames = '4-1'
                assert bpy.ops.renderview_pro.start_render_queue() == {'CANCELLED'}
                restored()
                settings.frames = '1,3'
                scene.render.image_settings.media_type = 'VIDEO'
                scene.render.image_settings.file_format = 'FFMPEG'
                assert bpy.ops.renderview_pro.start_render_queue() == {'CANCELLED'}
                scene.render.image_settings.media_type = 'IMAGE'
                scene.render.image_settings.file_format = 'PNG'
                settings.camera = None
                scene.camera = None
                memberships = {camera: tuple(camera.users_collection) for camera in (original_camera, second)}
                for camera in (original_camera, second):
                    for collection in memberships[camera]:
                        collection.objects.unlink(camera)
                assert bpy.ops.renderview_pro.start_render_queue() == {'CANCELLED'}
                for camera in (original_camera, second):
                    for collection in memberships[camera]:
                        collection.objects.link(camera)
                scene.camera = second
                settings.camera = original_camera
                restored()
                # Escape through Blender's native render modal path cancels the queue.
                scene.render.engine = 'CYCLES'
                scene.render.resolution_x = scene.render.resolution_y = 512
                scene.cycles.samples = 4096
                scene.cycles.use_adaptive_sampling = False
                settings.frames = '20-22'
                rendering.start(bpy.context)
                if '--manual-cancel' not in sys.argv:
                    rendering._job['waiting'] = True
                    rendering.render_cancel(scene)
                    rendering._advance()
                    phase = 7
                    return 0.2
                phase = 6
            elif phase == 6:
                if not bpy.app.is_job_running('RENDER'):
                    return 0.1
                print('WAITING_FOR_NATIVE_RENDER_CANCEL', flush=True)
                phase = 7
            elif phase == 7:
                if rendering.busy():
                    return 0.2
                assert rendering.status().startswith('Render cancelled'), rendering.status()
                assert not any(frame in (21, 22) for frame, camera in samples), samples
                restored()
                module.unregister()
                assert not hasattr(bpy.types.Scene, rendering.SETTINGS)
                assert rendering.render_complete not in bpy.app.handlers.render_complete
                assert not bpy.app.timers.is_registered(rendering._advance)
                report = {'passed': True, 'blender': bpy.app.version_string,
                          'rendered_frames_and_camera': samples,
                          'checks': ['custom/single/all frames', 'Cycles and EEVEE actual renders', 'camera marker lock',
                                     'popup source bridge and close while queued',
                                     'stop pending frames',
                                     'native cancellation' if '--manual-cancel' in sys.argv else 'cancel handler signal',
                                     'invalid input preserves state', 'scene restoration', 'cleanup']}
                (ROOT / 'dist' / 'primary-render-queue-report.json').write_text(json.dumps(report, indent=2))
                print('RENDER_QUEUE_GUI_PASSED', report, flush=True)
                bpy.ops.wm.quit_blender()
                return None
        return 0.2
    except Exception:
        traceback.print_exc()
        bpy.ops.wm.quit_blender()
        return None


bpy.app.timers.register(tick, first_interval=3)
