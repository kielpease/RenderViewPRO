"""M5 histogram and inline, live non-destructive Levels controls."""
import json
from math import isfinite
from pathlib import Path

import bpy
import gpu
import blf
from gpu_extras.batch import batch_for_shader

from . import histogram, image_info, pixel_inspector, slots, levels_adjustments
from .slot_store import atomic_json

_shown = False
_collapsed = False
_width = 260.0
_drag = None
_pointer = None
_edit = None
_edit_error = ""
_FIELDS = (("exposure", "Exposure (EV)", .1), ("black", "Black point", .01),
           ("gamma", "Gamma", .05), ("white", "White point", .01))
_handle = None
_in_viewer = None
error = ''
_channel = 'RGB'
_auto_range = True
_source_key = None
_samples = None
_histogram_key = None
_histogram = None
_message = 'Open an image to inspect its values'
_source_space = ''
_total_pixels = 0


def _settings_path():
    return Path(bpy.utils.user_resource('CONFIG')) / 'renderview_pro' / 'levels-ui.json'


def load_settings():
    global _shown, _collapsed, _width, error, _channel, _auto_range
    _shown, _collapsed, _width, error = False, False, 260.0, ''
    _channel, _auto_range = 'RGB', True
    clear_histogram()
    try:
        data = json.loads(_settings_path().read_text(encoding='utf-8'))
        width = float(data.get('width', 260))
        if not isfinite(width):
            raise ValueError('Invalid Levels width')
        _width = max(200, min(480, width))
        _shown = data.get('shown') is True
        _collapsed = data.get('collapsed') is True
        if data.get('channel') in {'RGB', 'R', 'G', 'B', 'A'}:
            _channel = data['channel']
        _auto_range = data.get('auto_range') is not False
    except (OSError, ValueError, TypeError, AttributeError):
        pass


def save_settings():
    global error
    try:
        path = _settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_json(path, {'shown': _shown, 'collapsed': _collapsed, 'width': _width,
                           'channel': _channel, 'auto_range': _auto_range})
        error = ''
    except (OSError, ValueError) as failure:
        error = f'Levels layout could not be saved: {failure}'


def deactivate():
    global _drag, _pointer, _width
    finish_edit(cancel=True)
    if _drag is not None:
        _width = _drag
    _drag = _pointer = None


def clear_histogram():
    global _source_key, _samples, _histogram_key, _histogram, _message
    _source_key = _samples = _histogram_key = _histogram = None
    _message = 'Open an image to inspect its values'


def set_histogram_view(channel=None, auto_range=None):
    """Change histogram inspection without changing the image display or pixels."""
    global _channel, _auto_range, _histogram_key, _histogram
    if channel is not None:
        if channel not in {'RGB', 'R', 'G', 'B', 'A'}:
            raise ValueError('Unknown histogram channel')
        _channel = channel
    if auto_range is not None:
        _auto_range = bool(auto_range)
    _histogram_key = _histogram = None
    save_settings()


