"""Windows integration with safe fallbacks so the code also runs on Linux/macOS for development."""
from __future__ import annotations

import contextlib
import os
import subprocess
import threading
import sys
import time
from pathlib import Path

IS_WIN = os.name == "nt"
_mutex_handle = None


def single_instance(name: str = "Local\\ZimoScribe.SingleInstance", wait: float = 0.0) -> bool:
    """True if we are the only running copy. With wait>0 we retry (used right after an update restart)."""
    if not IS_WIN:
        return True
    import ctypes
    from ctypes import wintypes
    global _mutex_handle
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
    k32.CreateMutexW.restype = wintypes.HANDLE
    deadline = time.time() + wait
    while True:
        h = k32.CreateMutexW(None, False, name)
        already = ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS
        if h and not already:
            _mutex_handle = h
            return True
        if h:
            k32.CloseHandle(h)
        if time.time() >= deadline:
            return False
        time.sleep(0.4)


def focus_existing_window(title: str = "Zimo Scribe") -> bool:
    """Bring the window of the already running copy to the front (used when a second launch hands over files)."""
    if not IS_WIN:
        return False
    try:
        import ctypes
        u32 = ctypes.WinDLL("user32", use_last_error=True)
        u32.FindWindowW.restype = ctypes.c_void_p
        hwnd = u32.FindWindowW(None, title)
        if not hwnd:
            return False
        u32.ShowWindow(ctypes.c_void_p(hwnd), 9)               # SW_RESTORE
        u32.SetForegroundWindow(ctypes.c_void_p(hwnd))
        return True
    except Exception:  # noqa: BLE001
        return False


def session_ending() -> bool:
    """True while Windows is logging off or shutting down: closing the window must then really close it."""
    if not IS_WIN:
        return False
    try:
        import ctypes
        return bool(ctypes.WinDLL("user32").GetSystemMetrics(0x2000))     # SM_SHUTTINGDOWN
    except Exception:  # noqa: BLE001
        return False


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart_command(exe: str) -> str:
    return f'"{exe}" --background'


def set_autostart(enabled: bool, exe: str | None = None, name: str = "ZimoScribe") -> bool:
    """Start Zimo Scribe quietly (tray only) when this person logs in to Windows. Only the installed program can do this.
    Returns True when the setting is now as asked."""
    if not IS_WIN:
        return False
    try:
        import winreg
        if enabled:
            exe = exe or (sys.executable if getattr(sys, "frozen", False) else "")
            if not exe:
                return False                                   # running from source: no program file to start
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            if enabled:
                winreg.SetValueEx(key, name, 0, winreg.REG_SZ, autostart_command(exe))
            else:
                try:
                    winreg.DeleteValue(key, name)
                except FileNotFoundError:
                    pass
        return True
    except Exception:  # noqa: BLE001
        return False


def autostart_enabled(name: str = "ZimoScribe") -> bool:
    if not IS_WIN:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, name)
        return True
    except Exception:  # noqa: BLE001
        return False


def set_app_id(app_id: str = "ZimoScribe.App") -> None:
    if not IS_WIN:
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:  # noqa: BLE001
        pass


def clipboard_text() -> str:
    """Read Unicode text from the clipboard without any extra dependency."""
    if not IS_WIN:
        for cmd in (["wl-paste", "-n"], ["xclip", "-selection", "clipboard", "-o"]):
            try:
                return subprocess.run(cmd, capture_output=True, text=True, timeout=1).stdout
            except Exception:  # noqa: BLE001
                continue
        return ""
    import ctypes
    from ctypes import wintypes
    u32, k32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    u32.OpenClipboard.argtypes = [wintypes.HWND]
    u32.OpenClipboard.restype = wintypes.BOOL
    u32.GetClipboardData.argtypes = [wintypes.UINT]
    u32.GetClipboardData.restype = wintypes.HANDLE
    k32.GlobalLock.argtypes = [wintypes.HANDLE]
    k32.GlobalLock.restype = wintypes.LPVOID
    k32.GlobalUnlock.argtypes = [wintypes.HANDLE]
    text = ""
    for _ in range(5):
        if u32.OpenClipboard(None):
            break
        time.sleep(0.03)
    else:
        return ""
    try:
        h = u32.GetClipboardData(13)  # CF_UNICODETEXT
        if h:
            p = k32.GlobalLock(h)
            if p:
                try:
                    text = ctypes.wstring_at(p)
                finally:
                    k32.GlobalUnlock(h)
    finally:
        u32.CloseClipboard()
    return text


