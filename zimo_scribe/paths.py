"""Where things live on disk."""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "Zimo Scribe"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def bundle_dir() -> Path:
    """Folder that holds bundled resources (ui, assets, bin)."""
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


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


def ui_dir() -> Path:
    env = os.environ.get("ZIMO_SCRIBE_UI_DIR")
    if env and (Path(env) / "index.html").exists():
        return Path(env)
    return bundle_dir() / "ui"


def default_output_dir() -> Path:
    env = os.environ.get("ZIMO_SCRIBE_OUT_DIR")
    if env:
        return Path(env)
    return Path.home() / "Documents" / APP_NAME


def bin_dirs() -> list[Path]:
    return [bundle_dir() / "bin"]


def logs_dir() -> Path:
    d = data_dir() / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d
