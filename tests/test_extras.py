"""Starred items, ZIP export, offline filler removal and the watch folder."""
import time
import zipfile
from pathlib import Path

from zimo_scribe import formats
from zimo_scribe.library import Library
from zimo_scribe.settings import Settings
from zimo_scribe.watcher import Watcher


def make_item(lib, title, text="Hello there world."):
    folder = lib.new_folder(title, "")
    lib.write_transcript(folder, {"title": title, "language": "en", "method": "whisper"},
                         [formats.seg(0, 3, text)])
    return folder.name


def test_star_filter_and_flag(tmp_path):
    lib = Library(Settings())
    a, b = make_item(lib, "Alpha"), make_item(lib, "Beta")
    assert lib.set_starred(a, True) and not lib.set_starred("nope", True)
    assert [i["id"] for i in lib.list(starred_only=True)] == [a]
    assert {i["id"]: i["starred"] for i in lib.list()} == {a: True, b: False}
    lib.set_starred(a, False)
    assert lib.list(starred_only=True) == []


def test_zip_export_contains_every_item_and_keeps_unique_names(tmp_path):
    lib = Library(Settings())
    ids = [make_item(lib, "Same title"), make_item(lib, "Same title"), make_item(lib, "Other")]
    dest = tmp_path / "all.zip"
    n = lib.export_zip(ids + ["missing-id"], "txt", dest)
    assert n == 3
    names = zipfile.ZipFile(dest).namelist()
    assert len(names) == 3 and len({x.lower() for x in names}) == 3
    assert not list(tmp_path.glob("*.part"))
    assert lib.export_zip(["missing-id"], "txt", tmp_path / "none.zip") == 0 and not (tmp_path / "none.zip").exists()


def seg(t):
    return {"start": 0, "end": 1, "text": t, "speaker": None}


def test_fillers_english_and_stutters():
    out, n = formats.remove_fillers([seg("Um, so I think, uh, that the the plan works.")], "en")
    assert out[0]["text"] == "So I think, that the plan works." and n == 3
    out, _ = formats.remove_fillers([seg("Umbrella, error and hummus are real words.")], "en")
    assert out[0]["text"] == "Umbrella, error and hummus are real words."


def test_fillers_never_touch_meaningful_repeats_or_other_languages():
    out, n = formats.remove_fillers([seg("No no no, that that was very very good.")], "en")
    assert n == 0 and out[0]["text"].startswith("No no no")
    out, n = formats.remove_fillers([seg("este es el libro, eh, bueno")], "es")
    assert out[0]["text"] == "este es el libro, bueno" and n == 1
    out, n = formats.remove_fillers([seg("اوم، من فکر می‌کنم هوم که درسته. خسته ام")], "fa")
    assert "خسته ام" in out[0]["text"] and "اوم" not in out[0]["text"] and "هوم" not in out[0]["text"]


def test_fillers_drop_lines_that_become_empty():
    out, n = formats.remove_fillers([seg("Um."), seg("Real words here.")], "en")
    assert [s["text"] for s in out] == ["Real words here."] and n == 1


def test_api_tidy_fillers_returns_segments():
    from zimo_scribe.api import Api
    a = Api.__new__(Api)
    r = a.tidy_fillers([{"start": 0, "end": 2, "text": "Uh, hello"}], "en")
    assert r["ok"] and r["segments"][0]["text"] == "Hello" and r["removed"] == 1


# ---------------- watch folder
class Rec:
    def __init__(self):
        self.calls = []

    def __call__(self, paths):
        self.calls.append(list(paths))


def make_watcher(tmp_path, folder, on=True):
    s = Settings()
    s.update({"watch_folder": str(folder), "watch_on": on})
    rec = Rec()
    return s, rec, Watcher(s, rec, state_file=tmp_path / "ws.json", interval=60, stable_scans=2)


def test_watch_ignores_existing_files_then_takes_new_stable_ones(tmp_path):
    folder = tmp_path / "in"
    folder.mkdir()
    (folder / "old.mp3").write_bytes(b"x" * 100)
    s, rec, w = make_watcher(tmp_path, folder)
    assert w.scan_once() == []                      # baseline: old.mp3 is NOT processed
    (folder / "new.mp3").write_bytes(b"y" * 100)
    (folder / "notes.txt").write_text("hi")
    assert w.scan_once() == []                      # seen once: wait until the size has settled
    got = w.scan_once()
    assert [Path(p).name for p in got] == ["new.mp3"] and rec.calls == [got]
    assert w.scan_once() == [] and len(rec.calls) == 1     # only once


def test_watch_waits_while_a_file_is_still_growing(tmp_path):
    folder = tmp_path / "in"
    folder.mkdir()
    s, rec, w = make_watcher(tmp_path, folder)
    w.scan_once()
    f = folder / "big.mp4"
    f.write_bytes(b"a" * 10)
    w.scan_once()
    f.write_bytes(b"a" * 20)                         # still being copied
    assert w.scan_once() == []
    assert len(w.scan_once()) == 1


def test_watch_is_off_by_default_and_survives_restarts(tmp_path):
    folder = tmp_path / "in"
    folder.mkdir()
    s, rec, w = make_watcher(tmp_path, folder, on=False)
    (folder / "a.mp3").write_bytes(b"x" * 10)
    assert w.scan_once() == [] and w.scan_once() == [] and rec.calls == []
    s.update({"watch_on": True})
    w.scan_once()                                    # baseline includes a.mp3
    (folder / "b.mp3").write_bytes(b"x" * 10)
    w2 = Watcher(s, rec, state_file=tmp_path / "ws.json", interval=60, stable_scans=2)   # app restarted
    w2.scan_once()
    assert [Path(p).name for p in w2.scan_once()] == ["b.mp3"]
    w2.scan_once()
    assert len(rec.calls) == 1


def test_watch_missing_folder_is_harmless(tmp_path):
    s, rec, w = make_watcher(tmp_path, tmp_path / "gone")
    assert w.scan_once() == [] and rec.calls == []


def test_settings_set_rejects_bad_watch_folder(tmp_path):
    from zimo_scribe.api import Api
    a = Api.__new__(Api)
    a._settings = Settings()
    a._lib = Library(a._settings)
    a._log = __import__("logging").getLogger("t")
    a._watcher = Watcher(a._settings, Rec(), state_file=tmp_path / "w.json")
    assert not a.settings_set({"watch_folder": str(tmp_path / "nope")})["ok"]
    assert not a.settings_set({"watch_on": True})["ok"]
    d = tmp_path / "ok"
    d.mkdir()
    r = a.settings_set({"watch_folder": str(d), "watch_on": True})
    assert r["ok"] and r["settings"]["watch_on"] is True


def test_finish_hook_fires_for_success(tmp_path, monkeypatch):
    import test_pipeline as tp
    s, lib, jm = tp.setup(tmp_path, monkeypatch)
    seen = []
    jm.on_finished = lambda job, ok: seen.append((job["id"], ok))
    ids = jm.enqueue_urls([{"url": "https://youtu.be/abc"}], {})
    deadline = time.time() + 20
    while time.time() < deadline and not seen:
        time.sleep(0.1)
    assert seen == [(ids[0], True)]


def test_alert_setting_defaults_on_and_hook_errors_never_break_jobs():
    assert Settings().get("alert_done") is True
    from zimo_scribe.jobs import JobManager
    jm = JobManager.__new__(JobManager)
    jm.on_finished = lambda job, ok: 1 / 0
    jm._announce({"id": "x"}, True)               # must not raise
