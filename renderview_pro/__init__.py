"""M0 feasibility prototype for a detached Blender Image Editor."""
import bpy

_viewer = None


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
                area.tag_redraw()
                self.report({'INFO'}, "RenderView PRO is already open")
                return {'FINISHED'}

        previous = {window.as_pointer() for window in windows}
        result = bpy.ops.wm.window_new()
        if 'FINISHED' not in result:
            return {'CANCELLED'}

        window = next((window for window in windows if window.as_pointer() not in previous), None)
        if window is None:
            self.report({'WARNING'}, "Blender did not provide a new window")
            return {'CANCELLED'}

        area = max(window.screen.areas, key=lambda item: item.width * item.height)
        area.type = 'IMAGE_EDITOR'
        area.spaces.active.image = bpy.data.images.get("Render Result")
        area.tag_redraw()
        _viewer = (window.as_pointer(), window.screen.as_pointer(), area.as_pointer())
        return {'FINISHED'}


class RENDERVIEWPRO_OT_render(bpy.types.Operator):
    bl_idname = "renderview_pro.render"
    bl_label = "Render Image"
    bl_description = "Render the current scene into the RenderView PRO viewer"

    @classmethod
    def poll(cls, context):
        return (RENDERVIEWPRO_OT_open.poll(context)
                and not bpy.app.is_job_running('RENDER')
                and bpy.ops.render.render.poll())

    def execute(self, context):
        window, area, region = context.window, context.area, context.region
        if not any(_viewer_area(candidate) is not None for candidate in context.window_manager.windows):
            if bpy.ops.renderview_pro.open() != {'FINISHED'}:
                return {'CANCELLED'}

        view = context.preferences.view
        display_type = view.render_display_type
        # Blender selects its render display during invocation.
        try:
            view.render_display_type = 'NONE'
            with context.temp_override(window=window, area=area, region=region):
                result = bpy.ops.render.render('INVOKE_DEFAULT')
        finally:
            view.render_display_type = display_type
        return {'CANCELLED'} if 'CANCELLED' in result else {'FINISHED'}


class RENDERVIEWPRO_OT_fit(bpy.types.Operator):
    bl_idname = "renderview_pro.fit"
    bl_label = "Fit Render"

    @classmethod
    def poll(cls, context):
        return _in_viewer(context)

    def execute(self, context):
        region = next(region for region in context.area.regions if region.type == 'WINDOW')
        with context.temp_override(region=region):
            return bpy.ops.image.view_all(fit_view=True)


class RENDERVIEWPRO_MT_render(bpy.types.Menu):
    bl_label = "RenderView PRO"

    def draw(self, context):
        self.layout.operator("renderview_pro.open", text="Open Viewer")
        self.layout.operator("renderview_pro.render", text="Render in Viewer")
        self.layout.separator()
        self.layout.menu("RENDERVIEWPRO_MT_settings")


class RENDERVIEWPRO_MT_settings(bpy.types.Menu):
    bl_label = "Native Blender Render Display"

    def draw(self, context):
        view = context.preferences.view
        for mode in ('NONE', 'AREA', 'SCREEN', 'WINDOW'):
            self.layout.prop_enum(view, "render_display_type", mode)


class RENDERVIEWPRO_PT_probe(bpy.types.Panel):
    bl_label = "RenderView PRO"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = "RenderView PRO"

    @classmethod
    def poll(cls, context):
        return _in_viewer(context)

    def draw(self, context):
        self.layout.label(text="M0 feasibility prototype")
        self.layout.label(text="Source: Blender Render Result")


def _draw_render_menu(self, context):
    self.layout.menu("RENDERVIEWPRO_MT_render")


def _draw_header(self, context):
    if _in_viewer(context):
        self.layout.operator("renderview_pro.fit", text="", icon='VIEWZOOM')
        active = bpy.app.is_job_running('RENDER')
        self.layout.label(text="Rendering" if active else "RenderView PRO")


_CLASSES = (
    RENDERVIEWPRO_OT_open, RENDERVIEWPRO_OT_render, RENDERVIEWPRO_OT_fit, RENDERVIEWPRO_MT_settings,
    RENDERVIEWPRO_MT_render, RENDERVIEWPRO_PT_probe,
)
_keymap_items = []


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    if bpy.app.background:
        return
    bpy.types.TOPBAR_MT_render.append(_draw_render_menu)
    bpy.types.IMAGE_HT_header.append(_draw_header)
    addon = bpy.context.window_manager.keyconfigs.addon
    if addon is not None:
        keymap = addon.keymaps.new(name='Image', space_type='IMAGE_EDITOR')
        item = keymap.keymap_items.new("renderview_pro.fit", 'F', 'PRESS')
        _keymap_items.append((keymap, item))


def unregister():
    global _viewer
    if not bpy.app.background:
        for keymap, item in _keymap_items:
            keymap.keymap_items.remove(item)
        _keymap_items.clear()
        bpy.types.IMAGE_HT_header.remove(_draw_header)
        bpy.types.TOPBAR_MT_render.remove(_draw_render_menu)
        for window in tuple(bpy.context.window_manager.windows):
            area = _viewer_area(window)
            if area is not None:
                area.tag_redraw()
    _viewer = None
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
