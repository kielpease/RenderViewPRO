"""Detached Blender Image Editor for render inspection."""
from math import isclose
from pathlib import Path
import sys

import bpy
from bpy_extras.io_utils import ImportHelper, ExportHelper
from bpy.app.handlers import persistent
from bpy.utils import previews

from . import render_session
from . import window_size
from . import background
from . import pixel_inspector
from . import image_export
from . import image_info
from . import slots
from . import levels
from . import levels_adjustments
from . import image_refs
from . import comparison
from . import open_guard
from . import region_render
from . import render_camera
from . import render_settings
from . import live_preview
from . import storage_paths
from .render_settings import rendering as settings_rendering

_viewer = None
_session = render_session.session
_toolbar_icons = None
_native_render_scene = None
_native_viewer_opened = False
_native_enabled = True
_previous_native_display = ""
_viewer_size = window_size.ViewerSize()
_check_restored_windows = True
_viewer_screen_key = "renderview_pro_viewer"
_native_header_draw = None
_native_tool_header_draw = None
_annotation_keys = set()
_undo_images = None
_image_view_sequence=0
_pending_view_origin=None


def _draw_image_header(self, context):
    if (live_preview.active() and context.area is not None
            and context.area.as_pointer() == live_preview._state['area']):
        return
    if _in_viewer(context):
        _draw_header(self, context)
    else:
        _native_header_draw(self, context)


def _draw_job_header(self, context):
    if _in_viewer(context):
        if bpy.app.is_job_running('RENDER'):
            self.layout.template_running_jobs()
    else:
        _native_tool_header_draw(self, context)


def _install_viewer_header():
    global _native_header_draw, _native_tool_header_draw
    tool = bpy.types.IMAGE_HT_tool_header
    tool.append(_draw_job_header)
    tool.remove(_draw_job_header)
    for index, callback in enumerate(tool.draw._draw_funcs):
        if callback.__module__ == 'bl_ui.space_image' and callback.__qualname__ == 'IMAGE_HT_tool_header.draw':
            _native_tool_header_draw = callback
            tool.draw._draw_funcs[index] = _draw_job_header
            break
    header = bpy.types.IMAGE_HT_header
    # Initialize Blender's extensible draw callback list through its public API.
    # Replace only the native callback, preserving other extensions and ordering.
    header.append(_draw_header)
    header.remove(_draw_header)
    callbacks = header.draw._draw_funcs
    for index, callback in enumerate(callbacks):
        if getattr(callback, '__module__', None) == 'bl_ui.space_image' and getattr(callback, '__qualname__', None) == 'IMAGE_HT_header.draw':
            _native_header_draw = callback
            callbacks[index] = _draw_image_header
            return
    raise RuntimeError("RenderView PRO could not locate Blender's native Image Editor header")


def _restore_native_header():
    global _native_header_draw
    callbacks = getattr(bpy.types.IMAGE_HT_header.draw, '_draw_funcs', ())
    if _native_header_draw is not None and _draw_image_header in callbacks:
        callbacks[callbacks.index(_draw_image_header)] = _native_header_draw
    _native_header_draw = None
    callbacks = getattr(bpy.types.IMAGE_HT_tool_header.draw, '_draw_funcs', ())
    if _draw_job_header in callbacks:
        callbacks[callbacks.index(_draw_job_header)] = _native_tool_header_draw


def _owned_viewer_area(window):
    if window is None or _viewer is None:
        return None
    viewer_window, viewer_screen, viewer_area = _viewer
    if window.as_pointer() != viewer_window or window.screen.as_pointer() != viewer_screen:
        return None
    return next(
        (area for area in window.screen.areas
         if area.as_pointer() == viewer_area and area.type in {'IMAGE_EDITOR', 'VIEW_3D'}),
        None,
    )


def _viewer_area(window):
    # Image-only tools must never run against a live 3D viewport.
    area = _owned_viewer_area(window)
    return area if area is not None and area.type == 'IMAGE_EDITOR' else None


def _in_viewer(context):
    area = _viewer_area(context.window)
    return area is not None and area == context.area


def _has_viewer(context):
    return any(_owned_viewer_area(window) is not None for window in context.window_manager.windows)


def _configure_viewer(window, area):
    global _viewer
    space = area.spaces.active
    space.show_gizmo_navigate = False
    space.overlay.show_text_info = False
    window.screen[_viewer_screen_key] = True
    _viewer = (window.as_pointer(), window.screen.as_pointer(), area.as_pointer())
    _sync_job_strip(window, area)


def _sync_job_strip(window, area):
    active = bpy.app.is_job_running('RENDER')
    space = area.spaces.active
    if space.show_region_tool_header != active:
        space.show_region_tool_header = active
        area.tag_redraw()
    region = next((r for r in area.regions if r.type == 'TOOL_HEADER'), None)
    if active and region and region.height > 1 and region.alignment != 'BOTTOM':
        with bpy.context.temp_override(window=window, area=area, region=region):
            bpy.ops.screen.region_flip()


def _recover_viewer(context):
    if _viewer is None:
        return
    window = next((window for window in context.window_manager.windows
                   if window.as_pointer() == _viewer[0]), None)
    if window is None or _viewer_area(window) is not None:
        return
    # Deleting the workspace a temporary window opened in can replace its
    # screen. Recover only our existing, single-editor temporary window.
    areas = tuple(window.screen.areas)
    if window.screen.is_temporary and len(areas) == 1 and areas[0].type == 'IMAGE_EDITOR':
        area = areas[0]
        _configure_viewer(window, area)
        if _viewer_size.last_zoom is not None:
            _viewer_size.pending_zoom = _viewer_size.last_zoom
        _refresh_viewer()
        slots.apply_visibility(area)
        pixel_inspector.start(window, area)


def _close_restored_viewers(context):
    for window in tuple(context.window_manager.windows):
        if window.parent is None or _viewer_area(window) is not None:
            continue
        screen = window.screen
        areas = [area for area in screen.areas if area.type != 'TOPBAR']
        if len(areas) != 1 or areas[0].type != 'IMAGE_EDITOR':
            continue
        image = areas[0].spaces.active.image
        legacy_viewer = (screen.name.split(".", 1)[0] == "temp"
                         and image is not None and image.type == 'RENDER_RESULT')
        if screen.get(_viewer_screen_key, False) or legacy_viewer:
            with context.temp_override(window=window, area=None, region=None):
                bpy.ops.wm.window_close()


_opened_image = None
_current_cleared = False
_tool_panel = None
_tool_sidebar = None


def _replace_opened_image(image=None):
    global _opened_image, _current_cleared
    slots.current()
    previous, _opened_image = _opened_image, image
    if image is not None:
        _current_cleared = False
    _refresh_viewer()
    if image_refs.alive(previous) and not previous.users:
        bpy.data.images.remove(previous)


def _display_image():
    return levels_adjustments.preview_for(_base_display_image())


def _active_pass_capture():
    return slots.selected_passes() if slots.selected_image() is not None else _session.passes


def _active_pass_base_image():
    return slots.selected_image() or _session.image


def _base_display_image():
    _discard_removed_images()
    if _session.region_job is not None:
        return _session.image
    selected_slot = slots.selected_image() if _session.status != 'Rendering' else None
    if selected_slot is not None:
        capture = slots.selected_passes()
        if capture is not None and capture.selected >= 0:
            preview = capture.displayed()
            if preview is not None:
                return preview
        return selected_slot
    if _current_cleared and _session.status != 'Rendering':
        return _session.image
    if _opened_image is not None and _session.status != 'Rendering':
        return _opened_image
    capture = _active_pass_capture()
    if _session.scene is None and capture and not comparison.enabled():
        preview = capture.displayed()
        if preview is not None:
            return preview
    if _session.status in {"Cancelled", "Render failed", "Capture failed"} and _session.image:
        return _session.image
    if _session.status != 'Rendering' and _session.image is not None:
        return _session.image
    return bpy.data.images.get("Render Result")


def _current_source():
    _discard_removed_images()
    if _session.scene is not None:
        return None
    return _opened_image if _opened_image is not None else _session.image


def _passes_for_image(image):
    return _session.passes if image is _session.image else None


def _default_save_stem(image, scene, *, project_path=None):
    """Choose the blend-file name for renders, and the source name for imports."""
    metadata = image.get(image_info.INFO, {})
    try:
        scene_name = metadata.get('Scene')
        recorded_project = metadata.get('Project', '')
    except AttributeError:
        scene_name = recorded_project = ''
    if scene_name:
        project_path = project_path if project_path is not None else bpy.data.filepath
        project_path = project_path or recorded_project
        if project_path and project_path != 'Unsaved project':
            project_stem = Path(project_path).stem
            if project_stem:
                return bpy.path.clean_name(project_stem) or 'Scene'
        return bpy.path.clean_name(scene_name) or 'Scene'
    if image == _session.image or image.source != 'FILE':
        return bpy.path.clean_name(scene.name) or 'Scene'
    return Path(bpy.path.abspath(image.filepath, library=image.library)).stem or 'image'


def _clear_levels_previews():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type != 'IMAGE_EDITOR' or area.spaces.active.image is None:
                continue
            source_name = area.spaces.active.image.get(levels_adjustments.SOURCE)
            if source_name:
                area.spaces.active.image = bpy.data.images.get(source_name)
    levels_adjustments.clear()


def _discard_removed_images():
    global _opened_image
    if _opened_image is not None and not image_refs.alive(_opened_image):
        _opened_image=None
    if _session.image is not None and not image_refs.alive(_session.image):
        _session.image=None
        _session.result_valid=False


@persistent
def _before_undo(_unused):
    global _undo_images,_opened_image
    live_preview.stop()
    levels.deactivate()
    levels.clear_histogram()
    _clear_levels_previews()
    try:
        slots.sync_notes()
    except (OSError,ValueError,ReferenceError) as failure:
        slots.error=f'Could not preserve note before Undo/Redo: {failure}'
    _undo_images=(image_refs.describe(_opened_image),image_refs.describe(_session.image),slots._selected,comparison.enabled())
    comparison.disable()
    comparison.clear()
    if _session.passes:
        _session.passes.unload()
    # Do not let draw/timer callbacks dereference pre-undo RNA while Blender
    # swaps its database. Disk originals and Python metadata remain intact.
    _opened_image=None
    _session.image=None
    _session.result_valid=False
    slots._image=None
    pixel_inspector.clear()


@persistent
def _after_undo(_unused):
    global _undo_images,_opened_image,_viewer
    records,_undo_images=_undo_images,None
    _clear_levels_previews()
    if records is None:
        return
    for attribute,record in (('opened',records[0]),('session',records[1])):
        try:
            image=image_refs.restore(record)
        except (OSError,ValueError,RuntimeError) as failure:
            print(f'RenderView PRO could not restore {attribute} after Undo/Redo: {failure}')
            image=None
        if attribute=='opened':
            _opened_image=image
        else:
            _session.image=image
    if _viewer is not None:
        window=next((w for w in bpy.context.window_manager.windows if w.as_pointer()==_viewer[0]),None)
        if window is not None:
            area=next((a for a in window.screen.areas if a.type=='IMAGE_EDITOR'),None)
            if area is not None:
                _viewer=(window.as_pointer(),window.screen.as_pointer(),area.as_pointer())
                window.screen[_viewer_screen_key]=True
    slots._selected=None
    if slots._drawer_module is not None:
        slots._drawer_module.clear()
    if records[2] is not None:
        try:
            slots.select(records[2])
        except (OSError,ValueError,RuntimeError,KeyError) as failure:
            slots.error=f'Could not restore selected slot after Undo/Redo: {failure}'
    _refresh_viewer()
    if records[3]:
        comparison.settings().enabled=True
    for window in bpy.context.window_manager.windows:
        area=_viewer_area(window)
        if area is not None:
            pixel_inspector.start(window,area)


