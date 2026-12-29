"""Viewer region rectangle and a staged Combined RGBA render patch."""
from array import array
from hashlib import sha256
from math import floor
from typing import NamedTuple

import bpy
import gpu
from gpu_extras.batch import batch_for_shader

from . import image_export, image_info

rectangle = None
enabled = False
armed = False
drag_start = None
drag_edges = None
draft = None


class RegionSignature(NamedTuple):
    settings: tuple
    camera: str
    transform: tuple
    lens: tuple
    frame: tuple


class ConfirmRegion(Exception):
    def __init__(self, changes, token):
        self.changes = changes
        self.token = token


def clear():
    global rectangle, enabled
    rectangle = None
    enabled = False
    stop_editing()


def toggle_selection():
    global enabled
    stop_editing()
    enabled = not enabled


def stop_editing():
    global armed, drag_start, drag_edges, draft
    armed = False
    drag_start = drag_edges = draft = None


def signature(scene):
    camera = scene.camera
    transform = tuple(value for row in camera.matrix_world for value in row) if camera else ()
    lens = tuple(getattr(camera.data, name) for name in (
        'type', 'lens', 'ortho_scale', 'shift_x', 'shift_y', 'sensor_width', 'sensor_height',
        'sensor_fit', 'clip_start', 'clip_end',
    )) if camera and camera.type == 'CAMERA' else ()
    settings = scene.render
    fields = image_info.render_info(scene)
    compatible = (
        tuple(fields[key] for key in ('Project', 'Scene', 'Engine', 'Enabled layers',
                                     'Color management', 'Exposure / Gamma')),
        settings.resolution_x, settings.resolution_y, settings.resolution_percentage,
        settings.pixel_aspect_x, settings.pixel_aspect_y,
        settings.film_transparent,
    )
    return RegionSignature(compatible, fields['Camera'], transform, lens,
                           (scene.frame_current, scene.frame_subframe))


def describe_changes(previous, current):
    changes = []
    if previous.frame != current.frame:
        old, new = (f'{frame + subframe:g}' for frame, subframe in (previous.frame, current.frame))
        changes.append(f'Frame changed from {old} to {new}.')
    if previous.camera != current.camera:
        changes.append(f'Camera changed from {previous.camera} to {current.camera}.')
    else:
        if previous.transform != current.transform:
            changes.append(f'Camera {current.camera} moved or changed orientation or scale.')
        if previous.lens != current.lens:
            changes.append(f'Camera {current.camera} lens or framing settings changed.')
    return changes


def screen_bounds(region, bounds):
    x0, y0, x1, y1 = bounds
    left, bottom = region.view2d.view_to_region(x0, y0, clip=False)
    right, top = region.view2d.view_to_region(x1, y1, clip=False)
    return left, bottom, right, top


def hit_edges(region, x, y, scale=1):
    left, bottom, right, top = screen_bounds(region, rectangle)
    margin_x = min(8 * scale, (right - left) / 4)
    margin_y = min(8 * scale, (top - bottom) / 4)
    if not (left-margin_x <= x <= right+margin_x and bottom-margin_y <= y <= top+margin_y):
        return None
    return tuple(index for index, distance, margin in (
        (0, abs(x-left), margin_x), (1, abs(y-bottom), margin_y),
        (2, abs(x-right), margin_x), (3, abs(y-top), margin_y),
    ) if distance <= margin)


def clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def edited_bounds(point):
    if armed:
        x0, y0 = map(clamp, drag_start)
        x1, y1 = map(clamp, point)
    elif drag_edges:
        coords = list(rectangle)
        for edge in drag_edges:
            axis = edge % 2
            coords[edge] = clamp(coords[edge] + point[axis] - drag_start[axis])
        x0, y0, x1, y1 = coords
    else:
        x0, y0, x1, y1 = rectangle
        dx = clamp(point[0] - drag_start[0], -x0, 1-x1)
        dy = clamp(point[1] - drag_start[1], -y0, 1-y1)
        return x0+dx, y0+dy, x1+dx, y1+dy
    left, right = sorted((x0, x1))
    bottom, top = sorted((y0, y1))
    return (left, bottom, right, top) if left < right and bottom < top else None


