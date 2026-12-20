"""Download fallbacks: self-healing yt-dlp refresh, direct media links, safe unpacking."""
import hashlib
import http.server
import io
import json
import subprocess
import threading
import zipfile

import pytest

from zimo_scribe import engines, enginefetch
from zimo_scribe.errors import FriendlyError
from zimo_scribe.settings import Settings


def make_wheel(version: str, extra: dict | None = None, core: bool = True) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        if core:
            z.writestr("yt_dlp/__init__.py", "")
            z.writestr("yt_dlp/version.py", f"__version__ = '{version}'\n")
            for i in range(60):
                z.writestr(f"yt_dlp/extractor/x{i}.py", "pass\n")
        z.writestr("yt_dlp-x.dist-info/METADATA", "Name: yt-dlp\n")
        for k, v in (extra or {}).items():
            z.writestr(k, v)
    return buf.getvalue()


@pytest.fixture()
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("ZIMO_SCRIBE_DATA_DIR", str(tmp_path / "data"))
    return tmp_path / "data"


def fake_pypi(monkeypatch, version, wheel, ejs=None, bad_hash=False):
    sha = "0" * 64 if bad_hash else hashlib.sha256(wheel).hexdigest()

    def get(url, proxy="", timeout=40, limit=0):
        if url.endswith("/yt-dlp/json"):
            return json.dumps({"info": {"version": version, "requires_dist": ["yt-dlp-ejs==0.9.1"] if ejs else []},
                               "urls": [{"filename": f"yt_dlp-{version}-py3-none-any.whl", "packagetype": "bdist_wheel",
                                         "url": "https://files/yt.whl", "digests": {"sha256": sha}}]}).encode()
        if "yt-dlp-ejs" in url:
            return json.dumps({"info": {"version": "0.9.1", "requires_dist": []},
                               "urls": [{"filename": "yt_dlp_ejs-0.9.1-py3-none-any.whl", "packagetype": "bdist_wheel",
                                         "url": "https://files/ejs.whl",
                                         "digests": {"sha256": hashlib.sha256(ejs).hexdigest()}}]}).encode()
        if url == "https://files/yt.whl":
            return wheel
        if url == "https://files/ejs.whl":
            return ejs
        raise OSError("unexpected " + url)
    monkeypatch.setattr(enginefetch, "_get", get)


def test_refresh_installs_newer_and_verifies_hash(data, monkeypatch):
    fake_pypi(monkeypatch, "2099.01.02", make_wheel("2099.01.02"))
    res = enginefetch.refresh("2026.10.26")
    assert res["ok"] and res["installed"] and res["to"] == "2099.01.02" and res["source"] == "PyPI"
    root = data / "components" / "yt-dlp"
    assert (root / "2099.01.02" / "yt_dlp" / "version.py").is_file()
    assert json.loads((root / "current.json").read_text())["version"] == "2099.01.02"
    meta = json.loads((root / "2099.01.02" / "component.json").read_text())
    assert meta["name"] == "yt-dlp" and meta["sys_path"] == ["."]


def test_refresh_skips_when_not_newer(data, monkeypatch):
    fake_pypi(monkeypatch, "2026.10.26", make_wheel("2026.10.26"))
    res = enginefetch.refresh("2026.10.26")
    assert res["ok"] and not res["installed"]
    assert not (data / "components").exists()


def test_refresh_rejects_wrong_hash_and_falls_to_github(data, monkeypatch):
    fake_pypi(monkeypatch, "2099.01.02", make_wheel("2099.01.02"), bad_hash=True)
    monkeypatch.setattr(enginefetch, "_from_github", lambda proxy: (_ for _ in ()).throw(enginefetch.RefreshError("no")))
    res = enginefetch.refresh("2026.10.26")
    assert not res["ok"] and not (data / "components" / "yt-dlp").exists() or not any((data / "components" / "yt-dlp").glob("2099*"))


def test_refresh_fetches_matching_ejs_too(data, monkeypatch):
    ejs = make_wheel("x", {"yt_dlp_ejs/core.js": "1"}, core=False)
    fake_pypi(monkeypatch, "2099.01.02", make_wheel("2099.01.02"), ejs=ejs)
    res = enginefetch.refresh("2026.10.26")
    assert res["installed"]
    assert (data / "components" / "yt-dlp" / "2099.01.02" / "yt_dlp_ejs" / "core.js").is_file()