def _set_zoom(window, area, zoom):
    region = next((region for region in area.regions if region.type == 'WINDOW'), None)
    if region is None:
        return False
    with bpy.context.temp_override(window=window, area=area, region=region):
        return bpy.ops.image.view_zoom_ratio.poll() and (
            'FINISHED' in bpy.ops.image.view_zoom_ratio(ratio=zoom)
        )


def _remember_view(context):
    for window in context.window_manager.windows:
        area = _viewer_area(window)
        if area is None:
            continue
        space = area.spaces.active
        if _viewer_size.scene_pointer != window.scene.as_pointer():
            _viewer_size.use_scene(window.scene)
        if _viewer_size.pending_default_frame is not None:
            width, height = _viewer_size.pending_default_frame
            if _viewer_size.resize_to_frame(window, area, width, height,
                                           fit_zoom=False, zoom=_viewer_size.pending_zoom or 100.0):
                _viewer_size.pending_default_frame = None
        zoom = None
        if space.image is not None and (_session.image is not None or space.image.has_data):
            if _viewer_size.pending_zoom is not None:
                if _set_zoom(window, area, _viewer_size.pending_zoom / 100):
                    _viewer_size.pending_zoom = None
            elif space.zoom[0] > 0:
                zoom = space.zoom_percentage
        _viewer_size.title_info = _viewer_title_info(window.scene)
        _viewer_size.remember(zoom)
        return


def _viewer_title_info(scene):
    active = bpy.app.is_job_running('RENDER') or _session.scene is not None
    selected = None if active else slots.selected_image()
    image = selected or _opened_image or _session.image
    fields = dict(image.get(image_info.INFO, {})) if image is not None else {}
    status = _session.status or 'Ready'
    if active:
        status = 'Rendering'
        fields = dict(_session.pending_info or {'Frame': str(scene.frame_current)})
        duration = _session.duration()
        if duration is not None:
            fields['Duration'] = f'{duration:.1f} s'
        fields['Memory'] = _session.memory
        fields['Peak memory'] = _session.peak_memory
    elif selected is not None:
        status = selected.get('renderview_slot_label', 'Kept slot')
    elif status in {'Cancelled', 'Render failed', 'Capture failed'}:
        if _opened_image is not None:
            status += ' · Opened image'
        elif _session.image is not None:
            status += ' · Last completed render'
        elif status == 'Cancelled':
            status += ' · Partial preview'
    elif _opened_image is not None:
        status = _opened_image.name
    details = [f'{label}: {fields[key]}' for label, key in (('Camera', 'Camera'), ('Frame', 'Frame'))
               if fields.get(key)]
    details.append(status)
    if levels_adjustments.active():
        details.append('Levels ON' if not levels_adjustments.error else 'Levels preview error')
    details.extend(f'{label}: {fields[key]}' for label, key in (
        ('Time', 'Duration'), ('Mem', 'Memory'), ('Peak', 'Peak memory')) if fields.get(key))
    return ' | '.join(details)


def _refresh_viewer(preserve_origin=False):
    global _image_view_sequence, _pending_view_origin
    if _session.passes and (slots.selected_image() is not None or comparison.enabled() or _opened_image is not None):
        _session.passes.selected = -1
    for window in bpy.context.window_manager.windows:
        area = _viewer_area(window)
        if area is not None:
            space = area.spaces.active
            image = _display_image()
            if space.image != image:
                zoom = space.zoom_percentage
                region=next((r for r in area.regions if r.type=='WINDOW'),None)
                window_id = window.as_pointer()
                frame = comparison.native_views.get(window_id)
                anchor = None
                if preserve_origin and region is not None and space.image is not None:
                    dimensions = region.width, region.height
                    if _pending_view_origin is not None and _pending_view_origin[:2] == (window_id, zoom):
                        anchor = _pending_view_origin[2]
                    elif frame and frame[:3] == (space.image.as_pointer(), zoom, dimensions):
                        anchor = frame[3]
                _pending_view_origin = None
                _image_view_sequence+=1
                sequence=_image_view_sequence
                space.image = image
                if image is not None and zoom > 0:
                    if preserve_origin:
                        # Retain the current percentage across the image swap.
                        space.zoom_percentage = zoom
                    else:
                        _set_zoom(window, area, zoom / 100)
                    if anchor is not None:
                        pointer = image.as_pointer()
                        _pending_view_origin = (window_id, space.zoom_percentage, anchor)
                        attempts = 0

                        def sync_origin(window=window, area=area, region=region,
                                        sequence=sequence, window_id=window_id,
                                        pointer=pointer, frame=frame, anchor=anchor):
                            global _pending_view_origin
                            nonlocal attempts
                            if sequence != _image_view_sequence:
                                return None
                            try:
                                if _viewer_area(window) == area:
                                    space = area.spaces.active
                                    if (space.image and space.image.as_pointer() == pointer
                                            and _pending_view_origin is not None
                                            and _pending_view_origin[:2] == (window_id, space.zoom_percentage)):
                                        drawn = comparison.native_views.get(window_id)
                                        if (drawn is not None and drawn is not frame
                                                and drawn[:3] == (pointer, space.zoom_percentage, (region.width, region.height))):
                                            offset = tuple((a-b)/(space.zoom_percentage/100) for a,b in zip(drawn[3],anchor))
                                            if any(abs(value) > .1 for value in offset):
                                                with bpy.context.temp_override(window=window,area=area,region=region):
                                                    bpy.ops.image.view_pan(offset=offset)
                                        elif attempts < 20:
                                            attempts += 1
                                            return .02
                            except (ReferenceError,RuntimeError):
                                pass
                            _pending_view_origin = None
                            return None
                        bpy.app.timers.register(sync_origin,first_interval=.02)
            area.tag_redraw()


def _finish_render():
    global _current_cleared
    if _session.scene is None:
        return None
    if bpy.app.is_job_running('RENDER'):
        return 0.1
    _session.finish()
    if _session.status == 'Complete':
        _current_cleared = False
    if _session.status == 'Complete' and _opened_image is not None:
        _replace_opened_image()
    else:
        _refresh_viewer()
    return None


def _preferences(context):
    addon = context.preferences.addons.get(__package__)
    return addon.preferences if addon is not None else None


@persistent
def _native_render_init(scene):
    global _native_render_scene, _native_viewer_opened
    live_preview.stop()
    if settings_rendering.owns_render(scene):
        return
    try:
        slots.current()
    except (OSError,ValueError) as error:
        slots.error = f'Could not save slot note: {error}'
    # Even untracked native renders invalidate the hover snapshot.
    _session.result_valid = False
    if (_native_enabled or _has_viewer(bpy.context)) and (
            _session.scene is None or _session.outcome is not None):
        if _session.scene is not None:
            _session.finish()
        _session.start(scene)
        _session.prepare_passes(scene)
        _native_render_scene = _session.scene
        _native_viewer_opened = False


def _monitor_viewer():
    global _native_render_scene, _native_viewer_opened, _native_enabled, _check_restored_windows
    context = bpy.context
    if context.window_manager is None:
        return 0.1
    live_preview.tick()
    if live_preview.active():
        _viewer_size.title_info = f'{live_preview.engine_label(live_preview._state["source"])} Live Preview'
        _viewer_size.remember()
    if _check_restored_windows:
        _check_restored_windows = False
        _close_restored_viewers(context)
    preferences = _preferences(context)
    if preferences is not None:
        _update_native_render(preferences, context)
    from . import window_focus
    try:
        window_focus.tick(_viewer_size.handle)
    except (OSError, ValueError):
        pass  # A closing native frame must not stop viewer maintenance.
    _recover_viewer(context)
    _remember_view(context)
    slots.tick()
    for window in context.window_manager.windows:
        area = _viewer_area(window)
        if area is not None:
            _sync_job_strip(window, area)
        if area is not None and not bpy.app.is_job_running('RENDER'):
            shown = area.spaces.active.image
            has_preview = shown is not None and bool(shown.get(levels_adjustments.SOURCE))
            if (levels_adjustments.active() or has_preview) and shown != _display_image():
                _refresh_viewer(preserve_origin=True)
            break
    levels_adjustments.prune()
    levels.tick(_viewer_area)
    if comparison.enabled():
        for window in context.window_manager.windows:
            area=_viewer_area(window)
            if area is not None:
                with context.temp_override(window=window,area=area):
                    comparison.prepare(context)
                break
    if _session.scene is not None:
        for window in context.window_manager.windows:
            area = _viewer_area(window)
            if area is not None:
                area.tag_redraw()
    if _native_render_scene is None:
        return 0.1
    if _session.scene != _native_render_scene:
        _native_render_scene = None
        return 0.1
    if not _native_viewer_opened:
        windows = context.window_manager.windows
        window = next((window for window in windows
                       if window.scene.as_pointer() == _native_render_scene),
                      context.window or next(iter(windows), None))
        if window is not None:
            try:
                _native_viewer_opened = _show_render_viewer(window)
            except RuntimeError as error:
                print(f"RenderView PRO could not open the viewer: {error}")
        if _has_viewer(context):
            _native_viewer_opened = True
    if not bpy.app.is_job_running('RENDER') and _session.outcome is not None:
        _finish_render()
        _native_render_scene = None
    return 0.1


@persistent
def _before_file_load(_filepath):
    global _native_render_scene, _native_viewer_opened, _viewer, _opened_image,_undo_images
    global _current_cleared
    global _tool_panel, _tool_sidebar
    live_preview.stop()
    levels.deactivate()
    levels.clear_histogram()
    levels_adjustments.reset()
    _clear_levels_previews()
    _tool_panel = _tool_sidebar = None
    _undo_images=None
    comparison.disable()
    comparison.clear()
    if bpy.context.window_manager is not None:
        _remember_view(bpy.context)
    try:
        slots.reset()
    except (OSError,ValueError,ReferenceError) as error:
        print(f'RenderView PRO could not persist the latest slot note: {error}')
        slots.reset(flush=False)
    _native_render_scene = None
    _native_viewer_opened = False
    _viewer = None
    _opened_image = None
    _current_cleared = False
    _viewer_size.reset_scene()
    render_session.session.clear()
    region_render.clear()
    pixel_inspector.clear()


@persistent
def _after_file_load(_filepath):
    global _check_restored_windows
    _check_restored_windows = True
    _clear_levels_previews()
    comparison.disable()
    comparison.clear()


@persistent
def _after_file_save(_filepath):
    try:
        slots.ensure()
        slots.sync_notes()
    except (OSError,ValueError) as error:
        slots.error = str(error)


def _restore_native_display(context):
    global _previous_native_display
    view = context.preferences.view
    if _previous_native_display and view.render_display_type == 'NONE':
        view.render_display_type = _previous_native_display
    _previous_native_display = ""


def _update_native_render(preferences, context):
    global _native_enabled, _previous_native_display
    _native_enabled = preferences.use_default_viewer or preferences.open_for_native_render
    if bpy.app.background or context is None:
        return
    view = context.preferences.view
    if preferences.use_default_viewer:
        if view.render_display_type != 'NONE':
            preferences.previous_native_display = view.render_display_type
            view.render_display_type = 'NONE'
        saved = preferences.previous_native_display
        _previous_native_display = saved if saved in {'AREA', 'SCREEN', 'WINDOW'} else ""
    elif _previous_native_display:
        _restore_native_display(context)
        preferences.previous_native_display = ""


