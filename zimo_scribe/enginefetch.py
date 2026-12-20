"""Self-healing downloader: fetch the newest OFFICIAL yt-dlp when the bundled one stops working.

Video sites change all the time and yt-dlp ships fixes within hours. This is the safety net that keeps users from
getting stuck even if they never update Zimo Scribe and even if your own update server is down:

  1. PyPI (pypi.org, the official Python package index): the pure-Python wheel, checked against the SHA-256
     that PyPI publishes for that exact file.
  2. GitHub (yt-dlp's own release page): the single-file release, checked against the SHA2-256SUMS file
     published in the same release.
  3. Only when a download really failed AND the stable release is not newer than what we already have: the official
     NIGHTLY channel (github.com/yt-dlp/yt-dlp-nightly-builds), which gets site fixes days before a stable release.
     Same checksum rule as above.

The files are unpacked into the same place the signed engine packs use (<data>/components/yt-dlp/<version>/), so the
existing start-up code loads them and the existing rollback code removes them again if they ever fail to start.
Only the standard library is used. Nothing here runs unless a download really failed (or the user presses the button).
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import time
import urllib.request
import zipfile
from pathlib import Path

from . import log, paths

PYPI_JSON = "https://pypi.org/pypi/{}/json"
GITHUB_LATEST = "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest"
NIGHTLY_LATEST = "https://api.github.com/repos/yt-dlp/yt-dlp-nightly-builds/releases/latest"
ALLOWED_TOP = ("yt_dlp", "yt_dlp_ejs")
MAX_DOWNLOAD = 80_000_000
COOLDOWN_SECONDS = 6 * 3600          # automatic attempts at most every 6 hours


class RefreshError(Exception):
    pass


_VERSION_RE = re.compile(r"^\d{4}\.\d{1,2}\.\d{1,2}(\.\d{1,6})?$")


def valid_version(v: str) -> bool:
    """The version string comes from the internet and becomes a folder name: only plain yt-dlp dates are accepted."""
    return bool(isinstance(v, str) and _VERSION_RE.match(v))


def vkey(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v or "0")) or (0,)


def _opener(proxy: str = ""):
    handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy and not proxy.startswith("socks") else []
    return urllib.request.build_opener(*handlers)


def _get(url: str, proxy: str = "", timeout: int = 40, limit: int = MAX_DOWNLOAD) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "ZimoScribe-downloader-refresh", "Accept": "*/*"})
    with _opener(proxy).open(req, timeout=timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise RefreshError("The download is larger than expected.")
    return data


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------- sources
def _pypi_wheel(name: str, version: str | None, proxy: str) -> dict:
    url = PYPI_JSON.format(name) if not version else f"https://pypi.org/pypi/{name}/{version}/json"
    data = json.loads(_get(url, proxy, limit=4_000_000))
    for f in data.get("urls") or []:
        fn = f.get("filename", "")
        if f.get("packagetype") == "bdist_wheel" and fn.endswith("-py3-none-any.whl") and f.get("digests", {}).get("sha256"):
            return {"version": data["info"]["version"], "url": f["url"], "sha256": f["digests"]["sha256"].lower(),
                    "requires": data["info"].get("requires_dist") or []}
    raise RefreshError(f"No usable wheel for {name} on PyPI.")


def _from_pypi(proxy: str) -> dict:
    main = _pypi_wheel("yt-dlp", None, proxy)
    blobs = []
    wheel = _get(main["url"], proxy)
    if _sha256(wheel) != main["sha256"]:
        raise RefreshError("The downloaded yt-dlp does not match PyPI's checksum.")
    blobs.append(wheel)
    # newer yt-dlp versions need a matching "ejs" helper (YouTube JavaScript challenges): fetch it the same way
    for req in main["requires"]:
        m = re.match(r"\s*yt[-_]dlp[-_]ejs\s*(?:==|~=|>=)\s*([0-9][0-9.]*)", req or "", re.I)
        if m and "extra ==" not in req:
            ej = _pypi_wheel("yt-dlp-ejs", m.group(1), proxy)
            ew = _get(ej["url"], proxy)
            if _sha256(ew) != ej["sha256"]:
                raise RefreshError("The downloaded yt-dlp-ejs does not match PyPI's checksum.")
            blobs.append(ew)
            break
    return {"version": main["version"], "blobs": blobs, "source": "PyPI"}


def _from_github(proxy: str, url: str = GITHUB_LATEST, label: str = "GitHub") -> dict:
    rel = json.loads(_get(url, proxy, limit=2_000_000))
    assets = {a.get("name"): a.get("browser_download_url") for a in rel.get("assets") or []}
    if "yt-dlp" not in assets or "SHA2-256SUMS" not in assets:
        raise RefreshError("The GitHub release has no single-file build or checksum list.")
    sums = _get(assets["SHA2-256SUMS"], proxy, limit=200_000).decode("utf-8", "replace")
    want = ""
    for line in sums.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].lstrip("*") == "yt-dlp":
            want = parts[0].lower()
    blob = _get(assets["yt-dlp"], proxy)
    if not want or _sha256(blob) != want:
        raise RefreshError("The downloaded yt-dlp does not match the release checksum.")
    version = str(rel.get("tag_name") or "").lstrip("v")
    return {"version": version, "blobs": [blob], "source": label}


def _from_nightly(proxy: str) -> dict:
    return _from_github(proxy, NIGHTLY_LATEST, "GitHub nightly")


# ---------------------------------------------------------------- unpack and install
def _safe_extract(blob: bytes, dest: Path) -> int:
    """Unpack only the yt_dlp / yt_dlp_ejs packages. Refuses anything that could escape the folder."""
    n = 0
    base = dest.resolve()
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            if info.is_dir() or name.startswith("/") or ".." in name.split("/") or ":" in name.split("/")[0]:
                continue
            if name.split("/")[0] not in ALLOWED_TOP or name.endswith((".pyc",)):
                continue
            target = (dest / name).resolve()
            if base not in target.parents:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
            n += 1
    return n


def _install(version: str, blobs: list[bytes], source: str) -> Path:
    root = paths.data_dir() / "components" / "yt-dlp"
    root.mkdir(parents=True, exist_ok=True)
    tmp, target = root / f".tmp-{version}", root / version
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    try:
        total = sum(_safe_extract(b, tmp) for b in blobs)
        ver_file = tmp / "yt_dlp" / "version.py"
        if total < 50 or not (tmp / "yt_dlp" / "__init__.py").is_file() or not ver_file.is_file() \
                or version not in ver_file.read_text(encoding="utf-8", errors="replace"):
            raise RefreshError("The downloaded package is not a valid yt-dlp.")
        (tmp / "component.json").write_text(json.dumps({
            "name": "yt-dlp", "version": version, "sys_path": ["."], "source": f"official ({source})"}), encoding="utf-8")
        shutil.rmtree(target, ignore_errors=True)
        os.replace(tmp, target)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    cur_file = root / "current.json"
    try:
        cur = json.loads(cur_file.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        cur = {}
    prev = cur.get("version") if cur.get("version") != version else cur.get("previous")
    fd = root / "current.json.tmp"
    fd.write_text(json.dumps({"version": version, "status": "good", "boots": 0, "previous": prev}), encoding="utf-8")
    os.replace(fd, cur_file)
    # the running program must see the new folder first (the frozen app's own importer would otherwise win)
    try:
        import zimo_boot
        if str(target) not in zimo_boot._OVERLAY_DIRS:  # noqa: SLF001
            zimo_boot._OVERLAY_DIRS.append(str(target))  # noqa: SLF001
        zimo_boot._install_finder()  # noqa: SLF001
    except Exception as e:  # noqa: BLE001
        log.get().info("overlay registration skipped: %s", e)
    return target


# ---------------------------------------------------------------- public
def _state_file() -> Path:
    return paths.data_dir() / "downloader-refresh.json"


def _last_attempt() -> float:
    try:
        return float(json.loads(_state_file().read_text(encoding="utf-8")).get("t", 0))
    except Exception:  # noqa: BLE001
        return 0.0


def _stamp() -> None:
    try:
        _state_file().write_text(json.dumps({"t": time.time()}), encoding="utf-8")
    except OSError:
        pass


def due() -> bool:
    return time.time() - _last_attempt() >= COOLDOWN_SECONDS


def refresh(current_version: str, proxy: str = "", bad: list[str] | None = None, nightly: bool = False) -> dict:
    """Fetch and install a NEWER official yt-dlp. Returns
    {"ok": bool, "installed": bool, "from": str, "to": str, "source": str, "message": str}.
    nightly=True adds the official nightly channel as a last source (used only when a download really failed)."""
    _stamp()
    errors: list[str] = []
    newest_seen = ""
    sources = [_from_pypi, _from_github] + ([_from_nightly] if nightly else [])
    for fetch in sources:
        try:
            got = fetch(proxy)
        except Exception as e:  # noqa: BLE001
            log.get().info("downloader source failed (%s): %s", fetch.__name__, e)
            errors.append(f"{fetch.__name__.replace('_from_', '')}: {str(e)[:120]}")
            continue
        ver = got["version"]
        if not valid_version(ver):
            errors.append("a source gave an unexpected version")
            continue
        if vkey(ver) <= vkey(current_version):
            if nightly and fetch is not _from_nightly:
                newest_seen = ver            # stable is not newer: the nightly channel is the next thing to try
                continue
            return {"ok": True, "installed": False, "from": current_version, "to": ver, "source": got["source"],
                    "message": "already newest"}
        if ver in (bad or []):
            errors.append(f"{ver} was rolled back before")
            continue
        try:
            _install(ver, got["blobs"], got["source"])
        except Exception as e:  # noqa: BLE001
            log.get().info("downloader install failed: %s", e)
            errors.append(f"install: {str(e)[:120]}")
            continue
        log.get().info("yt-dlp refreshed %s -> %s (%s)", current_version, ver, got["source"])
        return {"ok": True, "installed": True, "from": current_version, "to": ver, "source": got["source"],
                "message": "installed"}
    if newest_seen and len(errors) < len(sources):
        return {"ok": True, "installed": False, "from": current_version, "to": newest_seen, "source": "",
                "message": "already newest"}
    return {"ok": False, "installed": False, "from": current_version, "to": "", "source": "",
            "message": " | ".join(errors)[:300] or "no source answered"}
