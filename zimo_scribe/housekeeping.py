"""Quiet tidying so the app stays light after weeks of running.

Everything here is safe to run at any time: it only removes leftovers (half-finished downloads, old raw recordings,
notes nobody picked up, old engine versions) and never touches transcripts, settings or models."""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from . import log, paths

DAY = 86400


def _old(p: Path, seconds: float) -> bool:
    try:
        return p.stat().st_mtime < time.time() - seconds
    except OSError:
        return False


def sweep_folder(folder: Path, days: float, pattern: str = "*") -> int:
    """Delete plain files older than `days` in one folder (not recursive). Returns how many were removed."""
    n = 0
    try:
        for f in Path(folder).glob(pattern):
            if f.is_file() and _old(f, days * DAY):
                try:
                    f.unlink()
                    n += 1
                except OSError:
                    pass
    except OSError:
        pass
    return n


def sweep_work_dirs(library_root: Path, hours: float = 12) -> int:
    """Leftover `_work` folders (a crash or power cut in the middle of a download) inside library items."""
    n = 0
    try:
        for item in Path(library_root).iterdir():
            w = item / "_work"
            if w.is_dir() and _old(w, hours * 3600):
                shutil.rmtree(w, ignore_errors=True)
                n += 1
    except OSError:
        pass
    return n


def trim_old_engines(root: Path, keep: int = 2) -> int:
    """Old yt-dlp versions in <components>/yt-dlp/<version>/: keep the newest few (the active one is always kept)."""
    n = 0
    try:
        root = Path(root)
        active = ""
        cur = root / "current.json"
        if cur.exists():
            import json
            active = str(json.loads(cur.read_text(encoding="utf-8")).get("version", ""))
        dirs = sorted((d for d in root.iterdir() if d.is_dir()), key=lambda d: d.stat().st_mtime, reverse=True)
        for d in dirs[keep:]:
            if d.name != active:
                shutil.rmtree(d, ignore_errors=True)
                n += 1
    except (OSError, ValueError):
        pass
    return n


def run(library_root: Path | None = None) -> dict:
    """One tidy-up pass. Never raises."""
    out = {"files": 0, "work": 0, "engines": 0}
    try:
        data = paths.data_dir()
        out["files"] += sweep_folder(data / "recordings", 14, "Recording *")
        out["files"] += sweep_folder(data / "phone", 14)
        out["files"] += sweep_folder(data / "inbox", 2)
        out["files"] += sweep_folder(data / "dictation", 1)
        if library_root:
            out["work"] = sweep_work_dirs(library_root)
        out["engines"] = trim_old_engines(data / "components" / "yt-dlp")
    except Exception as e:  # noqa: BLE001
        log.get().info("housekeeping skipped: %s", e)
    if any(out.values()):
        log.get().info("housekeeping removed %s", out)
    return out
