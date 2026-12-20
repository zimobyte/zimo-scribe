"""Files handed to the running app from outside: the right-click menu in Explorer, 'Open with', a second launch.

A second copy of the program never opens a second window. It drops a small note in this folder and quits; the
running copy picks the note up within a second and puts the files into the queue."""
from __future__ import annotations

import json
import os
import itertools
import time
import uuid
from pathlib import Path

from . import paths
from .watcher import MEDIA_EXTS


_COUNTER = itertools.count()


def _dir(base: Path | None = None) -> Path:
    d = Path(base) if base else paths.data_dir() / "inbox"
    d.mkdir(parents=True, exist_ok=True)
    return d


def drop(files: list[str], base: Path | None = None) -> int:
    """Leave a note for the running app. Returns how many files were passed on."""
    good = [str(Path(f).resolve()) for f in files if f and Path(f).is_file()]
    if not good:
        return 0
    d = _dir(base)
    name = f"{time.time_ns():020d}-{next(_COUNTER):06d}-{os.getpid()}-{uuid.uuid4().hex[:6]}"   # sorts oldest first, even within one clock tick
    tmp = d / (name + ".tmp")
    tmp.write_text(json.dumps({"files": good}), encoding="utf-8")
    tmp.replace(d / (name + ".json"))                       # appears complete or not at all
    return len(good)


def take(base: Path | None = None, only_media: bool = True) -> list[str]:
    """All files waiting in the inbox (oldest first); the notes are removed. Notes older than a day are ignored."""
    d = _dir(base)
    out: list[str] = []
    for f in sorted(d.glob("*.json")):
        try:
            if time.time() - f.stat().st_mtime < 86400:
                for p in json.loads(f.read_text(encoding="utf-8")).get("files", []):
                    if isinstance(p, str) and Path(p).is_file() and (not only_media or Path(p).suffix.lower() in MEDIA_EXTS) and p not in out:
                        out.append(p)
        except (OSError, ValueError):
            pass
        try:
            f.unlink()
        except OSError:
            pass
    return out