def tick(area_for_window):
    """Read pixels outside draw callbacks, only for the visible expanded panel."""
    global _source_key, _samples, _histogram_key, _histogram, _message, _source_space, _total_pixels
    if not _shown or _collapsed:
        if _samples is not None:
            clear_histogram()
        return
    if bpy.app.is_job_running('RENDER'):
        clear_histogram()
        _message = 'Rendering — histogram updates on completion'
        return
    area = next((area_for_window(w) for w in bpy.context.window_manager.windows
                 if area_for_window(w) is not None), None)
    if area is None:
        clear_histogram()
        return
    image, reason = pixel_inspector.source_image(area.spaces.active)
    if image is None:
        clear_histogram()
        _message = reason
        return
    key = (image.as_pointer(), tuple(image.size), image.channels, image.is_dirty,
           image.colorspace_settings.name, image.get(image_info.INFO, {}).get('Image ID', ''))
    try:
        if key != _source_key:
            _samples, _total_pixels = histogram.read_samples(image)
            _source_key = key
            _source_space = image.colorspace_settings.name
            _histogram_key = None
        settings = (key, _channel, _auto_range, levels_adjustments.signature())
        if settings != _histogram_key:
            values = _samples
            data_values = image.colorspace_settings.is_data or image.get('renderview_scalar_pass')
            _source_space = ('Original data' if data_values else 'Original scene-linear' if image.is_float
                             else 'Original: ' + image.colorspace_settings.name)
            if (levels_adjustments.active() and levels_adjustments.supported(image)
                    and not levels_adjustments.failed(image)):
                values = levels_adjustments.transform(
                    _samples, levels_adjustments.recipe(), premultiplied=image.alpha_mode == 'PREMUL',
                    to_linear=levels_adjustments._processor(image))
                _source_space = 'Adjusted scene-linear'
            _histogram = histogram.calculate(values, _channel, _auto_range)
            _histogram_key = settings
            _message = ''
            area.tag_redraw()
    except (MemoryError, RuntimeError, ValueError, ReferenceError) as failure:
        clear_histogram()
        _message = 'Histogram unavailable: ' + str(failure)


def geometry(context, area, region):
    """Dock next to Slots, sharing at most 60% of the available image canvas."""
    scale = max(1, context.preferences.system.ui_scale)
    right = region.width - 8 * scale
    for other in area.regions:
        if (other.type == 'UI' and area.spaces.active.show_region_ui and other.width > 30
                and region.x < other.x < region.x + region.width):
            right = min(right, other.x - region.x - 8 * scale)
    available = max(1, right - 8 * scale)
    occupied = 0
    if slots._shown:
        from . import slot_drawer
        drawer = slot_drawer.layout(context, area, region)['bounds']
        occupied = right - drawer[0] + 8 * scale
    maximum = max(1, min(480 * scale, available * .60 - occupied))
    minimum = min(200 * scale, maximum)
    width = max(minimum, min(_width * scale, maximum))
    right -= occupied
    left = max(0, right - width)
    top = region.height - 6 * scale
    bottom = (pixel_inspector.footer_height(context, area) + 6 * scale
              if context.window_manager.renderview_pro_inspector.show_readout else pixel_inspector.canvas_bottom(context, area) + 6 * scale)
    if _collapsed:
        bottom = max(bottom, top - 34 * scale)
    content_left, content_right = left + 14 * scale, right - 14 * scale
    button_width = max(1, (content_right - content_left) / 5)
    buttons = [(label, (content_left + i * button_width, top - 70 * scale,
                        content_left + (i + 1) * button_width - 2 * scale, top - 44 * scale))
               for i, label in enumerate(('RGB', 'R', 'G', 'B', 'A'))]
    # Reserve controls first; shorten the graph in smaller viewer windows.
    plot_top = top - 110 * scale
    plot_bottom = max(plot_top - 142 * scale, bottom + 310 * scale)
    controls_top = max(bottom + 214 * scale, plot_bottom - 70 * scale)
    fields = [(name, (content_left, controls_top - (i + 1) * 30 * scale,
                      content_right, controls_top - (i * 30 + 4) * scale))
              for i, (name, _label, _step) in enumerate(_FIELDS)]
    tone_width = max(1, (content_right - content_left) / 2)
    return {'bounds': (left, bottom, right, top), 'scale': scale, 'channels': buttons,
            'plot': (content_left, plot_bottom, content_right, plot_top),
            'tone_fields': fields,
            'tone_steps': [(name, direction,
                            (rect[2] - offset * scale, rect[1],
                             rect[2] - (offset - 20) * scale, rect[3]))
                           for name, rect in fields
                           for direction, offset in ((-1, 44), (1, 22))],
            'tone_buttons': [(action, (content_left + i * tone_width, controls_top - 158 * scale,
                                       content_left + (i + 1) * tone_width - 2 * scale, controls_top - 132 * scale))
                             for i, action in enumerate(('BYPASS', 'RESET'))],
            'range': (content_left, top - 102 * scale, content_right - 30 * scale, top - 78 * scale),
            'refresh': (content_right - 26 * scale, top - 102 * scale, content_right, top - 78 * scale),
            'width_limits': (minimum / scale, maximum / scale),
            'grip': (left - 4 * scale, bottom, left + 6 * scale, top),
            'fold': (left + 8 * scale, top - 28 * scale, left + 30 * scale, top - 5 * scale),
            'close': (right - 29 * scale, top - 28 * scale, right - 6 * scale, top - 5 * scale)}


