"""Detached Blender Image Editor for render inspection."""
from math import isclose
from pathlib import Path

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


def _draw_image_header(self, context):
    if _in_viewer(context):
        _draw_header(self, context)
    else:
        _native_header_draw(self, context)


def _install_viewer_header():
    global _native_header_draw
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


def _viewer_area(window):
    if window is None or _viewer is None:
        return None
    viewer_window, viewer_screen, viewer_area = _viewer
    if window.as_pointer() != viewer_window or window.screen.as_pointer() != viewer_screen:
        return None
    return next(
        (area for area in window.screen.areas
         if area.as_pointer() == viewer_area and area.type == 'IMAGE_EDITOR'),
        None,
    )


def _in_viewer(context):
    area = _viewer_area(context.window)
    return area is not None and area == context.area


def _has_viewer(context):
    return any(_viewer_area(window) is not None for window in context.window_manager.windows)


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


def _replace_opened_image(image=None):
    global _opened_image
    previous, _opened_image = _opened_image, image
    _refresh_viewer()
    if previous is not None and not previous.users:
        bpy.data.images.remove(previous)


def _display_image():
    if _opened_image is not None and _session.status != 'Rendering':
        return _opened_image
    if _session.status in {"Cancelled", "Render failed", "Capture failed"} and _session.image:
        return _session.image
    return bpy.data.images.get("Render Result")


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
        zoom = None
        if space.image is not None and (_session.image is not None or space.image.has_data):
            if _viewer_size.pending_zoom is not None:
                if _set_zoom(window, area, _viewer_size.pending_zoom):
                    _viewer_size.pending_zoom = None
            elif space.zoom[0] > 0:
                zoom = space.zoom[0]
        _viewer_size.remember(zoom)
        return


def _refresh_viewer():
    for window in bpy.context.window_manager.windows:
        area = _viewer_area(window)
        if area is not None:
            space = area.spaces.active
            image = _display_image()
            if space.image != image:
                zoom = space.zoom[0]
                space.image = image
                if image is not None and zoom > 0:
                    _set_zoom(window, area, zoom)
            area.tag_redraw()


def _finish_render():
    if _session.scene is None:
        return None
    if bpy.app.is_job_running('RENDER'):
        return 0.1
    _session.finish()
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
    # Even untracked native renders invalidate the hover snapshot.
    _session.result_valid = False
    if _native_enabled and (_session.scene is None or _session.outcome is not None):
        _session.start(scene)
        _native_render_scene = _session.scene
        _native_viewer_opened = False


def _monitor_viewer():
    global _native_render_scene, _native_viewer_opened, _native_enabled, _check_restored_windows
    context = bpy.context
    if context.window_manager is None:
        return 0.1
    if _check_restored_windows:
        _check_restored_windows = False
        _close_restored_viewers(context)
    preferences = _preferences(context)
    if preferences is not None:
        _update_native_render(preferences, context)
    _remember_view(context)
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
        if _has_viewer(context):
            _refresh_viewer()
        else:
            windows = context.window_manager.windows
            window = next((window for window in windows
                           if window.scene.as_pointer() == _native_render_scene),
                          context.window or next(iter(windows), None))
            if window is not None:
                try:
                    with context.temp_override(window=window, area=None, region=None):
                        _native_viewer_opened = 'FINISHED' in bpy.ops.renderview_pro.open()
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
    global _native_render_scene, _native_viewer_opened, _viewer, _opened_image
    if bpy.context.window_manager is not None:
        _remember_view(bpy.context)
    _native_render_scene = None
    _native_viewer_opened = False
    _viewer = None
    _opened_image = None
    render_session.session.clear()
    pixel_inspector.clear()


@persistent
def _after_file_load(_filepath):
    global _check_restored_windows
    _check_restored_windows = True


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

    open_for_native_render: bpy.props.BoolProperty(
        name="Open Viewer on Native Render",
        description="Open RenderView PRO for Blender Render Image and its shortcut",
        default=True,
        update=_update_native_render,
    )

    def draw(self, context):
        _draw_viewer_preferences(self.layout, self)


