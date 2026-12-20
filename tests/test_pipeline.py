"""End-to-end tests of the job pipeline with the network / speech engine faked out."""
import json
import threading
import time
import urllib.request
from pathlib import Path

import pytest

from zimo_scribe import ai, engines, errors, formats, models, transcribe
from zimo_scribe.jobs import JobManager, ModelDownloads
from zimo_scribe.library import Library
from zimo_scribe.media_server import MediaServer
from zimo_scribe.settings import Settings

SEGS = [formats.seg(0, 4, "Hello and welcome to the show."), formats.seg(4, 9, "Today we talk about speech."),
        formats.seg(9, 14, "It runs on your own computer.")]


class FakeAI(ai.AIClient):
    def __init__(self, settings, ok=True):
        super().__init__(settings)
        self.ok = ok

    def usable(self):
        return [ai.BY_ID["gemini"]] if self.ok else []

    def chat(self, messages, only=None, max_tokens=None, temperature=0.3):
        u = messages[-1]["content"]
        if "JSON array of" in u:
            n = int(u.split("JSON array of ")[1].split()[0])
            return json.dumps([f"T{i}" for i in range(n)]), "gemini"
        if "chapters" in u:
            return '```json\n[{"t":0,"title":"Intro"},{"t":9,"title":"Main"}]\n```', "gemini"
        return "**TL;DR:** fine\n- [00:04] point", "gemini"


def setup(tmp_path, monkeypatch, ai_ok=True):
    s = Settings()
    lib = Library(s)
    monkeypatch.setattr(engines, "extract_info", lambda url, st, say=None, cancel=None: (
        {"title": "My Video", "duration": 14, "language": "en", "subtitles": {}, "automatic_captions": {},
         "webpage_url": url, "uploader": "Zed"}, {"name": "Standard", "opts": {}}))

    def fake_audio(url, folder, st, first, progress, say=None, cancel=None):
        folder.mkdir(parents=True, exist_ok=True)
        p = folder / "audio.mp3"
        p.write_bytes(b"ID3" + b"\0" * 2000)
        progress(1.0, 0)
        return p

    monkeypatch.setattr(engines, "download_audio", fake_audio)
    monkeypatch.setattr(models, "is_ready", lambda q: True)
    monkeypatch.setattr(models, "model_dir", lambda q: tmp_path / "m")
    monkeypatch.setattr(transcribe, "run", lambda audio, md, lang, q, prog, cancel=None, **k: (
        [dict(x) for x in SEGS], {"language": "en", "probability": 0.99, "duration": 14.0}) if (prog(14, 14) or True) else None)
    monkeypatch.setattr(transcribe, "convert_to_mp3", lambda src, dest, kbps, cancel=None: dest.write_bytes(b"ID3") or dest)
    jm = JobManager(s, lib, FakeAI(s, ai_ok), ModelDownloads(s))
    return s, lib, jm


def wait(jm, jid, timeout=10):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = next(x for x in jm.snapshot() if x["id"] == jid)
        if j["state"] in ("done", "error", "cancelled"):
            return j
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_url_job_whisper_with_ai(tmp_path, monkeypatch):
    s, lib, jm = setup(tmp_path, monkeypatch)
    ids = jm.enqueue_urls([{"url": "https://youtu.be/abc"}], {"extras": {"summary": True, "chapters": True},
                                                           "translate_to": "de", "source": "whisper"})
    j = wait(jm, ids[0])
    assert j["state"] == "done", j["error"]
    item = lib.get(j["item_id"])
    assert item["meta"]["method"] == "whisper" and item["has_audio"]
    assert "TL;DR" in item["ai"]["summary"]
    assert item["ai"]["chapters"][0]["title"] == "Intro"
    assert item["ai"]["translations"]["de"][1]["text"] == "T1"
    assert (Path(item["folder"]) / "subtitles.srt").exists() and not (Path(item["folder"]) / "_work").exists()
    assert all(x["state"] in ("done", "skipped") for x in j["steps"])


