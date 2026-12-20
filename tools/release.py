#!/usr/bin/env python3
"""Zimo Scribe release tool. Runs on YOUR computer (never on the server).

  python tools/release.py init                 one-time: your update address + signing keys
  python tools/release.py pack-app             package the app code (zimo_scribe/ + ui/) as a signed-by-hash update
  python tools/release.py pack-engine          package the newest yt-dlp download engine
  python tools/release.py publish [options]    build + sign manifest.json, make the offline file, optionally upload

The private key lives in  ~/.zimo-scribe-keys/ (older setups: ~/.clipscript-keys/)  and is never uploaded anywhere.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = ROOT / "release"
# Signing keys. New setups use ~/.zimo-scribe-keys. If you already made keys in the older folder, that one keeps working.
KEY_DIR = Path.home() / ".zimo-scribe-keys"
if not KEY_DIR.exists() and (Path.home() / ".clipscript-keys").exists():
    KEY_DIR = Path.home() / ".clipscript-keys"
SHELL_VERSION_FILE = ROOT / "zimo_boot.py"


# ------------------------------------------------------------------ helpers
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def vkey(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v or "0")) or (0,)


def read_app_version() -> str:
    m = re.search(r'__version__\s*=\s*"([^"]+)"', (ROOT / "zimo_scribe" / "version.py").read_text())
    return m.group(1)


def read_requires_shell() -> str:
    m = re.search(r'REQUIRES_SHELL\s*=\s*"([^"]+)"', (ROOT / "zimo_scribe" / "version.py").read_text())
    return m.group(1) if m else "1.0.0"


def shell_version() -> str:
    m = re.search(r'SHELL_VERSION\s*=\s*"([^"]+)"', SHELL_VERSION_FILE.read_text())
    return m.group(1)


# ------------------------------------------------------------------ keys
def make_keypair() -> tuple[str, str]:
    """Returns (private_b64, public_b64) for a new Ed25519 key."""
    from cryptography.hazmat.primitives import serialization as s
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    k = Ed25519PrivateKey.generate()
    priv = k.private_bytes(s.Encoding.Raw, s.PrivateFormat.Raw, s.NoEncryption())
    pub = k.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)
    return base64.b64encode(priv).decode(), base64.b64encode(pub).decode()


def public_of(private_b64: str) -> str:
    from cryptography.hazmat.primitives import serialization as s
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    k = Ed25519PrivateKey.from_private_bytes(base64.b64decode(private_b64))
    return base64.b64encode(k.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)).decode()


def sign_bytes(data: bytes, private_b64: str) -> str:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    k = Ed25519PrivateKey.from_private_bytes(base64.b64decode(private_b64))
    return base64.b64encode(k.sign(data)).decode()


def load_private(path: Path | None = None) -> str:
    p = Path(path or KEY_DIR / "update_private.key")
    if not p.exists():
        sys.exit(f"Private key not found at {p}. Run:  python tools/release.py init")
    return p.read_text().strip()


def write_config(urls: list[str], public_keys: list[str]) -> None:
    cfg = ROOT / "zimo_update_config.py"
    text = cfg.read_text()
    text = re.sub(r"UPDATE_URLS\s*=\s*\[.*?\]", "UPDATE_URLS = " + json.dumps(urls), text, flags=re.S)
    text = re.sub(r"PUBLIC_KEYS\s*=\s*\[.*?\]", "PUBLIC_KEYS = " + json.dumps(public_keys), text, flags=re.S)
    cfg.write_text(text)


# ------------------------------------------------------------------ packing
def _zip_dir(src_root: Path, files: list[tuple[Path, str]], dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f, arc in files:
            z.write(f, arc)


def pack_app(out_dir: Path = RELEASE / "files") -> Path:
    ver = read_app_version()
    files: list[tuple[Path, str]] = []
    for base in ("zimo_scribe", "ui"):
        for f in sorted((ROOT / base).rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts and f.suffix not in (".pyc",):
                files.append((f, f.relative_to(ROOT).as_posix()))
    meta = {"name": "app", "version": ver, "requires_shell": read_requires_shell(), "sys_path": ["."]}
    tmp = Path(tempfile.mkdtemp()) / "component.json"
    tmp.write_text(json.dumps(meta, indent=2))
    files.append((tmp, "component.json"))
    dest = out_dir / f"app-{ver}.zip"
    _zip_dir(ROOT, files, dest)
    print(f"Packed app {ver}: {dest} ({dest.stat().st_size // 1024} KB)")
    return dest


def _pip_download(spec: str, dest: Path) -> Path:
    subprocess.run([sys.executable, "-m", "pip", "download", spec, "--no-deps", "-d", str(dest), "-q"], check=True)
    wheels = sorted(dest.glob("*.whl"), key=lambda p: p.stat().st_mtime)
    return wheels[-1]


def pack_engine(out_dir: Path = RELEASE / "files") -> Path:
    work = Path(tempfile.mkdtemp(prefix="zimo-scribe-engine-"))
    wheels = work / "wheels"
    ytw = _pip_download("yt-dlp", wheels)
    with zipfile.ZipFile(ytw) as z:
        meta_name = next(n for n in z.namelist() if n.endswith("METADATA"))
        meta_txt = z.read(meta_name).decode()
    m = re.search(r"yt-dlp-ejs\s*\(?==\s*([\w.]+)", meta_txt)
    pack = work / "pack"
    pack.mkdir()
    with zipfile.ZipFile(ytw) as z:
        z.extractall(pack)
    if m:
        ejs = _pip_download(f"yt-dlp-ejs=={m.group(1)}", wheels)
        with zipfile.ZipFile(ejs) as z:
            z.extractall(pack)
    else:
        print("WARNING: could not find the matching yt-dlp-ejs version; YouTube may need it.")
    for junk in pack.glob("*.dist-info"):
        shutil.rmtree(junk, ignore_errors=True)
    ver = re.search(r'__version__\s*=\s*[\'"]([^\'"]+)', (pack / "yt_dlp" / "version.py").read_text()).group(1)
    # prove the pack imports before we ship it
    probe = subprocess.run([sys.executable, "-I", "-c",
                            "import sys; sys.path.insert(0, sys.argv[1]); import yt_dlp, yt_dlp.version as v; print(v.__version__)",
                            str(pack)], capture_output=True, text=True)
    if probe.returncode != 0 or probe.stdout.strip() != ver:
        sys.exit("The engine pack does not import correctly:\n" + probe.stderr)
    (pack / "component.json").write_text(json.dumps({"name": "yt-dlp", "version": ver, "sys_path": ["."]}, indent=2))
    files = [(f, f.relative_to(pack).as_posix()) for f in sorted(pack.rglob("*"))
             if f.is_file() and "__pycache__" not in f.parts]
    dest = out_dir / f"yt-dlp-{ver}.zip"
    _zip_dir(pack, files, dest)
    print(f"Packed yt-dlp {ver}: {dest} ({dest.stat().st_size // 1024} KB)")
    return dest


# ------------------------------------------------------------------ manifest
def _component_meta(zip_path: Path) -> dict:
    with zipfile.ZipFile(zip_path) as z:
        return json.loads(z.read("component.json"))


def collect_components(files_dir: Path) -> dict:
    best: dict[str, tuple[tuple, Path, dict]] = {}
    for z in files_dir.glob("*.zip"):
        try:
            meta = _component_meta(z)
        except Exception:  # noqa: BLE001
            continue
        k = vkey(meta["version"])
        if meta["name"] not in best or k > best[meta["name"]][0]:
            best[meta["name"]] = (k, z, meta)
    out = {}
    for name, (_, z, meta) in best.items():
        out[name] = {"version": meta["version"], "file": f"files/{z.name}", "sha256": sha256(z),
                     "size": z.stat().st_size}
        if meta.get("requires_shell"):
            out[name]["requires_shell"] = meta["requires_shell"]
    return out


def build_manifest(release_dir: Path, *, min_version: str = "", min_shell: str = "", grace_days: int = 10,
                   title: str = "", why: str = "", notes=None, mirrors=None, notice=None, engines=None,
                   ai_defaults=None, model_mirrors=None, installer: Path | None = None, expires_days: int = 0,
                   previous: dict | None = None) -> dict:
    files = release_dir / "files"
    m: dict = {"format": 1, "sequence": int(time.time()), "issued": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "components": collect_components(files), "grace_days": grace_days}
    prev = previous or {}
    # keep earlier policy unless overridden
    m["min_version"] = min_version if min_version != "" else prev.get("min_version", "")
    m["min_shell"] = min_shell if min_shell != "" else prev.get("min_shell", "")
    for k in ("mirrors", "notice", "engines", "ai_defaults", "model_mirrors"):
        v = {"mirrors": mirrors, "notice": notice, "engines": engines, "ai_defaults": ai_defaults,
             "model_mirrors": model_mirrors}[k]
        if v is not None:
            m[k] = v
        elif k in prev:
            m[k] = prev[k]
    if title or why or notes:
        m["release"] = {"title": title, "why": why, "notes": notes or []}
    elif "release" in prev:
        m["release"] = prev["release"]
    inst = None
    if installer is not None:
        inst = {"version": re.search(r"(\d+(?:\.\d+)+)", installer.name).group(1), "file": f"files/{installer.name}",
                "sha256": sha256(installer), "size": installer.stat().st_size}
    else:
        cands = sorted(files.glob("ZimoScribe-Setup-*.exe"), key=lambda p: vkey(p.name))
        if cands:
            c = cands[-1]
            inst = {"version": re.search(r"(\d+(?:\.\d+)+)", c.name).group(1), "file": f"files/{c.name}",
                    "sha256": sha256(c), "size": c.stat().st_size}
    if inst:
        m["installer"] = inst
    if expires_days:
        m["expires"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + expires_days * 86400))
    return {k: v for k, v in m.items() if v not in ("", None) or k in ("min_version", "min_shell")}


def write_signed(release_dir: Path, manifest: dict, private_b64: str) -> None:
    raw = json.dumps(manifest, indent=2, sort_keys=True).encode()
    (release_dir / "manifest.json").write_bytes(raw)
    (release_dir / "manifest.json.sig").write_text(sign_bytes(raw, private_b64))


def make_offline_bundle(release_dir: Path, manifest: dict) -> Path:
    app_ver = manifest.get("components", {}).get("app", {}).get("version", "update")
    dest = release_dir / "offline" / f"ZimoScribe-update-{app_ver}.zimoscribeupdate"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_STORED) as z:
        z.write(release_dir / "manifest.json", "manifest.json")
        z.write(release_dir / "manifest.json.sig", "manifest.json.sig")
        for info in manifest.get("components", {}).values():
            z.write(release_dir / info["file"], info["file"])
    return dest


# ------------------------------------------------------------------ commands
def cmd_init(a) -> None:
    print("Zimo Scribe update setup\n")
    url = a.url or input("Your update address (for example https://updates.yourdomain.com/clipscript/): ").strip()
    if not url.startswith("https://"):
        sys.exit("The address must start with https://")
    if not url.endswith("/"):
        url += "/"
    KEY_DIR.mkdir(parents=True, exist_ok=True)
    pubs = []
    for name in (["update"] + ([] if a.no_backup else ["update_backup"])):
        path = KEY_DIR / f"{name}_private.key"
        if path.exists():
            from cryptography.hazmat.primitives import serialization as s
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
            k = Ed25519PrivateKey.from_private_bytes(base64.b64decode(path.read_text().strip()))
            pub = base64.b64encode(k.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)).decode()
            print(f"Keeping your existing {name} key.")
        else:
            priv, pub = make_keypair()
            path.write_text(priv)
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
            print(f"Created {path}")
        pubs.append(pub)
    write_config([url], pubs)
    print(f"\nDone. zimo_update_config.py now contains your address and public keys.\n"
          f"IMPORTANT: back up the folder {KEY_DIR} somewhere safe (USB stick, password manager).\n"
          f"Never upload it to GitHub or to your server. The 'backup' key is a spare: keep it offline.")


def cmd_pack_app(a) -> None:
    pack_app()


def cmd_pack_engine(a) -> None:
    pack_engine()


def cmd_publish(a) -> None:
    RELEASE.mkdir(exist_ok=True)
    (RELEASE / "files").mkdir(exist_ok=True)
    priv = load_private(Path(a.key) if a.key else None)
    prev = None
    if (RELEASE / "manifest.json").exists():
        prev = json.loads((RELEASE / "manifest.json").read_text())
    notes, title, why = None, a.title or "", a.why or ""
    if a.notes_file:
        nf = json.loads(Path(a.notes_file).read_text(encoding="utf-8"))
        title, why, notes = nf.get("title", title), nf.get("why", why), nf.get("notes", notes)
    if a.whats_new and Path(a.whats_new).is_file():
        items = []
        for line in Path(a.whats_new).read_text(encoding="utf-8").splitlines():
            line = line.strip().lstrip("-*• ").strip()
            if not line or line.startswith("#"):
                continue
            head, _, body = line.partition("|")
            items.append({"title": head.strip(), "body": body.strip()})
        if items:
            notes = {"en": items[:8]}
    engines = json.loads(Path(a.engines_file).read_text()) if a.engines_file else None
    if a.installer:
        shutil.copy2(a.installer, RELEASE / "files" / Path(a.installer).name)
    manifest = build_manifest(RELEASE, min_version=a.min_version, min_shell=a.min_shell, grace_days=a.grace_days,
                              title=title, why=why, notes=notes, mirrors=a.mirror or None, notice=a.notice,
                              engines=engines, installer=Path(a.installer) if a.installer else None,
                              expires_days=a.expires_days, previous=prev)
    write_signed(RELEASE, manifest, priv)
    bundle = make_offline_bundle(RELEASE, manifest) if manifest.get("components") else None
    print("\nPublished to ./release/ :")
    print(json.dumps({k: v for k, v in manifest.items() if k != "release"}, indent=2)[:1500])
    if bundle:
        print(f"\nOffline update file (share by Telegram etc.): {bundle}")
    if a.upload:
        upload(a.upload)
    else:
        print("\nNext: copy the CONTENTS of ./release/ to your server (see server/README.md), or run again with\n"
              "  --upload user@your-server:/var/www/clipscript/")


def upload(target: str) -> None:
    print(f"\nUploading to {target} ...")
    # files first, manifest last, so users never see a manifest that points to missing files
    subprocess.run(["scp", "-r", str(RELEASE / "files"), target], check=True)
    subprocess.run(["scp", str(RELEASE / "manifest.json.sig"), str(RELEASE / "manifest.json"), target], check=True)
    token, zone = os.environ.get("CF_API_TOKEN"), os.environ.get("CF_ZONE_ID")
    if token and zone:
        import urllib.request
        req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/zones/{zone}/purge_cache",
                                     json.dumps({"purge_everything": True}).encode(),
                                     {"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=30)
            print("Cloudflare cache purged.")
        except Exception as e:  # noqa: BLE001
            print("Could not purge Cloudflare cache:", e)
    else:
        print("Tip: set CF_API_TOKEN and CF_ZONE_ID to purge the Cloudflare cache automatically, "
              "or add a Cloudflare Cache Rule that bypasses cache for manifest.json*.")
    print("Upload finished.")


def cmd_verify(a) -> None:
    sys.path.insert(0, str(ROOT))
    import zimo_update_config as c
    import zimo_updater
    raw = (RELEASE / "manifest.json").read_bytes()
    sig = (RELEASE / "manifest.json.sig").read_text()
    print("Signature valid:", zimo_updater.verify_signature(raw, sig, c.PUBLIC_KEYS))


def cmd_check_live(a) -> None:
    """Ask the REAL update server what an old copy of the app would see (nothing is installed or changed)."""
    import tempfile
    os.environ["ZIMO_SCRIBE_DATA_DIR"] = tempfile.mkdtemp(prefix="zimo-scribe-live-")
    sys.path.insert(0, str(ROOT))
    import zimo_update_config as c
    import zimo_updater
    print("Update address :", ", ".join(c.UPDATE_URLS))
    u = zimo_updater.Updater(lambda: {"app": a.as_version})
    r = u.check()
    keys = ("error", "available", "latest", "required", "locked", "grace_days", "days_left", "title")
    for k in keys:
        if k in r and r[k] not in (None, "", False):
            print(f"{k:14}:", r[k])
    if r.get("error"):
        print("\nNOT OK: the update could not be checked:", r["error"])
        sys.exit(1)
    if not r.get("available"):
        print("\nNOT OK: an app at version", a.as_version, "would see NO update. Did the upload finish?")
        sys.exit(1)
    print("\nOK: the signed update is reachable and valid. Users on", a.as_version, "will see it.")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("--url")
    i.add_argument("--no-backup", action="store_true")
    i.set_defaults(fn=cmd_init)
    sub.add_parser("pack-app").set_defaults(fn=cmd_pack_app)
    sub.add_parser("pack-engine").set_defaults(fn=cmd_pack_engine)
    sub.add_parser("verify").set_defaults(fn=cmd_verify)
    b = sub.add_parser("publish")
    b.add_argument("--key")
    b.add_argument("--min-version", default="", help="app versions below this must update (starts the 10-day grace)")
    b.add_argument("--min-shell", default="", help="installer versions below this must reinstall")
    b.add_argument("--grace-days", type=int, default=10)
    b.add_argument("--title", default="")
    b.add_argument("--why", default="")
    b.add_argument("--notes-file", help="JSON file, see tools/release-notes.example.json")
    b.add_argument("--whats-new", help='plain text file, one line per item: "Short title | One sentence" (shown to users in the update box)')
    b.add_argument("--mirror", action="append", help="extra update address (repeatable)")
    b.add_argument("--notice", default=None)
    b.add_argument("--engines-file")
    b.add_argument("--installer", help="path to ZimoScribe-Setup-X.Y.Z.exe built by GitHub Actions")
    b.add_argument("--expires-days", type=int, default=0)
    b.add_argument("--upload", help="scp target, e.g. user@server:/var/www/clipscript/")
    b.set_defaults(fn=cmd_publish)
    c = sub.add_parser("check-live", help="ask the real server what an old copy would see")
    c.add_argument("--as-version", default="0.0.1")
    c.set_defaults(fn=cmd_check_live)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