def _inside(rect, x, y):
    return rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]


_COLORS = ((.95, .27, .25, 1), (.3, .85, .36, 1), (.3, .55, 1, 1), (.88, .88, .88, 1))


def _draw_histogram(data):
    from .slot_drawer import _rect, _text
    scale = data['scale']
    left, bottom, right, top = data['bounds']
    width = right - left - 28 * scale
    if top - bottom < 340 * scale or width < 80 * scale:
        return
    for label, rect in data['channels']:
        _rect(rect, (.2, .37, .58, 1) if _channel == label else (.15, .15, .15, 1))
        color = (.95, .95, .95, 1) if label == 'RGB' else _COLORS['RGBA'.index(label)]
        _text(label, rect[0] + 6 * scale, rect[1] + 7 * scale,
              rect[2] - rect[0] - 8 * scale, 10 * scale, color)
    range_rect = data['range']
    _rect(range_rect, (.12, .12, .12, 1))
    range_label = 'Alpha 0–1' if _channel == 'A' else ('Auto HDR' if _auto_range else 'Range 0–1')
    _text(range_label, range_rect[0] + 6 * scale,
          range_rect[1] + 6 * scale, range_rect[2] - range_rect[0] - 8 * scale, 10 * scale)
    _text('↻', data['refresh'][0] + 4 * scale, range_rect[1] + 5 * scale, 22 * scale, 15 * scale)
    x0, y0, x1, y1 = data['plot']
    if y1 - y0 < 30 * scale:
        return
    _rect(data['plot'], (.025, .025, .025, 1))
    for fraction in (.25, .5, .75):
        _rect((x0, y0 + (y1 - y0) * fraction, x1, y0 + (y1 - y0) * fraction + scale), (.10, .10, .10, 1))
    result = _histogram
    if result is None:
        _text(_message or 'Updating…', x0 + 8 * scale, (y0 + y1) / 2,
              width - 16 * scale, 10 * scale, (.65, .65, .65, 1))
        return
    if result['peak']:
        shader = gpu.shader.from_builtin('UNIFORM_COLOR')
        for index, counts in zip(result['indices'], result['counts']):
            points = [(x0 + (x1 - x0) * i / (len(counts) - 1),
                       y0 + 1 + (y1 - y0 - 3) * int(value) / result['peak'])
                      for i, value in enumerate(counts)]
            batch = batch_for_shader(shader, 'LINE_STRIP', {'pos': points})
            shader.bind()
            shader.uniform_float('color', _COLORS[index])
            batch.draw(shader)
    else:
        _text('No finite values in range', x0 + 8 * scale, (y0 + y1) / 2, width - 16 * scale, 10 * scale)
    low, high = result['range']
    _text(f'{low:.3g}', x0, y0 - 17 * scale, width / 2, 10 * scale, (.65, .65, .65, 1))
    high_label = f'{high:.3g}'
    blf.size(0, 10 * scale)
    high_x = max((x0 + x1) / 2, x1 - blf.dimensions(0, high_label)[0])
    _text(high_label, high_x, y0 - 17 * scale, width / 2, 10 * scale, (.65, .65, .65, 1))
    _text(f'Peak {result["peak"]:,}   <{result["below"]:,} >{result["above"]:,}',
          x0 + 5 * scale, y1 - 14 * scale, width - 10 * scale,
          9 * scale, (.6, .6, .6, 1))
    summary = f'{result["samples"]:,} / {_total_pixels:,} pixels sampled'
    _text(_source_space, left + 14 * scale, y0 - 37 * scale, width, 10 * scale, (.68, .68, .68, 1))
    _text(summary, left + 14 * scale, y0 - 55 * scale, width, 10 * scale, (.58, .58, .58, 1))


