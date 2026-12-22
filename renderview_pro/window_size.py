"""Remember the detached viewer's window size and image zoom."""
from math import ceil
import os
import sys
from pathlib import Path
from tomllib import loads

import bpy

_manifest = loads(Path(__file__).with_name('blender_manifest.toml').read_text(encoding='utf-8-sig'))
VIEWER_TITLE = f"RenderView PRO {_manifest['version']}"
_SCENE_LAYOUT_KEY = '_renderview_pro_viewer_layout'

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _enum_callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _user32.EnumWindows.argtypes = (_enum_callback, wintypes.LPARAM)
    _user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    _user32.IsWindowVisible.argtypes = (wintypes.HWND,)
    _user32.IsIconic.argtypes = (wintypes.HWND,)
    _user32.IsZoomed.argtypes = (wintypes.HWND,)
    _user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
    _user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    _user32.SetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPCWSTR)
    _user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    _user32.SetWindowPos.argtypes = (
        wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, wintypes.UINT,
    )
else:
    _user32 = None


def window_handles():
    handles = set()
    if _user32 is None:
        return handles

    @_enum_callback
    def visit(handle, _parameter):
        process_id = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(handle, ctypes.byref(process_id))
        if process_id.value == os.getpid() and _user32.IsWindowVisible(handle):
            handles.add(handle)
        return True

    _user32.EnumWindows(visit, 0)
    return handles


def _size(handle):
    rect = wintypes.RECT()
    if _user32.GetWindowRect(handle, ctypes.byref(rect)):
        return rect.right - rect.left, rect.bottom - rect.top
    return None


def _title(handle):
    buffer = ctypes.create_unicode_buffer(256)
    _user32.GetWindowTextW(handle, buffer, len(buffer))
    return buffer.value


def _settings_path():
    return Path(bpy.utils.user_resource('CONFIG')) / "renderview_pro" / "window.json"