def _draw_viewer_preferences(layout, preferences):
    layout.prop(preferences, "use_default_viewer")
    row = layout.row()
    row.enabled = not preferences.use_default_viewer
    row.prop(preferences, "open_for_native_render")


class RENDERVIEWPRO_Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    use_default_viewer: bpy.props.BoolProperty(
        name="Use as Default Render Viewer",
        description="Open RenderView PRO instead of Blender's automatic render display",
        default=False,
        update=_update_native_render,
    )
    previous_native_display: bpy.props.StringProperty(options={'HIDDEN'})
    jpeg_quality: bpy.props.IntProperty(
        name="JPEG Quality", default=95, min=1, max=100,
        description="Quality for converted JPEG exports; original file copies are unchanged")
    webp_lossless: bpy.props.BoolProperty(
        name="Lossless WebP", default=True,
        description="Preserve encoded RGB and alpha without lossy WebP compression")
    webp_quality: bpy.props.IntProperty(
        name="WebP Quality", default=90, min=1, max=99,
        description="Quality when Lossless WebP is disabled")
    slot_storage_directory: bpy.props.StringProperty(
        name="Slot Storage Directory", subtype='DIR_PATH', default='',
        description="Optional base folder; each project gets its own library. Empty uses the project's RenderViewPRO folder",
    )
    unsaved_image_directory: bpy.props.StringProperty(
        name='Unsaved Images', subtype='DIR_PATH',
        default=storage_paths.default_unsaved_directory('Images'),
        description='Default render output and viewer export folder before saving the blend file; OS temporary files may be cleaned')
    unsaved_slot_directory: bpy.props.StringProperty(
        name='Unsaved Slots', subtype='DIR_PATH',
        default=storage_paths.default_unsaved_directory('Slots'),
        description='Base for new temporary slot sessions; the active session stays put until save or close. Save the blend to retain slots')
    # Keep the stored identifier so existing users retain their choice.
    use_windows_save_dialog: bpy.props.BoolProperty(
        name="Use Windows File Dialogs",
        description="Use Windows Open and Save As instead of Blender File View",
        default=True,
    )

    open_for_native_render: bpy.props.BoolProperty(
        name="Open Viewer on Native Render",
        description="Open RenderView PRO for Blender Render Image and its shortcut",
        default=True,
        update=_update_native_render,
    )

    def draw(self, context):
        _draw_viewer_preferences(self.layout, self)
        if sys.platform == 'win32':
            self.layout.prop(self, "use_windows_save_dialog")
        quality = self.layout.box()
        quality.label(text="Export Quality")
        quality.prop(self, "jpeg_quality")
        quality.prop(self, "webp_lossless")
        row = quality.row()
        row.enabled = not self.webp_lossless
        row.prop(self, "webp_quality")
        quality.label(text="JPEG exports RGB and discards transparency.")
        storage = self.layout.box()
        storage.label(text='File Locations', icon='FILE_FOLDER')
        storage.label(text='Saved scenes: project folder unless Save To is customized')
        storage.prop(self, "slot_storage_directory", text='Kept Slots Base Override')
        storage.prop(self, 'unsaved_image_directory')
        storage.prop(self, 'unsaved_slot_directory')
        storage.label(text='Unsaved slots are temporary; save the blend to retain them.', icon='INFO')
        slots.draw_storage(storage)


def _use_windows_file_dialogs(context):
    if sys.platform != 'win32':
        return False
    preferences = _preferences(context)
    return preferences is None or preferences.use_windows_save_dialog


class RENDERVIEWPRO_OT_open(bpy.types.Operator):
    bl_idname = "renderview_pro.open"
    bl_label = "Open RenderView PRO"

    @classmethod
    def poll(cls, context):
        return not bpy.app.background and context.window is not None

    def execute(self, context):
        global _viewer, _tool_panel, _tool_sidebar
        windows = context.window_manager.windows
        _recover_viewer(context)
        for window in windows:
            area = _owned_viewer_area(window)
            if area is not None:
                if window.scene != context.scene:
                    live_preview.stop()
                    _remember_view(context)
                    window.scene = context.scene
                    _viewer_size.use_scene(window.scene)
                    _refresh_viewer()
                _viewer_size.focus()
                if area.type == 'IMAGE_EDITOR':
                    pixel_inspector.start(window, area)
                area.tag_redraw()
                self.report({'INFO'}, "RenderView PRO is already open")
                return {'FINISHED'}

        _viewer = None
        _tool_panel = _tool_sidebar = None
        previous = {window.as_pointer() for window in windows}
        native_handles = window_size.window_handles()
        # A true temporary render window has no workspace parent. A regular
        # child window follows its parent's workspace switches and deletions.
        source = context.window
        if source.screen.is_temporary:
            source = next((window for window in windows
                           if not window.screen.is_temporary and window.scene == context.scene), source)
        window = next((window for window in windows
                       if window.scene == source.scene and window.screen.is_temporary
                       and len(window.screen.areas) == 1
                       and any(area.type == 'IMAGE_EDITOR' and area.spaces.active.image is not None
                               and area.spaces.active.image.type == 'RENDER_RESULT'
                               for area in window.screen.areas)), None)
        existing_render_window = window is not None
        if window is None:
            view = context.preferences.view
            previous_display = view.render_display_type
            try:
                view.render_display_type = 'WINDOW'
                with context.temp_override(window=source, area=None, region=None):
                    result = bpy.ops.render.view_show('INVOKE_DEFAULT')
            finally:
                view.render_display_type = previous_display
            if 'FINISHED' not in result:
                return {'CANCELLED'}
            window = next((window for window in windows if window.as_pointer() not in previous
                           and window.screen.is_temporary), None)
        if window is None:
            self.report({'WARNING'}, "Blender did not provide a new window")
            return {'CANCELLED'}

        area = next((area for area in window.screen.areas if area.type == 'IMAGE_EDITOR'), None)
        if area is None:
            self.report({'WARNING'}, "Blender did not provide a render editor")
            return {'CANCELLED'}
        _configure_viewer(window, area)
        area.spaces.active.display_channels = 'COLOR_ALPHA'
        area.spaces.active.image = _display_image()
        area.tag_redraw()
        _viewer_size.attach(native_handles, source.scene,
                            existing_render_window=existing_render_window)
        _viewer_size.focus()
        # Native inspectors belong to their own editor. Slots is a separate
        # overlay and never opens/closes or scales Blender's N panel.
        def initialize_sidebar():
            try:
                if _viewer_area(window)==area:
                    area.spaces.active.show_region_ui=False
                    area.tag_redraw()
            except ReferenceError:
                pass
            return None
        bpy.app.timers.register(initialize_sidebar,first_interval=.05)
        try:
            slots.ensure()
        except (OSError,ValueError) as error:
            slots.error = str(error)
        slots.apply_visibility(area)
        pixel_inspector.start(window, area)
        return {'FINISHED'}


def _show_render_viewer(source_window):
    """Shared render-entry handoff: reuse one viewer and request foreground focus."""
    if bpy.app.background:
        return True
    live_preview.stop()
    with bpy.context.temp_override(window=source_window, area=None, region=None):
        return 'FINISHED' in bpy.ops.renderview_pro.open()


def _restore_live_image(window, area):
    _configure_viewer(window, area)
    _refresh_viewer()
    slots.apply_visibility(area)
    pixel_inspector.start(window, area)


class RENDERVIEWPRO_OT_live_preview(bpy.types.Operator):
    bl_idname = 'renderview_pro.live_preview'
    bl_label = 'Live Preview'
    bl_description = 'Toggle a live EEVEE camera preview using viewport samples; Esc returns to the image viewer'

    @classmethod
    def poll(cls, context):
        return (not bpy.app.background and (_in_viewer(context) or live_preview.active(context.window))
                and (live_preview.active(context.window) or live_preview.supports_engine(context.scene)))

    def execute(self, context):
        if live_preview.active(context.window):
            live_preview.stop()
            return {'FINISHED'}
        if bpy.app.is_job_running('RENDER') or settings_rendering.busy():
            self.report({'WARNING'}, 'Wait for rendering to finish before opening Live Preview')
            return {'CANCELLED'}
        try:
            _remember_view(context)
            live_preview.start(context.window, context.area)
            self.preview_state = live_preview._state
        except (ValueError, RuntimeError, ReferenceError) as error:
            self.report({'ERROR'}, str(error))
            return {'CANCELLED'}
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if live_preview._state is not self.preview_state:
            return {'FINISHED'}
        if (event.value == 'PRESS' and event.type == 'SPACE' and not event.is_repeat
                and not any(getattr(event, key) for key in ('ctrl', 'alt', 'shift', 'oskey'))
                and getattr(context, 'region_popup', None) is None):
            bpy.ops.renderview_pro.preview_pause()
            return {'RUNNING_MODAL'}
        if event.value == 'PRESS' and event.type in {'ESC', 'F12'}:
            live_preview.stop()
            if event.type == 'F12':
                bpy.ops.render.render('INVOKE_DEFAULT', animation=event.ctrl)
            return {'FINISHED'}
        return {'PASS_THROUGH'}


class RENDERVIEWPRO_OT_preview_pause(bpy.types.Operator):
    bl_idname = 'renderview_pro.preview_pause'
    bl_label = 'Play/Pause Live Preview'
    bl_description = 'Pause rendering on the current preview image, or resume live scene updates (Space)'

    @classmethod
    def poll(cls, context):
        return live_preview.active() and context.area is not None and context.area.type == 'VIEW_3D'

    def execute(self, context):
        try:
            live_preview.toggle_pause(context.area)
        except (OSError, RuntimeError, ValueError) as error:
            self.report({'ERROR'}, f'Could not pause the preview: {error}')
            return {'CANCELLED'}
        return {'FINISHED'}


class RENDERVIEWPRO_OT_capture_live_preview(bpy.types.Operator):
    bl_idname = 'renderview_pro.capture_live_preview'
    bl_label = 'Capture Live Preview'
    bl_description = 'Capture the displayed viewport, return to the image viewer, and enable Keep, Save, Inspect and A/B tools'

    @classmethod
    def poll(cls, context):
        return live_preview.active(context.window)

    def execute(self, context):
        source = live_preview._state['source']
        try:
            image = live_preview.capture_image()
            fields = image_info.render_info(source)
            fields['Type'] = 'Live EEVEE viewport capture'
            fields['Samples'] = f'{source.eevee.taa_samples} viewport samples'
            image_info.attach(image, fields)
            live_preview.stop()
            _replace_opened_image(image)
        except (OSError, RuntimeError, ValueError, ReferenceError) as error:
            self.report({'ERROR'}, f'Could not capture the live preview: {error}')
            return {'CANCELLED'}
        return {'FINISHED'}


@persistent
def _before_file_save(_filepath):
    # The linked preview scene is temporary and must never enter saved files.
    live_preview.stop()
    # Derived Levels buffers are session previews, not project image assets.
    _clear_levels_previews()