def test_unpack_refuses_path_tricks(tmp_path):
    blob = make_wheel("1.0", {"../evil.py": "x", "yt_dlp/../../evil2.py": "x", "other/pkg.py": "x", "/abs.py": "x"})
    dest = tmp_path / "d"
    dest.mkdir()
    enginefetch._safe_extract(blob, dest)
    assert not (tmp_path / "evil.py").exists() and not (tmp_path / "evil2.py").exists()
    assert not (dest / "other").exists()
    assert (dest / "yt_dlp" / "version.py").is_file()


def test_github_source_checks_the_sums_file(data, monkeypatch):
    wheel = make_wheel("2099.02.03")        # the single-file release is also a zip with yt_dlp/ inside
    good = hashlib.sha256(wheel).hexdigest()

    def get(url, proxy="", timeout=40, limit=0):
        if "releases/latest" in url:
            return json.dumps({"tag_name": "2099.02.03", "assets": [
                {"name": "yt-dlp", "browser_download_url": "https://gh/yt-dlp"},
                {"name": "SHA2-256SUMS", "browser_download_url": "https://gh/sums"}]}).encode()
        if url.endswith("/sums"):
            return f"{good}  yt-dlp\n{'1' * 64}  yt-dlp.exe\n".encode()
        if url.endswith("/yt-dlp"):
            return wheel
        raise OSError(url)
    monkeypatch.setattr(enginefetch, "_get", get)
    monkeypatch.setattr(enginefetch, "_from_pypi", lambda proxy: (_ for _ in ()).throw(OSError("pypi down")))
    res = enginefetch.refresh("2026.10.26")
    assert res["installed"] and res["source"] == "GitHub"


def test_all_engines_failing_triggers_refresh_once(data, monkeypatch):
    s = Settings(data / "s.json")
    calls = {"fn": 0, "refresh": 0}

    def fn(eng, opts):
        calls["fn"] += 1
        if calls["refresh"] == 0:
            raise RuntimeError("ERROR: [youtube] x: Unable to extract something")
        return "ok"

    def fake_refresh(settings, force=False, nightly=False):
        calls["refresh"] += 1
        return {"ok": True, "installed": True, "to": "9"}
    monkeypatch.setattr(engines, "refresh_downloader", fake_refresh)
    monkeypatch.setattr(engines, "base_opts", lambda settings, extra=None: {})
    out, eng = engines._run_engines(s, None, None, None, fn)
    assert out == "ok" and calls["refresh"] == 1


def test_private_video_does_not_trigger_refresh(data, monkeypatch):
    s = Settings(data / "s.json")
    monkeypatch.setattr(engines, "base_opts", lambda settings, extra=None: {})
    monkeypatch.setattr(engines, "refresh_downloader", lambda *a, **k: pytest.fail("should not refresh"))
    with pytest.raises(Exception):
        engines._run_engines(s, None, None, None, lambda e, o: (_ for _ in ()).throw(RuntimeError("Private video. Sign in")))


def test_refresh_can_be_switched_off(data, monkeypatch):
    s = Settings(data / "s.json")
    s.update({"auto_refresh_downloader": False})
    monkeypatch.setattr(engines, "base_opts", lambda settings, extra=None: {})
    monkeypatch.setattr(engines, "refresh_downloader", lambda *a, **k: pytest.fail("should not refresh"))
    with pytest.raises(FriendlyError):
        engines._run_engines(s, None, None, None, lambda e, o: (_ for _ in ()).throw(RuntimeError("Unable to extract")))


def test_direct_media_link_downloads_without_any_site_tool(tmp_path):
    wav = tmp_path / "srv" / "talk.wav"
    wav.parent.mkdir()
    subprocess.run([engines.ffmpeg_path(), "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=1", str(wav)], check=True)

    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(wav.parent), **k)

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        seen = []
        out = engines.direct_media(f"http://127.0.0.1:{srv.server_port}/talk.wav", tmp_path / "w", Settings(tmp_path / "s.json"),
                                   lambda p, e: seen.append(p))
        assert out.suffix == ".wav" and out.stat().st_size > 1000 and seen[-1] == 1.0
        with pytest.raises(RuntimeError):
            engines.direct_media(f"http://127.0.0.1:{srv.server_port}/", tmp_path / "w2", Settings(tmp_path / "s.json"), lambda p, e: None)
    finally:
        srv.shutdown()


