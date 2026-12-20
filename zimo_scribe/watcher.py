"""Watch folder: new audio/video files that appear in a chosen folder are transcribed automatically.

Safe by design: files that are already there when you switch it on are NOT processed (only new ones), a file
is taken only after its size has stopped changing (so a copy in progress is never read half-way), and every file
is processed once. Everything is local; nothing leaves the computer."""
from __future__ import annotations

import threading
from pathlib import Path

from . import log, paths
from .util import read_json, write_json

MEDIA_EXTS = {".mp3", ".m4a", ".aac", ".wav", ".ogg", ".opus", ".flac", ".mp4", ".m4v", ".mov", ".webm", ".mkv",
              ".avi", ".mpeg", ".mpg", ".3gp", ".wma"}
MAX_FILES = 3000
MAX_PER_SCAN = 20


def media_files(folder, limit: int = MAX_FILES) -> list[Path]:
    out: list[Path] = []
    try:
        for p in Path(folder).rglob("*"):
            if len(out) >= limit:
                break
            if p.suffix.lower() in MEDIA_EXTS and not p.name.startswith(".") and p.is_file() and not p.is_symlink():
                out.append(p)
    except OSError:
        pass
    return sorted(out, key=lambda x: str(x).lower())


class Watcher:
    def __init__(self, settings, enqueue, state_file: Path | None = None, interval: float = 8.0, stable_scans: int = 2):
        self._settings = settings
        self._enqueue = enqueue
        self._state_file = Path(state_file) if state_file else paths.data_dir() / "watch-state.json"
        self._interval = interval
        self._stable = stable_scans
        self._pending: dict[str, tuple] = {}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # ---- state
    def _load(self) -> dict:
        d = read_json(self._state_file, {}) or {}
        return {"folder": d.get("folder", ""), "active": bool(d.get("active")), "seen": d.get("seen", {})}

    def _save(self, st: dict) -> None:
        try:
            write_json(self._state_file, st)
        except OSError:
            pass

    @staticmethod
    def _sig(p: Path):
        s = p.stat()
        return [s.st_size, int(s.st_mtime)]

    # ---- one pass (public so it can be tested without threads)
    def scan_once(self) -> list[str]:
        on = bool(self._settings.get("watch_on"))
        folder = str(self._settings.get("watch_folder") or "")
        st = self._load()
        if not on or not folder or not Path(folder).is_dir():
            if st["active"]:
                st["active"] = False
                self._save(st)
            self._pending.clear()
            return []
        files = media_files(folder)
        if not st["active"] or st["folder"] != folder:       # just switched on (or folder changed): the baseline
            st = {"folder": folder, "active": True, "seen": {}}
            for p in files:
                try:
                    st["seen"][str(p)] = self._sig(p)
                except OSError:
                    pass
            self._pending.clear()
            self._save(st)
            return []
        ready: list[str] = []
        for p in files:
            key = str(p)
            try:
                sig = self._sig(p)
            except OSError:
                continue
            if st["seen"].get(key) == sig:
                continue
            prev = self._pending.get(key)
            if prev and prev[0] == sig:
                n = prev[1] + 1
            else:
                n = 1
            self._pending[key] = (sig, n)
            if n >= self._stable and sig[0] > 0:
                try:
                    with open(p, "rb"):
                        pass
                except OSError:
                    continue                                      # still being written / locked
                ready.append(key)
                if len(ready) >= MAX_PER_SCAN:
                    break
        for key in list(self._pending):                           # forget files that vanished
            if not Path(key).exists():
                self._pending.pop(key, None)
        if ready:
            try:
                self._enqueue(ready)
            except Exception as e:  # noqa: BLE001
                log.get().warning("watch folder could not queue files: %s", e)
                return []
            for key in ready:
                st["seen"][key] = self._pending.pop(key)[0]
            self._save(st)
            log.get().info("watch folder queued %d file(s)", len(ready))
        return ready

    # ---- background loop
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="watch-folder")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        was_on = True            # first pass always runs so a stale "active" flag gets cleared
        while not self._stop.wait(self._interval if was_on else max(self._interval, 20.0)):
            try:
                on = bool(self._settings.get("watch_on"))
                if not on and not was_on:
                    continue                                          # switched off: no disk work at all
                was_on = on
                self.scan_once()
            except Exception as e:  # noqa: BLE001
                log.get().warning("watch folder scan failed: %s", e)
