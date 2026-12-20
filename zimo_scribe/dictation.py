"""Dictation: press a key anywhere in Windows, speak, press it again, and the text appears where the cursor is.

How it works (all offline, nothing new to install):
  1. a global hotkey (Windows RegisterHotKey, costs nothing while idle) toggles listening,
  2. the microphone is recorded with the bundled ffmpeg (same as the Record page),
  3. the speech model transcribes the short clip (small model by default, loaded on demand, freed when idle),
  4. the text is pasted into the program that has the cursor (clipboard + Ctrl+V, the old clipboard is put back).
An optional clean-up pass through the user's own AI (punctuation, filler words, tidy sentences).
Needs Zimo Scribe to be running (it can be minimised). Windows only; everywhere else the pieces simply report 'unavailable'."""
from __future__ import annotations

import os
import re
import threading
import time
from pathlib import Path

from . import log, models, recorder, transcribe, winutil, dictate_text
from .errors import FriendlyError

IS_WIN = os.name == "nt"
MAX_SECONDS = 180
MIN_SECONDS = 0.6
HOLD_GRACE = 0.25           # push-to-talk: how long to wait for the key to show as pressed
WM_HOTKEY, WM_QUIT = 0x0312, 0x0012
MOD = {"alt": 0x1, "ctrl": 0x2, "control": 0x2, "shift": 0x4, "win": 0x8}
KEYS = {"space": 0x20, "enter": 0x0D, "tab": 0x09, "`": 0xC0, ";": 0xBA, ",": 0xBC, ".": 0xBE, "/": 0xBF}
DEFAULT_HOTKEY = "ctrl+alt+space"
CLEANUP_PROMPT = (
    "You clean up dictated speech. Fix punctuation and capitalisation, remove filler words and false starts, and "
    "tidy sentences without changing the meaning or adding anything. Keep the same language as the text. "
    "Reply with the cleaned text only, no comments.")


def parse_hotkey(text: str) -> tuple[int, int] | None:
    """'ctrl+alt+space' -> (modifiers, virtual-key code); None if it is not a usable combination."""
    parts = [p.strip().lower() for p in re.split(r"[+\s]+", text or "") if p.strip()]
    if len(parts) < 2:
        return None                                # a lone key would break normal typing
    mods, key = 0, None
    for p in parts:
        if p in MOD:
            mods |= MOD[p]
        elif key is None:
            if p in KEYS:
                key = KEYS[p]
            elif re.fullmatch(r"f([1-9]|1[0-9]|2[0-4])", p):
                key = 0x6F + int(p[1:])
            elif re.fullmatch(r"[a-z0-9]", p):
                key = ord(p.upper())
            else:
                return None
        else:
            return None
    if key is None or not mods:
        return None
    return mods, key


def hotkey_label(text: str) -> str:
    return "+".join(p.strip().capitalize() for p in re.split(r"[+\s]+", text or "") if p.strip())


# ---------------------------------------------------------------- Windows plumbing (each piece fails safe)
def beep(kind: str) -> None:
    if not IS_WIN:
        return
    try:
        import winsound
        winsound.Beep({"start": 880, "stop": 520, "error": 220}.get(kind, 660), 90 if kind != "error" else 220)
    except Exception:  # noqa: BLE001
        pass


def _clip_get() -> str | None:
    import ctypes
    u32, k32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    u32.GetClipboardData.restype = ctypes.c_void_p
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [ctypes.c_void_p]
    k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    if not u32.OpenClipboard(None):
        return None
    try:
        h = u32.GetClipboardData(13)               # CF_UNICODETEXT
        if not h:
            return None
        p = k32.GlobalLock(h)
        if not p:
            return None
        try:
            return ctypes.wstring_at(p)
        finally:
            k32.GlobalUnlock(h)
    finally:
        u32.CloseClipboard()


def _clip_set(text: str | None) -> bool:
    import ctypes
    u32, k32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    k32.GlobalAlloc.restype = ctypes.c_void_p
    k32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [ctypes.c_void_p]
    k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    u32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
    for _ in range(10):                            # another program may hold the clipboard for a moment
        if u32.OpenClipboard(None):
            break
        time.sleep(0.03)
    else:
        return False
    try:
        u32.EmptyClipboard()
        if text is None:
            return True
        data = (text + "\0").encode("utf-16-le")
        h = k32.GlobalAlloc(0x0042, len(data))     # GMEM_MOVEABLE | GMEM_ZEROINIT
        if not h:
            return False
        p = k32.GlobalLock(h)
        ctypes.memmove(p, data, len(data))
        k32.GlobalUnlock(h)
        return bool(u32.SetClipboardData(13, h))
    finally:
        u32.CloseClipboard()


