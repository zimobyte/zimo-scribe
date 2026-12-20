"""The small Zimo Scribe icon next to the Windows clock (system tray).

Left-click opens the window, right-click shows a short menu (Open, Dictation on/off, Quit). It lets Zimo Scribe keep running
in the background after the window is closed, so dictation and the watch folder keep working.
Pure ctypes (nothing to install). On other systems, or if Windows refuses, `ok` stays False and nothing else is affected:
the app then simply closes its window the normal way instead of hiding it."""
from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Callable

from . import log

IS_WIN = os.name == "nt"

WM_USER, WM_DESTROY, WM_NULL, WM_COMMAND = 0x0400, 0x0002, 0x0000, 0x0111
WM_LBUTTONUP, WM_LBUTTONDBLCLK, WM_RBUTTONUP, WM_CONTEXTMENU = 0x0202, 0x0203, 0x0205, 0x007B
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x1, 0x2, 0x4, 0x10
NIIF_INFO = 0x1
CB_MSG = WM_USER + 1
CMD_OPEN, CMD_DICTATE, CMD_QUIT = 1001, 1002, 1003

DEFAULT_LABELS = {"open": "Open Zimo Scribe", "dictate": "Dictation", "quit": "Quit Zimo Scribe"}


class Tray:
    """`on_open`, `on_dictation` (toggle) and `on_quit` are called from the tray's own thread."""

    def __init__(self, on_open: Callable[[], None], on_quit: Callable[[], None], on_dictation: Callable[[], None] | None = None,
                 *, icon: Path | None = None, tooltip: str = "Zimo Scribe", labels: dict | None = None,
                 dictation_checked: Callable[[], bool] | None = None):
        self._on_open, self._on_quit, self._on_dictation = on_open, on_quit, on_dictation
        self._icon, self._tip = icon, tooltip
        self._labels = {**DEFAULT_LABELS, **(labels or {})}
        self._checked = dictation_checked or (lambda: False)
        self.ok = False                         # True once the icon is really in the tray
        self._thread: threading.Thread | None = None
        self._hwnd = 0
        self._tid = 0
        self._impl = None

    # ---- public
    def start(self, timeout: float = 4.0) -> bool:
        if not IS_WIN or self._thread:
            return self.ok
        ready = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(ready,), daemon=True, name="tray")
        self._thread.start()
        ready.wait(timeout)
        return self.ok

    def set_tooltip(self, text: str) -> None:
        self._tip = text[:120]
        self._modify(NIF_TIP)

    def notify(self, title: str, text: str) -> None:
        """A small balloon message from the icon."""
        self._modify(NIF_INFO, title=title[:60], text=text[:200])

    def stop(self) -> None:
        if not (IS_WIN and self._tid):
            return
        try:
            import ctypes
            ctypes.WinDLL("user32").PostThreadMessageW(self._tid, 0x0012, 0, 0)    # WM_QUIT
        except Exception:  # noqa: BLE001
            pass
        self.ok = False

    # ---- Windows part (every call is guarded: a tray problem must never hurt the app)
    def _run(self, ready: threading.Event) -> None:
        try:
            self._loop(ready)
        except Exception as e:  # noqa: BLE001
            log.get().info("tray not available: %s", e)
        finally:
            self.ok = False
            ready.set()

    def _loop(self, ready: threading.Event) -> None:
        import ctypes
        from ctypes import wintypes

        u32 = ctypes.WinDLL("user32", use_last_error=True)
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        sh = ctypes.WinDLL("shell32", use_last_error=True)
        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

        class WNDCLASS(ctypes.Structure):
            _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                        ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HANDLE), ("hCursor", wintypes.HANDLE),
                        ("hbrBackground", wintypes.HANDLE), ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]

        class GUID(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

        class NID(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT), ("uFlags", wintypes.UINT),
                        ("uCallbackMessage", wintypes.UINT), ("hIcon", wintypes.HANDLE), ("szTip", wintypes.WCHAR * 128),
                        ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD), ("szInfo", wintypes.WCHAR * 256),
                        ("uTimeout", wintypes.UINT), ("szInfoTitle", wintypes.WCHAR * 64), ("dwInfoFlags", wintypes.DWORD),
                        ("guidItem", GUID), ("hBalloonIcon", wintypes.HANDLE)]

        class POINT(ctypes.Structure):
            _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

        u32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u32.DefWindowProcW.restype = LRESULT
        u32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASS)]
        u32.RegisterClassW.restype = wintypes.ATOM
        u32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int,
                                        ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
        u32.CreateWindowExW.restype = wintypes.HWND
        u32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
        u32.LoadImageW.restype = wintypes.HANDLE
        u32.LoadIconW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
        u32.LoadIconW.restype = wintypes.HANDLE
        u32.CreatePopupMenu.restype = wintypes.HMENU
        u32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
        u32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.LPVOID]
        u32.TrackPopupMenu.restype = wintypes.UINT
        u32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u32.SetForegroundWindow.argtypes = [wintypes.HWND]
        u32.DestroyMenu.argtypes = [wintypes.HMENU]
        u32.DestroyWindow.argtypes = [wintypes.HWND]
        u32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
        u32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
        u32.RegisterWindowMessageW.restype = wintypes.UINT
        u32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
        u32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
        sh.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NID)]
        sh.Shell_NotifyIconW.restype = wintypes.BOOL
        k32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        k32.GetModuleHandleW.restype = wintypes.HINSTANCE

        hinst = k32.GetModuleHandleW(None)
        taskbar_created = u32.RegisterWindowMessageW("TaskbarCreated")      # sent again when Explorer restarts
        hicon = None
        if self._icon and Path(self._icon).is_file():
            size = u32.GetSystemMetrics(49) or 16                            # SM_CXSMICON
            hicon = u32.LoadImageW(None, str(self._icon), 1, size, size, 0x10)   # IMAGE_ICON, LR_LOADFROMFILE
        if not hicon:
            hicon = u32.LoadIconW(None, ctypes.c_void_p(32512))              # the plain application icon

        def nid(flags, **kw):
            d = NID()
            d.cbSize = ctypes.sizeof(NID)
            d.hWnd, d.uID, d.uFlags, d.uCallbackMessage, d.hIcon = self._hwnd, 1, flags, CB_MSG, hicon
            d.szTip = self._tip[:127]
            if "text" in kw:
                d.szInfo, d.szInfoTitle, d.dwInfoFlags = kw["text"][:255], kw.get("title", "")[:63], NIIF_INFO
            return d

        def modify(flags, **kw):
            if self._hwnd:
                sh.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid(flags | NIF_ICON | NIF_MESSAGE, **kw)))

        self._impl = modify

        def add():
            return bool(sh.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid(NIF_ICON | NIF_MESSAGE | NIF_TIP))))

        def popup():
            menu = u32.CreatePopupMenu()
            u32.AppendMenuW(menu, 0, CMD_OPEN, self._labels["open"])
            if self._on_dictation:
                u32.AppendMenuW(menu, 0x8 if self._checked() else 0, CMD_DICTATE, self._labels["dictate"])    # 0x8 = MF_CHECKED
            u32.AppendMenuW(menu, 0x800, 0, None)                                                             # separator
            u32.AppendMenuW(menu, 0, CMD_QUIT, self._labels["quit"])
            pt = POINT()
            u32.GetCursorPos(ctypes.byref(pt))
            u32.SetForegroundWindow(self._hwnd)                  # without this the menu would not close when clicking elsewhere
            cmd = u32.TrackPopupMenu(menu, 0x0100 | 0x0002 | 0x0020, pt.x, pt.y, 0, self._hwnd, None)   # TPM_RETURNCMD | TPM_RIGHTBUTTON | TPM_BOTTOMALIGN
            u32.PostMessageW(self._hwnd, WM_NULL, 0, 0)
            u32.DestroyMenu(menu)
            return int(cmd or 0)

        def call(fn):
            if fn:
                threading.Thread(target=self._safe, args=(fn,), daemon=True, name="tray-action").start()

        def wndproc(hwnd, msg, wparam, lparam):
            try:
                if msg == CB_MSG:
                    ev = int(lparam) & 0xFFFF
                    if ev in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                        call(self._on_open)
                    elif ev in (WM_RBUTTONUP, WM_CONTEXTMENU):
                        cmd = popup()
                        call({CMD_OPEN: self._on_open, CMD_DICTATE: self._on_dictation, CMD_QUIT: self._on_quit}.get(cmd))
                    return 0
                if msg == taskbar_created:
                    add()
                    return 0
                if msg == WM_DESTROY:
                    sh.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid(0)))
                    u32.PostQuitMessage(0)
                    return 0
            except Exception as e:  # noqa: BLE001
                log.get().info("tray event failed: %s", e)
            return u32.DefWindowProcW(hwnd, msg, wparam, lparam)

        proc = WNDPROC(wndproc)                                   # kept alive until the loop ends
        wc = WNDCLASS()
        wc.lpfnWndProc, wc.hInstance, wc.lpszClassName = proc, hinst, "ZimoScribeTrayWindow"
        u32.RegisterClassW(ctypes.byref(wc))
        self._hwnd = u32.CreateWindowExW(0, "ZimoScribeTrayWindow", "Zimo Scribe tray", 0, 0, 0, 0, 0, wintypes.HWND(-3), None, hinst, None)   # HWND_MESSAGE
        if not self._hwnd:
            raise OSError("could not create the tray window")
        self._tid = k32.GetCurrentThreadId()
        self.ok = add()
        ready_ok = self.ok
        ready.set()
        if not ready_ok:
            u32.DestroyWindow(self._hwnd)
            return
        msg = wintypes.MSG()
        while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            u32.TranslateMessage(ctypes.byref(msg))
            u32.DispatchMessageW(ctypes.byref(msg))
        sh.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid(0)))
        u32.DestroyWindow(self._hwnd)

    def _modify(self, flags: int, **kw) -> None:
        try:
            if self._impl and self.ok:
                self._impl(flags, **kw)
        except Exception as e:  # noqa: BLE001
            log.get().info("tray update failed: %s", e)

    @staticmethod
    def _safe(fn) -> None:
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            log.get().info("tray action failed: %s", e)