class RENDERVIEWPRO_OT_render(bpy.types.Operator):
    bl_idname = "renderview_pro.render"
    bl_label = "Render Image"
    bl_description = "Render the current scene into the viewer (F12: Blender Render)"
    region_approval: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        if not RENDERVIEWPRO_OT_open.poll(context):
            return False
        if bpy.app.is_job_running('RENDER'):
            return not _has_viewer(context)
        return True

    def execute(self, context):
        live_preview.stop()
        window, scene = context.window, context.scene
        if settings_rendering.busy():
            self.report({'WARNING'}, 'Wait until the Render Settings queue finishes')
            return {'CANCELLED'}
        if not _show_render_viewer(window):
            return {'CANCELLED'}
        if bpy.app.is_job_running('RENDER'):
            self.report({'INFO'}, "Showing the render already in progress")
            return {'FINISHED'}
        if _session.scene is not None:
            if bpy.app.timers.is_registered(_finish_render):
                bpy.app.timers.unregister(_finish_render)
            _finish_render()

        slots.current()
        job = restore_camera = None
        in_viewer = _viewer_area(window) is not None
        render_region = in_viewer and region_render.enabled and region_render.rectangle is not None
        if self.region_approval and not render_region:
            self.report({'ERROR'}, 'The region is no longer active. Start the render again.')
            return {'CANCELLED'}
        if in_viewer:
            region_render.stop_editing()
        try:
            restore_camera = render_camera.lock(scene)
            if render_region:
                base = None if _opened_image is not None else _session.image
                job = region_render.RegionJob(scene, base, _session.base_signature, region_render.rectangle,
                                              cleared=_current_cleared, approval=self.region_approval,
                                              last_signature=_session.last_signature)
                comparison.disable()
        except region_render.ConfirmRegion as confirmation:
            if restore_camera is not None:
                restore_camera()
            return bpy.ops.renderview_pro.confirm_region(
                'INVOKE_DEFAULT', approval=confirmation.token, changes='\n'.join(confirmation.changes))
        except (ValueError, RuntimeError, ReferenceError) as error:
            if restore_camera is not None:
                restore_camera()
            self.report({'ERROR'}, str(error))
            return {'CANCELLED'}
        view = context.preferences.view
        display_type = view.render_display_type
        _session.start(scene, job, restore_camera)
        # Blender selects its render display during invocation.
        try:
            _refresh_viewer()
            if job is not None:
                job.apply()
            _session.prepare_passes(scene)
            view.render_display_type = 'NONE'
            with context.temp_override(window=window, area=None, region=None):
                result = bpy.ops.render.render('INVOKE_DEFAULT')
        except RuntimeError as error:
            self.report({'ERROR'}, str(error))
            result = {'CANCELLED'}
        finally:
            view.render_display_type = display_type
        if 'CANCELLED' in result:
            _session.finish()
            _refresh_viewer()
            return {'CANCELLED'}
        bpy.app.timers.register(_finish_render, first_interval=0.1)
        return {'FINISHED'}


class RENDERVIEWPRO_OT_confirm_region(bpy.types.Operator):
    bl_idname = 'renderview_pro.confirm_region'
    bl_label = 'Confirm Region Render'
    bl_options = {'INTERNAL'}
    approval: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    changes: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(
            self, width=460, title=self.bl_label, confirm_text='Render Anyway', cancel_default=True)

    def draw(self, context):
        for change in self.changes.splitlines():
            self.layout.label(text=change)
        self.layout.separator()
        self.layout.label(text='Pixels outside the region will keep their previous view and frame.')

    def execute(self, context):
        if not self.approval:
            return {'CANCELLED'}
        return bpy.ops.renderview_pro.render('EXEC_DEFAULT', region_approval=self.approval)


class RENDERVIEWPRO_OT_region(bpy.types.Operator):
    bl_idname = "renderview_pro.region"
    bl_label = "Render Region"
    bl_description = "Toggle region rendering. Drag outside the outline to draw a new region"

    @classmethod
    def poll(cls, context):
        return _in_viewer(context) and not bpy.app.is_job_running('RENDER')

    def execute(self, context):
        region_render.toggle_selection()
        if region_render.enabled:
            comparison.disable()
            slots.current()
            if _session.passes:
                _session.passes.selected = -1
        _refresh_viewer()
        return {'FINISHED'}


def _draw_region():
    context = bpy.context
    if (_in_viewer(context) and slots.selected_image() is None and not comparison.enabled()
            and not (_session.passes and _session.passes.selected >= 0)):
        region_render.draw(context.region)


class RENDERVIEWPRO_OT_render_pass(bpy.types.Operator):
    bl_idname = "renderview_pro.render_pass"
    bl_label = "Show Render Pass"
    index: bpy.props.IntProperty(default=-1, min=-1)

    @classmethod
    def poll(cls, context):
        capture = _active_pass_capture()
        return (_in_viewer(context) and _session.scene is None and capture is not None
                and _active_pass_base_image() is not None)

    def execute(self, context):
        capture = _active_pass_capture()
        combined = _active_pass_base_image()
        if capture is None or combined is None:
            return {'CANCELLED'}
        if self.index >= len(capture.outputs):
            return {'CANCELLED'}
        try:
            comparison.disable()
            region_render.stop_editing()
            capture.select(self.index, combined)
        except (OSError, RuntimeError, ValueError) as error:
            self.report({'ERROR'}, f'Could not show render pass: {error}')
            return {'CANCELLED'}
        pixel_inspector.clear()
        _refresh_viewer(preserve_origin=True)
        return {'FINISHED'}


class RENDERVIEWPRO_PT_render_passes(bpy.types.Panel):
    bl_label = 'Render Passes'
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'HEADER'
    bl_ui_units_x = 13

    @classmethod
    def poll(cls, context):
        return _in_viewer(context)

    def draw(self, context):
        selected_slot = slots.selected_image()
        capture = slots.selected_passes() if selected_slot is not None else _session.passes
        combined = selected_slot if selected_slot is not None else _session.image
        layout = self.layout
        if capture and _session.scene is None and combined is not None and (capture.outputs or capture.stale):
            layout.operator('renderview_pro.render_pass', text=f'{capture.primary_layer} · Combined',
                            icon='CHECKMARK' if capture.selected == -1 else 'NONE').index = -1
            for index, (layer, name, _, _path) in enumerate(capture.outputs):
                layout.operator('renderview_pro.render_pass', text=f'{layer} · {name}',
                                icon='CHECKMARK' if capture.selected == index else 'NONE').index = index
            if capture.stale:
                layout.separator()
                layout.label(text='Full render required to refresh these passes', icon='INFO')
                stale = layout.column()
                stale.enabled = False
                for layer, name, _kind in capture.stale:
                    stale.label(text=f'{layer} · {name} (Stale)')
        elif selected_slot is not None:
            if slots.selected_pass_error():
                layout.label(text=slots.selected_pass_error(), icon='ERROR')
            else:
                layout.label(text='No stored auxiliary passes')
        else:
            layout.label(text=_session.pass_status or 'Render a full frame in the viewer')


class RENDERVIEWPRO_OT_fit(bpy.types.Operator):
    bl_idname = "renderview_pro.fit"
    bl_label = "Fit Render"
    bl_description = "Center and fit the image (double-click the image, F, or Shift+F)"

    @classmethod
    def poll(cls, context):
        return _in_viewer(context)

    def execute(self, context):
        region = next(region for region in context.area.regions if region.type == 'WINDOW')
        with context.temp_override(region=region):
            result = bpy.ops.image.view_all(fit_view=True)
        image = context.space_data.image
        if result != {'FINISHED'} or image is None or min(image.size) <= 0:
            return result
        # Blender's native Fit leaves a generous margin. Use the full canvas
        # so the adjacent Resize Window command can match the image exactly.
        zoom = min(region.width * 100 / image.size[0],
                   region.height * 100 / image.size[1])
        return {'FINISHED'} if _set_zoom(context.window, context.area, round(zoom, 1) / 100) else {'CANCELLED'}


class RENDERVIEWPRO_OT_actual_size(bpy.types.Operator):
    bl_idname = "renderview_pro.actual_size"
    bl_label = "Actual Size"
    bl_description = "Show the render at 1:1 zoom (Numpad 1)"

    @classmethod
    def poll(cls, context):
        return _in_viewer(context)

    def execute(self, context):
        return {'FINISHED'} if _set_zoom(context.window, context.area, 1.0) else {'CANCELLED'}


class RENDERVIEWPRO_MT_render(bpy.types.Menu):
    bl_label = "RenderView PRO"

    def draw(self, context):
        self.layout.operator("renderview_pro.open", text="Open Viewer")
        self.layout.operator("renderview_pro.open_render_settings", text="Open Render Settings")
        self.layout.operator("renderview_pro.render", text="Render in Viewer")
        self.layout.separator()
        preferences = _preferences(context)
        if preferences is not None:
            _draw_viewer_preferences(self.layout, preferences)
        self.layout.menu("RENDERVIEWPRO_MT_settings")


class RENDERVIEWPRO_OT_channel(bpy.types.Operator):
    bl_idname = "renderview_pro.channel"
    bl_label = "Inspect Channel"

    channel: bpy.props.EnumProperty(items=(
        ('COLOR_ALPHA', "RGB", "RGB colors with alpha transparency"),
        ('RED', "Red", "Red channel in grayscale"),
        ('GREEN', "Green", "Green channel in grayscale"),
        ('BLUE', "Blue", "Blue channel in grayscale"),
        ('ALPHA', "Alpha", "Alpha channel in grayscale"),
    ))

    @classmethod
    def description(cls, context, properties):
        channel=properties.channel
        if channel=='COLOR_ALPHA':
            return 'Show full RGB color with alpha transparency (C)'
        label,key={'RED':('red','R'),'GREEN':('green','G'),'BLUE':('blue','B'),'ALPHA':('alpha','A')}[channel]
        detail='black is transparent, white is opaque' if channel=='ALPHA' else 'black is zero intensity, white is high intensity'
        return f'Show {label} channel intensity as grayscale; {detail}. Press {key} again for RGB ({key})'

    @classmethod
    def poll(cls, context):
        return _in_viewer(context) and context.region is not None and context.region.type in {'WINDOW', 'HEADER'}

    def execute(self, context):
        space = context.space_data
        space.display_channels = 'COLOR_ALPHA' if space.display_channels == self.channel else self.channel
        context.area.tag_redraw()
        return {'FINISHED'}


class RENDERVIEWPRO_MT_settings(bpy.types.Menu):
    bl_label = "Native Blender Render Display"

    def draw(self, context):
        view = context.preferences.view
        preferences = _preferences(context)
        if preferences is not None and preferences.use_default_viewer:
            self.layout.label(text="RenderView PRO is the default viewer")
            return
        for mode in ('NONE', 'AREA', 'SCREEN', 'WINDOW'):
            self.layout.prop_enum(view, "render_display_type", mode)


def _update_image_file_type(operator, context):
    """Synchronize bottom-panel changes through public file-browser properties."""
    opening = hasattr(operator, 'file_filter')
    if opening:
        pattern = image_export.OPEN_FILTER_GLOBS[operator.file_filter]
    else:
        pattern = image_export.FORMAT_GLOBS[operator.file_format]
        if operator.filepath and not operator.filepath.endswith(('\\', '/')):
            operator.filepath = str(image_export.export_path(operator.filepath, operator.file_format))
    operator.filter_glob = pattern
    space = context.space_data if context is not None else None
    if space is None or space.type != 'FILE_BROWSER':
        return
    active = space.active_operator
    if active is None or active.bl_rna.identifier != operator.bl_rna.identifier or space.params is None:
        return
    space.params.filter_glob = pattern
    if not opening and operator.filepath:
        space.params.filename = Path(operator.filepath).name
    context.area.tag_redraw()