def _send_ctrl_v() -> None:
    import ctypes
    from ctypes import wintypes

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class _U(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]

    u32 = ctypes.WinDLL("user32")
    u32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]

    def key(vk, up=False):
        return INPUT(1, _U(ki=KEYBDINPUT(vk, 0, 0x2 if up else 0, 0, 0)))

    seq = (INPUT * 4)(key(0x11), key(0x56), key(0x56, True), key(0x11, True))
    u32.SendInput(4, seq, ctypes.sizeof(INPUT))


def paste_text(text: str) -> bool:
    """Put `text` where the cursor is. The previous clipboard text comes back afterwards."""
    if not IS_WIN or not text:
        return False
    try:
        before = _clip_get()
        if not _clip_set(text):
            return False
        time.sleep(0.05)
        _send_ctrl_v()
        time.sleep(0.35)                           # let the other program read the clipboard first
        if before is not None:
            _clip_set(before)
        return True
    except Exception as e:  # noqa: BLE001
        log.get().info("paste failed: %s", e)
        return False


# ---------------------------------------------------------------- the feature
class Dictation:
    def __init__(self, settings, out_dir: Path, ai=None, *, rec=None, transcribe_fn=None, paste_fn=None,
                 beep_fn=None, devices_fn=None, ready_fn=None, key_down_fn=None):
        self._s = settings
        self._rec = rec or recorder.Recorder(Path(out_dir))
        self._ai = ai
        self._transcribe = transcribe_fn or transcribe.run
        self._paste = paste_fn or paste_text
        self._beep = beep_fn or beep
        self._devices = devices_fn or recorder.list_devices
        self._ready = ready_fn or models.is_ready
        self._lock = threading.Lock()
        self._state = "idle"                       # idle | listening | working
        self.on_state = None                       # optional callback(state): the tray icon shows "listening"
        self._key_down = key_down_fn or _key_is_down
        self._hk_vk = 0
        self._t0 = 0.0
        self._error = ""
        self._last = ""
        self._hk_thread: threading.Thread | None = None
        self._hk_tid = 0
        self._hk_ok = False
        self._hk_key = ""
        self._timer: threading.Timer | None = None
        self._release_timer: threading.Timer | None = None

    # ---- state for the settings page
    def state(self) -> dict:
        return {"supported": IS_WIN, "enabled": bool(self._s.get("dictation_on")), "state": self._state,
                "hotkey": hotkey_label(str(self._s.get("dictation_hotkey") or DEFAULT_HOTKEY)), "hotkey_ok": self._hk_ok,
                "mode": "hold" if self._s.get("dictation_mode") == "hold" else "toggle",
                "error": self._error, "last": self._last[-200:],
                "seconds": int(time.time() - self._t0) if self._state == "listening" else 0}

    # ---- turning the hotkey on and off
    def apply_settings(self) -> None:
        """Called at start and whenever settings change: (un)registers the hotkey to match the settings."""
        want = bool(self._s.get("dictation_on"))
        key = str(self._s.get("dictation_hotkey") or DEFAULT_HOTKEY)
        if want and not (self._hk_ok and self._hk_key == key):
            self._stop_hotkey()
            self._start_hotkey(key)
        elif not want:
            self._stop_hotkey()

    def _start_hotkey(self, key: str) -> None:
        self._error = ""
        parsed = parse_hotkey(key)
        if not parsed:
            self._error = "bad_hotkey"
            return
        if not IS_WIN:
            self._error = "unsupported"
            return
        ready = threading.Event()
        res: dict = {}

        def loop():
            import ctypes
            from ctypes import wintypes
            u32, k32 = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32")
            u32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
            u32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
            res["tid"] = k32.GetCurrentThreadId()
            res["ok"] = bool(u32.RegisterHotKey(None, 1, parsed[0] | 0x4000, parsed[1]))   # 0x4000: no auto-repeat
            ready.set()
            if not res["ok"]:
                return
            msg = wintypes.MSG()
            try:
                while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                    if msg.message == WM_HOTKEY:
                        threading.Thread(target=self._on_hotkey, daemon=True, name="dictation-toggle").start()
            finally:
                u32.UnregisterHotKey(None, 1)

        self._hk_thread = threading.Thread(target=loop, daemon=True, name="dictation-hotkey")
        self._hk_thread.start()
        ready.wait(3)
        self._hk_tid, self._hk_ok, self._hk_key = res.get("tid", 0), bool(res.get("ok")), key
        self._hk_vk = parsed[1]
        if not self._hk_ok:
            self._error = "hotkey_taken"           # another program already uses this combination

    def _stop_hotkey(self) -> None:
        if self._hk_tid and IS_WIN:
            try:
                import ctypes
                ctypes.WinDLL("user32").PostThreadMessageW(self._hk_tid, WM_QUIT, 0, 0)
            except Exception:  # noqa: BLE001
                pass
        self._hk_tid, self._hk_ok, self._hk_key = 0, False, ""

    def shutdown(self) -> None:
        self._stop_hotkey()
        try:
            self._rec.stop()
        except Exception:  # noqa: BLE001
            pass

    def _set_state(self, state: str) -> None:
        self._state = state
        if self.on_state:
            try:
                self.on_state(state)
            except Exception:  # noqa: BLE001
                pass

    def _on_hotkey(self) -> None:
        if self._s.get("dictation_mode") == "hold":
            self.hold()
        else:
            self.toggle()

    def hold(self) -> dict:
        """Push-to-talk: listen for as long as the shortcut's main key is held down, then write the text.
        If Windows does not report the key state at all, it quietly works like the normal toggle instead (press again to finish)."""
        r = self.start()
        if not r.get("ok"):
            return r
        vk, t0, seen = self._hk_vk, time.time(), False
        while self._state == "listening":
            down = bool(vk and self._key_down(vk))
            if down:
                seen = True
            elif seen:
                break                                          # released
            elif time.time() - t0 > HOLD_GRACE:
                return r                                       # never saw the key down: behave like the toggle
            time.sleep(0.02)
        return self.stop()

    # ---- the toggle (also usable from a button in the app)
    def toggle(self) -> dict:
        with self._lock:
            st = self._state
        if st == "idle":
            return self.start()
        if st == "listening":
            return self.stop()
        self._beep("error")
        return {"ok": False, "busy": True}

    def _pick_device(self) -> str:
        dev = str(self._s.get("dictation_device") or self._s.get("record_device") or "")
        if dev:
            return dev
        real = [d for d in self._devices() if not re.search(r"stereo mix|loopback|what u hear|virtual|cable|voicemeeter", d.get("name", ""), re.I)]
        real.sort(key=lambda d: 0 if re.search(r"mic|headset|array", d.get("name", ""), re.I) else 1)   # a microphone before anything else
        if real:
            return real[0].get("id") or real[0].get("name") or ""
        raise FriendlyError("unknown", "No microphone was found.")

    def start(self) -> dict:
        with self._lock:
            if self._state != "idle":
                return {"ok": False, "busy": True}
            self._set_state("listening")           # claimed before the slow part so a double press cannot start twice
        try:
            self._error = ""
            self._rec.start(self._pick_device())
            self._t0 = time.time()
            self._beep("start")
            self._timer = threading.Timer(MAX_SECONDS, self._auto_stop)
            self._timer.daemon = True
            self._timer.start()
            return {"ok": True}
        except Exception as e:  # noqa: BLE001
            self._set_state("idle")
            self._error = getattr(e, "message", "") or str(e)[:160] or "mic"
            self._beep("error")
            log.get().info("dictation could not start: %s", e)
            return {"ok": False, "error": self._error}

    def _auto_stop(self) -> None:
        if self._state == "listening":
            self.stop()

    def stop(self) -> dict:
        with self._lock:
            if self._state != "listening":
                return {"ok": False}
            self._set_state("working")
        if self._timer:
            self._timer.cancel()
        secs = time.time() - self._t0
        try:
            path = self._rec.stop()
        except Exception as e:  # noqa: BLE001
            path = None
            log.get().info("dictation stop failed: %s", e)
        self._beep("stop")
        if not path or secs < MIN_SECONDS:
            self._set_state("idle")
            if path:
                _drop(path)
            return {"ok": False, "short": True}
        threading.Thread(target=self._process, args=(path,), daemon=True, name="dictation-work").start()
        return {"ok": True}

    # ---- speech -> text -> cursor
    def _model(self) -> tuple[str, str]:
        lang = str(self._s.get("dictation_language") or self._s.get("default_language") or "auto")
        want = str(self._s.get("dictation_quality") or "fast")
        q = want
        if lang == "fa" and str(self._s.get("persian_engine") or "nava") != "whisper" and self._ready("nava"):
            q = "nava"                                           # never starts a 1.6 GB download from a hotkey
        if (q != "nava" and lang.split("-")[0].lower() in models.PARAKEET_LANGS and self._s.get("european_engine") != "whisper"
                and self._ready("parakeet")):
            q = "parakeet"                                       # fastest option for dictation, only if installed on purpose
        if not self._ready(q):
            for alt in ("fast", "balanced", "best"):           # use whatever is already downloaded
                if self._ready(alt):
                    q = alt
                    break
            else:
                raise FriendlyError("model_missing")
        return q, lang

    def text_from(self, path: Path) -> str:
        q, lang = self._model()
        def go(qq):
            kw = dict(vocab=str(self._s.get("vocab") or ""), device=str(self._s.get("device") or "auto"), words=False,
                      chunked=(qq == "nava"), cpu_use=str(self._s.get("cpu_use") or "balanced"))
            if qq == "parakeet":
                kw["engine"] = "parakeet"
            return self._transcribe(path, models.model_dir(qq), lang, qq, lambda *_: None, None, **kw)

        try:
            segs, _ = go(q)
        except Exception as e:  # noqa: BLE001
            if q != "parakeet":
                raise
            log.get().info("dictation: Parakeet failed (%s), using Whisper", e)          # beta engine: fall back, never fail
            alt = next((a for a in ("fast", "balanced", "best") if self._ready(a)), None)
            if not alt:
                raise
            segs, _ = go(alt)
        text = " ".join(str(s.get("text", "")).strip() for s in segs).strip()
        text = re.sub(r"\s+", " ", text)
        if text and self._s.get("dictation_tidy") is not False:
            text = dictate_text.tidy(text, lang)                 # offline and free: filler sounds, stutters, stray spaces
        if self._s.get("dictation_ai") and text:
            text = self._clean(text)
        if text and self._s.get("dictation_fixes"):
            text = dictate_text.apply_fixes(text, str(self._s.get("dictation_fixes")))   # the person's own spellings win last
        return text

    def _clean(self, text: str) -> str:
        """Tidy the text with the person's own AI. Any problem just means the raw text is used."""
        try:
            if not self._ai:
                return text
            out, _ = self._ai.chat([{"role": "system", "content": CLEANUP_PROMPT}, {"role": "user", "content": text}],
                                   max_tokens=max(200, len(text) // 2 + 200), temperature=0.1)
            out = (out or "").strip()
            return out if out and len(out) < len(text) * 3 + 80 else text
        except Exception as e:  # noqa: BLE001
            log.get().info("dictation clean-up skipped: %s", e)
            return text

    def _process(self, path: Path) -> None:
        try:
            text = self.text_from(path)
            if not text:
                self._error = "nothing"
                self._beep("error")
                return
            self._last = text
            if not self._paste(text):
                self._error = "paste_failed"
                self._beep("error")
        except Exception as e:  # noqa: BLE001
            self._error = getattr(e, "message", "") or str(e)[:160] or "failed"
            self._beep("error")
            log.get().info("dictation failed: %s", e)
        finally:
            _drop(path)
            self._set_state("idle")
            self._schedule_release()

    def _schedule_release(self) -> None:
        """Free the speech model's memory shortly after the last use (nothing else would, when no job ever ran)."""
        if self._release_timer:
            self._release_timer.cancel()
        self._release_timer = threading.Timer(45.0, transcribe.release)
        self._release_timer.daemon = True
        self._release_timer.start()


def _key_is_down(vk: int) -> bool:
    if not IS_WIN:
        return False
    try:
        import ctypes
        return bool(ctypes.WinDLL("user32").GetAsyncKeyState(vk) & 0x8000)
    except Exception:  # noqa: BLE001
        return False


def _drop(path) -> None:
    try:
        Path(path).unlink()
    except OSError:
        pass
