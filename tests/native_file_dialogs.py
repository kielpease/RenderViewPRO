"""Actual Windows common-dialog accept/cancel, isolated to this process only."""
from pathlib import Path
from threading import Thread, Event
from time import monotonic, sleep
from uuid import uuid4
import ctypes
from ctypes import wintypes
import json
import os
import sys
import traceback
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from renderview_pro import save_dialog, image_export
root = ROOT / 'dist' / ('native-dialogs-' + uuid4().hex[:8])
root.mkdir()
user = ctypes.WinDLL('user32', use_last_error=True)
CALLBACK = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user.EnumWindows.argtypes = (CALLBACK, wintypes.LPARAM)
user.EnumChildWindows.argtypes = (wintypes.HWND, CALLBACK, wintypes.LPARAM)
user.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
user.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
user.GetClassNameW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
user.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
user.SetDlgItemTextW.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.LPCWSTR)
user.IsWindowVisible.argtypes = (wintypes.HWND,)


def owned_dialogs():
    found = []
    @CALLBACK
    def visit(hwnd, unused):
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == os.getpid() and user.IsWindowVisible(hwnd):
            name, cls = ctypes.create_unicode_buffer(256), ctypes.create_unicode_buffer(256)
            user.GetWindowTextW(hwnd, name, 256)
            user.GetClassNameW(hwnd, cls, 256)
            if cls.value == '#32770':
                found.append((hwnd, name.value))
        return True
    user.EnumWindows(visit, 0)
    return found


def click_button(dialog, caption):
    found = []
    @CALLBACK
    def visit(hwnd, unused):
        name, cls = ctypes.create_unicode_buffer(256), ctypes.create_unicode_buffer(80)
        user.GetWindowTextW(hwnd, name, 256)
        user.GetClassNameW(hwnd, cls, 80)
        if cls.value == 'Button' and name.value.replace('&', '').strip().lower() == caption:
            found.append(hwnd)
        return True
    user.EnumChildWindows(dialog, visit, 0)
    if found:
        user.PostMessageW(found[0], 0xF5, 0, 0)  # BM_CLICK; task-dialog buttons have ID zero.
    return bool(found)


def run_dialog(call, title, *, cancel=False, filename=None, overwrite=None):
    done = Event()
    status = []
    def driver():
        deadline = monotonic() + 12
        sent = False
        main = None
        while not done.is_set():
            dialogs = owned_dialogs()
            if monotonic() > deadline:
                status.append('timeout')
                for hwnd, caption in dialogs:
                    click_button(hwnd, 'no')
                    user.PostMessageW(hwnd, 0x111, 2, 0)
                    user.PostMessageW(hwnd, 0x10, 0, 0)
                return
            if main is None:
                main = next((hwnd for hwnd, caption in dialogs if caption == title), None)
            if main and not sent:
                if filename is not None:
                    if not user.SetDlgItemTextW(main, 1148, str(filename)):
                        status.append('filename-control-unavailable')
                        user.PostMessageW(main, 0x111, 2, 0)
                        return
                user.PostMessageW(main, 0x111, 2 if cancel else 1, 0)
                sent = True
            if overwrite and sent:
                secondary = next((hwnd for hwnd, caption in dialogs if hwnd != main), None)
                if secondary:
                    if not click_button(secondary, 'yes' if overwrite == 'accept' else 'no'):
                        sleep(.05)
                        continue
                    status.append('overwrite-' + overwrite)
                    if overwrite == 'cancel':
                        sleep(.15)
                        user.PostMessageW(main, 0x111, 2, 0)
                    overwrite_mode_done[0] = True
                    return
            sleep(.05)
    overwrite_mode_done = [False]
    thread = Thread(target=driver, daemon=True)
    thread.start()
    try:
        result = call()
    finally:
        done.set()
        thread.join(timeout=2)
    assert 'timeout' not in status and 'filename-control-unavailable' not in status, status
    if overwrite:
        assert overwrite_mode_done[0], status
    return result


report = {'build': bpy.app.version_string, 'hash': bpy.app.build_hash.decode(), 'cases': []}
try:
    for fmt, suffix in image_export.FORMAT_EXTENSIONS.items():
        title = 'RVP disposable save ' + fmt
        path = root / ('output-' + fmt + suffix)
        choose = lambda: save_dialog.choose(owner=None, filename=str(path), file_format=fmt,
                                           title=title, directory=str(root), displayed=True)
        result = run_dialog(choose, title)
        assert result == (str(path), fmt), result
        assert run_dialog(choose, title, cancel=True) is None
        report['cases'].append(fmt + ' accept/cancel')
    image = bpy.data.images.new('Native open fixture', width=8, height=8)
    target = root / 'source.png'
    image.filepath_raw, image.file_format = str(target), 'PNG'
    image.save()
    bpy.data.images.remove(image)
    opened = run_dialog(lambda: save_dialog.choose_open(owner=None, directory=str(root)),
                        'Open Image — RenderView PRO', filename=target)
    assert opened == str(target), opened
    assert run_dialog(lambda: save_dialog.choose_open(owner=None, directory=str(root)),
                      'Open Image — RenderView PRO', cancel=True) is None
    report['cases'].append('Open accept/cancel')
    title = 'RVP disposable overwrite'
    old = target.read_bytes()
    choose = lambda: save_dialog.choose(owner=None, filename=str(target), file_format='PNG',
                                       title=title, directory=str(root))
    assert run_dialog(choose, title, overwrite='cancel') is None
    assert target.read_bytes() == old
    assert run_dialog(choose, title, overwrite='accept') == (str(target), 'PNG')
    report['cases'].append('native overwrite accept/reject; original bytes preserved')
    report['result'] = 'PASS'
except Exception:
    report['result'], report['error'] = 'FAIL', traceback.format_exc()
(ROOT / 'dist/native-file-dialogs-validation.json').write_text(json.dumps(report, indent=2))
print(report, flush=True)
