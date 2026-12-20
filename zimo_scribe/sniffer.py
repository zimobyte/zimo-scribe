"""Last-resort downloader that needs no knowledge of the site: find the media address the page itself uses.

When every yt-dlp engine (and the newest official yt-dlp) fails, many pages still play their video from a plain
address that is visible to any browser: an .m3u8 playlist, an .mp4 file, an .mpd manifest, an audio file. Two steps:

  1. static scan  - download the page's HTML and look for such addresses (works for plenty of sites, needs no browser)
  2. live scan    - open the page in a hidden browser window (the same WebView2 the app uses), let its scripts run
                    for a few seconds and read the addresses the page really requested (performance entries,
                    <video>/<audio> elements, og:video meta tags)

The best candidate is then downloaded with ffmpeg (audio only, mono, small) with the page as Referer.
Protected (DRM) video is never decoded: if the only streams are encrypted, ffmpeg fails and the user sees the normal error.
"""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import urljoin, urlparse

from . import log
from .errors import Cancelled

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
_EXT = r"(?:m3u8|mpd|mp4|m4v|webm|mp3|m4a|aac|ogg|opus|wav)"
_PIECE = r"(?:[^\s\"'<>\\]|\\/|\\u0026)"          # a URL character, or the JSON escapes \/ and \u0026
_URL_RE = re.compile(r"https?:(?:\\?/){2}" + _PIECE + r"+?\." + _EXT + r"(?:\?" + _PIECE + r"*)?", re.I)
_REL_RE = re.compile(r"[\"'](/[^\s\"'<>\\]+?\." + _EXT + r"(?:\?[^\s\"'<>]*)?)[\"']", re.I)
_BAD = ("doubleclick", "googlesyndication", "adserver", "/ads/", "preroll", "sprite", "thumb", "preview", "trailer",
        "teaser", "poster", "favicon", "analytics", "pixel", "/beacon", "silence", "blank.")

# Runs inside the page (hidden window). Returns a JSON string with every media-looking address it can see.
COLLECT_JS = r"""
(function () {
  var out = [];
  function add(u) { if (u && typeof u === 'string' && !/^(blob|data):/i.test(u)) out.push(u); }
  try { performance.getEntriesByType('resource').forEach(function (e) { add(e.name); }); } catch (e) {}
  try { document.querySelectorAll('video,audio,source').forEach(function (v) { add(v.currentSrc); add(v.src); }); } catch (e) {}
  try { document.querySelectorAll('meta[property="og:video"],meta[property="og:video:url"],meta[property="og:audio"],meta[name="twitter:player:stream"]')
        .forEach(function (m) { add(m.content); }); } catch (e) {}
  try { document.querySelectorAll('script[type="application/ld+json"]').forEach(function (s) {
        var m = s.textContent.match(/"contentUrl"\s*:\s*"([^"]+)"/g) || [];
        m.forEach(function (x) { add(x.replace(/.*:\s*"/, '').replace(/"$/, '')); }); }); } catch (e) {}
  return JSON.stringify(out);
})()
"""


def _clean(u: str) -> str:
    return u.replace("\\/", "/").replace("\\u0026", "&").replace("&amp;", "&").strip()


def candidates_from_html(html: str, base: str) -> list[str]:
    found = [_clean(m.group(0)) for m in _URL_RE.finditer(html)]
    found += [urljoin(base, _clean(m.group(1))) for m in _REL_RE.finditer(html)]
    return found


def _ext(u: str) -> str:
    return Path(urlparse(u).path).suffix.lower().lstrip(".")


def rank(urls: list[str]) -> list[str]:
    """Best first. Segments, ads, thumbnails and blob: addresses are dropped; audio files and playlists win."""
    seen, scored = set(), []
    for u in urls:
        if not u or u in seen or not u.lower().startswith(("http://", "https://")):
            continue
        seen.add(u)
        low = u.lower()
        e = _ext(u)
        if e in ("ts", "m4s", "aac") and "m3u8" not in low:
            continue
        if any(b in low for b in _BAD):
            continue
        if e not in ("m3u8", "mpd", "mp4", "m4v", "webm", "mp3", "m4a", "ogg", "opus", "wav", "aac"):
            continue
        s = {"mp3": 40, "m4a": 40, "opus": 38, "ogg": 36, "wav": 30, "m3u8": 30, "mp4": 26, "m4v": 24, "webm": 24, "mpd": 18}.get(e, 10)
        if e == "m3u8" and any(k in low for k in ("master", "playlist", "index", "manifest")):
            s += 8
        if re.search(r"(?:^|[/_.-])(?:seg|frag|chunk|part)[-_]?\d+", low):
            s -= 40
        scored.append((s, -len(scored), u))
    scored.sort(reverse=True)
    return [u for _, _, u in scored]


