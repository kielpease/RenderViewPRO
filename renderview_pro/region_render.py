"""Viewer region rectangle and a staged Combined RGBA render patch."""
from array import array
from math import floor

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
    return (
        tuple(fields[key] for key in ('Project', 'Scene', 'Camera', 'Frame', 'Engine',
                                     'Enabled layers', 'Color management', 'Exposure / Gamma')),
        settings.resolution_x, settings.resolution_y, settings.resolution_percentage,
        settings.pixel_aspect_x, settings.pixel_aspect_y, transform, lens,
        settings.film_transparent,
    )


def screen_bounds(region, bounds):
    x0, y0, x1, y1 = bounds
    left, bottom = region.view2d.view_to_region(x0, y0, clip=False)
    right, top = region.view2d.view_to_region(x1, y1, clip=False)
    return left, bottom, right, top


def hit_edges(region, x, y):
    left, bottom, right, top = screen_bounds(region, rectangle)
    margin_x = min(7, (right - left) / 4)
    margin_y = min(7, (top - bottom) / 4)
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


def handle_event(area, event, image_size):
    global armed, drag_start, drag_edges, draft, rectangle
    if not enabled or event.type not in {'ESC', 'WINDEACTIVATE', 'LEFTMOUSE', 'MOUSEMOVE'}:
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
    if drag_start is None:
        if event.type != 'LEFTMOUSE' or event.value != 'PRESS':
            return False
        drag_edges = hit_edges(region, x, y) if rectangle is not None else None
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
    return drag_start is not None or event.type == 'LEFTMOUSE'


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
    if right-left >= 16 and top-bottom >= 16:
        vertices = []
        for x, y in ((left, bottom), (left, top), (right, bottom), (right, top)):
            vertices.extend(((x-3, y-3), (x+3, y-3), (x+3, y+3),
                             (x-3, y-3), (x+3, y+3), (x-3, y+3)))
        batch_for_shader(shader, 'TRIS', {'pos': vertices}).draw(shader)


def frame_size(scene):
    render = scene.render
    return (render.resolution_x * render.resolution_percentage // 100,
            render.resolution_y * render.resolution_percentage // 100)


class RegionJob:
    border_keys = ('use_border', 'use_crop_to_border', 'border_min_x', 'border_min_y',
                   'border_max_x', 'border_max_y')

    def __init__(self, scene, base, base_signature, bounds, *, cleared=False):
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
        if not cleared and signature(scene) != base_signature:
            raise ValueError('Scene, camera, frame or render settings changed. Clear the region and render a new full image.')
        width, height = base.size
        if (width, height) != frame_size(scene):
            raise ValueError('Clear the frame buffer at the new resolution or render a new full image')
        x0, y0, x1, y1 = (floor(value * size) for value, size in zip(bounds, (width, height, width, height)))
        if x0 >= x1 or y0 >= y1:
            raise ValueError('Draw a region at least one pixel wide and tall')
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
        return {
            'Type': 'Region render · Combined',
            'Base revision': self.base[image_info.INFO]['Image ID'],
            'Region (x0, y0, x1, y1)': ', '.join(map(str, self.bounds)),
        }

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
