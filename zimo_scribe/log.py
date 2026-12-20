"""File logging with rotation, plus a tail helper for the Diagnostics screen."""
from __future__ import annotations

import logging
import logging.handlers
import sys
import threading

from . import paths

_ready = False


def setup() -> logging.Logger:
    global _ready
    log = logging.getLogger("zimo_scribe")
    if _ready:
        return log
    log.setLevel(logging.INFO)
    try:
        h = logging.handlers.RotatingFileHandler(paths.logs_dir() / "app.log", maxBytes=1_000_000,
                                                 backupCount=3, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(h)
    except Exception:
        pass
    if not getattr(sys, "frozen", False):
        sh = logging.StreamHandler()
        sh.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
        log.addHandler(sh)

    def hook(exc_type, exc, tb):
        log.error("Unhandled exception", exc_info=(exc_type, exc, tb))

    sys.excepthook = hook

    def thook(args):
        log.error("Unhandled thread exception", exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

    threading.excepthook = thook
    _ready = True
    return log


def get() -> logging.Logger:
    return setup()


def tail(lines: int = 200) -> str:
    p = paths.logs_dir() / "app.log"
    try:
        data = p.read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(data[-lines:])
    except Exception:
        return ""