class ViewerSize:
    def __init__(self):
        self.handle = None
        self.last_size = None
        self.last_zoom = None
        self.settings = {}
        self.pending_zoom = None
        self.previous_handles = None
        self.previous_title = None
        self.title_info = ''
        self.scene = None
        self.scene_pointer = None
        self.pending_default_frame = None

    def title(self):
        return f'{VIEWER_TITLE} | {self.title_info}' if self.title_info else VIEWER_TITLE

    def attach(self, before, scene, existing_render_window=False):
        self.handle = None
        self.previous_title = None
        self.last_size = None
        self.last_zoom = None
        self.scene = None
        self.scene_pointer = None
        self.use_scene(scene)
        self.previous_handles = before if _user32 is not None else None
        self._attach_handle(existing_render_window=existing_render_window)

    def use_scene(self, scene):
        """Load the viewer layout stored with a scene, or queue the 1080p default."""
        try:
            pointer = scene.as_pointer()
            if pointer == self.scene_pointer:
                return False
            data = scene.get(_SCENE_LAYOUT_KEY)
            self.settings = ({key: data[key] for key in data.keys()}
                             if hasattr(data, 'keys') else {})
            if 'size' in self.settings:
                self.settings['size'] = list(self.settings['size'])
        except (ReferenceError, TypeError, ValueError):
            pointer, self.settings = None, {}
        self.scene = scene
        self.scene_pointer = pointer
        size = self.settings.get('size')
        valid_size = isinstance(size, (list, tuple)) and len(size) == 2 and all(
            type(value) is int and 160 <= value <= 32768 for value in size)
        zoom = self.settings.get('zoom')
        self.pending_zoom = zoom if type(zoom) in (int, float) and 0 < zoom <= 256 else 100.0
        self.pending_default_frame = None if valid_size else (1920, 1080)
        if self.handle is not None and valid_size:
            _user32.SetWindowPos(self.handle, None, 0, 0, *size, 0x16)
            self.last_size = _size(self.handle)
        self.last_zoom = None
        return True

    def reset_scene(self):
        self.scene = None
        self.scene_pointer = None

    def _attach_handle(self, *, existing_render_window=False):
        if self.previous_handles is None:
            return
        created = window_handles() - self.previous_handles
        if not created and existing_render_window:
            titles = {'Blender Render', bpy.app.translations.pgettext_iface('Blender Render')}
            created = {handle for handle in self.previous_handles if _title(handle) in titles}
        if len(created) != 1:
            return
        self.handle, = created
        self.previous_handles = None
        self.previous_title = _title(self.handle)
        _user32.SetWindowTextW(self.handle, self.title())
        size = self.settings.get("size")
        if isinstance(size, (list, tuple)) and len(size) == 2 and all(
            type(value) is int and 160 <= value <= 32768 for value in size
        ):
            _user32.SetWindowPos(self.handle, None, 0, 0, *size, 0x16)
        self.last_size = _size(self.handle)

    def focus(self):
        if self.handle is not None:
            _user32.SetForegroundWindow(self.handle)

    def resize_to_image(self, window, area):
        """Size the viewer client area around the displayed image and current zoom."""
        space = area.spaces.active
        image = space.image
        if image is None or min(image.size) <= 0:
            return False
        return self.resize_to_frame(window, area, *image.size)

    def resize_to_frame(self, window, area, frame_width, frame_height):
        """Size the viewer client area around a frame at the current zoom."""
        if _user32 is None or frame_width <= 0 or frame_height <= 0:
            return False
        space = area.spaces.active
        self._attach_handle()
        if self.handle is None:
            return False
        from .render_settings._shared import native_windows
        native_windows.restore_and_focus(self.handle)
        zoom = max(1.0, float(space.zoom_percentage))
        canvas = next((region for region in area.regions if region.type == 'WINDOW'), None)
        current = native_windows.client_size(self.handle)
        if canvas is None or current is None or canvas.width <= 0 or canvas.height <= 0:
            return False
        # Use the actual image canvas delta so Blender's headers, sidebar and UI
        # scale are accounted for exactly instead of estimated with padding.
        target_width = current[0] + ceil(frame_width * zoom / 100) - canvas.width
        target_height = current[1] + ceil(frame_height * zoom / 100) - canvas.height
        actual = native_windows.fit_client(self.handle, target_width, target_height)
        if actual is None:
            return False
        actual_width, actual_height = actual
        chrome_width = max(0, current[0] - canvas.width)
        chrome_height = max(0, current[1] - canvas.height)
        available_width = max(1, actual_width - chrome_width)
        available_height = max(1, actual_height - chrome_height)
        fit_zoom = min(zoom, available_width * 100 / frame_width,
                       available_height * 100 / frame_height)
        if fit_zoom < zoom - 0.05:
            space.zoom_percentage = max(1.0, fit_zoom)
        area.tag_redraw()
        self.remember(space.zoom_percentage)
        return True

    def remember(self, zoom=None):
        self._attach_handle()
        if self.handle is not None and _title(self.handle) != self.title():
            _user32.SetWindowTextW(self.handle, self.title())
        changed = False
        if self.handle is not None and not _user32.IsIconic(self.handle) and not _user32.IsZoomed(self.handle):
            size = _size(self.handle)
            if size is not None and size != self.last_size:
                self.settings["size"] = size
                self.last_size = size
                changed = True
        if zoom is not None:
            if self.settings.get('zoom') != zoom:
                self.settings['zoom'] = float(zoom)
                changed = True
            self.last_zoom = zoom
        if not changed or self.scene is None:
            return
        try:
            self.scene[_SCENE_LAYOUT_KEY] = {
                'size': list(self.settings.get('size', ())),
                'zoom': float(self.settings.get('zoom', zoom or 100.0)),
            }
        except (OSError, TypeError, ReferenceError, ValueError) as error:
            print(f"RenderView PRO could not save the viewer layout: {error}")

    def restore_title(self):
        if self.handle is not None and self.previous_title is not None:
            _user32.SetWindowTextW(self.handle, self.previous_title)
