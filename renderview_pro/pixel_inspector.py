"""Pass-through hover tracking and a viewer-only pixel readout."""
from math import floor
from time import monotonic

import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader

from . import pixel_values
from . import image_info

_enabled = False
_area_for_window = None
_session = None
_home_action = None
_handle = None
_instances = {}
_states = {}


def readout_visible(context, window=None):
    window = window or context.window
    tracker = _instances.get(window.as_pointer(), {}) if window else {}
    return context.window_manager.renderview_pro_inspector.show_readout or tracker.get('holding_readout', False)


def canvas_double_click(context, window, area, event):
    tracker = _instances.get(window.as_pointer())
    if tracker is None or event.type != 'LEFTMOUSE':
        return None
    region = _canvas_region(area, event)
    if region is None or any(getattr(event, key, False) for key in ('shift', 'ctrl', 'alt', 'oskey')):
        tracker.pop('fit_click', None)
        return None
    if event.value == 'DOUBLE_CLICK':
        tracker.pop('fit_click', None)
        return region
    now = monotonic()
    point = event.mouse_x, event.mouse_y
    if event.value != 'PRESS':
        return None
    previous = tracker.pop('fit_click', None)
    interval = context.preferences.inputs.mouse_double_click_time / 1000
    radius = 5 * context.preferences.system.ui_scale
    if previous and now - previous[1] <= interval and max(abs(a-b) for a,b in zip(point, previous[0])) <= radius:
        return region
    tracker['fit_click'] = (point, now)
    return None


def _set_cursor(tracker, active, cursor=None):
    shape=cursor or ('CROSSHAIR' if active else None)
    if shape == tracker.get('cursor_shape'):
        return
    try:
        if shape:
            tracker['window'].cursor_modal_set(shape)
        else:
            tracker['window'].cursor_modal_restore()
    except (ReferenceError, RuntimeError):
        pass
    tracker['cursor_active'] = active
    tracker['cursor_shape'] = shape


def _sync_cursor(key):
    tracker = _instances.get(key)
    if tracker is None:
        return
    state = _states.get(key, {})
    active = readout_visible(bpy.context, tracker['window']) and tracker.get('pointer') is not None and not tracker.get('cursor_suspended', False) and 'raw' in state and not state.get('last', False)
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
    if source_name := image.get('renderview_levels_source'):
        image = bpy.data.images.get(source_name)
        if image is None:
            return None, 'Original Levels source is unavailable'
    if raw_name := image.get('renderview_raw_pass'):
        image = bpy.data.images.get(raw_name)
        if image is None:
            return None, 'Raw pass buffer unavailable'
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


def canvas_bottom(context, area=None):
    """Reserve an overlapping bottom job strip without covering viewer overlays."""
    area = area or context.area
    canvas = next((r for r in area.regions if r.type == 'WINDOW'), None) if area else None
    status = next((r for r in area.regions if area.spaces.active.show_region_tool_header and r.type == 'TOOL_HEADER'
                   and r.alignment == 'BOTTOM' and r.height > 1), None) if area else None
    return max(0, status.y + status.height - canvas.y) if canvas and status else 0


def footer_height(context, area=None):
    scale = max(1, context.preferences.system.ui_scale)
    area = area or context.area
    region = next((r for r in area.regions if r.type == 'WINDOW'), None) if area else None
    return canvas_bottom(context, area) + round((39 if region and region.width >= 900 * scale else 55) * scale)


def status_groups(space, image, session, rendering):
    fields = image.get(image_info.INFO, {}) if image is not None else {}
    status = 'Rendering' if rendering else session.status or ('Opened' if fields else 'Ready')
    if status == 'Cancelled':
        status += ' · Last completed render' if image is not None and image == session.image else (
            ' · Opened image' if image is not None else ' · Partial preview'
        )
    if not rendering and image is not None and image.get('renderview_slot_label'):
        status = image['renderview_slot_label']
    groups = [status, f'{space.zoom_percentage:.1f}%']
    groups.append({
        'COLOR_ALPHA': 'RGB', 'COLOR': 'RGB', 'ALPHA': 'Alpha', 'RED': 'Red',
        'GREEN': 'Green', 'BLUE': 'Blue', 'Z_BUFFER': 'Z',
    }.get(space.display_channels, space.display_channels))
    if rendering:
        fields = session.pending_info or {}
        duration = session.duration()
        if duration is not None:
            groups.append(f'{duration:.1f} s')
    for key in ('Dimensions', 'Duration', 'Engine', 'Scene'):
        if key in fields:
            groups.append(fields[key])
    if 'Frame' in fields:
        groups.append(f"Frame {fields['Frame']}")
    return groups