class RENDERVIEWPRO_OT_open_image(bpy.types.Operator, ImportHelper):
    bl_idname = "renderview_pro.open_image"
    bl_label = "Open Image"
    bl_description = "Open a PNG, OpenEXR, JPEG, WebP, or TIFF image in this viewer (Ctrl+O)"
    target:bpy.props.EnumProperty(items=(('A','Open as A','Replace the current image with protection'),
        ('SLOT','Open into Slot','Keep the imported image in a new slot; preserve A and B'),
        ('B','Open as B','Keep the imported image as reference B; preserve A')),default='A',options={'HIDDEN','SKIP_SAVE'})
    approved:bpy.props.BoolProperty(default=False,options={'HIDDEN','SKIP_SAVE'})
    expected_current:bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})
    check_current:bpy.props.BoolProperty(default=False,options={'HIDDEN','SKIP_SAVE'})
    filter_glob: bpy.props.StringProperty(default=image_export.ALL_FORMAT_GLOBS, options={'HIDDEN'})
    file_filter: bpy.props.EnumProperty(name="File Type", items=(
        ('ALL', "All Supported", "Show PNG, OpenEXR, JPEG, WebP, and TIFF images"),
        ('PNG', "PNG (.png)", "Show PNG images"),
        ('OPEN_EXR', "OpenEXR (.exr)", "Show OpenEXR images"),
        ('JPEG', "JPEG (.jpg, .jpeg)", "Show JPEG images"),
        ('WEBP', "WebP (.webp)", "Show WebP images"),
        ('TIFF', "TIFF (.tif, .tiff)", "Show TIFF images"),
    ), default='ALL', update=_update_image_file_type)

    def check(self, context):
        pattern = image_export.OPEN_FILTER_GLOBS[self.file_filter]
        changed = self.filter_glob != pattern
        self.filter_glob = pattern
        return changed

    def draw(self, context):
        # File type is displayed beneath the filename/actions row.
        pass

    @classmethod
    def poll(cls, context):
        return _in_viewer(context) and _session.scene is None and not bpy.app.is_job_running('RENDER')

    def invoke(self, context, event):
        if self.target=='A' and not self.approved and open_guard.needed():
            return bpy.ops.renderview_pro.open_guard('INVOKE_DEFAULT')
        self.expected_current=open_guard.revision()
        self.check_current=True
        image, _reason = pixel_inspector.source_image(context.space_data)
        directory = (str(Path(bpy.path.abspath(image.filepath, library=image.library)).parent)
                     if image is not None and image != _session.image else bpy.path.abspath('//'))
        self.file_filter = 'ALL'
        self.check(context)
        if not _use_windows_file_dialogs(context):
            self.filepath = str(Path(directory)) + '/'
            return ImportHelper.invoke(self, context, event)
        from . import save_dialog
        try:
            selection = save_dialog.choose_open(owner=_viewer_size.handle, directory=directory)
        except OSError as error:
            self.report({'ERROR'}, f"Could not open file dialog: {error}")
            return {'CANCELLED'}
        if selection is None:
            return {'CANCELLED'}
        self.filepath = selection
        return self.execute(context)

    def execute(self, context):
        if self.target=='A' and (self.check_current or self.expected_current) and self.expected_current!=open_guard.revision():
            self.report({'ERROR'},'Current A changed while choosing a file; choose Open again')
            return {'CANCELLED'}
        path = Path(bpy.path.abspath(self.filepath))
        if image_export.format_for_path(path) is None or not path.is_file():
            self.report({'ERROR'}, "Choose an existing supported PNG, OpenEXR, JPEG, WebP, or TIFF file")
            return {'CANCELLED'}
        image = None
        try:
            image = bpy.data.images.load(str(path), check_existing=False)
            if image.type == 'MULTILAYER' or min(image.size) <= 0 or not image.has_data:
                raise ValueError("No readable single-layer image")
            image_info.imported(image, path)
        except (RuntimeError, OSError, ValueError) as error:
            if image is not None:
                bpy.data.images.remove(image)
            self.report({'ERROR'}, f"Could not open image: {error}")
            return {'CANCELLED'}
        if self.target!='A':
            try:
                if bpy.app.is_job_running('RENDER'):
                    raise ValueError('Wait for rendering to finish before importing a slot')
                entry,_added=slots.keep(context,image=image,assign_reference=self.target=='B')
                comparison.disable()
                slots.select(entry['id'])
            except (OSError,RuntimeError,ValueError,KeyError) as failure:
                self.report({'ERROR'},f'Could not import slot: {failure}')
                return {'CANCELLED'}
            finally:
                image_refs.remove(image)
            return {'FINISHED'}
        _session.status = ""
        _session.elapsed = None
        comparison.disable()
        _replace_opened_image(image)
        return {'FINISHED'}


class RENDERVIEWPRO_OT_clear_current(bpy.types.Operator):
    bl_idname = 'renderview_pro.clear_current'
    bl_label = 'Clear Frame Buffer'
    bl_description = 'Clear A to transparency and retain the region and reference B (Ctrl+Shift+Delete)'
    approved: bpy.props.BoolProperty(options={'HIDDEN','SKIP_SAVE'})
    expected: bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return (RENDERVIEWPRO_OT_open_image.poll(context) and _current_source() is not None
                and context.region is not None and context.region.type in {'WINDOW', 'HEADER'})

    def execute(self, context):
        global _current_cleared
        if self.approved and self.expected != open_guard.revision():
            self.report({'ERROR'}, 'Current A changed; choose Clear again')
            return {'CANCELLED'}
        try:
            if not self.approved and open_guard.needed():
                return bpy.ops.renderview_pro.open_guard('INVOKE_DEFAULT',clear_after=True)
            # Flush any edited slot note before changing the current image.
            slots.current()
            _session.clear_frame(context.scene)
        except (OSError,RuntimeError,ValueError) as failure:
            self.report({'ERROR'}, f'Could not clear current image: {failure}')
            return {'CANCELLED'}
        comparison.disable()
        comparison.clear()
        pixel_inspector.clear()
        _current_cleared = True
        _replace_opened_image()
        return {'FINISHED'}


class RENDERVIEWPRO_MT_open(bpy.types.Menu):
    bl_label='Open Image Options'

    def draw(self,context):
        self.layout.operator_context='INVOKE_DEFAULT'
        for target,label in (('A','Open as A…'),('SLOT','Open into Slot…'),('B','Open as B…')):
            self.layout.operator('renderview_pro.open_image',text=label).target=target


class RENDERVIEWPRO_PT_open_options(bpy.types.Panel):
    bl_label = 'Open Image Options'
    bl_description = 'Open image options (Ctrl+O). Click the arrow again, click outside or press Esc to close'
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'HEADER'
    bl_ui_units_x = 12

    @classmethod
    def poll(cls, context):
        return _in_viewer(context)

    draw = RENDERVIEWPRO_MT_open.draw


def _invoke_default_save(context):
    image,reason=pixel_inspector.source_image(context.space_data)
    if image is None:
        return {'CANCELLED'}
    return bpy.ops.renderview_pro.save_image('INVOKE_DEFAULT',original=not open_guard.saved_once(image))


class RENDERVIEWPRO_OT_save_image(bpy.types.Operator, ExportHelper):
    bl_idname = "renderview_pro.save_image"
    bl_label = "Save Image"
    open_after:bpy.props.BoolProperty(default=False,options={'HIDDEN','SKIP_SAVE'})
    clear_after:bpy.props.BoolProperty(default=False,options={'HIDDEN','SKIP_SAVE'})
    save_current:bpy.props.BoolProperty(default=False,options={'HIDDEN','SKIP_SAVE'})
    expected_current:bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        if properties.displayed:
            return 'Save the displayed image with Levels in PNG, OpenEXR, JPEG, WebP, or TIFF format'
        return 'Save the source image or convert it to PNG, OpenEXR, JPEG, WebP, or TIFF (Ctrl+S)' if properties.original else 'Save an image copy as PNG, OpenEXR, JPEG, WebP, or TIFF'
    filepath: bpy.props.StringProperty(subtype='FILE_PATH', options={'HIDDEN', 'SKIP_SAVE'})
    check_extension = False
    filename_ext = ""
    filter_glob: bpy.props.StringProperty(default=image_export.ALL_FORMAT_GLOBS, options={'HIDDEN'})
    displayed: bpy.props.BoolProperty(default=False, options={'HIDDEN', 'SKIP_SAVE'})
    original: bpy.props.BoolProperty(default=False, options={'HIDDEN', 'SKIP_SAVE'})
    overwrite: bpy.props.BoolProperty(default=False, options={'HIDDEN', 'SKIP_SAVE'})
    file_format: bpy.props.EnumProperty(name="File Format", items=(
        ('PNG', "PNG (.png)", "16-bit RGBA PNG with display color conversion"),
        ('OPEN_EXR', "OpenEXR (.exr)", "32-bit float RGBA OpenEXR"),
        ('JPEG', "JPEG (.jpg)", "8-bit RGB JPEG; alpha is discarded"),
        ('WEBP', "WebP (.webp)", "8-bit RGBA WebP"),
        ('TIFF', "TIFF (.tif)", "16-bit RGBA TIFF"),
    ), default='PNG', update=_update_image_file_type)

    def check(self, context):
        pattern = image_export.FORMAT_GLOBS[self.file_format]
        path = str(image_export.export_path(self.filepath, self.file_format)) if self.filepath else ''
        changed = self.filter_glob != pattern or path != self.filepath
        self.filter_glob = pattern
        self.filepath = path
        return changed

    def draw(self, context):
        # The format selector lives beneath the native filename/actions row.
        pass

    @classmethod
    def poll(cls, context):
        return RENDERVIEWPRO_OT_open_image.poll(context) and context.space_data.image is not None

    def invoke(self, context, event):
        image, reason = (_current_source(),'Current A is unavailable') if self.save_current else pixel_inspector.source_image(context.space_data)
        if image is None:
            self.report({'ERROR'}, reason)
            return {'CANCELLED'}
        source = Path(bpy.path.abspath(image.filepath, library=image.library))
        self.overwrite = False
        source_format = image_export.format_for_path(source)
        self.file_format = source_format if self.original and source_format is not None else 'PNG'
        stem = _default_save_stem(image, context.scene)
        suffix = '-displayed' if self.displayed else ('-copy' if not self.original else '')
        self.filepath = f"{stem}{suffix}{image_export.FORMAT_EXTENSIONS[self.file_format]}"
        try:
            directory = settings_rendering.output_paths.directory(context.scene, create=True)
        except (OSError, ValueError) as error:
            self.report({'ERROR'}, f'Could not use the save folder: {error}')
            return {'CANCELLED'}
        if not _use_windows_file_dialogs(context):
            self.filepath = str(Path(directory) / self.filepath)
            self.check(context)
            return ExportHelper.invoke(self, context, event)
        from . import save_dialog
        try:
            selection = save_dialog.choose(
                owner=_viewer_size.handle, filename=self.filepath,
                file_format=self.file_format,
                displayed=self.displayed,
                title="Save Displayed — RenderView PRO" if self.displayed else "Save Original — RenderView PRO" if self.original else "Save As — RenderView PRO",
                directory=directory,
            )
        except OSError as error:
            self.report({'ERROR'}, f"Could not open save dialog: {error}")
            return {'CANCELLED'}
        if selection is None:
            return {'CANCELLED'}
        self.filepath, self.file_format = selection
        # Windows confirmed replacement for this exact path.
        self.overwrite = True
        return self.execute(context)

    def execute(self, context):
        if self.expected_current and self.expected_current!=open_guard.revision():
            self.report({'ERROR'},'Current A changed while saving; the action was stopped')
            return {'CANCELLED'}
        image, reason = (_current_source(),'Current A is unavailable') if self.save_current else pixel_inspector.source_image(context.space_data)
        if image is None:
            self.report({'ERROR'}, reason)
            return {'CANCELLED'}
        if not self.filepath or self.filepath.endswith(('\\', '/')):
            self.report({'ERROR'}, "Choose a destination filename")
            return {'CANCELLED'}
        source = Path(bpy.path.abspath(image.filepath, library=image.library))
        destination = Path(bpy.path.abspath(self.filepath))
        # Keep direct EXEC calls compatible with extension-based exports.
        # Native dialog results already include the approved path and format.
        if not self.properties.is_property_set('file_format'):
            self.file_format = image_export.format_for_path(destination) or (
                image_export.format_for_path(source) if self.original else None) or 'PNG'
        destination = image_export.export_path(str(destination), self.file_format)
        try:
            if destination.exists() and not self.overwrite:
                if not self.options.is_invoke:
                    raise FileExistsError("Destination already exists; explicitly approve overwrite")
                bpy.ops.renderview_pro.confirm_overwrite('INVOKE_DEFAULT',
                    filepath=str(destination), original=self.original, displayed=self.displayed, file_format=self.file_format,
                    open_after=self.open_after,clear_after=self.clear_after,
                    save_current=self.save_current,expected_current=self.expected_current)
                return {'FINISHED'}
            if self.displayed:
                if self.original or self.save_current or self.open_after or self.clear_after:
                    raise ValueError('Save Displayed exports a copy; use Save Original for protected Open/Clear actions')
                image_export.save_displayed(image, context.scene, destination, overwrite=self.overwrite)
            elif (self.original and image_export.format_for_path(source) == self.file_format
                  and destination.suffix.lower() == source.suffix.lower()):
                if image.source != 'FILE' or image_export.format_for_path(source) is None:
                    raise ValueError('No supported original image file is available')
                image_export.copy_new(source, destination, overwrite=self.overwrite)
            else:
                image_export.save_as(image, context.scene, destination, overwrite=self.overwrite)
        except (OSError, RuntimeError, ValueError) as error:
            self.report({'ERROR'}, f"Could not save image: {error}")
            return {'CANCELLED'}
        self.report({'INFO'}, f"Saved {destination.name}")
        if not self.displayed:
            open_guard.saved(image)
        if self.open_after or self.clear_after:
            try:
                return open_guard.resume(context,self.expected_current,self.clear_after)
            except (RuntimeError,ValueError) as failure:
                self.report({'ERROR'},str(failure))
                return {'CANCELLED'}
        return {'FINISHED'}


