import http.server
import json
import shutil
import threading
import time
import zipfile

import pytest

import tools.release as rel
import zimo_boot as boot
import zimo_updater as up


@pytest.fixture()
def keys():
    return rel.make_keypair()


def make_release(tmp_path, priv, app_ver="1.1.0", **kw):
    rd = tmp_path / "release"
    (rd / "files").mkdir(parents=True, exist_ok=True)
    z = rd / "files" / f"app-{app_ver}.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("component.json", json.dumps({"name": "app", "version": app_ver, "requires_shell": "1.0.0"}))
        zf.writestr("zimo_scribe/__init__.py", "")
        zf.writestr("zimo_scribe/version.py", f"__version__ = '{app_ver}'\n")
    prev = json.loads((rd / "manifest.json").read_text()) if (rd / "manifest.json").exists() else None
    m = rel.build_manifest(rd, previous=prev, **kw)
    rel.write_signed(rd, m, priv)
    return rd, m


@pytest.fixture()
def server(tmp_path):
    state = {"dir": None}

    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=state["dir"], **k)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield state, f"http://127.0.0.1:{srv.server_address[1]}/"
    srv.shutdown()


def updater(url, pub, app="1.0.0"):
    return up.Updater(lambda: {"app": app, "yt-dlp": "2026.1.1"}, urls=[url], keys=[pub])


def test_valid_manifest_and_install(tmp_path, keys, server):
    priv, pub = keys
    rd, _ = make_release(tmp_path, priv)
    state, url = server
    state["dir"] = str(rd)
    u = updater(url, pub)
    st = u.check()
    assert st["available"] and st["components"][0]["to"] == "1.1.0" and not st["required"]
    res = u.apply("all")
    assert res["installed"] == ["app"] and res["restart"]
    cur = boot.read_json(boot.components_dir() / "app" / "current.json")
    assert cur["version"] == "1.1.0" and cur["status"] == "pending"
    assert u.status()["restart_pending"]


def test_tampered_manifest_rejected(tmp_path, keys, server):
    priv, pub = keys
    rd, _ = make_release(tmp_path, priv)
    mf = rd / "manifest.json"
    mf.write_text(mf.read_text().replace("1.1.0", "9.9.9"))
    state, url = server
    state["dir"] = str(rd)
    st = updater(url, pub).check()
    assert not st["has_manifest"] and "Bad signature" in st["error"]


def test_wrong_key_rejected(tmp_path, keys, server):
    priv, _ = keys
    rd, _ = make_release(tmp_path, priv)
    state, url = server
    state["dir"] = str(rd)
    st = updater(url, rel.make_keypair()[1]).check()
    assert not st["has_manifest"]


def test_sequence_rollback_rejected(tmp_path, keys, server):
    priv, pub = keys
    rd, m1 = make_release(tmp_path, priv)
    state, url = server
    state["dir"] = str(rd)
    u = updater(url, pub)
    u.check()
    old = dict(m1, sequence=m1["sequence"] - 1000)
    rel.write_signed(rd, old, priv)
    st = u.check()
    assert "Older manifest" in st["error"]


def test_grace_period_flow(tmp_path, keys, server, monkeypatch):
    priv, pub = keys
    rd, _ = make_release(tmp_path, priv, min_version="1.1.0", grace_days=10)
    state, url = server
    state["dir"] = str(rd)
    t0 = time.time()
    clock = {"now": t0}
    monkeypatch.setattr(up.time, "time", lambda: clock["now"])
    u = updater(url, pub)
    st = u.check()
    assert st["required"] and st["days_left"] == 10 and not st["locked"] and st["reminder_due"]
    u.ack_reminder()
    assert not u.status()["reminder_due"]
    clock["now"] = t0 + 9 * 86400 + 100
    assert u.status()["days_left"] == 1 and not u.status()["locked"]
    clock["now"] = t0 + 10 * 86400 + 5
    assert u.status()["locked"]
    # setting the clock back must not unlock
    clock["now"] = t0
    assert u.status()["locked"]


def test_grace_starts_at_first_sight_not_release(tmp_path, keys, server, monkeypatch):
    priv, pub = keys
    rd, _ = make_release(tmp_path, priv, min_version="1.1.0", grace_days=10)
    state, url = server
    state["dir"] = str(rd)
    clock = {"now": time.time() + 30 * 86400}  # user opens the app a month after release
    monkeypatch.setattr(up.time, "time", lambda: clock["now"])
    st = updater(url, pub).check()
    assert st["days_left"] == 10 and not st["locked"]