def _canvas_region(area, event):
    x, y = getattr(event, 'mouse_x', -1), getattr(event, 'mouse_y', -1)
    regions = [r for r in area.regions if r.width > 1 and r.height > 1
               and r.x <= x < r.x + r.width and r.y <= y < r.y + r.height]
    return regions[0] if len(regions) == 1 and regions[0].type == 'WINDOW' else None


def _native_sample_click(context, area, event):
    if event.type not in {'LEFTMOUSE', 'RIGHTMOUSE', 'MIDDLEMOUSE'} or event.value != 'PRESS':
        return False
    if _canvas_region(area, event) is None:
        return False
    keymap = context.window_manager.keyconfigs.user.keymaps.get('Image')
    if keymap is None:
        return False
    return any(
        item.active and item.idname == 'image.sample' and item.type == event.type
        and item.value in {'PRESS', 'ANY'} and item.key_modifier == 'NONE'
        and (item.any or all(getattr(item, modifier) == int(getattr(event, modifier, False))
                             or getattr(item, modifier) == -1
                             for modifier in ('shift', 'ctrl', 'alt', 'oskey')))
        for item in keymap.keymap_items
    )


def current_state(context):
    state = _states.setdefault(context.window.as_pointer(), {})
    image, reason = source_image(context.area.spaces.active)
    from . import comparison
    if state.get('side')=='B' and comparison.enabled() and comparison._reference is not None:
        image=comparison._reference
    if image is None or state.get('image', image.as_pointer()) != image.as_pointer():
        state.clear()
        state['message'] = reason or 'Hover the image to inspect pixels'
    elif 'raw' in state:
        # A last sample must follow current view settings, even if the pointer
        # has moved into another Blender window to change color management.
        from . import levels_adjustments
        display, reason, adjusted = levels_adjustments.inspect_pixel(image, context.window.scene, state['raw'],
            render_view=True if state.get('side')!='B' and context.area.spaces.active.image.type == 'RENDER_RESULT' else None)
        if display != state.get('display'):
            state['display'] = display
            state['hex'] = pixel_values.hex_rgba(display)
            if display is not None:
                context.window_manager.renderview_pro_inspector.swatch = (*pixel_values.swatch_rgb(display), 1.0)
        state['reason'] = reason
        state['adjusted'] = adjusted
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
    held = _instances.get(key, {}).get('holding_readout', False)
    bottom = footer_height(bpy.context, area) if readout_visible(bpy.context, window) and not held else 0
    position = pixel_position(region, x, y, *image.size) if not covered and 0 <= x < region.width and bottom <= y < region.height else None
    from . import comparison
    side=comparison_side()
    if position is not None:
        sample=comparison.sample(region,x,y)
        if sample is not None:
            image,position,reason=sample
            side='B'
            if position is None:
                state.clear()
                state['message']=reason
                return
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
    from . import levels_adjustments
    display, reason, adjusted = levels_adjustments.inspect_pixel(image, window.scene, raw,
        render_view=True if side!='B' and area.spaces.active.image.type == 'RENDER_RESULT' else None)
    state.update(image=image.as_pointer(), side=side,position=position, raw=raw, display=display,
        adjusted=adjusted,
        hex=pixel_values.hex_rgba(display), reason=reason, last=False,
        format='float/HDR' if image.is_float and any(v < 0 or v > 1 for v in raw[:3]) else 'float' if image.is_float else '8-bit',
        data=image.colorspace_settings.is_data, alpha=image.alpha_mode, message='',
        scalar_pass=image.get('renderview_scalar_pass'))
    if display is not None:
        bpy.context.window_manager.renderview_pro_inspector.swatch = (*pixel_values.swatch_rgb(display), 1.0)


def comparison_side():
    from . import slots
    if slots.selected_image() is None:
        return 'A'
    return 'B' if slots._store is not None and slots._selected==slots._store.data['reference'] else ''


