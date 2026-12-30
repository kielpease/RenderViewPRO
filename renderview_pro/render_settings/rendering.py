"""Camera-locked, cancellable still-render queue using Blender's native renderer."""

import bpy
from bpy.app.handlers import persistent
from .frames import selected_frames
from .output import sequence_template
from . import output_paths

from .scene_settings import SETTINGS, migrate
_job = None
_status = 'Ready'


def camera_poll(self, obj):
    return obj.type == 'CAMERA'


class RENDERVIEWPRO_SETTINGS_PG_settings(bpy.types.PropertyGroup):
    mode: bpy.props.EnumProperty(name='Frames', default='SINGLE', items=(
        ('SINGLE', 'Single Frame', 'Render the current frame to Render Result'),
        ('CUSTOM', 'Custom Frames', 'Save an image sequence, for example 1-4,5,8'),
        ('ALL', 'All Frames', 'Save the scene start/end range using its frame step')))
    frames: bpy.props.StringProperty(name='Frame List', default='1-4,5,8', maxlen=4096)
    separator: bpy.props.EnumProperty(name='Frame Separator', default='UNDERSCORE', items=(
        ('UNDERSCORE', 'Underscore (_)', 'render_0001.png'),
        ('DOT', 'Dot (.)', 'render.0001.png'),
        ('NONE', 'None', 'render0001.png')))
    camera: bpy.props.PointerProperty(name='Render Camera', type=bpy.types.Object,
                                     poll=camera_poll)
    use_material_override: bpy.props.BoolProperty(name='Material Override')
    override_material: bpy.props.PointerProperty(name='Material', type=bpy.types.Material)
    legacy_imported: bpy.props.BoolProperty(options={'HIDDEN'})
    auto_output_directory: bpy.props.StringProperty(options={'HIDDEN'})


def effective_camera(scene):
    """Prefer the explicit choice, then scene camera, then a scene camera by name."""
    chosen = getattr(scene, SETTINGS).camera
    if chosen is not None:
        return chosen if chosen.type == 'CAMERA' and chosen.name in scene.objects else None
    if scene.camera and scene.camera.name in scene.objects:
        return scene.camera
    return next(iter(sorted((o for o in scene.objects if o.type == 'CAMERA'),
                            key=lambda o: o.name.casefold())), None)


def initialize_camera(scene):
    """Freeze the available default at panel opening or render start, never drawing."""
    settings = getattr(scene, SETTINGS)
    if settings.camera is None:
        settings.camera = effective_camera(scene)


def busy():
    return _job is not None


def owns_render(scene):
    return bool(_job and _job['waiting'] and _job['scene'] == scene)


def status():
    return _status


def _redraw():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            area.tag_redraw()


def _restore(job):
    scene = job['scene']
    try:
        live = scene.name in bpy.data.scenes
    except ReferenceError:
        live = False
    if not live:
        return
    for layer, material in job.get('original_overrides', ()):
        try:
            layer.material_override = material
        except ReferenceError:
            try:
                layer.material_override = None
            except ReferenceError:
                pass
    scene.render.filepath = job['filepath']
    for marker, camera in job['markers']:
        try:
            marker.camera = camera
        except ReferenceError:
            pass  # The user removed the marker while this job was running.
    scene.frame_set(job['original_frame'], subframe=job['subframe'])
    try:
        scene.camera = job['original_camera']
    except ReferenceError:
        scene.camera = None  # The original camera was deleted during rendering.


def _finish(message):
    global _job, _status
    job, _job = _job, None
    if job:
        _restore(job)
    _status = message
    _redraw()


def _finish_viewer_frame(job):
    """Complete the shared viewer buffer after a single-frame settings render."""
    if job.get('capture_viewer'):
        from .. import _finish_render
        _finish_render()


def _apply_material_override(job):
    material = job['override_material']
    if material is None:
        return
    for layer in job['scene'].view_layers:
        if not any(saved_layer == layer for saved_layer, _ in job['original_overrides']):
            job['original_overrides'].append((layer, layer.material_override))
        layer.material_override = material