def _draw_tone(data):
    from .slot_drawer import _rect, _text
    scale = data['scale']
    left, bottom, right, top = data['bounds']
    if top - bottom < 340 * scale or right - left < 100 * scale:
        return
    values = levels_adjustments.recipe()
    for (name, rect), (_key, label, _step) in zip(data['tone_fields'], _FIELDS):
        editing = _edit is not None and _edit['name'] == name
        _rect(rect, (.19, .30, .44, 1) if editing else (.16, .16, .16, 1))
        width = rect[2] - rect[0]
        _text(label, rect[0] + 6 * scale, rect[1] + 8 * scale,
              width * .44, 10 * scale)
        value = _edit['text'] + '|' if editing else f'{values[name]:.5g}'
        _text(value, rect[0] + width * .46, rect[1] + 8 * scale,
              width * .54 - 48 * scale, 10 * scale,
              (1, .6, .4, 1) if editing and _edit_error else (.95, .95, .95, 1))
    for _name, direction, rect in data['tone_steps']:
        hover = _pointer is not None and _inside(rect, *_pointer)
        _rect(rect, (.28, .36, .46, 1) if hover else (.22, .22, .22, 1))
        _text('+' if direction > 0 else '-', rect[0] + 6 * scale,
              rect[1] + 7 * scale, 14 * scale, 12 * scale)
    labels = {'BYPASS': 'Preview ON' if values['enabled'] else 'Preview OFF', 'RESET': 'Reset'}
    for action, rect in data['tone_buttons']:
        _rect(rect, (.2, .37, .58, 1) if action == 'BYPASS' and values['enabled'] else (.17, .17, .17, 1))
        _text(labels[action], rect[0] + 6 * scale, rect[1] + 8 * scale,
              rect[2] - rect[0] - 8 * scale, 10 * scale)
    status = _edit_error or levels_adjustments.error or error or 'Linked A/B · Preview only'
    image, _reason = pixel_inspector.source_image(bpy.context.space_data)
    if levels_adjustments.active() and image is not None and not levels_adjustments.supported(image):
        status = 'Data pass: Levels bypassed'
    _text(status, left + 14 * scale, bottom + 57 * scale, right - left - 28 * scale,
          10 * scale, (.65, .65, .65, 1))


def draw():
    context = bpy.context
    if not _shown or _in_viewer is None or not _in_viewer(context):
        return
    from .slot_drawer import _rect, _text
    data = geometry(context, context.area, context.region)
    left, bottom, right, top = data['bounds']
    scale = data['scale']
    if right - left < 50 * scale or top - bottom < 20 * scale:
        return
    previous = gpu.state.blend_get()
    try:
        gpu.state.blend_set('ALPHA')
        _rect(data['bounds'], (.065, .065, .065, 1))
        _rect((left, top - 34 * scale, right, top), (.11, .11, .11, 1))
        _text('›' if _collapsed else '⌄', left + 11 * scale, top - 23 * scale, 20 * scale, 16 * scale)
        _text('Levels · ON' if levels_adjustments.active() else 'Levels',
              left + 34 * scale, top - 22 * scale, right - left - 72 * scale, 13 * scale)
        _text('×', right - 24 * scale, top - 23 * scale, 20 * scale, 16 * scale)
        if not _collapsed:
            _rect((left + 10 * scale, top - 35 * scale, right - 10 * scale, top - 34 * scale),
                  (.25, .48, .76, 1))
            content_width = right - left - 28 * scale
            _draw_histogram(data)
            _draw_tone(data)
            _text('Type / wheel / arrows | Enter / Esc', left + 14 * scale, bottom + 34 * scale,
                  content_width, 10 * scale, (.65, .65, .65, 1))
            _text('L: hide | Drag left edge: resize', left + 14 * scale, bottom + 15 * scale,
                  content_width, 10 * scale, (.5, .5, .5, 1))
        hover = _pointer is not None and _inside(data['grip'], *_pointer)
        _rect((left, bottom, left + (3 if hover or _drag is not None else 1) * scale, top),
              (.32, .57, .85, 1) if hover or _drag is not None else (.25, .25, .25, 1))
    finally:
        gpu.state.blend_set(previous)