class RENDERVIEWPRO_PT_save_format(bpy.types.Panel):
    bl_label = "Image File Type"
    bl_space_type = 'FILE_BROWSER'
    bl_region_type = 'EXECUTE'
    # Dynamic execution regions size from one top-level panel. A child of
    # Blender's filename/actions panel is included in that panel's height.
    bl_parent_id = 'FILE_PT_execution_buttons'
    bl_options = {'HIDE_HEADER'}

    @classmethod
    def poll(cls, context):
        space = context.space_data
        op = space.active_operator if space and space.type == 'FILE_BROWSER' else None
        return op is not None and op.bl_rna.identifier in {
            RENDERVIEWPRO_OT_save_image.bl_rna.identifier,
            RENDERVIEWPRO_OT_open_image.bl_rna.identifier,
        }

    def draw(self, context):
        op = context.space_data.active_operator
        if op.bl_rna.identifier == RENDERVIEWPRO_OT_open_image.bl_rna.identifier:
            self.layout.prop(op, 'file_filter', text="File Type")
        else:
            self.layout.prop(op, 'file_format', text="Format")
            if op.displayed:
                if op.file_format == 'OPEN_EXR':
                    description = '32-bit scene-linear HDR + Levels'
                else:
                    description = f'{image_export.FORMAT_LABELS[op.file_format]} · sRGB view + Levels'
                self.layout.label(text=description)
                self.layout.label(text='JPEG discards alpha; other listed formats retain it')


class RENDERVIEWPRO_OT_confirm_overwrite(bpy.types.Operator):
    bl_idname = "renderview_pro.confirm_overwrite"
    bl_label = "Overwrite Image"
    bl_options = {'INTERNAL'}
    filepath: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    displayed: bpy.props.BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})
    original: bpy.props.BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})
    file_format: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    open_after:bpy.props.BoolProperty(default=False,options={'HIDDEN','SKIP_SAVE'})
    clear_after:bpy.props.BoolProperty(default=False,options={'HIDDEN','SKIP_SAVE'})
    save_current:bpy.props.BoolProperty(default=False,options={'HIDDEN','SKIP_SAVE'})
    expected_current:bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return RENDERVIEWPRO_OT_save_image.poll(context)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=480,
            title="Replace existing image?", confirm_text="Overwrite", cancel_default=True)

    def draw(self, context):
        path = Path(self.filepath)
        self.layout.label(text=path.name, icon='ERROR')
        self.layout.label(text=str(path.parent))
        self.layout.label(text="The existing file will be replaced.")

    def execute(self, context):
        return bpy.ops.renderview_pro.save_image('EXEC_DEFAULT', filepath=self.filepath,
            original=self.original, displayed=self.displayed, file_format=self.file_format, overwrite=True,
            open_after=self.open_after,clear_after=self.clear_after,
            save_current=self.save_current,expected_current=self.expected_current)


class RENDERVIEWPRO_OT_copy_image(bpy.types.Operator):
    bl_idname = "renderview_pro.copy_image"
    bl_label = "Copy Displayed Image"
    bl_description = "Copy the active full image A/B, excluding wipe and overlays (Ctrl+C)"

    @classmethod
    def poll(cls, context):
        return (_in_viewer(context) and context.region is not None
                and context.region.type in {'WINDOW', 'HEADER'}
                and context.space_data.image is not None
                and not bpy.app.is_job_running('RENDER'))

    def execute(self, context):
        region = next(region for region in context.area.regions if region.type == 'WINDOW')
        with context.temp_override(region=region):
            if not bpy.ops.image.clipboard_copy.poll():
                self.report({'ERROR'}, "No image pixels are available to copy")
                return {'CANCELLED'}
            return bpy.ops.image.clipboard_copy()


class RENDERVIEWPRO_MT_save(bpy.types.Menu):
    bl_label = "Save Image"

    def draw(self, context):
        self.layout.operator_context = 'INVOKE_DEFAULT'
        self.layout.operator("renderview_pro.save_image", text="Save Original").original = True
        self.layout.operator("renderview_pro.save_image", text="Save As").original = False
        self.layout.operator("renderview_pro.save_image", text="Save Displayed...").displayed = True
        self.layout.separator()
        self.layout.operator("renderview_pro.copy_image")


class RENDERVIEWPRO_PT_save_options(bpy.types.Panel):
    bl_label = 'Save Image Options'
    bl_description = 'Save image options (Ctrl+S). Click the arrow again, click outside or press Esc to close'
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'HEADER'
    bl_ui_units_x = 12

    @classmethod
    def poll(cls, context):
        return _in_viewer(context)

    draw = RENDERVIEWPRO_MT_save.draw


class RENDERVIEWPRO_MT_zoom(bpy.types.Menu):
    bl_label = "Zoom"

    def draw(self, context):
        layout = self.layout
        current = context.space_data.zoom_percentage
        for percent in (12.5, 25, 50, 75, 100, 150, 200, 400):
            layout.operator(
                "image.view_zoom_ratio",
                text=f"{percent:g}%",
                translate=False,
                icon='LAYER_ACTIVE' if isclose(current, percent, abs_tol=0.1) else 'NONE',
            ).ratio = percent / 100
        layout.separator()
        layout.operator("renderview_pro.fit", text="Reset View")


class RENDERVIEWPRO_PT_probe(bpy.types.Panel):
    bl_label = "RenderView PRO"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = "RenderView PRO"

    @classmethod
    def poll(cls, context):
        return _in_viewer(context)

    def draw(self, context):
        image = _display_image()
        self.layout.label(text=image.name if image is not None else "No image")


class RENDERVIEWPRO_PT_render_settings(bpy.types.Panel):
    bl_label = "Render Settings"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = 'RenderView PRO'
    bl_options = {'HIDE_HEADER'}
    bl_order = -100

    @classmethod
    def poll(cls, context):
        return _in_viewer(context) and _tool_panel in {None, 'SETTINGS'}

    def draw(self, context):
        scene = context.scene
        render = scene.render
        _draw_panel_heading(self.layout, self.bl_label, closable=_tool_panel == 'SETTINGS')
        self.layout.operator('renderview_pro.open_render_settings', text='Full Render Settings', icon='PREFERENCES')
        layout = self.layout.column()
        layout.use_property_split = True
        layout.use_property_decorate = False
        layout.enabled = not bpy.app.is_job_running('RENDER')
        settings = render_camera.controls_settings(scene)
        if settings is None:
            layout.prop(scene, "camera")
        else:
            layout.prop_search(settings, 'camera', scene, 'objects', text='Render Camera')
            if settings.camera is None and scene.camera is not None:
                layout.label(text=f'Scene camera: {scene.camera.name}')
        resolution = layout.column(align=True)
        resolution.prop(render, "resolution_x", text="Width")
        resolution.prop(render, "resolution_y", text="Height")
        resolution.prop(render, "resolution_percentage", text="Scale")
        if render.engine == 'CYCLES':
            layout.prop(scene.cycles, "samples", text="Samples")
        elif render.engine == 'BLENDER_EEVEE':
            layout.prop(scene.eevee, "taa_render_samples", text="Samples")
        preferences = _preferences(context)
        if preferences is not None:
            layout.separator()
            layout.prop(preferences, "use_default_viewer")


class RENDERVIEWPRO_PT_image_info(bpy.types.Panel):
    bl_label = "Render Info"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = 'RenderView PRO'
    bl_options = {'HIDE_HEADER'}
    bl_order = -100

    @classmethod
    def poll(cls, context):
        return _in_viewer(context) and _tool_panel == 'INFO'

    def draw(self, context):
        _draw_panel_heading(self.layout, self.bl_label)
        image, _ = pixel_inspector.source_image(context.space_data)
        fields = image.get(image_info.INFO) if image is not None else None
        if not fields:
            self.layout.label(text="No captured image information")
            slots.draw_storage(self.layout)
            return
        self.layout.prop(image, f'["{image_info.NOTE}"]', text="Note")
        self.layout.separator()
        column = self.layout.column(align=True)
        for label, value in fields.items():
            row = column.split(factor=0.42)
            row.label(text=label)
            row.label(text=value)
        self.layout.separator()
        if image.source=='FILE':
            self.layout.label(text='Displayed original:')
            for line in slots.path_lines(bpy.path.abspath(image.filepath)):
                self.layout.label(text=line)
        slots.draw_storage(self.layout)


def _draw_panel_heading(layout, title, *, closable=True):
    row = layout.row()
    row.label(text=title)
    if closable:
        close = row.row()
        close.alignment = 'RIGHT'
        close.operator('renderview_pro.close_panel', text='Close', icon='X')
    layout.separator(factor=.5)


class RENDERVIEWPRO_OT_close_panel(bpy.types.Operator):
    bl_idname = 'renderview_pro.close_panel'
    bl_label = 'Close Panel'
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return _in_viewer(context) and _tool_panel is not None

    def execute(self, context):
        _close_tool_panel(context.area)
        return {'FINISHED'}


def _close_tool_panel(area):
    global _tool_panel, _tool_sidebar
    if _tool_sidebar is not None:
        was_visible, category = _tool_sidebar
        if was_visible and category:
            region = next((item for item in area.regions if item.type == 'UI'), None)
            if region is not None:
                region.active_panel_category = category
        area.spaces.active.show_region_ui = was_visible
    _tool_panel = _tool_sidebar = None
    area.tag_redraw()