def test_captions_first(tmp_path, monkeypatch):
    s, lib, jm = setup(tmp_path, monkeypatch)
    info = {"title": "Cap Video", "duration": 14, "language": "en", "webpage_url": "u",
            "subtitles": {"en": [{"ext": "vtt", "url": "x"}]}, "automatic_captions": {},
            "chapters": [{"start_time": 0, "end_time": 7, "title": "Part one"}]}
    monkeypatch.setattr(engines, "extract_info", lambda url, st, say=None, cancel=None: (info, {"name": "Standard", "opts": {}}))
    monkeypatch.setattr(engines, "fetch_captions", lambda *a, **k: [dict(x) for x in SEGS])
    called = {"asr": 0}
    monkeypatch.setattr(transcribe, "run", lambda *a, **k: called.__setitem__("asr", 1))
    ids = jm.enqueue_urls([{"url": "https://youtu.be/abc"}], {})
    j = wait(jm, ids[0])
    assert j["state"] == "done", j["error"]
    item = lib.get(j["item_id"])
    assert item["meta"]["method"] == "captions" and called["asr"] == 0
    assert item["ai"]["chapters"] == [{"t": 0, "title": "Part one"}]
    assert item["has_audio"]  # audio is fetched afterwards for the player


def test_file_job_and_missing_key_warning(tmp_path, monkeypatch):
    s, lib, jm = setup(tmp_path, monkeypatch, ai_ok=False)
    f = tmp_path / "talk.mp4"
    f.write_bytes(b"x")
    ids = jm.enqueue_files([str(f)], {"extras": {"summary": True}})
    j = wait(jm, ids[0])
    assert j["state"] == "done" and j["warnings"][0]["code"] == "ai_no_key"
    assert lib.get(j["item_id"])["meta"]["source_type"] == "file"


def test_error_is_friendly_and_cleans_up(tmp_path, monkeypatch):
    s, lib, jm = setup(tmp_path, monkeypatch)

    def boom(*a, **k):
        raise errors.FriendlyError("yt_bot", details="Sign in to confirm you're not a bot")

    monkeypatch.setattr(engines, "download_audio", boom)
    ids = jm.enqueue_urls([{"url": "https://youtu.be/x"}], {"source": "whisper"})
    j = wait(jm, ids[0])
    assert j["state"] == "error" and j["error"]["code"] == "yt_bot" and "settings:network" in j["error"]["actions"]
    assert lib.list() == [] and not any(lib.root().iterdir())


def test_cancel(tmp_path, monkeypatch):
    s, lib, jm = setup(tmp_path, monkeypatch)
    gate = threading.Event()

    def slow(audio, md, lang, q, prog, cancel=None, **k):
        while not cancel.is_set():
            time.sleep(0.02)
        raise errors.Cancelled()

    monkeypatch.setattr(transcribe, "run", slow)
    ids = jm.enqueue_urls([{"url": "https://youtu.be/x"}], {"source": "whisper"})
    time.sleep(0.4)
    jm.cancel(ids[0])
    j = wait(jm, ids[0])
    assert j["state"] == "cancelled" and lib.list() == []


def test_update_lock_blocks_links_not_files(tmp_path, monkeypatch):
    s, lib, jm = setup(tmp_path, monkeypatch)
    jm.is_locked = lambda: True
    with pytest.raises(errors.FriendlyError) as e:
        jm.enqueue_urls([{"url": "https://x.com/v"}], {})
    assert e.value.code == "update_required"
    f = tmp_path / "a.mp3"
    f.write_bytes(b"x")
    assert jm.enqueue_files([str(f)], {})


