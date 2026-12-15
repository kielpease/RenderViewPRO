"""Track renders launched by the viewer and retain the last completed image."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import bpy
from bpy.app.handlers import persistent

from . import image_info
from . import image_refs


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

    def start(self, scene):
        self.result_valid = False
        self.scene = scene.as_pointer()
        self.outcome = None
        self.status = "Rendering"
        self.started_at = monotonic()
        self.elapsed = None
        self.pending_info = None

    def finish(self):
        self.elapsed = self.duration()
        self.started_at = None
        if self.outcome == "Complete":
            try:
                scene = next(scene for scene in bpy.data.scenes if scene.as_pointer() == self.scene)
                self._capture(scene)
            except (OSError, RuntimeError, ValueError, StopIteration) as error:
                print(f"RenderView PRO capture failed: {error}")
                self.outcome = "Capture failed"
        self.status = self.outcome or "Render failed"
        self.scene = None
        self.outcome = None
        self.pending_info = None

    def duration(self):
        return monotonic() - self.started_at if self.started_at is not None else self.elapsed

    def _capture(self, scene):
        directory = TemporaryDirectory(prefix="renderview-pro-")
        path = str(Path(directory.name) / "render.exr")
        settings = scene.render.image_settings
        media_type, file_format = settings.media_type, settings.file_format
        color_mode, color_depth = settings.color_mode, settings.color_depth
        interleave = settings.use_exr_interleave
        try:
            try:
                settings.media_type = 'IMAGE'
                settings.file_format = 'OPEN_EXR'
                settings.color_mode = 'RGBA'
                settings.color_depth = '32'
                settings.use_exr_interleave = False
                bpy.data.images["Render Result"].save_render(path, scene=scene)
            finally:
                settings.media_type = media_type
                settings.file_format = file_format
                settings.color_mode = color_mode
                settings.color_depth = color_depth
                settings.use_exr_interleave = interleave
            image = bpy.data.images.load(path, check_existing=False)
            image_info.attach(image, {
                **(self.pending_info or {'Type': 'Render · settings unavailable'}),
                'Duration': f'{self.elapsed:.2f} s',
            })
        except Exception:
            directory.cleanup()
            raise

        image.name = "RenderView PRO Last Completed"
        image.use_view_as_render = True
        self.release_image()
        self.image = image
        self.directory = directory
        self.result_valid = True
        self.render_slot = bpy.data.images['Render Result'].render_slots.active_index

    def release_image(self):
        self.result_valid = False
        self.render_slot = None
        if self.image is not None:
            image_refs.remove(self.image)
            self.image = None
        if self.directory is not None:
            self.directory.cleanup()
            self.directory = None

    def clear(self):
        self.release_image()
        self.scene = None
        self.outcome = None
        self.status = ""
        self.started_at = None
        self.elapsed = None
        self.pending_info = None


session = RenderSession()


@persistent
def before_render(scene):
    if session.scene == scene.as_pointer():
        session.pending_info = image_info.render_info(scene)


@persistent
def complete(scene):
    if session.scene == scene.as_pointer():
        session.outcome = "Complete"


@persistent
def cancel(scene):
    if session.scene == scene.as_pointer():
        session.outcome = "Cancelled"
