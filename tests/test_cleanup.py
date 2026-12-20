"""Shorten pauses, remove um/uh, cut selected lines, captions on video. Planning is checked exactly; cutting uses the real ffmpeg."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from zimo_scribe import clips, engines, errors, formats, winutil
from test_newfeatures import api, lib  # noqa: F401  (fixtures: a library with one item, and an Api)

FF = engines.ffmpeg_path()
needs_ffmpeg = pytest.mark.skipif(not (shutil.which(FF) or Path(FF).is_file()), reason="ffmpeg not available")


def seg(a, b, text="x", w=None):
    d = {"start": a, "end": b, "text": text}
    if w:
        d["w"] = w
    return d


def duration(path):
    err = subprocess.run([FF, "-i", str(path)], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", err)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


# ---------------------------------------------------------------- planning
def test_short_pauses_stay_and_long_ones_shrink():
    r = clips.silence_ranges([seg(0, 2), seg(2.5, 4), seg(10, 12)])
    assert r == [(0.0, 4.15), (9.85, 12.15)]                    # the 0.5 s pause stays, the 6 s one becomes about 0.3 s
    assert clips.silence_ranges([seg(0, 2, "  ")]) == []


def test_fillers_are_found_through_word_timing():
    w = [[0.0, 0.4, "Hello"], [0.5, 0.9, "um,"], [1.0, 1.5, "world"], [2.0, 2.2, "the"]]
    assert clips.filler_cuts([seg(0, 2.2, "Hello um, world the", w)], "en") == [(0.5, 0.9)]
    assert clips.filler_cuts([seg(0, 2, "um die Ecke", [[0, 0.3, "um"]])], "de") == []     # "um" is a real German word
    assert clips.filler_cuts([seg(0, 1, "uh hello")], "en") == []                          # no word timing: left alone
    assert clips.filler_cuts([seg(0, 4, "uh", [[0, 3.0, "uh"]])], "en") == []              # a 3 s "uh" is a timing error


def test_plan_combines_silence_fillers_and_selected_lines():
    segs = [seg(0, 4, "a um b", [[1.0, 1.4, "um"]]), seg(10, 12, "c"), seg(13, 15, "d")]
    r = clips.plan_cleanup(segs, lang="en")
    assert r[0] == (0.0, 1.0) and r[1][0] == pytest.approx(1.4) and r[1][1] == pytest.approx(4.15)
    r2 = clips.plan_cleanup(segs, fillers=False, remove=(10, 12))
    assert all(not (a < 11 < b) for a, b in r2)                 # the selected lines are gone
    r3 = clips.plan_cleanup(segs, silence=False, fillers=False, remove=(4.5, 9.5))
    assert r3[0][0] == 0.0 and (4.5, 9.5) not in r3 and r3[-1][1] > 15


def test_nothing_left_is_an_error(tmp_path):
    (tmp_path / "a.mp3").write_bytes(b"x")
    with pytest.raises(ValueError):
        clips.render_cut(tmp_path / "a.mp3", [], tmp_path / "o.mp3", FF)


# ---------------------------------------------------------------- real cutting
@needs_ffmpeg
def test_render_cut_joins_the_kept_parts(tmp_path):
    src = tmp_path / "in.mp3"
    subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=12", str(src)], check=True)
    out = clips.render_cut(src, [(0, 2), (8, 10)], tmp_path / "o" / "out.mp3", FF)
    assert out.exists() and 3.6 <= duration(out) <= 4.6
    with pytest.raises(FileNotFoundError):
        clips.render_cut(tmp_path / "none.mp3", [(0, 1)], tmp_path / "x.mp3", FF)


@needs_ffmpeg
def test_render_cut_video_keeps_picture_and_sound(tmp_path):
    src = tmp_path / "in.mp4"
    r = subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=15:duration=8", "-f", "lavfi", "-i",
                        "sine=frequency=300:duration=8", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(src)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        pytest.skip("this ffmpeg cannot make a test video")
    out = clips.render_cut(src, [(0, 2), (5, 7)], tmp_path / "out.mp4", FF, video=True)
    err = subprocess.run([FF, "-i", str(out)], capture_output=True, text=True).stderr
    assert "Video:" in err and "Audio:" in err and 3.5 <= duration(out) <= 4.8


def test_output_names_do_not_overwrite(tmp_path):
    a = clips.output_path(tmp_path, "My: talk?", "cleaned", ".mp3")
    a.write_bytes(b"x")
    b = clips.output_path(tmp_path, "My: talk?", "cleaned", ".mp3")
    assert a != b and ":" not in a.name and b.name.endswith("2.mp3")


# ---------------------------------------------------------------- burn-in (the command only: this sandbox's ffmpeg has no caption filter)
def test_burn_captions_builds_a_safe_command(tmp_path, monkeypatch):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x" * 1000)
    seen = {}
    monkeypatch.setattr(clips, "has_filter", lambda ff, name: True)

    def fake_run(cmd, cwd=None, timeout=0):
        seen["cmd"], seen["cwd"] = cmd, cwd
        assert (Path(cwd) / "subs.srt").read_text(encoding="utf-8").startswith("1\n")
        Path(cmd[-1]).write_bytes(b"y" * 1000)

    monkeypatch.setattr(clips, "_run_ffmpeg", fake_run)
    out = clips.burn_captions(video, [formats.seg(0, 2, "Hello there")], tmp_path / "o" / "out.mp4", FF, size=26, position="top")
    vf = seen["cmd"][seen["cmd"].index("-vf") + 1]
    assert vf.startswith("subtitles=subs.srt:force_style='") and "FontSize=26" in vf and "Alignment=6" in vf
    assert "C:" not in vf and out.exists()                       # no absolute path inside the filter: nothing to escape on Windows


def test_burn_needs_a_ffmpeg_that_can_draw_captions(tmp_path, monkeypatch):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x" * 1000)
    monkeypatch.setattr(clips, "has_filter", lambda ff, name: False)
    with pytest.raises(RuntimeError, match="cannot draw captions"):
        clips.burn_captions(video, [formats.seg(0, 2, "Hi")], tmp_path / "o.mp4", FF)


# ---------------------------------------------------------------- the Api
@needs_ffmpeg
def test_cleanup_export_saves_a_shorter_file(api, monkeypatch):
    monkeypatch.setattr(winutil, "reveal", lambda p: None)
    item = api._lib.get(api._iid)
    segs = [seg(0, 2, "one", [[0.5, 0.8, "um"]]), seg(8, 10, "two")]
    r = api.cleanup_export(api._iid, segs, {})
    assert not r["ok"] and r["error"]["code"] == "cut_failed"        # the item has no audio.mp3 yet
    subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=12", str(Path(item["folder"]) / "audio.mp3")], check=True)
    r = api.cleanup_export(api._iid, segs, {})
    assert r["ok"] and Path(r["path"]).exists() and not r["video"] and r["saved_seconds"] >= 6
    assert 3.0 <= duration(r["path"]) <= 4.6
    r = api.cleanup_export(api._iid, segs, {"silence": False, "fillers": False, "remove": {"start": 8, "end": 10}})
    assert r["ok"] and "(cut)" in Path(r["path"]).name
    assert api.cleanup_export(api._iid, segs, {"silence": False, "fillers": False})["error"]["code"] == "cut_failed"   # nothing chosen
    assert api.burn_export(api._iid, segs)["need_video"] is True      # no original video on this PC: the screen must ask for one
