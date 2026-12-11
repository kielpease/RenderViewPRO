"""Pass-through hover tracking and a viewer-only pixel readout."""
from math import floor

import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader

from . import pixel_values

_enabled = False
_area_for_window = None
_session = None
_handle = None
_instances = {}
_states = {}


def _set_cursor(tracker, active):
    if active == tracker.get('cursor_active', False):
        return
    try:
        if active:
            tracker['window'].cursor_modal_set('CROSSHAIR')
        else:
            tracker['window'].cursor_modal_restore()
    except (ReferenceError, RuntimeError):
        pass
    tracker['cursor_active'] = active


def _sync_cursor(key):
    tracker = _instances.get(key)
    if tracker is None:
        return
    state = _states.get(key, {})
    settings = bpy.context.window_manager.renderview_pro_inspector
    active = settings.show_readout and tracker.get('pointer') is not None and not tracker.get('cursor_suspended', False) and 'raw' in state and not state.get('last', False)
    _set_cursor(tracker, active)


def _stop(key):
    tracker = _instances.pop(key, None)
    if tracker is not None:
        _set_cursor(tracker, False)
        try:
            tracker['manager'].event_timer_remove(tracker['timer'])
        except (ReferenceError, RuntimeError):
            pass
    _states.pop(key, None)


def _redraw_viewers(_self, context):
    if _enabled:
        if not context.window_manager.renderview_pro_inspector.show_readout:
            for tracker in _instances.values():
                _set_cursor(tracker, False)
        for window in context.window_manager.windows:
            area = _area_for_window(window)
            if area is not None:
                area.tag_redraw()


def source_image(space):
    image = space.image
    if image is None:
        return None, 'No image — hover a completed render to inspect pixels'
    if image.type == 'RENDER_RESULT':
        if bpy.app.is_job_running('RENDER'):
            return None, 'Rendering — use Blender\'s native sampler for live pixels'
        user = space.image_user
        if user.multilayer_layer != 0 or user.multilayer_pass != 0 or user.multilayer_view != 0:
            return None, 'Layer/pass/view not captured — use native sampler'
        if not _session.result_valid or _session.status != 'Complete' or _session.image is None:
            return None, 'No matching completed capture — use native sampler'
        if image.render_slots.active_index != _session.render_slot:
            return None, 'Render slot not captured — use native sampler'
        image = _session.image
    if image.source not in {'FILE', 'GENERATED'}:
        return None, 'This image source is not supported by the hover readout'
    if image.type == 'MULTILAYER':
        return None, 'Multilayer image: use native sampler'
    # Image.load is lazy; querying dimensions loads the file-backed capture.
    if min(image.size) <= 0 or image.channels not in {1, 3, 4}:
        return None, 'Pixel buffer unavailable — use native sampler'
    return image, ''


def pixel_position(region, x, y, width, height):
    u, v = region.view2d.region_to_view(x, y)
    if not (0 <= u < 1 and 0 <= v < 1):
        return None
    return floor(u * width), floor(v * height)


def footer_height(context):
    return round(24 * max(1, context.preferences.system.ui_scale))


def current_state(context):
    state = _states.setdefault(context.window.as_pointer(), {})
    image, reason = source_image(context.area.spaces.active)
    if image is None or state.get('image', image.as_pointer()) != image.as_pointer():
        state.clear()
        state['message'] = reason or 'Hover the image to inspect pixels'
    elif 'raw' in state:
        # A last sample must follow current view settings, even if the pointer
        # has moved into another Blender window to change color management.
        display, reason = pixel_values.display_rgba(image, context.window.scene, state['raw'],
            render_view=True if context.area.spaces.active.image.type == 'RENDER_RESULT' else None)
        if display != state.get('display'):
            state['display'] = display
            state['hex'] = pixel_values.hex_rgba(display)
            if display is not None:
                context.window_manager.renderview_pro_inspector.swatch = tuple(max(0, min(1, v)) for v in display)
        state['reason'] = reason
    return state


def update_sample(window, area, x, y):
    key = window.as_pointer()
    state = _states.setdefault(key, {})
    image, reason = source_image(area.spaces.active)
    if image is None:
        state.clear()
        state['message'] = reason
        return
    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
    if region is None:
        return
    wx, wy = region.x+x, region.y+y
    covered = any(r.type in {'UI', 'TOOLS', 'ASSET_SHELF'} and r.width > 1 and r.height > 1
        and r.x <= wx < r.x+r.width and r.y <= wy < r.y+r.height for r in area.regions)
    bottom = footer_height(bpy.context) if bpy.context.window_manager.renderview_pro_inspector.show_readout else 0
    position = pixel_position(region, x, y, *image.size) if not covered and 0 <= x < region.width and bottom <= y < region.height else None
    if position is None:
        # The last valid sample remains available while opening the sidebar.
        state['last'] = True
        state['message'] = 'Hover the image to inspect pixels'
        if state.get('image') != image.as_pointer():
            state.clear()
            state['message'] = 'Hover the image to inspect pixels'
        return
    raw = pixel_values.read_pixel(image, *position)
    if raw is None:
        state.clear()
        state['message'] = 'Pixel buffer unavailable'
        return
    display, reason = pixel_values.display_rgba(image, window.scene, raw,
        render_view=True if area.spaces.active.image.type == 'RENDER_RESULT' else None)
    state.update(image=image.as_pointer(), position=position, raw=raw, display=display,
        hex=pixel_values.hex_rgba(display), reason=reason, last=False,
        format='float/HDR' if image.is_float and any(v < 0 or v > 1 for v in raw[:3]) else 'float' if image.is_float else '8-bit',
        data=image.colorspace_settings.is_data, alpha=image.alpha_mode, message='')
    if display is not None:
        bpy.context.window_manager.renderview_pro_inspector.swatch = tuple(max(0, min(1, v)) for v in display)


