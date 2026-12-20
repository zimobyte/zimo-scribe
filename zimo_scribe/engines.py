"""Download engines: several yt-dlp configurations tried in order, plus caption fetching.

Add your own tools (for example the ones from your download bot) in EXTRA_FETCHERS at the bottom:
each is a function  fetch(url, folder, progress, cancel) -> Path  that returns an audio/video file.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import urllib.request
from pathlib import Path

from . import formats, log, paths
from .errors import CATALOG, Cancelled, FriendlyError, classify_code

# Order matters: the first engine that works is used. The signed update manifest may replace this list.
DEFAULT_ENGINES: list[dict] = [
    {"name": "Standard", "opts": {}},
    {"name": "TV client", "opts": {"extractor_args": {"youtube": {"player_client": ["tv", "web_safari"]}}}},
    {"name": "Mobile web", "opts": {"extractor_args": {"youtube": {"player_client": ["mweb"]}}}},
    {"name": "Android VR", "opts": {"extractor_args": {"youtube": {"player_client": ["android_vr"]}}}},
    {"name": "iOS client", "opts": {"extractor_args": {"youtube": {"player_client": ["ios"]}}}},
    {"name": "Embedded player", "opts": {"extractor_args": {"youtube": {"player_client": ["web_embedded", "tv_simply"]}}}},
    {"name": "Creator web", "opts": {"extractor_args": {"youtube": {"player_client": ["web_creator"]}}}},
    {"name": "Other countries", "opts": {"geo_bypass": True}},
]
ALLOWED_OPT_KEYS = {"extractor_args", "format", "format_sort", "geo_bypass", "geo_bypass_country"}

# Plug-in point for extra download tools. Each item: (name, function).
EXTRA_FETCHERS: list[tuple[str, object]] = []

_remote: list[dict] | None = None
_mod = None
_stamp = None


def set_remote_engines(lst) -> None:
    """Accept an engine list from the signed manifest (validated and filtered)."""
    global _remote
    clean = []
    for e in lst or []:
        if isinstance(e, dict) and isinstance(e.get("name"), str) and isinstance(e.get("opts", {}), dict):
            clean.append({"name": e["name"][:40], "opts": {k: v for k, v in e["opts"].items() if k in ALLOWED_OPT_KEYS}})
    _remote = clean or None


def engines() -> list[dict]:
    return _remote or DEFAULT_ENGINES


# ---------- yt-dlp loading (supports hot-swapping a newer signed engine pack) ----------
def _pack_info():
    cur = paths.data_dir() / "components" / "yt-dlp" / "current.json"
    try:
        data = json.loads(cur.read_text(encoding="utf-8"))
        root = cur.parent / data["version"]
        return (root if root.is_dir() else None), cur.stat().st_mtime
    except Exception:  # noqa: BLE001
        return None, 0


def yt():
    global _mod, _stamp
    root, stamp = _pack_info()
    if _mod is None or stamp != _stamp:
        if root is not None and str(root) not in sys.path:
            sys.path.insert(0, str(root))
        if _mod is not None:
            for name in [m for m in sys.modules if m.split(".")[0] in ("yt_dlp", "yt_dlp_ejs")]:
                del sys.modules[name]
        try:
            import yt_dlp
        except Exception:  # noqa: BLE001
            if root is None:
                raise
            log.get().info("the newer yt-dlp could not be loaded; going back to the bundled one")
            try:
                import zimo_boot
                zimo_boot.rollback("yt-dlp", "import failed")
            except Exception:  # noqa: BLE001
                pass
            for name in [m for m in sys.modules if m.split(".")[0] in ("yt_dlp", "yt_dlp_ejs")]:
                del sys.modules[name]
            if str(root) in sys.path:
                sys.path.remove(str(root))
            try:
                import zimo_boot as _zb
                if str(root) in _zb._OVERLAY_DIRS:  # noqa: SLF001
                    _zb._OVERLAY_DIRS.remove(str(root))  # noqa: SLF001
            except Exception:  # noqa: BLE001
                pass
            import yt_dlp
            stamp = 0
        _mod, _stamp = yt_dlp, stamp
        log.get().info("yt-dlp %s loaded from %s", version(), getattr(yt_dlp, "__file__", "?"))
    return _mod


def version() -> str:
    try:
        from yt_dlp.version import __version__
        return __version__
    except Exception:  # noqa: BLE001
        return "unknown"


def ffmpeg_path() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return shutil.which("ffmpeg") or "ffmpeg"


def find_deno() -> str:
    names = ["deno.exe", "deno"] if os.name == "nt" else ["deno"]
    for d in paths.bin_dirs():
        for n in names:
            if (d / n).is_file():
                return str(d / n)
    return shutil.which("deno") or ""


def _js_opts() -> dict:
    """YouTube needs a JavaScript runtime; we bundle Deno and tell yt-dlp where it is."""
    try:
        deno = find_deno()
        args = ["--js-runtimes", f"deno:{deno}" if deno else "deno"]
        po = yt().parse_options(args)
        d = po[3] if isinstance(po, tuple) else po.ydl_opts
        return {k: d[k] for k in ("js_runtimes", "remote_components") if k in d}
    except Exception as e:  # noqa: BLE001
        log.get().info("JS runtime options not applied: %s", e)
        return {}


def base_opts(settings, extra: dict | None = None) -> dict:
    o = {"quiet": True, "no_warnings": True, "noplaylist": True, "retries": 3, "fragment_retries": 3,
         "socket_timeout": 25, "ffmpeg_location": ffmpeg_path(), "no_color": True}
    proxy = settings.get("proxy")
    if proxy:
        o["proxy"] = proxy
    cf = settings.get("cookies_file")
    if cf and Path(cf).is_file():
        o["cookiefile"] = cf
    elif settings.get("cookies_browser"):
        o["cookiesfrombrowser"] = (settings.get("cookies_browser"),)
    o.update(_js_opts())
    o.update(extra or {})
    return o


def _check(cancel) -> None:
    if cancel is not None and cancel.is_set():
        raise Cancelled()


def _summarize(errs: list[tuple[str, Exception]]) -> FriendlyError:
    codes = [classify_code(e) for _, e in errs]
    details = " | ".join(f"{n}: {str(e)[:220]}" for n, e in errs)
    non_generic = [c for c in codes if c not in ("unknown", "forbidden", "engines_failed")]
    if non_generic and len(set(non_generic)) == 1:
        return FriendlyError(non_generic[0], details=details)
    for c in ("yt_bot", "signin", "network"):
        if c in codes:
            return FriendlyError(c, details=details)
    return FriendlyError("engines_failed", details=details)


def _ordered(first_name: str | None) -> list[dict]:
    engs = list(engines())
    if first_name:
        engs.sort(key=lambda e: 0 if e["name"] == first_name else 1)
    return engs


# errors that a newer yt-dlp can plausibly fix (not "private", "removed", "no internet" ...)
REFRESH_CODES = {"yt_bot", "unknown", "forbidden", "engines_failed", "unsupported_url"}


def refresh_downloader(settings, force: bool = False, nightly: bool = False) -> dict:
    """Fetch the newest official yt-dlp (see enginefetch.py) and load it. Never raises."""
    from . import enginefetch
    try:
        if not force and not enginefetch.due():
            return {"ok": True, "installed": False, "message": "tried recently", "from": version(), "to": ""}
        try:
            import zimo_boot
            bad = zimo_boot.bad_versions("yt-dlp")
        except Exception:  # noqa: BLE001
            bad = []
        res = enginefetch.refresh(version(), settings.get("proxy") or "", bad, nightly=nightly)
        if res.get("installed"):
            yt()                                   # load the new copy now
            res["to"] = version()
        return res
    except Exception as e:  # noqa: BLE001
        log.get().info("downloader refresh failed: %s", e)
        return {"ok": False, "installed": False, "from": "", "to": "", "message": str(e)[:200]}


def _run_engines(settings, first_name, say, cancel, fn, _healed=False):
    """Try each engine; stop early on errors that another engine cannot fix.
    If every engine fails in a way a newer yt-dlp might fix, fetch the newest official one and try once more."""
    errs: list[tuple[str, Exception]] = []
    engs = _ordered(first_name)
    for i, eng in enumerate(engs, 1):
        _check(cancel)
        if say:
            say(eng["name"], i, len(engs))
        try:
            return fn(eng, base_opts(settings, eng["opts"])), eng
        except Cancelled:
            raise
        except Exception as e:  # noqa: BLE001
            if cancel is not None and cancel.is_set():
                raise Cancelled() from e
            log.get().info("engine %s failed: %s", eng["name"], str(e)[:300])
            errs.append((eng["name"], e))
            code = classify_code(e)
            if code == "unsupported_url":
                break        # the YouTube-specific engines cannot help; a newer yt-dlp might (below)
            if CATALOG.get(code, {}).get("permanent"):
                raise
    if not _healed and settings.get("auto_refresh_downloader", True) \
            and any(classify_code(e) in REFRESH_CODES for _, e in errs) \
            and not all(classify_code(e) == "network" for _, e in errs):
        if say:
            say("the newest official downloader", 0, 0)
        res = refresh_downloader(settings, nightly=True)   # stable first; the nightly channel only if stable is not newer
        if res.get("installed"):
            _check(cancel)
            return _run_engines(settings, first_name, say, cancel, fn, _healed=True)
    raise _summarize(errs)


# ---------- public API ----------
def extract_info(url: str, settings, say=None, cancel=None):
    def go(eng, opts):
        with yt().YoutubeDL(opts) as y:
            info = y.extract_info(url, download=False)
        if not info:
            raise RuntimeError("The site returned no information.")
        return info

    return _run_engines(settings, None, say, cancel, go)


def inspect(url: str, settings, cancel=None) -> dict:
    """Is this link one video or a playlist? (flat, fast)"""
    yt_dlp = yt()
    opts = base_opts(settings, {"extract_flat": "in_playlist", "noplaylist": False, "playlistend": 200})
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(url, download=False)
    if not info:
        raise RuntimeError("The site returned no information.")
    if info.get("_type") == "playlist" and info.get("entries"):
        items = []
        for e in info["entries"]:
            if not e:
                continue
            u = e.get("url") or e.get("webpage_url")
            if u and not u.startswith("http") and e.get("id"):
                u = f"https://www.youtube.com/watch?v={e['id']}"
            if u:
                items.append({"url": u, "title": e.get("title") or u, "duration": e.get("duration")})
        return {"kind": "playlist", "title": info.get("title") or "Playlist", "items": items}
    return {"kind": "video", "title": info.get("title") or url, "duration": info.get("duration")}


_MEDIA_EXT = (".mp3", ".m4a", ".aac", ".wav", ".ogg", ".opus", ".flac", ".mp4", ".m4v", ".mov", ".webm", ".mkv",
              ".avi", ".mpeg", ".mpg", ".3gp", ".wma")


def direct_media(url: str, folder: Path, settings, progress, cancel=None) -> Path:
    """Last-resort tool that needs no video-site knowledge: a link that IS an audio or video file
    (podcast feeds, files on a web server...). Plain HTTP download with progress."""
    from urllib.parse import urlparse
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.netloc:
        raise RuntimeError("Not a web link.")
    proxy = settings.get("proxy")
    handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy and not str(proxy).startswith("socks") else []
    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 ZimoScribe"})
    ext = Path(u.path).suffix.lower()
    with opener.open(req, timeout=30) as r:
        ctype = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ext not in _MEDIA_EXT and not ctype.startswith(("audio/", "video/")):
            raise RuntimeError("The link is a web page, not a media file.")
        if ext not in _MEDIA_EXT:
            ext = {"audio/mpeg": ".mp3", "audio/mp4": ".m4a", "audio/x-m4a": ".m4a", "audio/wav": ".wav",
                   "audio/ogg": ".ogg", "video/mp4": ".mp4", "video/webm": ".webm"}.get(ctype, ".mp4")
        total = int(r.headers.get("Content-Length") or 0)
        folder.mkdir(parents=True, exist_ok=True)
        out = folder / ("audio" + ext)
        done = 0
        with open(out, "wb") as f:
            while True:
                _check(cancel)
                chunk = r.read(1 << 18)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if total:
                    progress(min(0.99, done / total), None)
    if done < 1000:
        out.unlink(missing_ok=True)
        raise RuntimeError("The file was empty.")
    progress(1.0, 0)
    return out


def download_audio(url: str, folder: Path, settings, first_engine: str | None, progress, say=None, cancel=None) -> Path:
    kbps = int(settings.get("audio_kbps") or 64)
    folder.mkdir(parents=True, exist_ok=True)

    def hook(d):
        _check(cancel)
        if d.get("status") == "downloading":
            tot = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            if tot:
                progress(min(0.99, d.get("downloaded_bytes", 0) / tot), d.get("eta"))
        elif d.get("status") == "finished":
            progress(1.0, 0)

    def go(eng, opts):
        for old in folder.glob("audio.*"):
            old.unlink(missing_ok=True)
        opts = dict(opts, format="bestaudio/best", outtmpl=str(folder / "audio.%(ext)s"), progress_hooks=[hook],
                    postprocessors=[{"key": "FFmpegExtractAudio", "preferredcodec": "mp3",
                                     "preferredquality": str(kbps)}],
                    postprocessor_args={"extractaudio": ["-ac", "1"]})
        with yt().YoutubeDL(opts) as y:
            y.download([url])
        out = folder / "audio.mp3"
        if not out.exists():
            cands = sorted(folder.glob("audio.*"))
            if not cands:
                raise RuntimeError("Download finished but no audio file was produced.")
            out = cands[0]
        return out

    try:
        path, _ = _run_engines(settings, first_engine, say, cancel, go)
        return path
    except Cancelled:
        raise
    except Exception as first:  # noqa: BLE001
        if isinstance(first, FriendlyError) and CATALOG.get(first.code, {}).get("permanent"):
            raise                       # private / removed / no disk space: no other tool can fix that
        # yt-dlp engines are exhausted: a direct media link, then a page scan, then any registered extra tools
        try:
            if say:
                say("direct file download", 0, 0)
            return direct_media(url, folder, settings, progress, cancel)
        except Cancelled:
            raise
        except Exception as e:  # noqa: BLE001
            log.get().info("direct download not applicable: %s", e)
        if settings.get("page_sniffer", True):
            try:
                if say:
                    say("page scan", 0, 0)
                from . import sniffer
                return sniffer.fetch(url, folder, settings, progress, ffmpeg_path(), cancel)
            except Cancelled:
                raise
            except Exception as e:  # noqa: BLE001
                log.get().info("page scan found nothing: %s", e)
        for name, fetch in EXTRA_FETCHERS:
            try:
                if say:
                    say(name, 0, 0)
                return fetch(url, folder, progress, cancel)
            except Cancelled:
                raise
            except Exception as e:  # noqa: BLE001
                log.get().info("extra engine %s failed: %s", name, e)
        raise first


def pick_caption(info: dict, lang: str, allow_auto: bool):
    """Choose a caption track in the spoken language. Returns (key, 'manual'|'auto') or None."""
    subs = {k: v for k, v in (info.get("subtitles") or {}).items() if k != "live_chat" and v}
    autos = {k: v for k, v in (info.get("automatic_captions") or {}).items() if v}
    vlang = (info.get("language") or "").split("-")[0].lower()
    want = (lang or "").split("-")[0].lower()
    if want == "auto":
        want = ""
    target = want or vlang

    def find(d, code):
        for k in d:
            if k.lower() == code or k.lower().split("-")[0] == code:
                return k
        return None

    if subs:
        if target and find(subs, target):
            return find(subs, target), "manual"
        if not target and len(subs) == 1:
            return next(iter(subs)), "manual"
    if allow_auto and autos:
        for k in autos:  # original-language track, e.g. "en-orig"
            if k.endswith("-orig") and (not target or k.lower().startswith(target)):
                return k, "auto"
        if target and find(autos, target):
            return find(autos, target), "auto"
    return None


def fetch_captions(url: str, key: str, kind: str, workdir: Path, settings, first_engine, say=None, cancel=None):
    workdir.mkdir(parents=True, exist_ok=True)

    def go(eng, opts):
        for old in workdir.glob("cap.*"):
            old.unlink(missing_ok=True)
        opts = dict(opts, skip_download=True, writesubtitles=(kind == "manual"), writeautomaticsub=(kind == "auto"),
                    subtitleslangs=[key], subtitlesformat="json3/vtt/best", outtmpl=str(workdir / "cap.%(ext)s"))
        with yt().YoutubeDL(opts) as y:
            y.download([url])
        files = [p for p in workdir.glob("cap.*") if p.suffix.lower() in (".json3", ".vtt", ".srt")]
        if not files:
            raise RuntimeError("No caption file was produced.")
        files.sort(key=lambda p: {".json3": 0, ".vtt": 1, ".srt": 2}[p.suffix.lower()])
        segs = formats.merge_for_reading(formats.parse_any(files[0]))
        if len(segs) < 3:
            raise RuntimeError("Captions were empty.")
        return segs

    segs, _ = _run_engines(settings, first_engine, say, cancel, go)
    return segs


def download_thumbnail(info: dict, folder: Path, settings) -> str:
    url = info.get("thumbnail")
    if not url:
        return ""
    ext = ".jpg"
    for e in (".webp", ".png", ".jpg", ".jpeg"):
        if e in url.lower().split("?")[0]:
            ext = e
            break
    try:
        proxy = settings.get("proxy")
        handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
        opener = urllib.request.build_opener(*handlers)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 ZimoScribe"})
        with opener.open(req, timeout=15) as r:
            data = r.read(3_000_000)
        name = "thumbnail" + ext
        (folder / name).write_bytes(data)
        return name
    except Exception as e:  # noqa: BLE001
        log.get().info("thumbnail failed: %s", e)
        return ""
