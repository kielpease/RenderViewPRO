"""Track renders launched by the viewer and retain the last completed image."""
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from time import monotonic

import bpy
from bpy.app.handlers import persistent

from . import image_export, image_info, region_render
from . import image_refs, render_passes


class RenderSession:
    def __init__(self):
        self.scene = None
        self.outcome = None
        self.status = ""
        self.image = None
        self.directory = None
        self.started_at = None
        self.elapsed = None
        self.result_valid = False
        self.render_slot = None
        self.pending_info = None
        self.pending_signature = None
        self.base_signature = None
        self.last_signature = None
        self.region_job = None
        self.pending_passes = None
        self.passes = None
        self.pass_status = ''
        self.pending_pass_status = ''
        self.render_frames = 0
        self.restore_camera = None
        self.memory = ''
        self.peak_memory = ''

    def start(self, scene, region_job=None, restore_camera=None):
        self.result_valid = False
        self.scene = scene.as_pointer()
        self.outcome = None
        self.status = "Rendering"
        self.started_at = monotonic()
        self.elapsed = None
        self.pending_info = None
        self.pending_signature = None
        self.region_job = region_job
        self.pending_pass_status = ''
        self.render_frames = 0
        self.restore_camera = restore_camera
        self.memory = self.peak_memory = ''

    def prepare_passes(self, scene):
        if self.region_job and (self.passes is None or not self.passes.outputs):
            self.pending_pass_status = 'Turn off Render Region and render a full frame to capture passes'
            return
        capture = render_passes.PassCapture(scene)
        try:
            if capture.install(region=self.region_job is not None):
                self.pending_passes = capture
                return
            self.pending_pass_status = capture.unavailable_reason
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            print(f'RenderView PRO pass setup failed: {error}')
            self.pending_pass_status = 'Could not set up pass capture'
        capture.close()

    def finish(self):
        self.elapsed = self.duration()
        self.started_at = None
        if self.pending_passes is not None:
            self.pending_passes.detach()
            if self.render_frames > 1:
                self.pending_passes.close()
                self.pending_passes = None
        if self.outcome == "Complete":
            try:
                scene = next(scene for scene in bpy.data.scenes if scene.as_pointer() == self.scene)
                self._capture(scene)
            except (OSError, RuntimeError, ValueError, StopIteration) as error:
                print(f"RenderView PRO capture failed: {error}")
                self.outcome = "Capture failed"
        self.restore_region()
        self.restore_render_camera()
        if self.pending_passes is not None:
            self.pending_passes.close()
            self.pending_passes = None
        self.status = self.outcome or "Render failed"
        self.scene = None
        self.outcome = None
        self.pending_info = None

    def restore_render_camera(self):
        if self.restore_camera is not None:
            restore, self.restore_camera = self.restore_camera, None
            restore()

    def duration(self):
        return monotonic() - self.started_at if self.started_at is not None else self.elapsed

    def _capture(self, scene):
        directory = TemporaryDirectory(prefix="renderview-pro-")
        path = Path(directory.name) / "render.exr"
        source_path = path.with_name("patch.exr") if self.region_job else path
        image = None
        region_info = {}
        try:
            with image_export.image_format(scene, '.exr'):
                bpy.data.images["Render Result"].save_render(str(source_path), scene=scene)
            image = bpy.data.images.load(str(source_path), check_existing=False)
            if self.pending_passes:
                try:
                    self.pending_passes.complete()
                except OSError as error:
                    print(f'RenderView PRO pass catalog failed: {error}')
                    self.pending_passes.close()
                    self.pending_passes = None
                else:
                    region_info['View layer'] = self.pending_passes.primary_layer
                    region_info['Pass'] = 'Combined'
            if self.region_job:
                region_info = self.region_job.merge(image, path)
                image_refs.remove(image)
                image = None
                source_path.unlink()
                image = bpy.data.images.load(str(path), check_existing=False)
                if self.passes is not None:
                    if self.pending_passes is None:
                        self.pending_passes = render_passes.PassCapture(scene)
                    self.pending_passes.merge_region(self.passes, self.region_job)
                    region_info['View layer'] = self.passes.primary_layer
                    region_info['Pass'] = 'Combined'
            image_info.attach(image, {
                **(self.pending_info or {'Type': 'Render · settings unavailable'}),
                **region_info,
                'Duration': f'{self.elapsed:.2f} s',
                **({'Memory': self.memory} if self.memory else {}),
                **({'Peak memory': self.peak_memory} if self.peak_memory else {}),
            })
        except Exception:
            if image is not None:
                image_refs.remove(image)
            directory.cleanup()
            raise

        image.name = "RenderView PRO Last Completed"
        image.use_view_as_render = True
        base_signature = self.base_signature if self.region_job and self.base_signature else self.pending_signature
        self.release_image()
        self.passes, self.pending_passes = self.pending_passes, None
        self.pass_status = (self.pending_pass_status or
                            ('Full render required to refresh passes' if self.region_job
                             else 'Blender produced no additional pass buffers'))
        self.image = image
        self.directory = directory
        self.result_valid = self.region_job is None
        self.base_signature = base_signature
        self.last_signature = self.pending_signature
        self.render_slot = bpy.data.images['Render Result'].render_slots.active_index

    def release_image(self):
        if self.passes is not None:
            self.passes.close()
            self.passes = None
        self.pass_status = ''
        self.result_valid = False
        self.base_signature = None
        self.last_signature = None
        self.render_slot = None
        if self.image is not None:
            image_refs.remove(self.image)
            self.image = None
        if self.directory is not None:
            self.directory.cleanup()
            self.directory = None

    def clear_frame(self, scene):
        directory = TemporaryDirectory(prefix="renderview-pro-")
        path = Path(directory.name) / "cleared.exr"
        image = None
        blank = None
        try:
            width, height = region_render.frame_size(scene)
            blank = bpy.data.images.new("RenderView PRO Clear", width, height, alpha=True, float_buffer=True)
            blank.generated_color = (0.0, 0.0, 0.0, 0.0)
            with image_export.image_format(scene, '.exr'):
                blank.save_render(str(path), scene=scene)
            image = bpy.data.images.load(str(path), check_existing=False)
            if tuple(image.size) != (width, height) or not image.is_float or image.channels != 4:
                raise ValueError('Could not create the transparent RGBA buffer')
            image_info.attach(image, {'Type': 'Cleared frame buffer'})
        except Exception:
            image_refs.remove(image)
            directory.cleanup()
            raise
        finally:
            image_refs.remove(blank)
        self.clear()
        image.name = "RenderView PRO Cleared Frame Buffer"
        image.use_view_as_render = True
        self.image = image
        self.directory = directory
        self.status = "Frame buffer cleared"

    def clear(self):
        self.restore_region()
        self.restore_render_camera()
        if self.pending_passes is not None:
            self.pending_passes.close()
            self.pending_passes = None
        self.release_image()
        self.scene = None
        self.outcome = None
        self.status = ""
        self.started_at = None
        self.elapsed = None
        self.pending_info = None
        self.pending_signature = None
        self.memory = self.peak_memory = ''

    def restore_region(self):
        if self.region_job is not None:
            self.region_job.restore()
            self.region_job = None


session = RenderSession()


@persistent
def before_render(scene):
    if session.scene == scene.as_pointer():
        session.render_frames += 1
        if session.render_frames > 1 and session.pending_passes is not None:
            # Blender can retain the evaluated graph until the animation job ends.
            session.pending_passes.detach()
            session.pending_passes.discard_patches()
            session.pending_pass_status = 'Render a still image to capture passes'
        session.pending_info = image_info.render_info(scene)
        if session.region_job or not scene.render.use_border:
            session.pending_signature = region_render.signature(scene)


@persistent
def render_stats(message, *_unused):
    if session.scene is not None:
        for name, value in re.findall(r'\b(Mem|Peak):\s*([\d.]+\s*[KMGTP]?(?:i?B)?)', message):
            if name == 'Mem':
                session.memory = value.strip()
            else:
                session.peak_memory = value.strip()


@persistent
def complete(scene):
    if session.scene == scene.as_pointer():
        session.outcome = "Complete"


@persistent
def cancel(scene):
    if session.scene == scene.as_pointer():
        session.outcome = "Cancelled"