def test_up_to_date_is_not_required(tmp_path, keys, server):
    priv, pub = keys
    rd, _ = make_release(tmp_path, priv, min_version="1.1.0")
    state, url = server
    state["dir"] = str(rd)
    st = updater(url, pub, app="1.1.0").check()
    assert not st["required"] and not st["locked"] and not st["available"]


def test_checksum_mismatch(tmp_path, keys, server):
    priv, pub = keys
    rd, _ = make_release(tmp_path, priv)
    (rd / "files" / "app-1.1.0.zip").write_bytes(b"corrupt")
    state, url = server
    state["dir"] = str(rd)
    u = updater(url, pub)
    u.check()
    with pytest.raises(up.UpdateError):
        u.apply("all")
    assert boot.current_version("app") is None


def test_zip_slip_rejected(tmp_path):
    z = tmp_path / "evil.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("../evil.txt", "x")
    with zipfile.ZipFile(z) as zf, pytest.raises(up.UpdateError):
        up._safe_extract(zf, tmp_path / "dest")


def test_mirror_fallback(tmp_path, keys, server):
    priv, pub = keys
    rd, _ = make_release(tmp_path, priv)
    state, url = server
    state["dir"] = str(rd)
    u = up.Updater(lambda: {"app": "1.0.0"}, urls=["http://127.0.0.1:9/", url], keys=[pub])
    assert u.check()["has_manifest"]


def test_offline_bundle(tmp_path, keys):
    priv, pub = keys
    rd, m = make_release(tmp_path, priv)
    bundle = rel.make_offline_bundle(rd, m)
    u = updater("https://updates.invalid/", pub)
    res = u.install_offline(bundle)
    assert res["installed"] == ["app"]
    bad = tmp_path / "bad.zimoscribeupdate"
    shutil.copy(bundle, bad)
    with zipfile.ZipFile(bad, "a") as z:
        pass
    other = up.Updater(lambda: {"app": "1.0.0"}, urls=["https://x.invalid/"], keys=[rel.make_keypair()[1]])
    with pytest.raises(up.UpdateError):
        other.install_offline(bundle)


def test_boot_activation_and_rollback(tmp_path):
    root = boot.components_dir() / "app"
    (root / "2.0.0" / "zimo_scribe").mkdir(parents=True)
    (root / "1.5.0").mkdir(parents=True)
    (root / "2.0.0" / "component.json").write_text(json.dumps({"name": "app", "version": "2.0.0"}))
    boot.write_json(root / "current.json", {"version": "2.0.0", "status": "pending", "boots": 0, "previous": "1.5.0"})
    import sys
    before = list(sys.path)
    boot.activate_components()
    assert str(root / "2.0.0") in sys.path
    boot.activate_components()          # second start without mark_good
    boot.activate_components()          # third: must roll back
    cur = boot.read_json(root / "current.json")
    assert cur["version"] == "1.5.0" and "2.0.0" in boot.bad_versions("app")
    sys.path[:] = before


def test_mark_good_cleans_old(tmp_path):
    root = boot.components_dir() / "app"
    for v in ("1.0.0", "1.1.0", "1.2.0"):
        (root / v).mkdir(parents=True)
    boot.write_json(root / "current.json", {"version": "1.2.0", "status": "pending", "boots": 1, "previous": "1.1.0"})
    boot.mark_good()
    assert sorted(p.name for p in root.iterdir() if p.is_dir()) == ["1.1.0", "1.2.0"]
    assert boot.read_json(root / "current.json")["status"] == "good"


def test_overlay_finder_beats_normal_path(tmp_path, monkeypatch):
    """A component folder must win even when another copy of the package is already importable."""
    import importlib
    import sys
    import zimo_boot
    normal, overlay = tmp_path / "normal", tmp_path / "overlay"
    for root, tag in ((normal, "normal"), (overlay, "overlay")):
        (root / "shadowpkg").mkdir(parents=True)
        (root / "shadowpkg" / "__init__.py").write_text(f"V = '{tag}'")
        (root / "shadowpkg" / "sub.py").write_text(f"W = '{tag}'")
    monkeypatch.syspath_prepend(str(normal))
    monkeypatch.setattr(zimo_boot, "_OVERLAY_DIRS", [str(overlay)])
    zimo_boot._install_finder()
    try:
        assert importlib.import_module("shadowpkg").V == "overlay"
        assert importlib.import_module("shadowpkg.sub").W == "overlay"
    finally:
        sys.modules.pop("shadowpkg", None)
        sys.modules.pop("shadowpkg.sub", None)
        sys.meta_path[:] = [f for f in sys.meta_path if f.__class__.__name__ != "_OverlayFinder"]