def static_scan(page_url: str, proxy: str = "", timeout: int = 20) -> list[str]:
    handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy and not str(proxy).startswith("socks") else []
    req = urllib.request.Request(page_url, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
    with urllib.request.build_opener(*handlers).open(req, timeout=timeout) as r:
        html = r.read(4_000_000).decode("utf-8", "replace")
    return rank(candidates_from_html(html, page_url))


def live_scan(page_url: str, seconds: int = 14, cancel=None) -> list[str]:
    """Open the page in a hidden WebView2 window and read what it requested. Never raises; returns [] on any problem."""
    try:
        import webview
    except Exception:  # noqa: BLE001
        return []
    win = None
    try:
        win = webview.create_window("Zimo Scribe scan", page_url, hidden=True, width=1000, height=700)
        deadline = time.time() + seconds
        urls: list[str] = []
        while time.time() < deadline:
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            time.sleep(1.0)
            try:
                raw = win.evaluate_js(COLLECT_JS)
                urls = json.loads(raw) if raw else urls
            except Exception:  # noqa: BLE001
                continue
            if any(_ext(u) in ("m3u8", "mp3", "m4a", "mp4") for u in rank(urls)) and time.time() > deadline - seconds + 5:
                break
        return rank(urls)
    except Cancelled:
        raise
    except Exception as e:  # noqa: BLE001
        log.get().info("live scan failed: %s", e)
        return []
    finally:
        try:
            if win is not None:
                win.destroy()
        except Exception:  # noqa: BLE001
            pass


def _duration_from_log(text: str) -> float:
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", text)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def ffmpeg_fetch(media_url: str, page_url: str, folder: Path, ffmpeg: str, kbps: int, progress, cancel=None) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / "audio.mp3"
    out.unlink(missing_ok=True)
    headers = f"Referer: {page_url}\r\nUser-Agent: {UA}\r\n"
    # only network protocols: a playlist from a web page must never be able to make ffmpeg read files on this PC
    cmd = [ffmpeg, "-y", "-nostdin", "-v", "error", "-protocol_whitelist", "http,https,tls,tcp,crypto",
           "-headers", headers, "-i", media_url, "-vn", "-ac", "1",
           "-b:a", f"{kbps}k", "-progress", "pipe:1", "-nostats", str(out)]
    with tempfile.TemporaryFile() as errf:
        flags = 0x08000000 if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errf, text=True, creationflags=flags)
        total = [0.0]

        def watch():
            for line in p.stdout:                    # type: ignore[union-attr]
                if line.startswith("out_time_ms="):
                    try:
                        sec = int(line.split("=")[1]) / 1_000_000
                    except ValueError:
                        continue
                    if total[0]:
                        progress(min(0.99, sec / total[0]), None)
        t = threading.Thread(target=watch, daemon=True)
        t.start()
        try:
            while p.poll() is None:
                if cancel is not None and cancel.is_set():
                    p.kill()
                    raise Cancelled()
                if not total[0]:
                    errf.seek(0)
                    total[0] = _duration_from_log(errf.read().decode("utf-8", "replace"))
                time.sleep(0.4)
        finally:
            if p.poll() is None:
                p.kill()
        t.join(2)
        errf.seek(0)
        err = errf.read().decode("utf-8", "replace")[-300:]
    if p.returncode != 0 or not out.exists() or out.stat().st_size < 2000:
        out.unlink(missing_ok=True)
        raise RuntimeError("The stream could not be saved: " + (err.strip() or "ffmpeg failed"))
    progress(1.0, 0)
    return out


def fetch(page_url: str, folder: Path, settings, progress, ffmpeg: str, cancel=None, live=True) -> Path:
    """Public entry: try the static scan, then the live scan; try the best few candidates with ffmpeg."""
    if not str(page_url).lower().startswith(("http://", "https://")):
        raise RuntimeError("Only web links can be scanned.")
    proxy = settings.get("proxy") or ""
    kbps = int(settings.get("audio_kbps") or 64)
    tried: list[str] = []
    errors: list[str] = []
    stages = [("static", lambda: static_scan(page_url, proxy))]
    if live:
        stages.append(("live", lambda: live_scan(page_url, cancel=cancel)))
    for name, scan in stages:
        try:
            cands = [u for u in scan() if u not in tried][:4]
        except Cancelled:
            raise
        except Exception as e:  # noqa: BLE001
            errors.append(f"{name} scan: {str(e)[:100]}")
            continue
        log.get().info("%s scan found %d candidate(s)", name, len(cands))
        for u in cands:
            tried.append(u)
            try:
                return ffmpeg_fetch(u, page_url, folder, ffmpeg, kbps, progress, cancel)
            except Cancelled:
                raise
            except Exception as e:  # noqa: BLE001
                errors.append(str(e)[:120])
    raise RuntimeError("No playable media address was found on the page. " + " | ".join(errors)[:300])