def _show_tool_panel(context, panel):
    global _tool_panel, _tool_sidebar
    area, window = context.area, context.window
    space = area.spaces.active
    if _tool_panel == panel and space.show_region_ui:
        _close_tool_panel(area)
        return
    region = next((item for item in area.regions if item.type == 'UI'), None)
    if _tool_sidebar is None:
        _tool_sidebar = (space.show_region_ui, region.active_panel_category if region is not None else '')
    _tool_panel = panel
    space.show_region_ui = True
    area.tag_redraw()

    def select_category():
        try:
            if _viewer_area(window) == area and _tool_panel == panel:
                sidebar = next((item for item in area.regions if item.type == 'UI'), None)
                if sidebar is not None and area.spaces.active.show_region_ui:
                    sidebar.active_panel_category = 'RenderView PRO'
                    area.tag_redraw()
        except ReferenceError:
            pass

    bpy.app.timers.register(select_category, first_interval=.05)


class RENDERVIEWPRO_OT_toolbar(bpy.types.Operator):
    bl_idname='renderview_pro.toolbar'
    bl_label='Viewer Tools'
    action: bpy.props.EnumProperty(items=(('SAVE','Save',''),('SETTINGS','Render Settings',''),('INFO','Render Info',''),('ZOOM','Zoom',''),('RESIZE','Resize window to image','')))

    @classmethod
    def poll(cls,context):
        return _in_viewer(context)

    @classmethod
    def description(cls,context,properties):
        return {'SAVE':'Save image (Ctrl+S): Save Original first, then Save As after a successful save',
                'SETTINGS':'Render settings: camera, resolution and samples',
                'INFO':'Render information, image notes and slot storage location',
                'ZOOM':'Choose a zoom preset; reset to Fit with Shift+F',
                'RESIZE':'Resize the viewer around the current image and zoom without covering it with toolbar controls'}[properties.action]

    def execute(self,context):
        if self.action=='SAVE':
            return _invoke_default_save(context)
        if self.action=='ZOOM':
            bpy.ops.wm.call_menu(name='RENDERVIEWPRO_MT_zoom')
        elif self.action=='RESIZE':
            if not _viewer_size.resize_to_image(context.window, context.area):
                self.report({'WARNING'}, 'Could not resize the viewer to the current image on this platform')
                return {'CANCELLED'}
        else:
            _show_tool_panel(context, self.action)
        return {'FINISHED'}


def _draw_render_menu(self, context):
    self.layout.menu("RENDERVIEWPRO_MT_render")


class RENDERVIEWPRO_OT_file_menu(bpy.types.Operator):
    bl_idname = 'renderview_pro.file_menu'
    bl_label = 'File Options'
    menu: bpy.props.EnumProperty(items=(('open', 'Open Options', ''), ('save', 'Save Options', '')))

    @classmethod
    def description(cls, context, properties):
        return 'Open image options (Ctrl+O)' if properties.menu == 'open' else 'Save image options (Ctrl+S)'

    def execute(self, context):
        return bpy.ops.wm.call_menu(name='RENDERVIEWPRO_MT_' + self.menu)


def _draw_header(self, context):
    if not _in_viewer(context):
        return
    self.layout.scale_x = 1.13
    self.layout.scale_y = 1.17
    if live_preview.active(context.window) or live_preview.supports_engine(context.scene):
        button = self.layout.row()
        button.enabled = live_preview.active(context.window) or (
            not bpy.app.is_job_running('RENDER') and not settings_rendering.busy())
        button.operator('renderview_pro.live_preview', text='Live', icon='SHADING_RENDERED',
                        depress=live_preview.active(context.window))
    active = bpy.app.is_job_running('RENDER')
    row = self.layout.row(align=True)
    render = row.row(align=True)
    render.enabled = not active
    render.operator("renderview_pro.render", text="", icon='PLAY')
    row.operator('renderview_pro.region', text='', icon_value=_toolbar_icons['region'].icon_id,
                 depress=region_render.enabled)
    self.layout.separator(factor=1.65)
    row = self.layout.row(align=True)
    row.operator("renderview_pro.open_image", text="", icon='FILE_FOLDER')
    row.popover(panel='RENDERVIEWPRO_PT_open_options', text='')
    save_button=row.row(align=True)
    save_button.enabled=RENDERVIEWPRO_OT_save_image.poll(context)
    save_button.operator('renderview_pro.toolbar',text='',icon='FILE_TICK').action='SAVE'
    save_button.popover(panel='RENDERVIEWPRO_PT_save_options', text='')
    row.operator("renderview_pro.copy_image", text="", icon='DUPLICATE')
    row.operator("renderview_pro.clear_current", text="", icon='X')
    self.layout.separator(factor=1.65)
    row = self.layout.row(align=True)
    keep_row = row.row(align=True)
    keep_row.enabled = not active and not slots.kept()
    keep_row.operator_context = 'INVOKE_DEFAULT'
    keep_row.operator('renderview_pro.keep',text='Kept' if slots.kept() else 'Keep',icon='PINNED')
    row.operator('renderview_pro.slots_toggle',text='',icon='RENDERLAYERS',depress=slots.visible(context.area))
    row.operator('renderview_pro.current',text='A',depress=slots.selected_image() is None)
    row.operator('renderview_pro.compare',text='A/B',depress=slots._selected is not None and slots._store is not None and slots._selected==slots._store.data['reference'])
    row.operator('renderview_pro.wipe',text='',icon='MOD_MIRROR',depress=comparison.enabled())
    if comparison.enabled():
        row.operator('renderview_pro.wipe',text='',icon='FILE_REFRESH').rotate=True
    self.layout.separator(factor=1.65)
    row = self.layout.row(align=True)
    current_channel = context.space_data.display_channels
    for channel, label, icon in (
        ('COLOR_ALPHA', 'RGB', 'NONE'), ('RED', 'R', 'COLORSET_01_VEC'),
        ('GREEN', 'G', 'COLORSET_03_VEC'), ('BLUE', 'B', 'COLORSET_04_VEC'), ('ALPHA', 'A', 'NONE'),
    ):
        if channel=='ALPHA':
            row.operator('renderview_pro.channel',text=label,icon_value=_toolbar_icons['alpha'].icon_id,
                         depress=current_channel==channel).channel=channel
        else:
            row.operator("renderview_pro.channel", text=label, icon=icon,
                         depress=current_channel == channel).channel = channel
    selected_slot = slots.selected_image()
    has_pass_base = selected_slot is not None or (_opened_image is None and _session.image is not None)
    if not active and has_pass_base:
        capture = slots.selected_passes() if selected_slot is not None else _session.passes
        pass_name = capture.outputs[capture.selected][1] if capture and capture.selected >= 0 else 'Combined'
        if capture is not None or (selected_slot is not None and slots.selected_pass_error()):
            row.separator(factor=0.6)
            if capture is None:
                pass_name = 'Passes unavailable'
            row.popover(panel='RENDERVIEWPRO_PT_render_passes', text=pass_name)
    self.layout.separator(factor=1.65)
    row = self.layout.row(align=True)
    row.operator("renderview_pro.fit", text="", icon_value=_toolbar_icons['fit'].icon_id)
    row.operator("renderview_pro.actual_size", text="1:1")
    zoom = round(context.space_data.zoom_percentage, 1)
    zoom_button = row.row(align=True)
    zoom_button.operator_context = 'INVOKE_DEFAULT'
    zoom_button.operator('renderview_pro.toolbar',text=f'{zoom:g}%',icon='TRIA_DOWN').action='ZOOM'
    resize_button = row.row(align=True)
    resize_button.enabled = context.space_data.image is not None and min(context.space_data.image.size) > 0
    resize_button.operator('renderview_pro.toolbar', text='', icon='FULLSCREEN_ENTER').action = 'RESIZE'
    settings = context.window_manager.renderview_pro_background
    row.prop(settings, 'mode', text="")
    if settings.mode == 'CUSTOM':
        row.prop(settings, 'color', text="")
    self.layout.separator(factor=1.65)
    row = self.layout.row(align=True)
    inspector = context.window_manager.renderview_pro_inspector
    row.prop(inspector, 'show_readout', text="", icon='EYEDROPPER', toggle=True)
    row.operator('renderview_pro.levels_toggle', text='', icon='SEQ_HISTOGRAM',
                 depress=levels._shown or levels_adjustments.active())
    settings_button = row.row(align=True)
    settings_button.operator_context = 'INVOKE_DEFAULT'
    settings_button.operator('renderview_pro.open_render_settings', text='', icon='PREFERENCES')
    row.operator('renderview_pro.toolbar', text='', icon='INFO',
                 depress=_tool_panel == 'INFO' and context.space_data.show_region_ui).action = 'INFO'
    if _viewer_size.handle is None and not inspector.show_readout:
        self.layout.label(text=_viewer_title_info(context.scene))
    self.layout.separator()


_CLASSES = (
    RENDERVIEWPRO_Preferences, RENDERVIEWPRO_OT_open, RENDERVIEWPRO_OT_render,
    RENDERVIEWPRO_OT_live_preview,
    RENDERVIEWPRO_OT_preview_pause,
    RENDERVIEWPRO_OT_capture_live_preview,
    RENDERVIEWPRO_OT_fit, RENDERVIEWPRO_OT_actual_size, RENDERVIEWPRO_MT_settings,
    RENDERVIEWPRO_MT_render, RENDERVIEWPRO_MT_zoom, RENDERVIEWPRO_OT_channel, RENDERVIEWPRO_OT_open_image,
    RENDERVIEWPRO_OT_clear_current,
    RENDERVIEWPRO_OT_region, RENDERVIEWPRO_OT_confirm_region,
    RENDERVIEWPRO_OT_render_pass, RENDERVIEWPRO_PT_render_passes,
    RENDERVIEWPRO_MT_open, RENDERVIEWPRO_PT_open_options,
    RENDERVIEWPRO_PT_save_options, RENDERVIEWPRO_OT_save_image, RENDERVIEWPRO_PT_save_format, RENDERVIEWPRO_OT_confirm_overwrite,
    RENDERVIEWPRO_OT_copy_image, RENDERVIEWPRO_MT_save,
    RENDERVIEWPRO_PT_probe, RENDERVIEWPRO_PT_render_settings, RENDERVIEWPRO_PT_image_info,
    RENDERVIEWPRO_OT_toolbar, RENDERVIEWPRO_OT_close_panel, RENDERVIEWPRO_OT_file_menu,
)
_keymap_items = []
_region_draw_handle = None
_handlers = (
    (bpy.app.handlers.undo_pre, _before_undo),
    (bpy.app.handlers.undo_post, _after_undo),
    (bpy.app.handlers.redo_pre, _before_undo),
    (bpy.app.handlers.redo_post, _after_undo),
    (bpy.app.handlers.render_init, _native_render_init),
    (bpy.app.handlers.render_pre, render_session.before_render),
    (bpy.app.handlers.render_stats, render_session.render_stats),
    (bpy.app.handlers.render_complete, render_session.complete),
    (bpy.app.handlers.render_cancel, render_session.cancel),
    (bpy.app.handlers.load_pre, _before_file_load),
    (bpy.app.handlers.load_post, _after_file_load),
    (bpy.app.handlers.save_post, _after_file_save),
    (bpy.app.handlers.save_pre, _before_file_save),
)