def start(context):
    """Validate completely before changing scene state or scheduling a renderer."""
    global _job, _status
    if _job or bpy.app.is_job_running('RENDER'):
        raise ValueError('A render is already running')
    scene = context.scene
    settings = migrate(scene)
    if scene.render.engine not in {'CYCLES', 'BLENDER_EEVEE'}:
        raise ValueError('This build supports Cycles and EEVEE; V-Ray is planned')
    camera = effective_camera(scene)
    if camera is None:
        raise ValueError('Choose a camera belonging to this scene, or add a camera first')
    if settings.use_material_override and settings.override_material is None:
        raise ValueError('Choose a material for the render override')
    frames = selected_frames(settings.mode, scene.frame_current, scene.frame_start,
                             scene.frame_end, scene.frame_step, settings.frames)
    save_sequence = settings.mode != 'SINGLE'
    if save_sequence and scene.render.is_movie_format:
        raise ValueError('Choose an image format such as PNG or OpenEXR for frame sequences')
    output_paths.initialize(scene)
    if save_sequence and not scene.render.filepath.strip():
        raise ValueError('Set the output path before rendering a frame sequence')
    initialize_camera(scene)
    template = sequence_template(scene.render.filepath, scene.render.file_extension,
        {'UNDERSCORE': '_', 'DOT': '.', 'NONE': ''}[settings.separator], scene.render.use_file_extension)
    _job = {'scene': scene, 'window': context.window, 'camera': camera,
            'frames': frames, 'index': 0, 'save': save_sequence,
            'capture_viewer': settings.mode == 'SINGLE' and len(frames) == 1,
            'filepath': scene.render.filepath, 'original_camera': scene.camera,
            'output_template': template,
            'original_frame': scene.frame_current, 'subframe': scene.frame_subframe,
            'markers': [(m, m.camera) for m in scene.timeline_markers if m.camera],
            'override_material': settings.override_material if settings.use_material_override else None,
            'original_overrides': [],
            'waiting': False, 'result': None, 'stop': False}
    _status = f'Queued {len(frames)} frame(s) with {camera.name}'
    if not bpy.app.timers.is_registered(_advance):
        bpy.app.timers.register(_advance, first_interval=0.1)
    _redraw()


def _advance():
    """Advance only on the main thread after native render jobs have finished."""
    global _status
    if _job is None:
        return None
    job = _job
    try:
        if bpy.app.is_job_running('RENDER'):
            return 0.2
        if job['waiting']:
            if job['result'] is None:
                return 0.2
            if job['result'] == 'CANCELLED':
                _finish_viewer_frame(job)
                _finish('Render cancelled; remaining frames skipped')
                return None
            _finish_viewer_frame(job)
            job['index'] += 1
            job['waiting'] = False
        if job['stop']:
            _finish('Stopped after the current frame')
            return None
        if job['index'] == len(job['frames']):
            _finish(f'Completed {len(job["frames"])} frame(s)')
            return None
        scene, camera = job['scene'], job['camera']
        if scene.name not in bpy.data.scenes or camera.name not in scene.objects:
            raise ValueError('The render scene or chosen camera is no longer available')
        window = job['window']
        if window not in list(bpy.context.window_manager.windows) or window.scene != scene:
            raise ValueError('The source scene/window changed; reopen Render Controls')
        _apply_material_override(job)
        # Native camera markers must not override this job's explicit camera.
        for marker, _camera in job['markers']:
            marker.camera = None
        frame = job['frames'][job['index']]
        scene.frame_set(frame)
        scene.camera = camera
        scene.render.filepath = job['filepath']
        if job['save']:
            scene.render.filepath = job['output_template']
            scene.render.filepath = scene.render.frame_path(frame=frame)
        job['result'] = None
        job['waiting'] = True
        _status = f'Rendering frame {frame} ({job["index"] + 1}/{len(job["frames"])}) — {camera.name}'
        _redraw()
        from .. import _show_render_viewer, _refresh_viewer, render_session
        if not job.get('viewer_opened'):
            if not _show_render_viewer(window):
                raise ValueError('Could not open the RenderView PRO frame buffer')
            job['viewer_opened'] = True
        if job['capture_viewer']:
            render_session.session.start(scene)
            render_session.session.prepare_passes(scene)
            _refresh_viewer()
        area = max(window.screen.areas, key=lambda item: item.width * item.height)
        region = next(r for r in area.regions if r.type == 'WINDOW')
        view = bpy.context.preferences.view
        previous_display = view.render_display_type
        try:
            view.render_display_type = 'NONE'
            with bpy.context.temp_override(window=window, area=area, region=region):
                result = bpy.ops.render.render('INVOKE_DEFAULT', animation=False,
                                              write_still=job['save'], use_viewport=False,
                                              scene=scene.name)
        finally:
            view.render_display_type = previous_display
        if 'CANCELLED' in result:
            _finish_viewer_frame(job)
            _finish('Render could not start')
            return None
        if 'FINISHED' in result:
            job['result'] = 'COMPLETE'
        return 0.2
    except (RuntimeError, ValueError, ReferenceError) as error:
        if _job is not None:
            _finish_viewer_frame(_job)
        _finish(f'Render stopped: {error}')
        print('Blender Render Controls:', _status)
        return None