def editing():
    return _edit is not None


def start_edit(name):
    """Start an inline transaction. Valid numeric input previews immediately."""
    global _edit, _edit_error
    finish_edit()
    _edit = {'name': name, 'before': levels_adjustments.recipe(),
             'text': f'{levels_adjustments.recipe()[name]:.8g}', 'replace': True}
    _edit_error = ''


def _preview_text():
    global _edit_error
    try:
        value = float(_edit['text'])
        levels_adjustments.set_recipe(**{_edit['name']: value})
        _edit_error = ''
    except ValueError as failure:
        _edit_error = str(failure) if _edit['text'] else 'Enter a number'


def finish_edit(cancel=False):
    global _edit, _edit_error
    if _edit is not None and (cancel or _edit_error):
        levels_adjustments.set_recipe(**_edit['before'])
    _edit = None
    _edit_error = ''


def _step_edit(direction):
    name = _edit['name']
    step = next(step for key, _label, step in _FIELDS if key == name)
    value = levels_adjustments.recipe()[name] + step * direction
    _edit['text'] = f'{value:.8g}'
    _edit['replace'] = True
    _preview_text()


def _edit_key(event):
    """Consume keyboard input before viewer hotkeys while a field has focus."""
    if (_edit is None or event.value != 'PRESS' or event.type in
            {'LEFTMOUSE', 'RIGHTMOUSE', 'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE', 'WINDEACTIVATE', 'TIMER', 'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}):
        return False
    if event.type == 'ESC':
        finish_edit(cancel=True)
    elif event.type in {'RET', 'NUMPAD_ENTER'}:
        if not _edit_error:
            finish_edit()
    elif event.type == 'TAB':
        names = [item[0] for item in _FIELDS]
        name = names[(names.index(_edit['name']) + (-1 if event.shift else 1)) % len(names)]
        if not _edit_error:
            start_edit(name)
    elif event.type == 'A' and event.ctrl:
        _edit['replace'] = True
    elif event.type in {'UP_ARROW', 'DOWN_ARROW'}:
        _step_edit(-1 if event.type == 'DOWN_ARROW' else 1)
    elif event.type in {'BACK_SPACE', 'DEL'}:
        _edit['text'] = '' if _edit['replace'] or event.type == 'DEL' else _edit['text'][:-1]
        _edit['replace'] = False
        _preview_text()
    else:
        text = getattr(event, 'unicode', '')
        if text and all(char in '0123456789.+-eE' for char in text) and not event.ctrl and not event.alt:
            _edit['text'] = text if _edit['replace'] else _edit['text'] + text
            _edit['replace'] = False
            _preview_text()
    return True


def handle_event(context, window, area, event):
    global _drag, _pointer, _shown, _collapsed, _width
    if not _shown or context.window != window or getattr(context, 'region_popup', None) is not None:
        return False
    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
    if region is None:
        return False
    data = geometry(context, area, region)
    x, y = event.mouse_x - region.x, event.mouse_y - region.y
    grip = _inside(data['grip'], x, y)
    inside = grip or _inside(data['bounds'], x, y)
    if _edit_key(event):
        area.tag_redraw()
        return True
    if event.type == 'WINDEACTIVATE':
        deactivate()
        area.tag_redraw()
        return False
    if _drag is not None:
        if event.type == 'ESC' and event.value == 'PRESS':
            deactivate()
            area.tag_redraw()
            return True
        if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
            low, high = data['width_limits']
            _width = max(low, min(high, (data['bounds'][2] - x) / data['scale']))
            area.tag_redraw()
            return 'RESIZE'
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            _drag = None
            save_settings()
            area.tag_redraw()
            return True
    if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE', 'TIMER'}:
        _pointer = (x, y) if inside else None
        area.tag_redraw()
        return 'RESIZE' if grip else inside
    if event.type == 'RIGHTMOUSE' and event.value == 'PRESS' and editing():
        finish_edit(cancel=True)
        area.tag_redraw()
        return True
    if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
        finish_edit()
    if (inside and not _collapsed and not bpy.app.is_job_running('RENDER')
            and data['bounds'][3] - data['bounds'][1] >= 340 * data['scale']
            and event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}):
        name = next((name for name, rect in data['tone_fields'] if _inside(rect, x, y)), None)
        if name is not None:
            start_edit(name)
            _step_edit(1 if event.type == 'WHEELUPMOUSE' else -1)
            finish_edit()
            area.tag_redraw()
            return True
    if inside and event.type == 'LEFTMOUSE' and event.value == 'PRESS':
        if grip:
            _drag = _width
            return 'RESIZE'
        if _inside(data['close'], x, y):
            _shown = False
            deactivate()
            save_settings()
        elif _inside(data['fold'], x, y):
            _collapsed = not _collapsed
            save_settings()
        elif not _collapsed and data['bounds'][3] - data['bounds'][1] >= 340 * data['scale']:
            tone_action = next((name for name, rect in data['tone_buttons'] if _inside(rect, x, y)), None)
            numeric = next((name for name, rect in data['tone_fields'] if _inside(rect, x, y)), None)
            increment = next(((name, direction) for name, direction, rect in data['tone_steps']
                              if _inside(rect, x, y)), None)
            if increment is not None:
                if not bpy.app.is_job_running('RENDER'):
                    start_edit(increment[0])
                    _step_edit(increment[1])
                    finish_edit()
                area.tag_redraw()
                return True
            if numeric:
                if not bpy.app.is_job_running('RENDER'):
                    start_edit(numeric)
                area.tag_redraw()
                return True
            if tone_action:
                identifier = {'BYPASS': 'levels_bypass', 'RESET': 'levels_reset'}[tone_action]
                with context.temp_override(window=window, area=area, region=region):
                    getattr(bpy.ops.renderview_pro, identifier)('EXEC_DEFAULT')
                area.tag_redraw()
                return True
            if data['bounds'][3] - data['bounds'][1] < 340 * data['scale']:
                return True
            channel = next((label for label, rect in data['channels'] if _inside(rect, x, y)), None)
            if channel is not None:
                set_histogram_view(channel=channel)
            elif _inside(data['range'], x, y):
                if _channel != 'A':
                    set_histogram_view(auto_range=not _auto_range)
            elif _inside(data['refresh'], x, y):
                clear_histogram()
                levels_adjustments.invalidate()
        area.tag_redraw()
        return True
    # Pointer actions over the panel must not pan, inspect or change the image.
    return inside and event.type in {'LEFTMOUSE', 'RIGHTMOUSE', 'MIDDLEMOUSE',
                                    'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}


class RENDERVIEWPRO_OT_levels_toggle(bpy.types.Operator):
    bl_idname = 'renderview_pro.levels_toggle'
    bl_label = 'Levels Panel'
    bl_description = 'Show or hide Levels (L). Collapse or resize its panel; enabled adjustments stay active when hidden'

    @classmethod
    def poll(cls, context):
        return _in_viewer is not None and _in_viewer(context)

    def execute(self, context):
        global _shown
        _shown = not _shown
        deactivate()
        save_settings()
        context.area.tag_redraw()
        return {'FINISHED'}


class RENDERVIEWPRO_OT_levels_adjust(bpy.types.Operator):
    bl_idname = 'renderview_pro.levels_adjust'
    bl_label = 'Levels — Linked A/B'
    bl_description = 'Set non-destructive scene-linear exposure, input black/white points and gamma for A and B'

    enabled: bpy.props.BoolProperty(name='Enable preview', default=True,
                                    description='Apply the shared A/B preview without editing originals')
    exposure: bpy.props.FloatProperty(name='Exposure (EV)', default=0, min=-32, max=32, precision=3,
                                       description='Multiply scene-linear RGB by 2 to the EV power before remapping')
    black: bpy.props.FloatProperty(name='Black point', default=0, min=-1e6, max=1e6,
                                   soft_min=-1, soft_max=1, precision=5,
                                   description='Exposure-adjusted linear input value mapped to zero')
    gamma: bpy.props.FloatProperty(name='Gamma', default=1, min=.01, max=10, soft_max=3, precision=3,
                                    description='Signed power 1/gamma; values above one brighten positive midtones')
    white: bpy.props.FloatProperty(name='White point', default=1, min=-1e6, max=1e6,
                                   soft_min=0, soft_max=4, precision=5,
                                   description='Exposure-adjusted linear input mapped to one; must exceed black')

    @classmethod
    def poll(cls, context):
        return (_in_viewer is not None and _in_viewer(context)
                and not bpy.app.is_job_running('RENDER'))

    def invoke(self, context, event):
        for name, value in levels_adjustments.recipe().items():
            setattr(self, name, value)
        self.enabled = True
        return context.window_manager.invoke_props_dialog(self, width=400, confirm_text='Apply')

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        for name in ('enabled', 'exposure', 'black', 'gamma', 'white'):
            layout.prop(self, name)
        layout.separator()
        layout.label(text='Linked A/B preview; originals remain unchanged.')
        layout.label(text='Scene-linear input range; signed/HDR values retained.')

    def execute(self, context):
        try:
            levels_adjustments.set_recipe(**{name: getattr(self, name) for name in
                ('enabled', 'exposure', 'black', 'gamma', 'white')})
        except ValueError as failure:
            self.report({'ERROR'}, str(failure))
            return {'CANCELLED'}
        context.area.tag_redraw()
        return {'FINISHED'}


class RENDERVIEWPRO_OT_levels_bypass(bpy.types.Operator):
    bl_idname = 'renderview_pro.levels_bypass'
    bl_label = 'Enable / Bypass Levels'
    bl_description = 'Toggle the linked A/B Levels preview without losing its numeric settings'

    @classmethod
    def poll(cls, context):
        return _in_viewer is not None and _in_viewer(context)

    def execute(self, context):
        levels_adjustments.set_recipe(enabled=not levels_adjustments.recipe()['enabled'])
        context.area.tag_redraw()
        return {'FINISHED'}


class RENDERVIEWPRO_OT_levels_reset(bpy.types.Operator):
    bl_idname = 'renderview_pro.levels_reset'
    bl_label = 'Reset Levels'
    bl_description = 'Restore neutral exposure, black/white and gamma values and enable the linked preview at neutral settings'

    @classmethod
    def poll(cls, context):
        return _in_viewer is not None and _in_viewer(context)

    def execute(self, context):
        levels_adjustments.reset()
        context.area.tag_redraw()
        return {'FINISHED'}


_CLASSES = (RENDERVIEWPRO_OT_levels_toggle, RENDERVIEWPRO_OT_levels_adjust,
            RENDERVIEWPRO_OT_levels_bypass, RENDERVIEWPRO_OT_levels_reset)


def register(in_viewer):
    global _in_viewer, _handle
    _in_viewer = in_viewer
    load_settings()
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background:
        _handle = bpy.types.SpaceImageEditor.draw_handler_add(draw, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    global _handle, _in_viewer
    deactivate()
    clear_histogram()
    if _handle is not None:
        bpy.types.SpaceImageEditor.draw_handler_remove(_handle, 'WINDOW')
        _handle = None
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
    _in_viewer = None