def _handle_viewer_home(context, window, area, event):
    # Route viewer Home/Space/Save bindings without changing native keymaps.
    if (context.window != window or event.value != 'PRESS'
            or event.is_repeat
            or getattr(context,'region_popup',None) is not None):
        return False
    if event.type in {'S','O'} and event.ctrl and not any(getattr(event,m,False) for m in ('alt','shift','oskey')):
        identifier='renderview_pro.save_image' if event.type=='S' else 'renderview_pro.open_image'
    elif event.type in {'HOME','SPACE','W','L'} and not any(getattr(event,m,False) for m in ('ctrl','alt','shift','oskey')):
        identifier={'HOME':'renderview_pro.current','SPACE':'renderview_pro.compare',
                    'W':'renderview_pro.wipe','L':'renderview_pro.levels_toggle'}[event.type]
    else:
        return False
    keymap = context.window_manager.keyconfigs.user.keymaps.get('Window')
    if keymap is None or not any(i.active and i.idname == identifier
            and i.type == event.type and i.value in {'PRESS','ANY'} and i.key_modifier == 'NONE'
            and (i.any or all(getattr(i,m) in {-1,int(getattr(event,m,False))}
                             for m in ('ctrl','alt','shift','oskey')))
            for i in keymap.keymap_items):
        return False
    regions = [r for r in area.regions if r.width > 1 and r.height > 1
               and r.x <= event.mouse_x < r.x+r.width and r.y <= event.mouse_y < r.y+r.height]
    allowed_regions = {'WINDOW', 'HEADER'} if event.type in {'SPACE', 'L'} else {'WINDOW'}
    if not regions or any(r.type not in allowed_regions for r in regions):
        return False
    with context.temp_override(window=window,area=area,region=regions[0]):
        try:
            if event.type=='S':
                if bpy.ops.renderview_pro.save_image.poll():
                    _invoke_default_save(context)
            elif event.type=='O':
                bpy.ops.renderview_pro.open_image('INVOKE_DEFAULT')
            elif event.type=='HOME':
                bpy.ops.renderview_pro.current('EXEC_DEFAULT')
            elif event.type=='W':
                bpy.ops.renderview_pro.wipe('EXEC_DEFAULT')
            elif event.type=='L':
                bpy.ops.renderview_pro.levels_toggle('EXEC_DEFAULT')
            elif bpy.ops.renderview_pro.compare.poll():
                bpy.ops.renderview_pro.compare('EXEC_DEFAULT')
        except RuntimeError:
            # The operator already reports storage errors. Retain the tracker
            # and prevent native Fit from masking a failed return-to-current.
            pass
    return True


def _handle_viewer_event(context,window,area,event):
    # D is Blender's temporary Annotate tool. The viewer has no annotation UI.
    if (context.window == window and event.type == 'D'
            and not any(getattr(event, m, False) for m in ('ctrl', 'alt', 'oskey'))
            and getattr(context, 'region_popup', None) is None
            and any(r.type in {'WINDOW', 'HEADER', 'TOOL_HEADER'}
                    and r.x <= event.mouse_x < r.x+r.width
                    and r.y <= event.mouse_y < r.y+r.height for r in area.regions)):
        if event.value == 'PRESS':
            _annotation_keys.add(window.as_pointer())
        elif event.value == 'RELEASE':
            _annotation_keys.discard(window.as_pointer())
        return True
    if event.type in {'D', 'WINDEACTIVATE'} and event.value != 'PRESS':
        _annotation_keys.discard(window.as_pointer())
    if window.as_pointer() in _annotation_keys and event.type == 'LEFTMOUSE':
        return True
    if not levels.editing() and event.type == 'L' and _handle_viewer_home(context, window, area, event):
        return True
    levels_action = levels.handle_event(context, window, area, event)
    if levels_action:
        return levels_action
    # Inspection actions have no scene Undo history. Keep accidental Ctrl+Z/Y
    # in this canvas/header from undoing the source scene; native text fields and
    # other editors still receive their usual undo events.
    if (context.window==window and event.type in {'Z','Y'} and event.ctrl
            and not event.alt and not event.oskey and event.value=='PRESS'
            and getattr(context,'region_popup',None) is None):
        regions=[r for r in area.regions if r.width>1 and r.height>1
                 and r.x<=event.mouse_x<r.x+r.width and r.y<=event.mouse_y<r.y+r.height]
        if regions and all(r.type in {'WINDOW','HEADER'} for r in regions):
            return True
    editing_region = (
        not bpy.app.is_job_running('RENDER') and slots.selected_image() is None
        and not comparison.enabled() and getattr(context, 'region_popup', None) is None
        and not (_session.passes and _session.passes.selected >= 0)
    )
    if not editing_region and (region_render.armed or region_render.drag_start is not None):
        region_render.stop_editing()
        area.tag_redraw()
    if editing_region and region_render.drag_start is not None and event.type != 'LEFTMOUSE':
        source = _current_source()
        region_action = region_render.handle_event(area, event, tuple(source.size) if source is not None else None)
        if region_action:
            return region_action
    action=slots.handle_event(context,window,area,event)
    if action:
        return action
    if event.type == 'LEFTMOUSE' and context.window == window:
        region = pixel_inspector.canvas_double_click(context, window, area, event)
        if region is not None and area.spaces.active.image is not None:
            region_render.stop_editing()
            with context.temp_override(window=window, area=area, region=region):
                return bpy.ops.renderview_pro.fit() == {'FINISHED'}
    if (editing_region and region_render.enabled
            and (event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'} or
                 (event.type == 'LEFTMOUSE' and (event.value == 'PRESS' or region_render.drag_start is not None)))):
        source = _current_source()
        region_action = region_render.handle_event(area, event, tuple(source.size) if source is not None else None)
        if region_action:
            return region_action
    if comparison.handle_event(context,window,area,event):
        return True
    return _handle_viewer_home(context,window,area,event)


def register():
    global _native_enabled, _check_restored_windows, _toolbar_icons, _region_draw_handle
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    render_settings.register()
    background.register(_in_viewer)
    comparison.register(_viewer_area,_current_source,_refresh_viewer)
    open_guard.register(_in_viewer,_current_source,_viewer_area)
    pixel_inspector.register(_viewer_area, _session, _handle_viewer_event)
    slots.register(_in_viewer, _current_source, _refresh_viewer, _preferences, _passes_for_image)
    levels.register(_in_viewer)
    if bpy.app.background:
        return
    _region_draw_handle = bpy.types.SpaceImageEditor.draw_handler_add(_draw_region, (), 'WINDOW', 'POST_PIXEL')
    for handlers, callback in _handlers:
        handlers.append(callback)
    preferences = _preferences(bpy.context)
    _native_enabled = True
    if preferences is not None:
        _update_native_render(preferences, bpy.context)
    _check_restored_windows = True
    bpy.app.timers.register(_monitor_viewer, persistent=True)
    bpy.types.TOPBAR_MT_render.append(_draw_render_menu)
    _toolbar_icons = previews.new()
    directory = Path(__file__).with_name('icons')
    for name in ('save', 'fit','alpha', 'region'):
        _toolbar_icons.load(name, str(directory / f'{name}.png'), 'IMAGE')
    _install_viewer_header()
    live_preview.register(_restore_live_image)
    addon = bpy.context.window_manager.keyconfigs.addon
    if addon is not None:
        keymap = addon.keymaps.new(name='Image', space_type='IMAGE_EDITOR')
        item = keymap.keymap_items.new("renderview_pro.fit", 'F', 'PRESS')
        _keymap_items.append((keymap, item))
        item = keymap.keymap_items.new("renderview_pro.open_image", 'O', 'PRESS', ctrl=True)
        _keymap_items.append((keymap, item))
        item = keymap.keymap_items.new("renderview_pro.copy_image", 'C', 'PRESS', ctrl=True)
        _keymap_items.append((keymap, item))
        item = keymap.keymap_items.new("renderview_pro.clear_current", 'DEL', 'PRESS', ctrl=True, shift=True)
        _keymap_items.append((keymap, item))
        item = keymap.keymap_items.new("renderview_pro.fit", 'F', 'PRESS', shift=True)
        _keymap_items.append((keymap, item))
        for identifier,key in (('keep','K'),('slots_toggle','S')):
            item = keymap.keymap_items.new('renderview_pro.'+identifier,key,'PRESS',head=True)
            _keymap_items.append((keymap,item))
        # Keep the binding discoverable/remappable in Blender preferences;
        # the existing viewer tracker handles native Home/playback conflicts.
        window_map = addon.keymaps.new(name='Window',space_type='EMPTY')
        render_map = addon.keymaps.new(name='Screen', space_type='EMPTY')
        for key in ('RET', 'NUMPAD_ENTER'):
            item = render_map.keymap_items.new('renderview_pro.start_render_queue', key,
                                              'PRESS', ctrl=True, head=True)
            _keymap_items.append((render_map, item))
        for identifier,key in (('current','HOME'),('compare','SPACE'),('wipe','W'),('levels_toggle','L')):
            item = window_map.keymap_items.new('renderview_pro.'+identifier,key,'PRESS',head=True)
            _keymap_items.append((window_map,item))
        item=window_map.keymap_items.new('renderview_pro.save_image','S','PRESS',ctrl=True,head=True)
        item.properties.original=True
        _keymap_items.append((window_map,item))
        item=window_map.keymap_items.new('renderview_pro.open_image','O','PRESS',ctrl=True,head=True)
        _keymap_items.append((window_map,item))
        for key, channel in (('R', 'RED'), ('G', 'GREEN'), ('B', 'BLUE'), ('A', 'ALPHA'), ('C', 'COLOR_ALPHA')):
            item = keymap.keymap_items.new("renderview_pro.channel", key, 'PRESS')
            item.properties.channel = channel
            _keymap_items.append((keymap, item))


def unregister():
    global _viewer, _native_render_scene, _opened_image, _toolbar_icons
    global _current_cleared, _region_draw_handle, _tool_panel, _tool_sidebar
    _annotation_keys.clear()
    if not bpy.app.background:
        live_preview.unregister()
    levels.deactivate()
    levels_adjustments.reset()
    _clear_levels_previews()
    _tool_panel = _tool_sidebar = None
    render_settings.unregister()
    region_render.clear()
    if _region_draw_handle is not None:
        bpy.types.SpaceImageEditor.draw_handler_remove(_region_draw_handle, 'WINDOW')
        _region_draw_handle = None
    comparison.unregister()
    open_guard.unregister()
    levels.unregister()
    slots.unregister()
    pixel_inspector.unregister()
    background.unregister()
    if not bpy.app.background:
        _restore_native_display(bpy.context)
        for handlers, callback in _handlers:
            handlers.remove(callback)
        if bpy.app.timers.is_registered(_finish_render):
            bpy.app.timers.unregister(_finish_render)
        if bpy.app.timers.is_registered(_monitor_viewer):
            bpy.app.timers.unregister(_monitor_viewer)
        _remember_view(bpy.context)
        for keymap, item in _keymap_items:
            keymap.keymap_items.remove(item)
        _keymap_items.clear()
        _restore_native_header()
        if _toolbar_icons is not None:
            previews.remove(_toolbar_icons)
            _toolbar_icons = None
        bpy.types.TOPBAR_MT_render.remove(_draw_render_menu)
        for window in tuple(bpy.context.window_manager.windows):
            area = _viewer_area(window)
            if area is not None:
                _viewer_size.restore_title()
                area.spaces.active.show_gizmo_navigate = True
                if _session.image is not None and area.spaces.active.image == _session.image:
                    area.spaces.active.image = bpy.data.images.get("Render Result")
                area.tag_redraw()
        _session.clear()
    _viewer = None
    _opened_image = None
    _current_cleared = False
    _native_render_scene = None
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