class RENDERVIEWPRO_OT_open(bpy.types.Operator):
    bl_idname = "renderview_pro.open"
    bl_label = "Open RenderView PRO"

    @classmethod
    def poll(cls, context):
        return not bpy.app.background and context.window is not None

    def execute(self, context):
        global _viewer
        windows = context.window_manager.windows
        for window in windows:
            area = _viewer_area(window)
            if area is not None:
                _viewer_size.focus()
                pixel_inspector.start(window, area)
                area.tag_redraw()
                self.report({'INFO'}, "RenderView PRO is already open")
                return {'FINISHED'}

        _viewer = None
        previous = {window.as_pointer() for window in windows}
        native_handles = window_size.window_handles()
        with context.temp_override(window=context.window, area=None, region=None):
            result = bpy.ops.wm.window_new()
        if 'FINISHED' not in result:
            return {'CANCELLED'}

        window = next((window for window in windows if window.as_pointer() not in previous), None)
        if window is None:
            self.report({'WARNING'}, "Blender did not provide a new window")
            return {'CANCELLED'}

        area = max(window.screen.areas, key=lambda item: item.width * item.height)
        area.type = 'IMAGE_EDITOR'
        area.spaces.active.show_gizmo_navigate = False
        area.spaces.active.display_channels = 'COLOR_ALPHA'
        window.screen[_viewer_screen_key] = True
        area.spaces.active.image = _display_image()
        area.tag_redraw()
        _viewer = (window.as_pointer(), window.screen.as_pointer(), area.as_pointer())
        _viewer_size.attach(native_handles)
        _viewer_size.focus()
        pixel_inspector.start(window, area)
        return {'FINISHED'}


class RENDERVIEWPRO_OT_render(bpy.types.Operator):
    bl_idname = "renderview_pro.render"
    bl_label = "Render Image"
    bl_description = "Render the current scene into the RenderView PRO viewer"

    @classmethod
    def poll(cls, context):
        if not RENDERVIEWPRO_OT_open.poll(context):
            return False
        if bpy.app.is_job_running('RENDER'):
            return not _has_viewer(context)
        return True

    def execute(self, context):
        window, scene = context.window, context.scene
        if not _has_viewer(context):
            if bpy.ops.renderview_pro.open() != {'FINISHED'}:
                return {'CANCELLED'}
        if bpy.app.is_job_running('RENDER'):
            self.report({'INFO'}, "Showing the render already in progress")
            return {'FINISHED'}
        if _session.scene is not None:
            if bpy.app.timers.is_registered(_finish_render):
                bpy.app.timers.unregister(_finish_render)
            _finish_render()

        view = context.preferences.view
        display_type = view.render_display_type
        _session.start(scene)
        _refresh_viewer()
        # Blender selects its render display during invocation.
        try:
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


class RENDERVIEWPRO_OT_fit(bpy.types.Operator):
    bl_idname = "renderview_pro.fit"
    bl_label = "Fit Render"
    bl_description = "Center the image and fit it to the viewer"

    @classmethod
    def poll(cls, context):
        return _in_viewer(context)

    def execute(self, context):
        region = next(region for region in context.area.regions if region.type == 'WINDOW')
        with context.temp_override(region=region):
            return bpy.ops.image.view_all(fit_view=True)


class RENDERVIEWPRO_OT_actual_size(bpy.types.Operator):
    bl_idname = "renderview_pro.actual_size"
    bl_label = "Actual Size"
    bl_description = "Show the render at 1:1 zoom"

    @classmethod
    def poll(cls, context):
        return _in_viewer(context)

    def execute(self, context):
        return {'FINISHED'} if _set_zoom(context.window, context.area, 1.0) else {'CANCELLED'}


class RENDERVIEWPRO_MT_render(bpy.types.Menu):
    bl_label = "RenderView PRO"

    def draw(self, context):
        self.layout.operator("renderview_pro.open", text="Open Viewer")
        self.layout.operator("renderview_pro.render", text="Render in Viewer")
        self.layout.separator()
        preferences = _preferences(context)
        if preferences is not None:
            _draw_viewer_preferences(self.layout, preferences)
        self.layout.menu("RENDERVIEWPRO_MT_settings")


class RENDERVIEWPRO_OT_channel(bpy.types.Operator):
    bl_idname = "renderview_pro.channel"
    bl_label = "Inspect Channel"
    bl_description = "Inspect a channel in grayscale; select it again to return to RGB"

    channel: bpy.props.EnumProperty(items=(
        ('COLOR_ALPHA', "RGB", "RGB colors with alpha transparency"),
        ('RED', "Red", "Red channel in grayscale"),
        ('GREEN', "Green", "Green channel in grayscale"),
        ('BLUE', "Blue", "Blue channel in grayscale"),
        ('ALPHA', "Alpha", "Alpha channel in grayscale"),
    ))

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


