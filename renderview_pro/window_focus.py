"""Keep the viewer and Render Settings together when either is activated."""
from ctypes import wintypes
from .render_settings._shared import floating, native_windows

_last = None


def tick(viewer_handle):
    global _last
    api = native_windows._api()
    if api is None:
        return
    api.GetForegroundWindow.restype = wintypes.HWND
    active = api.GetForegroundWindow()
    changed = active != _last
    _last = active
    if changed:
        raise_group(active, viewer_handle)


def raise_group(active, viewer_handle):
    """Raise only the partner behind the selected panel; never change scene focus."""
    api = native_windows._api()
    if api is None or not viewer_handle:
        return []
    owned = native_windows.process_windows()
    panels = {entry.get('native_handle') for entry in floating._windows.values()
              if entry.get('operator') == 'renderview_pro.open_render_settings'}
    panels.add(viewer_handle)
    panels &= owned
    if active not in panels or len(panels) < 2:
        return []
    partners = panels - {active}
    for handle in partners:
        if api.IsIconic(handle):
            api.ShowWindow(handle, 4)  # Restore partner without activation.
        api.SetWindowPos(handle, active, 0, 0, 0, 0, 0x0013)  # no move/size/activation
    return sorted(partners)