class RENDERVIEWPRO_InspectorSettings(bpy.types.PropertyGroup):
    show_readout: bpy.props.BoolProperty(name='Pixel Readout',
        description='Show or hide the bottom pixel readout; details remain in N > RenderView PRO > Pixel Inspector',
        default=True, update=_redraw_viewers)
    mode: bpy.props.EnumProperty(name='Footer Values', items=(
        ('RAW', 'Raw', 'Unchanged source RGBA values'),
        ('DISPLAY', 'Display', 'Straight, display-transformed RGBA; excludes background and channel isolation'),
    ), default='RAW', update=_redraw_viewers)
    swatch: bpy.props.FloatVectorProperty(name='Display Color', subtype='COLOR_GAMMA', size=4,
        min=0, max=1, default=(0, 0, 0, 1))


class RENDERVIEWPRO_OT_inspect(bpy.types.Operator):
    bl_idname = 'renderview_pro.inspect'
    bl_label = 'Track Viewer Pixels'
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return _enabled and _area_for_window(context.window) is not None

    def invoke(self, context, event):
        self.key = context.window.as_pointer()
        if self.key in _instances:
            return {'CANCELLED'}
        self.window = context.window
        self.manager = context.window_manager
        self.timer = self.manager.event_timer_add(0.1, window=self.window)
        # Store cleanup data independently: Blender destroys modal operator RNA
        # immediately when its window closes, before another modal event arrives.
        _instances[self.key] = {'window': self.window, 'manager': self.manager, 'timer': self.timer, 'pointer': None, 'cursor_active': False, 'cursor_suspended': False}
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def stop(self):
        _stop(self.key)

    def modal(self, context, event):
        if not _enabled or self.key not in _instances:
            self.stop()
            return {'CANCELLED'}
        try:
            tracker = _instances[self.key]
            area = _area_for_window(self.window)
            if area is None:
                self.stop()
                return {'CANCELLED'}
            if event.type == 'WINDEACTIVATE':
                tracker['pointer'] = None
                _set_cursor(tracker, False)
                if self.key in _states:
                    _states[self.key]['last'] = True
                area.tag_redraw()
            elif event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                tracker['pointer'] = (event.mouse_x, event.mouse_y)
                tracker['cursor_suspended'] = False
            elif event.type in {'LEFTMOUSE', 'RIGHTMOUSE', 'MIDDLEMOUSE'} and event.value == 'PRESS':
                # Yield the cursor before Blender starts sampling, panning or
                # editing a control; resume on the next ordinary pointer move.
                tracker['cursor_suspended'] = True
                _set_cursor(tracker, False)
            if not context.window_manager.renderview_pro_inspector.show_readout and not area.spaces.active.show_region_ui:
                return {'PASS_THROUGH'}
            if tracker['pointer'] is not None and event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE', 'TIMER'}:
                region = next(r for r in area.regions if r.type == 'WINDOW')
                previous = _states.get(self.key, {}).copy()
                update_sample(self.window, area, tracker['pointer'][0] - region.x, tracker['pointer'][1] - region.y)
                if previous != _states.get(self.key):
                    area.tag_redraw()
                _sync_cursor(self.key)
        except ReferenceError:
            self.stop()
            return {'CANCELLED'}
        # Never consume clicks, shortcuts, navigation, or native sampler events.
        return {'PASS_THROUGH'}