def open_path(path: Path) -> None:
    path = Path(path)
    if IS_WIN:
        os.startfile(str(path))  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


def reveal(path: Path) -> None:
    path = Path(path)
    if IS_WIN:
        if path.is_file():
            subprocess.Popen(["explorer", f"/select,{path}"])
        else:
            os.startfile(str(path))  # noqa: S606
    else:
        open_path(path if path.is_dir() else path.parent)


def open_url(url: str) -> None:
    import webbrowser
    webbrowser.open(url)


def message_box(title: str, text: str) -> None:
    if IS_WIN:
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, title, 0x10)
            return
        except Exception:  # noqa: BLE001
            pass
    print(f"{title}: {text}", file=sys.stderr)


def restart_self(extra_args: list[str] | None = None) -> None:
    """Start a new copy that waits for this one to release the single-instance lock."""
    args = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(Path(sys.argv[0]).resolve())]
    args += ["--restarted"] + (extra_args or [])
    flags = 0x00000008 | 0x00000200 if IS_WIN else 0  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(args, close_fds=True, creationflags=flags)


def window_in_background() -> bool:
    """True when one of this program's windows exists but is not the window the user is working in."""
    if not IS_WIN:
        return False
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        fg = u.GetForegroundWindow()
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(fg, ctypes.byref(pid))
        return pid.value != os.getpid()
    except Exception:  # noqa: BLE001
        return False


def flash_taskbar(sound: bool = True) -> None:
    """Make this program's taskbar button flash (and play the soft system sound) until the user comes back."""
    if not IS_WIN:
        return
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        found = []
        pid_me = os.getpid()
        proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def each(hwnd, _):
            pid = wintypes.DWORD()
            u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == pid_me and u.IsWindowVisible(hwnd) and not u.GetWindow(hwnd, 4):   # 4 = owner
                found.append(hwnd)
            return True

        u.EnumWindows(proc(each), 0)

        class FLASHWINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("hwnd", wintypes.HWND), ("dwFlags", wintypes.DWORD),
                        ("uCount", wintypes.UINT), ("dwTimeout", wintypes.DWORD)]
        for h in found[:1]:
            u.FlashWindowEx(ctypes.byref(FLASHWINFO(ctypes.sizeof(FLASHWINFO), h, 0x0000000F, 3, 0)))   # ALL | TIMERNOFG
        if sound:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- keep the PC responsive during heavy work
BELOW_NORMAL = 0x00004000
_prio_lock = threading.Lock()
_prio = {"users": 0, "old": None}


def _get_prio():
    """Current priority class of this program (Windows), or None."""
    if not IS_WIN:
        return None
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.GetPriorityClass.argtypes = [wintypes.HANDLE]
    k32.GetPriorityClass.restype = wintypes.DWORD
    return int(k32.GetPriorityClass(k32.GetCurrentProcess())) or None


def _set_prio(value) -> bool:
    if not IS_WIN or not value:
        return False
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.SetPriorityClass.restype = wintypes.BOOL
    return bool(k32.SetPriorityClass(k32.GetCurrentProcess(), int(value)))


@contextlib.contextmanager
def lower_priority():
    """Run heavy work (speech recognition, audio conversion) at 'below normal' priority so the rest of the PC stays smooth.
    Programs started inside inherit it. Nested or parallel uses share one change; the old priority comes back at the end.
    Does nothing (and never fails) on systems where it is not supported."""
    entered = False
    try:
        with _prio_lock:
            if _prio["users"] == 0:
                _prio["old"] = _get_prio()
                if _prio["old"] and _prio["old"] != BELOW_NORMAL:
                    _set_prio(BELOW_NORMAL)
            _prio["users"] += 1
            entered = True
    except Exception:  # noqa: BLE001
        pass
    try:
        yield
    finally:
        if entered:
            try:
                with _prio_lock:
                    _prio["users"] -= 1
                    if _prio["users"] == 0 and _prio["old"] and _prio["old"] != BELOW_NORMAL:
                        _set_prio(_prio["old"])
            except Exception:  # noqa: BLE001
                pass
