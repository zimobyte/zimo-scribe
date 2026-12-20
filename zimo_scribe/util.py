"""Small helpers shared by every module."""
from __future__ import annotations

import json
import os
import re
import tempfile
import time
from pathlib import Path

URL_RE = re.compile(r"https?://[^\s<>\"'`]+", re.I)
RTL_LANGS = {"fa", "ar", "he", "ur", "ps", "sd", "yi", "ug", "ckb"}
_RESERVED = {"con", "prn", "aux", "nul", *{f"com{i}" for i in range(1, 10)}, *{f"lpt{i}" for i in range(1, 10)}}


def extract_urls(text: str) -> list[str]:
    out: list[str] = []
    for m in URL_RE.finditer(text or ""):
        u = m.group(0).rstrip(".,;)]}»”’")
        if u not in out:
            out.append(u)
    return out


def platform_of(url: str) -> str:
    u = (url or "").lower()
    for key, name in (("youtu", "youtube"), ("instagram.", "instagram"), ("tiktok.", "tiktok"),
                      ("twitter.com", "x"), ("x.com/", "x"), ("facebook.", "facebook"), ("fb.watch", "facebook"),
                      ("vimeo.", "vimeo"), ("soundcloud.", "soundcloud"), ("twitch.", "twitch")):
        if key in u:
            return name
    return "web"


def fmt_clock(sec: float) -> str:
    sec = max(0, int(sec))
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"


def fmt_stamp(t: float, comma: bool = True) -> str:
    ms_total = max(0, int(round(t * 1000)))
    h, r = divmod(ms_total, 3600000)
    m, r = divmod(r, 60000)
    s, ms = divmod(r, 1000)
    return f"{h:02}:{m:02}:{s:02}{',' if comma else '.'}{ms:03}"


def safe_name(s: str, maxlen: int = 80) -> str:
    s = re.sub(r'[\x00-\x1f\\/:*?"<>|]+', " ", s or "")
    s = re.sub(r"\s+", " ", s).strip(" .")
    s = s[:maxlen].strip(" .")
    if not s:
        s = "untitled"
    if s.lower() in _RESERVED:
        s += "_"
    return s


def human_bytes(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n} B"


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def atomic_write(path: Path, data) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data.encode("utf-8") if isinstance(data, str) else data)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_json(path: Path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path: Path, obj) -> None:
    atomic_write(path, json.dumps(obj, ensure_ascii=False, indent=2))


def vkey(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v or "0")) or (0,)