def test_subtitles_join_flashing_short_cues_but_keep_normal_ones():
    from zimo_scribe import formats
    segs = [formats.seg(0, 5.5, "Olá pessoal, vou mostrar como fazer esta linda pia quadrada de cimento,"),
            formats.seg(5.5, 7.0, "com esse efeito bem"), formats.seg(7.0, 8.0, "interessante."),
            formats.seg(8.0, 14.2, "Para isso vou usar esta vasilha e esta caixa de isopor como forma. Esta caixa"),
            formats.seg(30, 31, "Another speaker.", "B"), formats.seg(31, 32, "Same.", "A")]
    out = formats.tidy_short(segs)
    assert out[0]["text"].startswith("Olá pessoal")                  # long first cue untouched
    assert out[1]["text"] == "com esse efeito bem interessante." and out[1]["end"] == 8.0
    assert len(out) == 5                                             # B and A are never merged together
    srt = formats.to_srt(segs)
    assert "com esse efeito bem interessante." in srt.replace("\n", " ")
    assert srt.count("-->") == 5


def test_version_string_is_strictly_validated():
    from zimo_scribe import enginefetch
    for good in ("2026.11.03", "2025.1.5", "2026.11.03.123456"[:10]):
        assert enginefetch.valid_version(good)
    for bad in ("", "../../evil", "2026.11.03/../x", "v2026.11.03", "2026.11", "2026.11.03; rm", None, "..\\x"):
        assert not enginefetch.valid_version(bad)


def test_refresh_rejects_path_like_version(data, monkeypatch):
    from zimo_scribe import enginefetch
    monkeypatch.setattr(enginefetch, "_from_pypi", lambda proxy: {"version": "../../evil", "blobs": [b""], "source": "PyPI"})
    monkeypatch.setattr(enginefetch, "_from_github", lambda proxy: (_ for _ in ()).throw(RuntimeError("off")))
    r = enginefetch.refresh("2020.01.01")
    assert not r["ok"] and not r["installed"]


def test_reveal_path_refuses_relative_and_missing():
    from zimo_scribe.api import Api
    a = Api.__new__(Api)
    assert a.reveal_path("") is False
    assert a.reveal_path("relative/file.txt") is False
    assert a.reveal_path("/definitely/not/here.txt") is False


def test_updater_refuses_unsafe_component_names(tmp_path):
    import pytest
    import zimo_updater
    u = zimo_updater.Updater.__new__(zimo_updater.Updater)
    for name, ver in (("../x", "1.0.0"), ("app", "../../1"), ("a/b", "1.0.0"), ("app", "1.0.0/../..")):
        with pytest.raises(zimo_updater.UpdateError):
            u._install_zip(name, ver, tmp_path / "none.zip")


def test_nightly_is_used_only_when_stable_is_not_newer(data, monkeypatch):
    seen = []
    stable = make_wheel("2026.10.10")
    night = make_wheel("2026.10.10.233141")

    def fake_stable(proxy):
        seen.append("stable")
        return {"version": "2026.10.10", "blobs": [stable], "source": "PyPI"}

    def fake_night(proxy):
        seen.append("nightly")
        return {"version": "2026.10.10.233141", "blobs": [night], "source": "GitHub nightly"}
    monkeypatch.setattr(enginefetch, "_from_pypi", fake_stable)
    monkeypatch.setattr(enginefetch, "_from_github", lambda proxy: (_ for _ in ()).throw(OSError("off")))
    monkeypatch.setattr(enginefetch, "_from_nightly", fake_night)
    # normal refresh: stable is not newer -> nothing installed, nightly never contacted
    r = enginefetch.refresh("2026.10.10")
    assert r["ok"] and not r["installed"] and seen == ["stable"]
    # after a real failure: nightly gets installed
    seen.clear()
    r = enginefetch.refresh("2026.10.10", nightly=True)
    assert r["installed"] and r["to"] == "2026.10.10.233141" and r["source"] == "GitHub nightly"
    assert (data / "components" / "yt-dlp" / "2026.10.10.233141" / "yt_dlp" / "version.py").is_file()


def test_nightly_not_newer_reports_already_newest(data, monkeypatch):
    monkeypatch.setattr(enginefetch, "_from_pypi", lambda proxy: {"version": "2026.10.10", "blobs": [b""], "source": "PyPI"})
    monkeypatch.setattr(enginefetch, "_from_github", lambda proxy: (_ for _ in ()).throw(OSError("off")))
    monkeypatch.setattr(enginefetch, "_from_nightly", lambda proxy: {"version": "2026.10.09.100000", "blobs": [b""], "source": "GitHub nightly"})
    r = enginefetch.refresh("2026.10.10", nightly=True)
    assert r["ok"] and not r["installed"]


def test_nightly_version_with_time_part_is_valid():
    assert enginefetch.valid_version("2026.10.10.233141")
    assert not enginefetch.valid_version("2026.10.10.1234567")
    assert enginefetch.vkey("2026.10.10.233141") > enginefetch.vkey("2026.10.10")
    assert enginefetch.vkey("2026.10.09.235959") < enginefetch.vkey("2026.10.10")
