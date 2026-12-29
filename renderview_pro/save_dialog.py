"""Windows Open and Save As, with system file types and overwrite confirmation."""
import ctypes
from ctypes import wintypes
from pathlib import Path
import sys


class OPENFILENAMEW(ctypes.Structure):
    _fields_ = [
        ('lStructSize', wintypes.DWORD), ('hwndOwner', wintypes.HWND),
        ('hInstance', wintypes.HINSTANCE), ('lpstrFilter', wintypes.LPCWSTR),
        ('lpstrCustomFilter', wintypes.LPWSTR), ('nMaxCustFilter', wintypes.DWORD),
        ('nFilterIndex', wintypes.DWORD), ('lpstrFile', wintypes.LPWSTR),
        ('nMaxFile', wintypes.DWORD), ('lpstrFileTitle', wintypes.LPWSTR),
        ('nMaxFileTitle', wintypes.DWORD), ('lpstrInitialDir', wintypes.LPCWSTR),
        ('lpstrTitle', wintypes.LPCWSTR), ('Flags', wintypes.DWORD),
        ('nFileOffset', wintypes.WORD), ('nFileExtension', wintypes.WORD),
        ('lpstrDefExt', wintypes.LPCWSTR), ('lCustData', wintypes.LPARAM),
        ('lpfnHook', ctypes.c_void_p), ('lpTemplateName', wintypes.LPCWSTR),
        ('pvReserved', ctypes.c_void_p), ('dwReserved', wintypes.DWORD),
        ('FlagsEx', wintypes.DWORD),
    ]


def choose(*, owner, filename, file_format, title, directory='', displayed=False):
    """Return the exact approved (path, format), or None on cancellation.

    Typed supported extensions take precedence, as in other Windows apps.
    Do not normalize the path after the system's overwrite confirmation.
    """
    if sys.platform != 'win32':
        raise OSError('Windows Save As is only available on Windows')
    dialog = ctypes.WinDLL('comdlg32', use_last_error=True)
    dialog.GetSaveFileNameW.argtypes = (ctypes.POINTER(OPENFILENAMEW),)
    dialog.GetSaveFileNameW.restype = wintypes.BOOL
    dialog.CommDlgExtendedError.restype = wintypes.DWORD
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    user32.GetActiveWindow.restype = wintypes.HWND
    # Leave the suggested name extensionless so switching Save as type always
    # supplies the chosen extension before Windows checks for an overwrite.
    suggested = Path(filename)
    if suggested.suffix.lower() in {'.png', '.exr'}:
        filename = str(suggested.with_suffix(''))
    buffer = ctypes.create_unicode_buffer(filename, 32768)
    options = OPENFILENAMEW()
    options.lStructSize = ctypes.sizeof(options)
    options.hwndOwner = owner or user32.GetActiveWindow()
    options.lpstrFilter = ('PNG - sRGB view + Levels (*.png)\0*.png\0OpenEXR - linear HDR + Levels (*.exr)\0*.exr\0\0'
                          if displayed else 'PNG (*.png)\0*.png\0OpenEXR (*.exr)\0*.exr\0\0')
    options.nFilterIndex = 2 if file_format == 'OPEN_EXR' else 1
    options.lpstrFile = ctypes.cast(buffer, wintypes.LPWSTR)
    options.nMaxFile = len(buffer)
    options.lpstrInitialDir = directory or None
    options.lpstrTitle = title
    options.lpstrDefExt = 'exr' if file_format == 'OPEN_EXR' else 'png'
    # OVERWRITEPROMPT | HIDEREADONLY | NOCHANGEDIR | PATHMUSTEXIST |
    # EXPLORER | ENABLESIZING. Windows owns both dialogs and cancel behavior.
    options.Flags = 0x2 | 0x4 | 0x8 | 0x800 | 0x80000 | 0x800000
    if not dialog.GetSaveFileNameW(ctypes.byref(options)):
        error = dialog.CommDlgExtendedError()
        if error:
            raise OSError(f'Windows file dialog error 0x{error:04X}')
        return None
    suffix = Path(buffer.value).suffix.lower()
    if suffix not in {'.png', '.exr'}:
        raise OSError('Choose a PNG (.png) or OpenEXR (.exr) filename')
    return buffer.value, 'OPEN_EXR' if suffix == '.exr' else 'PNG'


def choose_open(*, owner, directory=''):
    """Return one existing filename, or None when the user cancels."""
    if sys.platform != 'win32':
        raise OSError('Windows Open is only available on Windows')
    dialog = ctypes.WinDLL('comdlg32', use_last_error=True)
    dialog.GetOpenFileNameW.argtypes = (ctypes.POINTER(OPENFILENAMEW),)
    dialog.GetOpenFileNameW.restype = wintypes.BOOL
    dialog.CommDlgExtendedError.restype = wintypes.DWORD
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    user32.GetActiveWindow.restype = wintypes.HWND
    buffer = ctypes.create_unicode_buffer(32768)
    options = OPENFILENAMEW()
    options.lStructSize = ctypes.sizeof(options)
    options.hwndOwner = owner or user32.GetActiveWindow()
    options.lpstrFilter = ('PNG and OpenEXR (*.png;*.exr)\0*.png;*.exr\0'
                          'PNG (*.png)\0*.png\0OpenEXR (*.exr)\0*.exr\0\0')
    options.nFilterIndex = 1
    options.lpstrFile = ctypes.cast(buffer, wintypes.LPWSTR)
    options.nMaxFile = len(buffer)
    options.lpstrInitialDir = directory or None
    options.lpstrTitle = 'Open Image — RenderView PRO'
    # HIDEREADONLY | NOCHANGEDIR | PATHMUSTEXIST | FILEMUSTEXIST |
    # EXPLORER | ENABLESIZING. No multiple selection or source modification.
    options.Flags = 0x4 | 0x8 | 0x800 | 0x1000 | 0x80000 | 0x800000
    if not dialog.GetOpenFileNameW(ctypes.byref(options)):
        error = dialog.CommDlgExtendedError()
        if error:
            raise OSError(f'Windows file dialog error 0x{error:04X}')
        return None
    return buffer.value
