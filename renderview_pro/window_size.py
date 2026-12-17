"""Remember the detached viewer's window size and image zoom."""
import json
import os
import sys
from pathlib import Path
from tomllib import loads

import bpy

_manifest = loads(Path(__file__).with_name('blender_manifest.toml').read_text(encoding='utf-8-sig'))
VIEWER_TITLE = f"RenderView PRO {_manifest['version']}"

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
        self.default_size = None

    def title(self):
        return f'{VIEWER_TITLE} | {self.title_info}' if self.title_info else VIEWER_TITLE

    def attach(self, before, default_size=None, existing_render_window=False):
        self.handle = None
        self.previous_title = None
        self.last_size = None
        self.last_zoom = None
        self.settings = {}
        self.default_size = default_size
        try:
            data = json.loads(_settings_path().read_text(encoding="utf-8"))
            if isinstance(data, list):
                self.settings = {"size": data}
            elif isinstance(data, dict):
                self.settings = data
        except (OSError, ValueError):
            pass
        zoom = self.settings.get("zoom")
        self.pending_zoom = zoom if type(zoom) in (int, float) and 0 < zoom <= 256 else None
        self.previous_handles = before if _user32 is not None else None
        self._attach_handle(existing_render_window=existing_render_window)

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
        size = self.settings.get("size", self.default_size)
        if isinstance(size, (list, tuple)) and len(size) == 2 and all(
            type(value) is int and 160 <= value <= 32768 for value in size
        ):
            _user32.SetWindowPos(self.handle, None, 0, 0, *size, 0x16)
        self.last_size = _size(self.handle)

    def focus(self):
        if self.handle is not None:
            _user32.SetForegroundWindow(self.handle)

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
            if self.last_zoom is not None and abs(self.last_zoom - zoom) >= 0.001:
                self.settings["zoom"] = zoom
                changed = True
            self.last_zoom = zoom
        if not changed:
            return
        try:
            path = _settings_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(f"window.{os.getpid()}.tmp")
            temporary.write_text(json.dumps(self.settings), encoding="utf-8")
            temporary.replace(path)
        except OSError as error:
            print(f"RenderView PRO could not save the viewer layout: {error}")

    def restore_title(self):
        if self.handle is not None and self.previous_title is not None:
            _user32.SetWindowTextW(self.handle, self.previous_title)