class RENDERVIEWPRO_OT_open_image(bpy.types.Operator, ImportHelper):
    bl_idname = "renderview_pro.open_image"
    bl_label = "Open Image"
    bl_description = "Open a PNG or single-layer EXR in this viewer"
    filter_glob: bpy.props.StringProperty(default="*.png;*.exr", options={'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return _in_viewer(context) and _session.scene is None and not bpy.app.is_job_running('RENDER')

    def execute(self, context):
        path = Path(bpy.path.abspath(self.filepath))
        if path.suffix.lower() not in {'.png', '.exr'} or not path.is_file():
            self.report({'ERROR'}, "Choose an existing PNG or EXR file")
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
        _session.status = ""
        _session.elapsed = None
        _replace_opened_image(image)
        return {'FINISHED'}


class RENDERVIEWPRO_OT_save_image(bpy.types.Operator, ExportHelper):
    bl_idname = "renderview_pro.save_image"
    bl_label = "Save Image"
    check_extension = False
    filename_ext = ""
    original: bpy.props.BoolProperty(default=False, options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return RENDERVIEWPRO_OT_open_image.poll(context) and context.space_data.image is not None

    def invoke(self, context, event):
        image, reason = pixel_inspector.source_image(context.space_data)
        if image is None:
            self.report({'ERROR'}, reason)
            return {'CANCELLED'}
        source = Path(bpy.path.abspath(image.filepath, library=image.library))
        stem = 'render' if image == _session.image else source.stem
        self.filepath = f"{stem}-copy{source.suffix if self.original else '.png'}"
        return ExportHelper.invoke(self, context, event)

    def execute(self, context):
        image, reason = pixel_inspector.source_image(context.space_data)
        if image is None:
            self.report({'ERROR'}, reason)
            return {'CANCELLED'}
        source = Path(bpy.path.abspath(image.filepath, library=image.library))
        destination = Path(bpy.path.abspath(self.filepath))
        try:
            if self.original:
                if image.source != 'FILE' or source.suffix.lower() not in {'.png', '.exr'}:
                    raise ValueError("No PNG or EXR original is available")
                if destination.suffix.lower() != source.suffix.lower():
                    raise ValueError(f"Save Original requires a {source.suffix} filename")
                image_export.copy_new(source, destination)
            else:
                image_export.save_as(image, context.scene, destination)
        except (OSError, RuntimeError, ValueError) as error:
            self.report({'ERROR'}, f"Could not save image: {error}")
            return {'CANCELLED'}
        self.report({'INFO'}, f"Saved {destination.name}")
        return {'FINISHED'}


class RENDERVIEWPRO_OT_copy_image(bpy.types.Operator):
    bl_idname = "renderview_pro.copy_image"
    bl_label = "Copy Displayed Image"
    bl_description = "Copy the full image with Blender's clipboard color conversion"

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
        self.layout.operator("renderview_pro.save_image", text="Save Original").original = True
        self.layout.operator("renderview_pro.save_image", text="Save As").original = False
        self.layout.separator()
        self.layout.operator("renderview_pro.copy_image")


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
    bl_region_type = 'HEADER'
    bl_ui_units_x = 15

    @classmethod
    def poll(cls, context):
        return _in_viewer(context)

    def draw(self, context):
        scene = context.scene
        render = scene.render
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        layout.enabled = not bpy.app.is_job_running('RENDER')
        layout.prop(scene, "camera")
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
    bl_region_type = 'HEADER'
    bl_ui_units_x = 29

    @classmethod
    def poll(cls, context):
        return _in_viewer(context)

    def draw(self, context):
        image, _ = pixel_inspector.source_image(context.space_data)
        fields = image.get(image_info.INFO) if image is not None else None
        if not fields:
            self.layout.label(text="No captured image information")
            return
        column = self.layout.column(align=True)
        for label, value in fields.items():
            row = column.split(factor=0.29)
            row.label(text=label)
            row.label(text=value)
        self.layout.separator()
        self.layout.prop(image, f'["{image_info.NOTE}"]', text="Note")


def _draw_render_menu(self, context):
    self.layout.menu("RENDERVIEWPRO_MT_render")


def _draw_header(self, context):
    if not _in_viewer(context):
        return
    active = bpy.app.is_job_running('RENDER')
    row = self.layout.row(align=True)
    if active:
        # Blender's progress widget includes the render job's native Stop button.
        row.template_running_jobs()
    else:
        row.operator("renderview_pro.render", text="", icon='PLAY')
    self.layout.separator(factor=0.5)
    row = self.layout.row(align=True)
    row.operator("renderview_pro.open_image", text="", icon='FILE_FOLDER')
    row.menu("RENDERVIEWPRO_MT_save", text="", icon_value=_toolbar_icons['save'].icon_id)
    row.operator("renderview_pro.copy_image", text="", icon='DUPLICATE')
    self.layout.separator(factor=0.5)
    row = self.layout.row(align=True)
    current_channel = context.space_data.display_channels
    for channel, label, icon in (
        ('COLOR_ALPHA', 'RGB', 'NONE'), ('RED', 'R', 'COLORSET_01_VEC'),
        ('GREEN', 'G', 'COLORSET_03_VEC'), ('BLUE', 'B', 'COLORSET_04_VEC'), ('ALPHA', 'A', 'NONE'),
    ):
        row.operator("renderview_pro.channel", text=label, icon=icon,
                     depress=current_channel == channel).channel = channel
    self.layout.separator(factor=0.5)
    row = self.layout.row(align=True)
    inspector = context.window_manager.renderview_pro_inspector
    row.prop(inspector, 'show_readout', text="", icon='EYEDROPPER', toggle=True)
    row.popover(panel="RENDERVIEWPRO_PT_render_settings", text="", icon='PREFERENCES')
    self.layout.separator(factor=0.5)
    row = self.layout.row(align=True)
    row.operator("renderview_pro.fit", text="", icon_value=_toolbar_icons['fit'].icon_id)
    row.operator("renderview_pro.actual_size", text="1:1")
    zoom = round(context.space_data.zoom_percentage, 1)
    zoom_button = row.row(align=True)
    zoom_button.operator_context = 'INVOKE_DEFAULT'
    zoom_button.operator("wm.call_menu", text=f"{zoom:g}%", icon='TRIA_DOWN').name = "RENDERVIEWPRO_MT_zoom"
    settings = context.window_manager.renderview_pro_background
    row.prop(settings, 'mode', text="")
    if settings.mode == 'CUSTOM':
        row.prop(settings, 'color', text="")
    self.layout.separator(factor=0.5)
    self.layout.popover(panel="RENDERVIEWPRO_PT_image_info", text="", icon='INFO')
    if inspector.show_readout:
        return
    status = "" if active else _session.status or "Ready"
    if not active and _opened_image is not None and status not in {'Cancelled', 'Render failed', 'Capture failed'}:
        status = _opened_image.name
    if status == "Cancelled":
        if _opened_image is not None:
            status += " · Opened image"
        else:
            status += " · Last completed render" if _session.image is not None else " · Partial preview"
    duration = _session.duration()
    if duration is not None and (_opened_image is None or active or status in {'Cancelled', 'Render failed', 'Capture failed'}):
        duration_text = f"{duration:.1f} s"
        status = f"{status} · {duration_text}" if status else duration_text
    if status:
        self.layout.label(text=status)
    self.layout.separator()


_CLASSES = (
    RENDERVIEWPRO_Preferences, RENDERVIEWPRO_OT_open, RENDERVIEWPRO_OT_render,
    RENDERVIEWPRO_OT_fit, RENDERVIEWPRO_OT_actual_size, RENDERVIEWPRO_MT_settings,
    RENDERVIEWPRO_MT_render, RENDERVIEWPRO_MT_zoom, RENDERVIEWPRO_OT_channel, RENDERVIEWPRO_OT_open_image,
    RENDERVIEWPRO_OT_save_image, RENDERVIEWPRO_OT_copy_image, RENDERVIEWPRO_MT_save,
    RENDERVIEWPRO_PT_probe, RENDERVIEWPRO_PT_render_settings, RENDERVIEWPRO_PT_image_info,
)
_keymap_items = []
_handlers = (
    (bpy.app.handlers.render_init, _native_render_init),
    (bpy.app.handlers.render_pre, render_session.before_render),
    (bpy.app.handlers.render_complete, render_session.complete),
    (bpy.app.handlers.render_cancel, render_session.cancel),
    (bpy.app.handlers.load_pre, _before_file_load),
    (bpy.app.handlers.load_post, _after_file_load),
)


def register():
    global _native_enabled, _check_restored_windows, _toolbar_icons
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    background.register(_in_viewer)
    pixel_inspector.register(_viewer_area, _session)
    if bpy.app.background:
        return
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
    for name in ('save', 'fit'):
        _toolbar_icons.load(name, str(directory / f'{name}.png'), 'IMAGE')
    _install_viewer_header()
    addon = bpy.context.window_manager.keyconfigs.addon
    if addon is not None:
        keymap = addon.keymaps.new(name='Image', space_type='IMAGE_EDITOR')
        item = keymap.keymap_items.new("renderview_pro.fit", 'F', 'PRESS')
        _keymap_items.append((keymap, item))
        item = keymap.keymap_items.new("renderview_pro.open_image", 'O', 'PRESS', ctrl=True)
        _keymap_items.append((keymap, item))
        item = keymap.keymap_items.new("renderview_pro.copy_image", 'C', 'PRESS', ctrl=True)
        _keymap_items.append((keymap, item))
        item = keymap.keymap_items.new("renderview_pro.fit", 'F', 'PRESS', shift=True)
        _keymap_items.append((keymap, item))
        for key, channel in (('R', 'RED'), ('G', 'GREEN'), ('B', 'BLUE'), ('A', 'ALPHA'), ('C', 'COLOR_ALPHA')):
            item = keymap.keymap_items.new("renderview_pro.channel", key, 'PRESS')
            item.properties.channel = channel
            _keymap_items.append((keymap, item))


def unregister():
    global _viewer, _native_render_scene, _opened_image, _toolbar_icons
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
    _native_render_scene = None
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
