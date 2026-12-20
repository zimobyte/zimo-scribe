"""Zimo Scribe boot layer ("shell").

STABLE CODE: this file and zimo_updater.py live in the installed app and are never replaced by signed
overlays, so a bad overlay can always be rolled back automatically.

Components (signed packages from your update server) are unpacked to  <data>/components/<name>/<version>/
and activated here by putting them first on sys.path BEFORE the app imports anything:
  - "app"     : the zimo_scribe/ Python package and ui/ (new features and fixes without a new installer)
  - "yt-dlp"  : the download engine pack (fixes reach users within hours)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

# 2.0.0 = the Zimo Scribe shell. Older shells ("Clipscript" builds) keep their bundled copy and are told to install the new setup.
SHELL_VERSION = "2.0.0"


def data_dir() -> Path:
    env = os.environ.get("ZIMO_SCRIBE_DATA_DIR")
    if env:
        base = Path(env)
    elif os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "ZimoScribe"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")) / "ZimoScribe"
    base.mkdir(parents=True, exist_ok=True)
    return base


def components_dir() -> Path:
    return data_dir() / "components"


def vkey(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v or "0")) or (0,)


def read_json(p: Path, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def write_json(p: Path, obj) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)
    os.replace(tmp, p)


def current(name: str) -> dict | None:
    cur = read_json(components_dir() / name / "current.json")
    if cur and cur.get("version") and (components_dir() / name / cur["version"]).is_dir():
        return cur
    return None


def current_version(name: str) -> str | None:
    c = current(name)
    return c["version"] if c else None


def bad_versions(name: str) -> list[str]:
    return read_json(components_dir() / name / "bad.json", []) or []


def rollback(name: str, reason: str = "") -> str | None:
    """Mark the active version of a component as bad and go back to the previous one (or the bundled copy)."""
    cur = read_json(components_dir() / name / "current.json")
    if not cur:
        return None
    bad = bad_versions(name)
    if cur.get("version") and cur["version"] not in bad:
        bad.append(cur["version"])
    write_json(components_dir() / name / "bad.json", bad)
    prev = cur.get("previous")
    if prev and (components_dir() / name / prev).is_dir():
        write_json(components_dir() / name / "current.json",
                   {"version": prev, "status": "good", "boots": 0, "previous": None})
        _log(f"rolled back {name} {cur.get('version')} -> {prev} ({reason})")
        return prev
    try:
        (components_dir() / name / "current.json").unlink()
    except OSError:
        pass
    _log(f"rolled back {name} {cur.get('version')} -> bundled ({reason})")
    return None


def _log(msg: str) -> None:
    try:
        p = data_dir() / "logs"
        p.mkdir(parents=True, exist_ok=True)
        with open(p / "boot.log", "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except OSError:
        pass


import importlib.machinery as _m  # noqa: E402  (must be imported before the finder is installed)

_OVERLAY_DIRS: list = []


class _OverlayFinder:
    """Makes overlay folders win over copies bundled inside the frozen executable.
    (PyInstaller's own importer may otherwise find the bundled copy first.)"""

    def _tops(self):
        out = set()
        for d in _OVERLAY_DIRS:
            try:
                for e in os.scandir(d):
                    if e.is_dir() and not e.name.startswith((".", "_")) or e.name.endswith(".py"):
                        out.add(e.name[:-3] if e.name.endswith(".py") else e.name)
            except OSError:
                pass
        return out

    def find_spec(self, fullname, path=None, target=None):
        if not _OVERLAY_DIRS:
            return None
        if path is None:
            if fullname in self._tops():
                return _m.PathFinder.find_spec(fullname, list(_OVERLAY_DIRS))
            return None
        parent = sys.modules.get(fullname.rpartition(".")[0])
        origin = str(getattr(getattr(parent, "__spec__", None), "origin", "") or "")
        if origin and any(origin.startswith(d) for d in _OVERLAY_DIRS):
            return _m.PathFinder.find_spec(fullname, path)
        return None


def _install_finder() -> None:
    if not any(isinstance(f, _OverlayFinder) for f in sys.meta_path):
        sys.meta_path.insert(0, _OverlayFinder())


def activate_components() -> dict:
    """Call once at startup, BEFORE importing zimo_scribe or yt_dlp."""
    info: dict = {"active": {}, "rolled_back": []}
    _OVERLAY_DIRS.clear()
    if os.environ.get("ZIMO_SCRIBE_DEV") == "1":
        return info
    root = components_dir()
    if not root.is_dir():
        return info
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        name = d.name
        cur = read_json(d / "current.json")
        if not cur or not cur.get("version"):
            continue
        if cur.get("status") == "pending":
            if cur.get("boots", 0) >= 2:  # it failed to prove itself twice in a row
                info["rolled_back"].append(name)
                rollback(name, "failed to start twice")
                cur = read_json(d / "current.json")
                if not cur:
                    continue
            else:
                cur["boots"] = cur.get("boots", 0) + 1
                write_json(d / "current.json", cur)
        vdir = d / cur["version"]
        if not vdir.is_dir():
            continue
        meta = read_json(vdir / "component.json", {}) or {}
        if meta.get("requires_shell") and vkey(meta["requires_shell"]) > vkey(SHELL_VERSION):
            continue  # needs a newer installer; keep using the bundled copy
        for rel in meta.get("sys_path", ["."]):
            sys.path.insert(0, str(vdir / rel))
            _OVERLAY_DIRS.append(str(vdir / rel))
            _install_finder()
        for rel in meta.get("path", []):
            os.environ["PATH"] = str(vdir / rel) + os.pathsep + os.environ.get("PATH", "")
        if (vdir / "ui" / "index.html").exists():
            os.environ["ZIMO_SCRIBE_UI_DIR"] = str(vdir / "ui")
        info["active"][name] = cur["version"]
    return info


def mark_good() -> None:
    """Called once the interface has loaded successfully: pending components become trusted."""
    root = components_dir()
    if not root.is_dir():
        return
    for d in root.iterdir():
        cur = read_json(d / "current.json") if d.is_dir() else None
        if cur and cur.get("status") == "pending":
            cur.update(status="good", boots=0)
            write_json(d / "current.json", cur)
            prev = cur.get("previous")
            for old in d.iterdir():  # keep only the active and the previous version
                if old.is_dir() and old.name not in (cur["version"], prev):
                    shutil.rmtree(old, ignore_errors=True)
