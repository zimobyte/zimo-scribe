"""Running in the background: closing the window hides it (the tray icon stays) so dictation and the watch folder keep working.

Safe by design: the window is only hidden when the tray icon really exists, so a person can never end up with a program they
cannot find. Quitting for real is always possible from the tray menu or from Settings."""
from __future__ import annotations

from typing import Callable

from . import log, winutil

HINT_TITLE = "Zimo Scribe is still running"
HINT_TEXT = "Dictation and the watch folder keep working. Click the icon to open it, right-click to quit."


class Background:
    def __init__(self, settings, tray, window_fn: Callable[[], object], *, quitting_fn: Callable[[], bool] = lambda: False,
                 ending_fn: Callable[[], bool] = winutil.session_ending):
        self._s, self._tray, self._window, self._quitting, self._ending = settings, tray, window_fn, quitting_fn, ending_fn
        self.hidden = False

    def wanted(self) -> bool:
        """Should closing the window hide it instead of quitting?"""
        if not getattr(self._tray, "ok", False) or self._quitting() or self._ending():
            return False
        return bool(self._s.get("run_in_background") or self._s.get("dictation_on"))

    def hide(self) -> bool:
        w = self._window()
        if not w:
            return False
        try:
            w.hide()
        except Exception as e:  # noqa: BLE001
            log.get().info("could not hide the window: %s", e)
            return False
        self.hidden = True
        if not self._s.get("bg_hint_shown"):
            self._s.update({"bg_hint_shown": True})
            try:
                self._tray.notify(HINT_TITLE, HINT_TEXT)
            except Exception:  # noqa: BLE001
                pass
        return True

    def show(self) -> bool:
        w = self._window()
        if not w:
            return False
        ok = False
        for name in ("show", "restore"):
            try:
                getattr(w, name)()
                ok = True
            except Exception as e:  # noqa: BLE001
                log.get().info("window.%s failed: %s", name, e)
        self.hidden = False
        return ok

    def on_closing(self) -> bool:
        """For the window's 'closing' event. True = let it close, False = it was hidden instead."""
        if self.wanted() and self.hide():
            return False
        return True