def _record(scene, result):
    if _job and _job['scene'] == scene and _job['waiting']:
        _job['result'] = result


@persistent
def render_complete(scene, *_args):
    _record(scene, 'COMPLETE')


@persistent
def render_cancel(scene, *_args):
    _record(scene, 'CANCELLED')


@persistent
def cleanup(*_args):
    """Drop pending frames and restore temporary scene settings on load/disable."""
    if bpy.app.timers.is_registered(_advance):
        bpy.app.timers.unregister(_advance)
    _finish('Ready')


class RENDERVIEWPRO_SETTINGS_OT_start(bpy.types.Operator):
    bl_idname = 'renderview_pro.start_render_queue'
    bl_label = 'Render'
    bl_description = 'Render the selected frames and open or focus the frame buffer (Ctrl+Enter)'

    def execute(self, context):
        from ._shared import floating
        try:
            with floating.invocation_context(context):
                start(context)
        except (ValueError, RuntimeError) as error:
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        return {'FINISHED'}


class RENDERVIEWPRO_SETTINGS_OT_stop(bpy.types.Operator):
    bl_idname = 'renderview_pro.stop_render_queue'
    bl_label = 'Stop After Current Frame'
    bl_description = 'Skip pending frames; use Escape in the native render window to cancel immediately'

    def execute(self, context):
        if _job:
            _job['stop'] = True
        return {'FINISHED'}


class RENDERVIEWPRO_SETTINGS_OT_use_png(bpy.types.Operator):
    bl_idname = 'renderview_pro.settings_use_png'
    bl_label = 'Use PNG'
    bl_description = 'Set this scene output to PNG; save the blend file to keep it'
    bl_options = {'INTERNAL'}  # Retain the old operator for existing custom actions.

    def execute(self, context):
        from ._shared import floating
        if busy():
            self.report({'WARNING'}, 'Wait until this render job finishes')
            return {'CANCELLED'}
        try:
            with floating.invocation_context(context):
                image = context.scene.render.image_settings
                if 'media_type' in image.bl_rna.properties:
                    image.media_type = 'IMAGE'
                image.file_format = 'PNG'
        except (ValueError, RuntimeError) as error:
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        return {'FINISHED'}


CLASSES = (RENDERVIEWPRO_SETTINGS_PG_settings, RENDERVIEWPRO_SETTINGS_OT_start,
           RENDERVIEWPRO_SETTINGS_OT_stop, RENDERVIEWPRO_SETTINGS_OT_use_png)


def register(resources):
    """Attach scene settings and handlers to the caller's reverse-cleanup stack."""
    for cls in CLASSES:
        bpy.utils.register_class(cls)
        resources.callback(bpy.utils.unregister_class, cls)
    setattr(bpy.types.Scene, SETTINGS, bpy.props.PointerProperty(type=RENDERVIEWPRO_SETTINGS_PG_settings))
    resources.callback(delattr, bpy.types.Scene, SETTINGS)
    for handlers, callback in ((bpy.app.handlers.render_complete, render_complete),
                               (bpy.app.handlers.render_cancel, render_cancel),
                               (bpy.app.handlers.save_post, output_paths.after_save),
                               (bpy.app.handlers.load_pre, cleanup)):
        handlers.append(callback)
        resources.callback(handlers.remove, callback)
    resources.callback(cleanup)
