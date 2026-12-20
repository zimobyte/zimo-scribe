"""Signed update client ("shell"): checks YOUR server, verifies Ed25519 signatures, installs components.

STABLE CODE (never replaced by overlays). Only needs the standard library and `cryptography`.

How it works
  manifest.json + manifest.json.sig   signed description of the latest release (see tools/release.py)
  files/<component>-<version>.zip     signed-by-hash packages (the manifest lists their SHA-256)
The app trusts only manifests signed by the PUBLIC_KEYS in zimo_update_config.py. The private key stays on
your computer. Update addresses can be changed by the signed manifest itself (mirrors), so the app can
always be pointed to a new home.

Grace period: when a manifest says "min_version" is higher than the installed app, the user gets
`grace_days` (default 10) counted from the first time THIS copy saw that requirement. A daily reminder is shown.
After that only video-site downloads are switched off; local files, the editor and the library keep working.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import zimo_boot as boot
from zimo_boot import vkey

MAX_UNPACKED = 900 * 1024 * 1024
MAX_FILES = 40000


class UpdateError(Exception):
    pass


def _config():
    try:
        import zimo_update_config as c
        return list(getattr(c, "UPDATE_URLS", [])), list(getattr(c, "PUBLIC_KEYS", []))
    except Exception:  # noqa: BLE001
        return [], []


def verify_signature(data: bytes, sig_b64: str, public_keys: list[str]) -> bool:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    try:
        sig = base64.b64decode(sig_b64.strip())
    except Exception:  # noqa: BLE001
        return False
    for k in public_keys:
        try:
            Ed25519PublicKey.from_public_bytes(base64.b64decode(k)).verify(sig, data)
            return True
        except (InvalidSignature, ValueError):
            continue
    return False


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_extract(zf: zipfile.ZipFile, dest: Path) -> None:
    total, root = 0, dest.resolve()
    infos = zf.infolist()
    if len(infos) > MAX_FILES:
        raise UpdateError("Package has too many files")
    for i in infos:
        total += i.file_size
        if total > MAX_UNPACKED:
            raise UpdateError("Package is too large")
        target = (dest / i.filename).resolve()
        if root != target and root not in target.parents:
            raise UpdateError("Unsafe path in package")
        if (i.external_attr >> 16) & 0o170000 == 0o120000:
            raise UpdateError("Links are not allowed in packages")
    zf.extractall(dest)


class Updater:
    def __init__(self, versions_fn, proxy_fn=lambda: "", extra_urls_fn=lambda: [], urls=None, keys=None,
                 log=lambda *a: None):
        cfg_urls, cfg_keys = _config()
        self._urls = urls if urls is not None else cfg_urls
        self._keys = keys if keys is not None else cfg_keys
        self._versions = versions_fn
        self._proxy = proxy_fn
        self._extra = extra_urls_fn
        self._log = log
        self._lock = threading.RLock()
        self.dir = boot.data_dir() / "update"
        self.dir.mkdir(parents=True, exist_ok=True)
        self._state = boot.read_json(self.dir / "state.json", {}) or {}
        self._state.setdefault("first_seen", {})
        self._state.setdefault("seq", 0)
        self._manifest: dict | None = self._load_cached()

    # ----- persistence -----
    def _save(self) -> None:
        boot.write_json(self.dir / "state.json", self._state)

    def _load_cached(self):
        try:
            raw = (self.dir / "manifest.json").read_bytes()
            sig = (self.dir / "manifest.json.sig").read_text()
            if self._keys and verify_signature(raw, sig, self._keys):
                return json.loads(raw)
        except Exception:  # noqa: BLE001
            pass
        return None

    # ----- config -----
    def configured(self) -> bool:
        return bool(self._keys) and bool(self.bases()) and not all("example.com" in b for b in self.bases())

    def bases(self) -> list[str]:
        out: list[str] = []
        for u in list(self._urls) + list((self._manifest or {}).get("mirrors", [])) + list(self._extra() or []):
            if isinstance(u, str) and self._url_ok(u):
                u = u if u.endswith("/") else u + "/"
                if u not in out:
                    out.append(u)
        return out

    @staticmethod
    def _url_ok(u: str) -> bool:
        if u.startswith("https://"):
            return True
        return os.environ.get("ZIMO_SCRIBE_ALLOW_HTTP") == "1" and u.startswith("http://")

    # ----- time -----
    def _now(self) -> float:
        """Never let a clock set backwards extend the grace period."""
        now = max(time.time(), float(self._state.get("last_seen_ts", 0)))
        self._state["last_seen_ts"] = now
        return now

    # ----- network -----
    def _opener(self):
        proxy = self._proxy()
        handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy and not proxy.startswith("socks") else []
        return urllib.request.build_opener(*handlers)

    def _get(self, url: str, timeout: float = 25, max_bytes: int = 2_000_000) -> bytes:
        req = urllib.request.Request(url, headers={"User-Agent": f"ZimoScribe-Updater/{boot.SHELL_VERSION}",
                                                   "Cache-Control": "no-cache"})
        with self._opener().open(req, timeout=timeout) as r:
            data = r.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise UpdateError("Response too large")
        return data

    def _accept(self, raw: bytes, sig: str) -> dict:
        if not verify_signature(raw, sig, self._keys):
            raise UpdateError("Bad signature")
        m = json.loads(raw)
        if m.get("format") != 1:
            raise UpdateError("Unknown manifest format")
        if int(m.get("sequence", 0)) < int(self._state.get("seq", 0)):
            raise UpdateError("Older manifest than the one already seen")
        exp = m.get("expires")
        if exp and time.strptime(exp, "%Y-%m-%dT%H:%M:%SZ") < time.gmtime():
            raise UpdateError("Manifest expired")
        return m

    def _adopt(self, m: dict, raw: bytes, sig: str) -> None:
        (self.dir / "manifest.json").write_bytes(raw)
        (self.dir / "manifest.json.sig").write_text(sig)
        self._manifest = m
        self._state["seq"] = int(m.get("sequence", 0))
        self._note_requirement(m)

    # ----- policy -----
    def _req_key(self, m: dict) -> str:
        return f"req:{m.get('min_version', '')}:{m.get('min_shell', '')}"

    def _is_required(self, m: dict, v: dict) -> bool:
        return bool((m.get("min_version") and vkey(v["app"]) < vkey(m["min_version"]))
                    or (m.get("min_shell") and vkey(boot.SHELL_VERSION) < vkey(m["min_shell"])))

    def _note_requirement(self, m: dict) -> None:
        v = self._versions()
        if self._is_required(m, v):
            self._state["first_seen"].setdefault(self._req_key(m), self._now())

    # ----- public -----
    def check(self) -> dict:
        with self._lock:
            if not self.configured():
                return self.status()
            self._state["last_check"] = time.time()
            errs = []
            for base in self.bases():
                try:
                    stamp = f"?t={int(time.time())}"
                    raw = self._get(base + "manifest.json" + stamp)
                    sig = self._get(base + "manifest.json.sig" + stamp, max_bytes=2000).decode().strip()
                    m = self._accept(raw, sig)
                    self._adopt(m, raw, sig)
                    self._state["last_ok"] = time.time()
                    self._state["last_error"] = ""
                    break
                except Exception as e:  # noqa: BLE001
                    errs.append(f"{base}: {str(e)[:100]}")
            else:
                self._state["last_error"] = " | ".join(errs)[:400]
            self._save()
            return self.status()

    def remote_config(self) -> dict:
        m = self._manifest or {}
        return {"engines": m.get("engines"), "ai_defaults": m.get("ai_defaults") or {},
                "model_mirrors": [x for x in m.get("model_mirrors", []) if isinstance(x, str)],
                "notice": m.get("notice")}

    def _installed(self, name: str) -> tuple[str, bool]:
        """(version considered installed, restart pending?)"""
        loaded = self._versions().get(name) or "0"
        cur = boot.current_version(name) or "0"
        if vkey(cur) > vkey(loaded):
            return cur, True
        return loaded, False

    def status(self) -> dict:
        with self._lock:
            m = self._manifest
            v = self._versions()
            now = self._now()
            st: dict = {"configured": self.configured(), "last_check": self._state.get("last_check", 0),
                        "last_ok": self._state.get("last_ok", 0), "error": self._state.get("last_error", ""),
                        "current": {"shell": boot.SHELL_VERSION, **v}, "available": False, "components": [],
                        "installer": None, "required": False, "locked": False, "grace_days": 0, "days_left": None,
                        "deadline": None, "reminder_due": False, "release": None, "restart_pending": False,
                        "needs_installer": False, "notice": None, "has_manifest": bool(m)}
            if not m:
                return st
            restart = False
            for name, info in (m.get("components") or {}).items():
                inst, pending = self._installed(name)
                if info["version"] in boot.bad_versions(name) and vkey(info["version"]) <= vkey(inst):
                    continue
                if vkey(info["version"]) > vkey(inst) and info["version"] not in boot.bad_versions(name):
                    st["components"].append({
                        "name": name, "kind": "app" if name == "app" else "engine", "from": inst,
                        "to": info["version"], "size": info.get("size", 0),
                        "needs_installer": bool(info.get("requires_shell")
                                                and vkey(info["requires_shell"]) > vkey(boot.SHELL_VERSION))})
                restart = restart or (pending and name == "app")
            ins = m.get("installer")
            if ins and vkey(ins.get("version", "0")) > vkey(boot.SHELL_VERSION):
                st["installer"] = {"version": ins["version"], "size": ins.get("size", 0)}
            st["needs_installer"] = bool(st["installer"]) and (
                self._is_required(m, v) and not any(not c["needs_installer"] for c in st["components"] if c["kind"] == "app")
                or any(c["needs_installer"] for c in st["components"]))
            st["available"] = bool(st["components"] or st["installer"])
            st["restart_pending"] = restart
            required = self._is_required(m, v)
            st["required"] = required
            if required:
                days = max(1, min(60, int(m.get("grace_days", 10))))
                first = self._state["first_seen"].setdefault(self._req_key(m), now)
                deadline = first + days * 86400
                st["grace_days"], st["deadline"] = days, deadline
                st["days_left"] = max(0, math.ceil((deadline - now) / 86400))
                st["locked"] = now >= deadline
                st["reminder_due"] = (not st["locked"]) and self._state.get("reminder_date") != time.strftime("%Y-%m-%d")
            rel = m.get("release") or {}
            notes = rel.get("notes") or []
            st["release"] = {"version": (m.get("components", {}).get("app") or {}).get("version") or rel.get("version", ""),
                             "title": rel.get("title", ""), "why": rel.get("why", ""), "notes": notes}
            st["notice"] = m.get("notice")
            return st

    def ack_reminder(self) -> None:
        with self._lock:
            self._state["reminder_date"] = time.strftime("%Y-%m-%d")
            self._save()

    # ----- downloading -----
    def _download(self, rel: str, dest: Path, sha256: str, size: int, progress=None) -> Path:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() and _sha256(dest) == sha256:
            return dest
        part = dest.with_name(dest.name + ".part")
        errs = []
        for base in self.bases():
            url = base + rel
            for attempt in range(3):
                try:
                    start = part.stat().st_size if part.exists() else 0
                    headers = {"User-Agent": f"ZimoScribe-Updater/{boot.SHELL_VERSION}"}
                    if start:
                        headers["Range"] = f"bytes={start}-"
                    try:
                        resp = self._opener().open(urllib.request.Request(url, headers=headers), timeout=30)
                    except urllib.error.HTTPError as e:
                        if e.code == 416 and start:
                            resp = None
                        else:
                            raise
                    if resp is not None:
                        resumed = start > 0 and resp.status == 206
                        if start and not resumed:
                            start = 0
                        got = start
                        with resp, open(part, "ab" if resumed else "wb") as f:
                            while True:
                                chunk = resp.read(262144)
                                if not chunk:
                                    break
                                f.write(chunk)
                                got += len(chunk)
                                if progress:
                                    progress(got, max(size, got))
                    if _sha256(part) != sha256:
                        part.unlink(missing_ok=True)
                        raise UpdateError("Checksum mismatch")
                    os.replace(part, dest)
                    return dest
                except UpdateError as e:
                    errs.append(f"{url}: {e}")
                    break
                except (urllib.error.URLError, OSError, TimeoutError) as e:
                    errs.append(f"{url}: {str(e)[:80]}")
                    time.sleep(1.5 * (attempt + 1))
        raise UpdateError("Download failed. " + " | ".join(errs[-3:]))

    # ----- installing -----
    def _install_zip(self, name: str, version: str, zip_path: Path) -> None:
        # defence in depth: the manifest is signed, but names that become folder names must still be plain
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", str(name)) or not re.fullmatch(r"\d+(\.\d+){0,3}([-+.][A-Za-z0-9.]{1,20})?", str(version)):
            raise UpdateError("Unsafe component name or version in the update")
        root = boot.components_dir() / name
        root.mkdir(parents=True, exist_ok=True)
        tmp, target = root / f".tmp-{version}", root / version
        shutil.rmtree(tmp, ignore_errors=True)
        with zipfile.ZipFile(zip_path) as zf:
            _safe_extract(zf, tmp)
        meta = boot.read_json(tmp / "component.json", {}) or {}
        if meta.get("name") != name or str(meta.get("version")) != version:
            shutil.rmtree(tmp, ignore_errors=True)
            raise UpdateError("Package does not match the manifest")
        if meta.get("requires_shell") and vkey(meta["requires_shell"]) > vkey(boot.SHELL_VERSION):
            shutil.rmtree(tmp, ignore_errors=True)
            raise UpdateError("This update needs a newer installer")
        shutil.rmtree(target, ignore_errors=True)
        os.replace(tmp, target)
        cur = boot.read_json(root / "current.json", {}) or {}
        prev = cur.get("version") if cur.get("version") != version else cur.get("previous")
        status = "pending" if name == "app" else "good"
        boot.write_json(root / "current.json", {"version": version, "status": status, "boots": 0, "previous": prev})
        bad = [b for b in boot.bad_versions(name) if b != version]
        boot.write_json(root / "bad.json", bad)

    def apply(self, which: str = "all", progress=None) -> dict:
        """Download and install pending components. which = 'app' | 'engine' | 'all'."""
        with self._lock:
            m = self._manifest
            if not m:
                raise UpdateError("No update information yet")
            st = self.status()
            installed, skipped = [], []
            for c in st["components"]:
                if which != "all" and c["kind"] != which:
                    continue
                if c["needs_installer"]:
                    skipped.append(c["name"])
                    continue
                info = m["components"][c["name"]]
                zp = self._download(info["file"] if "/" in info["file"] else "files/" + info["file"],
                                    self.dir / "downloads" / Path(info["file"]).name, info["sha256"], info.get("size", 0),
                                    (lambda a, b, n=c["name"]: progress(n, a, b)) if progress else None)
                self._install_zip(c["name"], c["to"], zp)
                installed.append(c["name"])
                try:
                    zp.unlink()
                except OSError:
                    pass
            self._save()
            return {"installed": installed, "needs_installer": skipped, "restart": "app" in installed}

    def download_installer(self, progress=None) -> Path:
        m = self._manifest or {}
        ins = m.get("installer")
        if not ins:
            raise UpdateError("No installer in this release")
        dest = self._download(ins["file"] if "/" in ins["file"] else "files/" + ins["file"],
                              self.dir / "downloads" / Path(ins["file"]).name, ins["sha256"], ins.get("size", 0),
                              (lambda a, b: progress("installer", a, b)) if progress else None)
        return dest

    @staticmethod
    def launch_installer(path: Path) -> None:
        flags = (0x00000008 | 0x00000200) if os.name == "nt" else 0
        subprocess.Popen([str(path), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"],
                         close_fds=True, creationflags=flags)

    def install_offline(self, bundle: Path) -> dict:
        """Install a .zimoscribeupdate file (manifest + packages in one zip), e.g. received by Telegram."""
        with self._lock:
            if not self._keys:
                raise UpdateError("Updates are not configured in this build")
            with zipfile.ZipFile(bundle) as zf:
                raw = zf.read("manifest.json")
                sig = zf.read("manifest.json.sig").decode().strip()
                if not verify_signature(raw, sig, self._keys):
                    raise UpdateError("This update file is not signed by the Zimo Scribe publisher")
                m = json.loads(raw)
                if m.get("format") != 1:
                    raise UpdateError("Unknown update format")
                installed = []
                for name, info in (m.get("components") or {}).items():
                    inst, _ = self._installed(name)
                    if vkey(info["version"]) <= vkey(inst):
                        continue
                    if info.get("requires_shell") and vkey(info["requires_shell"]) > vkey(boot.SHELL_VERSION):
                        raise UpdateError("This update needs a newer installer (download the full Setup file)")
                    member = info["file"] if info["file"] in zf.namelist() else "files/" + Path(info["file"]).name
                    out = self.dir / "downloads" / Path(info["file"]).name
                    out.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(member) as src, open(out, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    if _sha256(out) != info["sha256"]:
                        out.unlink(missing_ok=True)
                        raise UpdateError("Checksum mismatch inside the update file")
                    self._install_zip(name, info["version"], out)
                    out.unlink(missing_ok=True)
                    installed.append(name)
            if int(m.get("sequence", 0)) >= int(self._state.get("seq", 0)):
                self._adopt(m, raw, sig)
            self._save()
            return {"installed": installed, "restart": "app" in installed}