class RENDERVIEWPRO_PT_inspector(bpy.types.Panel):
    bl_label = 'Pixel Inspector'
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = 'RenderView PRO'

    @classmethod
    def poll(cls, context):
        return _enabled and _area_for_window(context.window) == context.area

    def draw(self, context):
        layout = self.layout
        settings = context.window_manager.renderview_pro_inspector
        layout.prop(settings, 'show_readout')
        layout.prop(settings, 'mode', expand=True)
        state = current_state(context)
        if 'raw' not in state:
            layout.label(text=state.get('message', 'Hover the image to inspect pixels'))
            return
        layout.label(text=('Last sample: ' if state.get('last') else '') + f"X: {state['position'][0]}  Y: {state['position'][1]}")
        layout.label(text='Origin: bottom left, zero based')
        layout.label(text=f"Source: {state['format']} / {state['alpha']}")
        raw_label = 'Data' if state['data'] else 'Raw linear' if state['format'].startswith('float') else 'Raw encoded'
        layout.label(text=f'{raw_label} RGBA:')
        grid = layout.grid_flow(row_major=True, columns=2, even_columns=True)
        for channel, value in zip('RGBA', state['raw']):
            grid.label(text=f'{channel}: {value:.5g}')
        if state['display'] is None:
            layout.label(text=state['reason'])
        else:
            layout.label(text='Display sRGB RGBA (straight):')
            grid = layout.grid_flow(row_major=True, columns=2, even_columns=True)
            for channel, value in zip('RGBA', state['display']):
                grid.label(text=f'{channel}: {value:.5g}')
            layout.label(text='sRGB HEX: ' + state['hex'])
            row = layout.row()
            row.enabled = False
            row.prop(settings, 'swatch', text='')
        layout.label(text='HEX/swatch: clipped 8-bit sRGB')
        if not state['data'] and state['format'].startswith('float'):
            layout.label(text='Raw linear values are not screen RGB')
        if state['alpha'] == 'PREMUL':
            layout.label(text='Raw RGB is weighted by alpha')
        layout.label(text='Background and isolated channels excluded')


def draw():
    context = bpy.context
    if not _enabled or _area_for_window(context.window) != context.area:
        return
    if not context.window_manager.renderview_pro_inspector.show_readout:
        return
    region = context.region
    scale = max(1, context.preferences.system.ui_scale)
    height = footer_height(context)
    state = current_state(context)
    if 'raw' in state:
        settings = context.window_manager.renderview_pro_inspector
        values = state['raw'] if settings.mode == 'RAW' else state['display']
        label = ('Data' if state['data'] else 'Raw linear' if state['format'].startswith('float') else 'Raw encoded') if settings.mode == 'RAW' else 'Display sRGB'
        parts = [('Last ' if state.get('last') else '') + f"X: {state['position'][0]} Y: {state['position'][1]}",
            f'{label} RGBA ' + (pixel_values.format_rgba(values) if values is not None else 'unavailable'),
            state['hex'] or 'HEX unavailable', 'N: details']
    else:
        parts = [state.get('message', 'Hover the image for pixel values'), 'N: details']
    font = 0
    blf.size(font, 11 * scale)
    while len(parts) > 1 and blf.dimensions(font, '  |  '.join(parts))[0] > region.width - 24 * scale:
        parts.pop(-2 if len(parts) > 2 else -1)
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    batch = batch_for_shader(shader, 'TRI_FAN', {'pos': [(0, 0), (region.width, 0), (region.width, height), (0, height)]})
    blend = gpu.state.blend_get()
    try:
        gpu.state.blend_set('ALPHA')
        shader.bind()
        shader.uniform_float('color', (0, 0, 0, 0.5))
        batch.draw(shader)
        blf.position(font, 10 * scale, 7 * scale, 0)
        blf.color(font, 0.9, 0.9, 0.9, 1)
        blf.draw(font, '  |  '.join(parts))
    finally:
        gpu.state.blend_set(blend)


def start(window, area):
    for key, tracker in tuple(_instances.items()):
        try:
            tracker['window'].as_pointer()
        except ReferenceError:
            _stop(key)
    if not _enabled or window.as_pointer() in _instances:
        return
    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
    if region is not None:
        with bpy.context.temp_override(window=window, area=area, region=region):
            bpy.ops.renderview_pro.inspect('INVOKE_DEFAULT')


def clear():
    for tracker in _instances.values():
        _set_cursor(tracker, False)
    _states.clear()


def register(area_for_window, session):
    global _enabled, _area_for_window, _session, _handle
    _area_for_window, _session = area_for_window, session
    for cls in (RENDERVIEWPRO_InspectorSettings, RENDERVIEWPRO_OT_inspect, RENDERVIEWPRO_PT_inspector):
        bpy.utils.register_class(cls)
    bpy.types.WindowManager.renderview_pro_inspector = bpy.props.PointerProperty(type=RENDERVIEWPRO_InspectorSettings)
    _enabled = not bpy.app.background
    if _enabled:
        _handle = bpy.types.SpaceImageEditor.draw_handler_add(draw, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    global _enabled, _handle
    _enabled = False
    for key in tuple(_instances):
        _stop(key)
    clear()
    if _handle is not None:
        bpy.types.SpaceImageEditor.draw_handler_remove(_handle, 'WINDOW')
        _handle = None
    del bpy.types.WindowManager.renderview_pro_inspector
    for cls in (RENDERVIEWPRO_PT_inspector, RENDERVIEWPRO_OT_inspect, RENDERVIEWPRO_InspectorSettings):
        bpy.utils.unregister_class(cls)
    pixel_values._processor.cache_clear()
