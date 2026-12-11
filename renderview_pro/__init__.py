"""Detached Blender Image Editor for render inspection."""
from math import isclose

import bpy
from bpy.app.handlers import persistent

from . import render_session
from . import window_size
from . import background
from . import pixel_inspector

_viewer = None
_session = render_session.session
_native_render_scene = None
_native_viewer_opened = False
_native_enabled = True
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


def _display_image():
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
        _native_enabled = preferences.open_for_native_render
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
    global _native_render_scene, _native_viewer_opened, _viewer
    if bpy.context.window_manager is not None:
        _remember_view(bpy.context)
    _native_render_scene = None
    _native_viewer_opened = False
    _viewer = None
    render_session.session.clear()
    pixel_inspector.clear()


@persistent
def _after_file_load(_filepath):
    global _check_restored_windows
    _check_restored_windows = True


def _update_native_render(preferences, _context):
    global _native_enabled
    _native_enabled = preferences.open_for_native_render


class RENDERVIEWPRO_Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    open_for_native_render: bpy.props.BoolProperty(
        name="Open Viewer on Native Render",
        description="Open RenderView PRO for Blender Render Image and its shortcut",
        default=True,
        update=_update_native_render,
    )

    def draw(self, context):
        self.layout.prop(self, "open_for_native_render")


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
            self.layout.prop(preferences, "open_for_native_render")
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
        for mode in ('NONE', 'AREA', 'SCREEN', 'WINDOW'):
            self.layout.prop_enum(view, "render_display_type", mode)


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
        self.layout.label(text="Last completed render" if _display_image() == _session.image
                          else "Blender Render Result")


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
        row.operator("renderview_pro.render", text="Render", icon='RENDER_STILL')
    row.popover(panel="RENDERVIEWPRO_PT_render_settings", text="", icon='PREFERENCES')
    row = self.layout.row(align=True)
    row.operator("renderview_pro.fit", text="Fit")
    row.operator("renderview_pro.actual_size", text="1:1")
    zoom = round(context.space_data.zoom_percentage, 1)
    row.menu("RENDERVIEWPRO_MT_zoom", text=f"{zoom:g}%")
    row = self.layout.row(align=True)
    current_channel = context.space_data.display_channels
    for channel, label in (('COLOR_ALPHA', 'RGB'), ('RED', 'R'), ('GREEN', 'G'), ('BLUE', 'B'), ('ALPHA', 'A')):
        row.operator("renderview_pro.channel", text=label, depress=current_channel == channel).channel = channel
    settings = context.window_manager.renderview_pro_background
    row.prop(settings, 'mode', text="", icon='IMAGE_BACKGROUND', icon_only=True)
    if settings.mode == 'CUSTOM':
        row.prop(settings, 'color', text="")
    row.prop(context.window_manager.renderview_pro_inspector, 'show_readout', text="", icon='EYEDROPPER', toggle=True)
    status = "" if active else _session.status or "Ready"
    if status == "Cancelled":
        status += " · Last completed render" if _session.image is not None else " · Partial preview"
    duration = _session.duration()
    if duration is not None:
        duration_text = f"{duration:.1f} s"
        status = f"{status} · {duration_text}" if status else duration_text
    if status:
        self.layout.label(text=status)
    self.layout.separator()


_CLASSES = (
    RENDERVIEWPRO_Preferences, RENDERVIEWPRO_OT_open, RENDERVIEWPRO_OT_render,
    RENDERVIEWPRO_OT_fit, RENDERVIEWPRO_OT_actual_size, RENDERVIEWPRO_MT_settings,
    RENDERVIEWPRO_MT_render, RENDERVIEWPRO_MT_zoom, RENDERVIEWPRO_OT_channel,
    RENDERVIEWPRO_PT_probe, RENDERVIEWPRO_PT_render_settings,
)
_keymap_items = []
_handlers = (
    (bpy.app.handlers.render_init, _native_render_init),
    (bpy.app.handlers.render_complete, render_session.complete),
    (bpy.app.handlers.render_cancel, render_session.cancel),
    (bpy.app.handlers.load_pre, _before_file_load),
    (bpy.app.handlers.load_post, _after_file_load),
)


def register():
    global _native_enabled, _check_restored_windows
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    background.register(_in_viewer)
    pixel_inspector.register(_viewer_area, _session)
    if bpy.app.background:
        return
    for handlers, callback in _handlers:
        handlers.append(callback)
    preferences = _preferences(bpy.context)
    _native_enabled = preferences is None or preferences.open_for_native_render
    _check_restored_windows = True
    bpy.app.timers.register(_monitor_viewer, persistent=True)
    bpy.types.TOPBAR_MT_render.append(_draw_render_menu)
    _install_viewer_header()
    addon = bpy.context.window_manager.keyconfigs.addon
    if addon is not None:
        keymap = addon.keymaps.new(name='Image', space_type='IMAGE_EDITOR')
        item = keymap.keymap_items.new("renderview_pro.fit", 'F', 'PRESS')
        _keymap_items.append((keymap, item))
        item = keymap.keymap_items.new("renderview_pro.fit", 'F', 'PRESS', shift=True)
        _keymap_items.append((keymap, item))
        for key, channel in (('R', 'RED'), ('G', 'GREEN'), ('B', 'BLUE'), ('A', 'ALPHA'), ('C', 'COLOR_ALPHA')):
            item = keymap.keymap_items.new("renderview_pro.channel", key, 'PRESS')
            item.properties.channel = channel
            _keymap_items.append((keymap, item))


def unregister():
    global _viewer, _native_render_scene
    pixel_inspector.unregister()
    background.unregister()
    if not bpy.app.background:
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
        bpy.types.TOPBAR_MT_render.remove(_draw_render_menu)
        for window in tuple(bpy.context.window_manager.windows):
            area = _viewer_area(window)
            if area is not None:
                if _session.image is not None and area.spaces.active.image == _session.image:
                    area.spaces.active.image = bpy.data.images.get("Render Result")
                area.tag_redraw()
        _session.clear()
    _viewer = None
    _native_render_scene = None
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