class RENDERVIEWPRO_InspectorSettings(bpy.types.PropertyGroup):
    show_readout: bpy.props.BoolProperty(name='Pixel Readout',
        description='Show or hide the bottom pixel readout; details remain in N > RenderView PRO > Pixel Inspector',
        default=False, update=_redraw_viewers)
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
            if tracker.get('holding_readout') and (event.type == 'WINDEACTIVATE'
                    or (event.type == 'RIGHTMOUSE' and event.value == 'RELEASE')):
                tracker['holding_readout'] = False
                _sync_cursor(self.key)
                area.tag_redraw()
                if event.type == 'RIGHTMOUSE':
                    return {'RUNNING_MODAL'}
            if getattr(context,'region_popup',None) is not None or (context.region is not None and context.region.type=='TEMPORARY'):
                tracker['holding_readout'] = False
                tracker.pop('fit_click', None)
                tracker['pointer']=None
                tracker['cursor_suspended']=True
                _set_cursor(tracker,False)
                return {'PASS_THROUGH'}
            action=_home_action(context,self.window,area,event) if _home_action is not None else False
            if action:
                tracker['pointer']=None
                tracker['cursor_suspended']=True
                cursor = {'RESIZE':'MOVE_X','RESIZE_Y':'MOVE_Y',
                          'REGION_MOVE':'SCROLL_XY','REGION_CORNER':'CROSSHAIR'}.get(action)
                tracker['tool_cursor'] = cursor is not None
                _set_cursor(tracker, False, cursor)
                return {'RUNNING_MODAL'}
            if (event.type == 'RIGHTMOUSE' and event.value in {'PRESS', 'DOUBLE_CLICK'}
                    and not any(getattr(event, key) for key in ('shift', 'ctrl', 'alt', 'oskey'))):
                region = _canvas_region(area, event)
                if region is not None and area.spaces.active.image is not None:
                    tracker['holding_readout'] = True
                    tracker['pointer'] = (event.mouse_x, event.mouse_y)
                    tracker['cursor_suspended'] = False
                    update_sample(self.window, area, event.mouse_x-region.x, event.mouse_y-region.y)
                    _sync_cursor(self.key)
                    area.tag_redraw()
                    return {'RUNNING_MODAL'}
            if event.type == 'TIMER' and tracker.get('tool_cursor'):
                return {'RUNNING_MODAL'}
            if tracker.pop('tool_cursor', False) or tracker.get('cursor_shape') == 'MOVE_X':
                _set_cursor(tracker,False)
            if event.type == 'WINDEACTIVATE':
                tracker.pop('fit_click', None)
                tracker['pointer'] = None
                _set_cursor(tracker, False)
                if self.key in _states:
                    _states[self.key]['last'] = True
                area.tag_redraw()
            elif event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                tracker['pointer'] = (event.mouse_x, event.mouse_y)
                click = tracker.get('fit_click')
                if click and max(abs(a-b) for a,b in zip(tracker['pointer'], click[0])) > 5 * context.preferences.system.ui_scale:
                    tracker.pop('fit_click', None)
                tracker['cursor_suspended'] = False
            elif event.type in {'LEFTMOUSE', 'RIGHTMOUSE', 'MIDDLEMOUSE'} and event.value == 'PRESS':
                # Yield the cursor before Blender starts sampling, panning or
                # editing a control; resume on the next ordinary pointer move.
                tracker['cursor_suspended'] = True
                if event.type != 'LEFTMOUSE':
                    tracker.pop('fit_click', None)
                _set_cursor(tracker, False)
                if event.type == 'MIDDLEMOUSE' and not any(
                    getattr(event, modifier, False) for modifier in ('ctrl', 'alt', 'oskey')
                ):
                    region = _canvas_region(area, event)
                    if region is not None and context.window == self.window:
                        with context.temp_override(window=self.window, area=area, region=region):
                            if bpy.ops.image.view_pan.poll():
                                bpy.ops.image.view_pan('INVOKE_DEFAULT')
                        return {'RUNNING_MODAL'}
                if _native_sample_click(context, area, event):
                    return {'RUNNING_MODAL'}
            if not readout_visible(context, self.window) and not area.spaces.active.show_region_ui:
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
        # Keep navigation and unrelated clicks available to Blender.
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
        state = current_state(context)
        if 'raw' not in state:
            layout.label(text=state.get('message', 'Hover the image to inspect pixels'))
            return
        layout.label(text=('Last sample: ' if state.get('last') else '') + f"X: {state['position'][0]}  Y: {state['position'][1]}")
        layout.label(text='Origin: bottom left, zero based')
        layout.label(text=f"Source: {state['format']} / {state['alpha']}")
        if state.get('scalar_pass'):
            layout.label(text=f"Raw {state['scalar_pass']}: {state['raw'][0]:.6g}")
            layout.label(text='Grayscale preview maps nearer pixels to lighter values')
            return
        raw_label = 'Data' if state['data'] else 'Raw linear' if state['format'].startswith('float') else 'Raw encoded'
        layout.label(text=('Original ' if state.get('adjusted') is not None else '') + f'{raw_label} RGBA:')
        grid = layout.grid_flow(row_major=True, columns=2, even_columns=True)
        for channel, value in zip('RGBA', state['raw']):
            grid.label(text=f'{channel}: {value:.5g}')
        if state['display'] is None:
            layout.label(text=state['reason'])
        else:
            layout.label(text='Display + Levels sRGB RGBA (straight):' if state.get('adjusted') is not None
                         else 'Display sRGB RGBA (straight):')
            grid = layout.grid_flow(row_major=True, columns=2, even_columns=True)
            for channel, value in zip('RGBA', state['display']):
                grid.label(text=f'{channel}: {value:.5g}')
            layout.label(text='HSV  ' + pixel_values.format_hsv(state['display']))
            row = layout.row()
            row.label(text=state['hex'])
            swatch = row.row()
            swatch.enabled = False
            swatch.prop(settings, 'swatch', text='')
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
    if not readout_visible(context):
        return
    region = context.region
    scale = max(1, context.preferences.system.ui_scale)
    height = footer_height(context)
    base = canvas_bottom(context)
    state = current_state(context)
    swatch = None
    if 'raw' in state:
        label = 'Data' if state['data'] else 'Raw linear' if state['format'].startswith('float') else 'Raw encoded'
        position = ('Last  ' if state.get('last') else '') + f"X: {state['position'][0]}  Y: {state['position'][1]}"
        if state.get('side'):
            position=state['side']+'  |  '+position
        raw = ('Original ' if state.get('adjusted') is not None else '') + f'{label} RGBA    ' + pixel_values.format_rgba(state['raw'])
        display = state['display']
        if state.get('scalar_pass'):
            groups = [position, f"Raw {state['scalar_pass']}  {state['raw'][0]:.6g}"]
        elif display is None:
            groups = [position, state['reason'], raw]
        else:
            groups = [position, ('Display + Levels RGBA  ' if state.get('adjusted') is not None else 'Display RGBA  ') + pixel_values.format_rgba(display),
                      'HSV  ' + pixel_values.format_hsv(display), raw]
            swatch = pixel_values.swatch_rgb(display)
    else:
        groups = [state.get('message', 'Hover the image for pixel values')]
    narrow = height - base > 45 * scale
    lines = ['   |   '.join(groups[:2]), '   |   '.join(groups[2:])] if narrow and len(groups) > 2 else ['   |   '.join(groups)]
    space = context.area.spaces.active
    image, _ = source_image(space)
    lines.insert(0, '   |   '.join(status_groups(space, image, _session, bpy.app.is_job_running('RENDER'))))
    font = 0
    blf.size(font, 11 * scale)
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    batch = batch_for_shader(shader, 'TRI_FAN', {'pos': [(0, base), (region.width, base), (region.width, height), (0, height)]})
    blend = gpu.state.blend_get()
    try:
        gpu.state.blend_set('ALPHA')
        shader.bind()
        shader.uniform_float('color', (0, 0, 0, 0.5))
        batch.draw(shader)
        blf.color(font, 0.9, 0.9, 0.9, 1)
        for index, line in enumerate(lines):
            blf.size(font, 11 * scale)
            y = height - (16 + 15 * index) * scale
            has_swatch = swatch is not None and index == len(lines) - 1
            suffix = 35 * scale + blf.dimensions(font, state['hex'])[0] if has_swatch else 0
            width = blf.dimensions(font, line)[0]
            if width:
                blf.size(font, min(11 * scale, max(6 * scale, 11 * scale * (region.width - 20 * scale - suffix) / width)))
            blf.position(font, 10 * scale, y, 0)
            blf.draw(font, line)
        if swatch is not None:
            x = 22 * scale + blf.dimensions(font, lines[-1])[0]
            y = height - (18 + 15 * (len(lines) - 1)) * scale
            right, top = x + 22 * scale, y + 11 * scale
            chip = batch_for_shader(shader, 'TRI_FAN', {
                'pos': [(x, y), (right, y), (right, top), (x, top)],
            })
            shader.bind()
            shader.uniform_float('color', (*swatch, 1.0))
            chip.draw(shader)
            blf.position(font, right + 7 * scale, y + 2 * scale, 0)
            blf.draw(font, state['hex'])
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
        tracker['holding_readout'] = False
        tracker.pop('fit_click', None)
        _set_cursor(tracker, False)
    _states.clear()


def register(area_for_window, session, home_action=None):
    global _enabled, _area_for_window, _session, _handle, _home_action
    _home_action = home_action
    _area_for_window, _session = area_for_window, session
    for cls in (RENDERVIEWPRO_InspectorSettings, RENDERVIEWPRO_OT_inspect, RENDERVIEWPRO_PT_inspector):
        bpy.utils.register_class(cls)
    bpy.types.WindowManager.renderview_pro_inspector = bpy.props.PointerProperty(type=RENDERVIEWPRO_InspectorSettings)
    _enabled = not bpy.app.background
    if _enabled:
        _handle = bpy.types.SpaceImageEditor.draw_handler_add(draw, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    global _enabled, _handle, _home_action
    _home_action = None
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