def _cursor_action(edges):
    if edges is None or (any(i % 2 == 0 for i in edges) and any(i % 2 for i in edges)):
        return 'REGION_CORNER'
    if not edges:
        return 'REGION_MOVE'
    return 'RESIZE' if edges[0] % 2 == 0 else 'RESIZE_Y'


def handle_event(area, event, image_size):
    global armed, drag_start, drag_edges, draft, rectangle
    if not enabled or event.type not in {'ESC', 'WINDEACTIVATE', 'LEFTMOUSE', 'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
        return False
    if event.type in {'ESC', 'WINDEACTIVATE'}:
        if not armed and drag_start is None:
            return False
        stop_editing()
        area.tag_redraw()
        return event.type == 'ESC'
    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
    if region is None:
        return False
    x, y = event.mouse_x - region.x, event.mouse_y - region.y
    if drag_start is None and not (0 <= x < region.width and 0 <= y < region.height):
        return False
    point = region.view2d.region_to_view(x, y)
    scale = max(1, bpy.context.preferences.system.ui_scale)
    if drag_start is None and event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
        edges = hit_edges(region, x, y, scale) if rectangle is not None else None
        return _cursor_action(edges) if edges else False
    if drag_start is None:
        if event.type != 'LEFTMOUSE' or event.value != 'PRESS':
            return False
        drag_edges = hit_edges(region, x, y, scale) if rectangle is not None else None
        armed = drag_edges is None
        drag_start = point
    else:
        draft = edited_bounds(point)
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            if draft is not None and (image_size is None or all(
                floor(draft[axis] * size) < floor(draft[axis+2] * size)
                for axis, size in enumerate(image_size)
            )):
                rectangle = draft
            stop_editing()
    area.tag_redraw()
    return _cursor_action(drag_edges) if drag_start is not None else event.type == 'LEFTMOUSE'


def draw(region):
    bounds = draft if draft is not None else rectangle
    if not enabled or bounds is None:
        return
    left, bottom, right, top = screen_bounds(region, bounds)
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    shader.bind()
    shader.uniform_float('color', (1.0, 0.62, 0.15, 1.0))
    batch_for_shader(shader, 'LINE_STRIP', {'pos': (
        (left, bottom), (right, bottom), (right, top), (left, top), (left, bottom),
    )}).draw(shader)
    scale = max(1, bpy.context.preferences.system.ui_scale)
    if right-left >= 16 * scale and top-bottom >= 16 * scale:
        vertices = []
        handles = [(x, y, 3, 3) for x, y in ((left, bottom), (left, top), (right, bottom), (right, top))]
        if right-left >= 40 * scale and top-bottom >= 40 * scale:
            handles.extend(((left, (bottom+top)/2, 3, 7), (right, (bottom+top)/2, 3, 7),
                            ((left+right)/2, bottom, 7, 3), ((left+right)/2, top, 7, 3)))
        for x, y, hx, hy in handles:
            hx, hy = hx * scale, hy * scale
            vertices.extend(((x-hx, y-hy), (x+hx, y-hy), (x+hx, y+hy),
                             (x-hx, y-hy), (x+hx, y+hy), (x-hx, y+hy)))
        batch_for_shader(shader, 'TRIS', {'pos': vertices}).draw(shader)


def frame_size(scene):
    render = scene.render
    return (render.resolution_x * render.resolution_percentage // 100,
            render.resolution_y * render.resolution_percentage // 100)


class RegionJob:
    border_keys = ('use_border', 'use_crop_to_border', 'border_min_x', 'border_min_y',
                   'border_max_x', 'border_max_y')

    def __init__(self, scene, base, base_signature, bounds, *, cleared=False, approval='', last_signature=None):
        render = scene.render
        if (scene.render.engine not in {'CYCLES', 'BLENDER_EEVEE'} or render.use_multiview
                or (render.use_compositing and scene.compositing_node_group is not None)):
            raise ValueError('Region rendering needs Cycles or EEVEE with one view and no compositor')
        if sum(layer.use for layer in scene.view_layers) != 1:
            raise ValueError('Enable one view layer to render a region')
        editor = scene.sequence_editor
        if render.use_sequencer and editor is not None and len(editor.strips):
            raise ValueError('Disable the Video Sequencer render output before rendering a region')
        if base is None or not base.is_float or base.channels != 4:
            raise ValueError('Complete a full render before rendering a region')
        width, height = base.size
        if (width, height) != frame_size(scene):
            raise ValueError('Clear the frame buffer at the new resolution or render a new full image')
        x0, y0, x1, y1 = (floor(value * size) for value, size in zip(bounds, (width, height, width, height)))
        if x0 >= x1 or y0 >= y1:
            raise ValueError('Draw a region at least one pixel wide and tall')
        self.changes = []
        if not cleared:
            current = signature(scene)
            if base_signature is None or current.settings != base_signature.settings:
                raise ValueError('The base or render settings are incompatible. Clear the frame buffer or render a new full image.')
            self.changes = describe_changes(base_signature, current)
            if not self.changes and last_signature is not None:
                self.changes = describe_changes(last_signature, current)
        if self.changes or approval:
            revision = base.get(image_info.INFO, {}).get('Image ID', '')
            token = sha256(repr((revision, current if not cleared else None, bounds, cleared)).encode()).hexdigest()
            if approval and (approval != token or not self.changes):
                raise ValueError('The render context changed after confirmation. Start the region render again.')
            if not approval:
                raise ConfirmRegion(self.changes, token)
        self.bounds = x0, y0, x1, y1
        self.scene = scene
        self.base = base
        self.previous = tuple(getattr(render, key) for key in self.border_keys)

    def apply(self):
        render = self.scene.render
        width, height = self.base.size
        # Put each normalized border just inside its pixel bin. Blender
        # truncates the normalized float border to full-frame pixel indices.
        border = tuple(min(1, (pixel + .125) / size)
                       for pixel, size in zip(self.bounds, (width, height, width, height)))
        for key, value in zip(self.border_keys, (True, True, *border)):
            setattr(render, key, value)

    def restore(self):
        for key, value in zip(self.border_keys, self.previous):
            setattr(self.scene.render, key, value)

    def merge(self, patch, path):
        self.merge_buffers(self.base, patch, path)
        metadata = {
            'Type': 'Region render · Combined',
            'Base revision': self.base[image_info.INFO]['Image ID'],
            'Region (x0, y0, x1, y1)': ', '.join(map(str, self.bounds)),
        }
        if self.changes:
            metadata['Camera / frame override'] = ' '.join(self.changes)
        return metadata

    def merge_buffers(self, base, patch, path):
        width, height = self.base.size
        x0, y0, x1, y1 = self.bounds
        patch_width, patch_height = x1-x0, y1-y0
        if (tuple(base.size) != (width, height) or base.channels != 4 or not base.is_float
                or tuple(patch.size) != (patch_width, patch_height) or patch.channels != 4
                or not patch.is_float or patch.colorspace_settings.name != base.colorspace_settings.name
                or patch.alpha_mode != base.alpha_mode):
            raise ValueError('Region output does not match the expected bounds or base format')
        pixels = array('f', [0]) * (width * height * 4)
        patch_pixels = array('f', [0]) * (patch_width * patch_height * 4)
        base.pixels.foreach_get(pixels)
        patch.pixels.foreach_get(patch_pixels)
        stride = patch_width * 4
        for row in range(patch_height):
            offset = ((y0 + row) * width + x0) * 4
            pixels[offset:offset+stride] = patch_pixels[row*stride:(row+1)*stride]
        output = bpy.data.images.new('Region merge', width, height, alpha=True, float_buffer=True)
        try:
            output.alpha_mode = base.alpha_mode
            output.colorspace_settings.name = base.colorspace_settings.name
            output.pixels.foreach_set(pixels)
            output.update()
            with image_export.image_format(self.scene, '.exr'):
                output.save_render(str(path), scene=self.scene)
        finally:
            bpy.data.images.remove(output)