def test_library_search_rename_delete_export(tmp_path, monkeypatch):
    s, lib, jm = setup(tmp_path, monkeypatch)
    ids = jm.enqueue_urls([{"url": "https://youtu.be/abc"}], {"source": "whisper"})
    item_id = wait(jm, ids[0])["item_id"]
    # (a slow job left over from an earlier test can still add a folder to this shared test directory: look at our own item)
    hits = [h for h in lib.list("own computer") if h["id"] == item_id]
    assert len(hits) == 1 and "own computer" in hits[0]["snippet"]
    assert lib.list("nonexistent") == []
    assert lib.rename(item_id, "Better title") and lib.get(item_id)["title"] == "Better title"
    for fmt in ("txt", "srt", "vtt", "md", "json", "docx", "csv", "html"):
        assert lib.export(item_id, fmt).exists()
    segs = lib.get(item_id)["segments"]
    segs[0]["text"] = "Edited line"
    lib.save_edits(item_id, segs, {})
    assert "Edited line" in (Path(lib.get(item_id)["folder"]) / "transcript.txt").read_text()
    assert lib.path_of("../x") is None and lib.path_of("") is None
    assert lib.delete(item_id) and item_id not in [x["id"] for x in lib.list()]


def test_media_server_range_and_token(tmp_path, monkeypatch):
    s, lib, jm = setup(tmp_path, monkeypatch)
    d = lib.root() / "item"
    d.mkdir()
    (d / "audio.mp3").write_bytes(bytes(range(256)) * 40)
    (d / "secret.txt").write_text("no")
    ms = MediaServer(lambda: lib.root())
    ms.start()
    url = ms.url("item", "audio.mp3")
    req = urllib.request.Request(url, headers={"Range": "bytes=10-19"})
    with urllib.request.urlopen(req) as r:
        assert r.status == 206 and r.read() == bytes(range(10, 20))
    with pytest.raises(Exception):
        urllib.request.urlopen(url.replace(ms.token, "wrong"))
    with pytest.raises(Exception):
        urllib.request.urlopen(ms.url("item", "secret.txt"))
    with pytest.raises(Exception):
        urllib.request.urlopen(ms.url("..", "audio.mp3"))
    ms.stop()


def test_ai_helpers():
    assert ai.extract_json('text ```json\n[1,2]\n``` more') == [1, 2]
    assert ai._parse_lines("1. a\n2. b", 2) == ["a", "b"]
    assert ai._parse_lines('["a"]', 2) is None
    fake = FakeAI(Settings())
    out = ai.translate(fake, SEGS, "de")
    assert [s["text"] for s in out] == ["T0", "T1", "T2"] and out[0]["start"] == 0
    assert ai.chapters(fake, SEGS)[1]["t"] == 9


def test_error_classification():
    assert errors.classify_code(RuntimeError("ERROR: Sign in to confirm you’re not a bot")) == "yt_bot"
    assert errors.classify_code(RuntimeError("Private video. Sign in")) == "yt_private"
    assert errors.classify_code(RuntimeError("<urlopen error [Errno -2] Name or service not known>")) == "network"
    assert errors.classify_code(OSError(28, "No space left on device")) == "disk_full"
    assert errors.classify_code(RuntimeError("weird")) == "unknown"


def test_caption_picker():
    info = {"language": "en", "subtitles": {"en": [1], "fr": [1]}, "automatic_captions": {"en-orig": [1], "de": [1]}}
    assert engines.pick_caption(info, "auto", False) == ("en", "manual")
    assert engines.pick_caption({"language": "fa", "subtitles": {}, "automatic_captions": {"fa-orig": [1], "en": [1]}},
                                "auto", False) is None
    assert engines.pick_caption({"language": "fa", "subtitles": {}, "automatic_captions": {"fa-orig": [1], "en": [1]}},
                                "auto", True) == ("fa-orig", "auto")


def test_settings_validation(tmp_path):
    s = Settings()
    s.update({"quality": "bogus", "font_size": 99, "theme": "light", "extras": {"summary": True, "x": 1}})
    a = s.all()
    assert a["quality"] == "balanced" and a["font_size"] == 24 and a["theme"] == "light"
    assert a["extras"]["summary"] is True and "x" not in a["extras"]
