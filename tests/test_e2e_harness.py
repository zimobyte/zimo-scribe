"""The built program has a real end-to-end mode (`ZimoScribe.exe --e2e`) that runs once on GitHub with internet.
This test runs the same code here with the network and speech engine faked, so a typo in it cannot waste a build."""
import importlib
import json
import sys
import urllib.request
from pathlib import Path

from zimo_scribe import engines, formats, models, transcribe

ROOT = Path(__file__).resolve().parent.parent


class _Resp:
    def __init__(self, data):
        self._d = data

    def read(self):
        return self._d


def test_e2e_mode_runs_with_fakes(tmp_path, monkeypatch, capsys):
    monkeypatch.syspath_prepend(str(ROOT))
    monkeypatch.setenv("ZIMO_SCRIBE_DATA_DIR", str(tmp_path / "outer"))  # restored after the test
    app = importlib.import_module("app")
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=0: _Resp(b"fLaC" + b"\0" * 5000))
    monkeypatch.setattr(models, "is_ready", lambda q: True)
    monkeypatch.setattr(models, "model_dir", lambda q: tmp_path / "m")
    segs = [formats.seg(0, 5, "Ask not what your country can do for you."), formats.seg(5, 9, "Ask what you can do for your country.")]
    monkeypatch.setattr(transcribe, "run", lambda audio, md, lang, q, prog, cancel=None, **k: (
        [dict(x) for x in segs], {"language": "en", "probability": 0.99, "duration": 9.0}) if (prog(9, 9) or True) else None)
    monkeypatch.setattr(transcribe, "convert_to_mp3", lambda src, dest, kbps, cancel=None: dest.write_bytes(b"ID3") or dest)
    monkeypatch.setattr(engines, "inspect", lambda url, st, cancel=None: {"kind": "video", "title": "T", "duration": 9})
    monkeypatch.setattr(engines, "extract_info", lambda url, st, say=None, cancel=None: (
        {"title": "Zoo", "duration": 9, "language": "en", "subtitles": {}, "automatic_captions": {}, "webpage_url": url,
         "uploader": "Z"}, {"name": "Standard", "opts": {}}))

    def fake_audio(url, folder, st, first, progress, say=None, cancel=None):
        folder.mkdir(parents=True, exist_ok=True)
        p = folder / "audio.mp3"
        p.write_bytes(b"ID3" + b"\0" * 2000)
        progress(1.0, 0)
        return p

    monkeypatch.setattr(engines, "download_audio", fake_audio)
    monkeypatch.setattr(engines, "refresh_downloader", lambda settings, force=False: {
        "ok": True, "installed": False, "message": "already newest", "source": "PyPI", "from": "1", "to": "1"})
    monkeypatch.setattr(app, "_make_test_video", lambda src, dest: dest.write_bytes(b"mp4"))
    monkeypatch.setenv("ZIMO_SCRIBE_E2E_URLS", "https://youtu.be/abc")
    monkeypatch.setenv("ZIMO_SCRIBE_E2E_GEMINI_KEY", "fake-key")
    monkeypatch.setenv("ZIMO_SCRIBE_E2E_REPORT_DIR", str(tmp_path / "reports"))
    from zimo_scribe import ai as ai_mod

    def fake_chat(self, messages, only=None, max_tokens=None, temperature=0.3):
        u = messages[-1]["content"]
        n = int(u.split("JSON array of ")[1].split()[0])
        return json.dumps([f"T{i}" for i in range(n)]), "gemini"

    monkeypatch.setattr(ai_mod.AIClient, "chat", fake_chat)
    monkeypatch.setattr(ai_mod, "tts_pcm", lambda client, text, voice, lang, progress=None, cancel=None: (b"\0\0" * 4800, 24000))
    monkeypatch.setattr(transcribe, "convert_to_mp3", lambda src, dest, kbps, cancel=None: dest.write_bytes(b"ID3" + b"\0" * 2000) or dest)
    rc = app._e2e()
    out = capsys.readouterr().out
    assert rc == 0, out
    assert "E2E PASSED" in out
    for name in ("transcribe a local file", "transcribe a local video", "exports", "library: copy, rename, search, edit", "real AI: translations in 5 languages",
                 "direct file link download (fallback tool)", "downloader refresh from official sources"):
        assert f"OK   {name}" in out, out
    assert (tmp_path / "reports" / "translation-samples.txt").exists()
    assert (tmp_path / "reports" / "voice-sample-spanish.mp3").exists()
    sys.modules.pop("app", None)
