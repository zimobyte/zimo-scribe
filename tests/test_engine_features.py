"""Word timings, graphics-card fallback, clean-audio filter, live preview, recorder parsing and recording."""
import time
from pathlib import Path

import numpy as np
import pytest

from zimo_scribe import formats, recorder, speakers, transcribe


# ---------------------------------------------------------------- word timings
def test_words_kept_only_while_they_match_the_text():
    w = [[0, 0.4, "Hello"], [0.5, 0.9, "big"], [1.0, 1.4, "world."]]
    s = formats.seg(0, 1.5, "Hello big world.", None, w)
    assert s["w"][1] == [0.5, 0.9, "big"]
    edited = formats.clean([dict(s, text="Hello small world.")])
    assert "w" not in edited[0]                          # edited line: back to line timing, never wrong highlights
    assert formats.clean([s])[0]["w"] == s["w"]
    assert formats.seg(0, 1, "x", None, [[0, 1]]).get("w") is None   # garbage words are ignored


def test_cues_use_real_word_times():
    words = "one two three four five six seven eight nine ten".split()
    w = [[i * 1.0, i * 1.0 + 0.5, x] for i, x in enumerate(words)]
    s = formats.seg(0, 10, " ".join(words), None, w)
    cues = formats.cues([s], max_chars=20)
    assert len(cues) > 1
    assert cues[1][0] == pytest.approx(float(len(cues[0][2].split())))     # second cue starts at its first real word


def test_merge_keeps_or_drops_words_correctly():
    a = formats.seg(0, 1, "Hello there", None, [[0, .4, "Hello"], [.5, 1, "there"]])
    b = formats.seg(1, 2, "my friend", None)
    assert "w" not in formats._join(a, b)
    c = formats.seg(1, 2, "my friend", None, [[1, 1.4, "my"], [1.5, 2, "friend"]])
    assert len(formats._join(a, c)["w"]) == 4


# ---------------------------------------------------------------- graphics card
class _Info:
    language, language_probability, duration = "en", 1.0, 3.0


class _Word:
    def __init__(self, s, e, w):
        self.start, self.end, self.word = s, e, w


class _Seg:
    def __init__(self, s, e, t):
        self.start, self.end, self.text = s, e, t
        self.words = [_Word(s, (s + e) / 2, t.split()[0]), _Word((s + e) / 2, e, " ".join(t.split()[1:]))]


class _Model:
    def __init__(self, fail=False):
        self.fail, self.kw = fail, {}

    def transcribe(self, samples, **kw):
        self.kw = kw

        def gen():
            if self.fail:
                raise RuntimeError("Library cublas64_12.dll is not found")
            yield _Seg(0, 1, "hello world")
            yield _Seg(1, 3, "second line")
        return gen(), _Info()


@pytest.fixture()
def quiet(monkeypatch):
    monkeypatch.setattr(transcribe, "decode_pcm", lambda a, c=None, clean=False: np.zeros(16000, dtype="float32"))
    transcribe._cache.update(dir=None, model=None, device="cpu", gpu_bad=False)
    yield
    transcribe._cache.update(dir=None, model=None, device="cpu", gpu_bad=False)


def test_resolve_device(monkeypatch, quiet):
    monkeypatch.setattr(transcribe, "gpu_count", lambda: 1)
    assert transcribe.resolve_device("auto") == "cuda"
    assert transcribe.resolve_device("cuda") == "cuda"
    assert transcribe.resolve_device("cpu") == "cpu"
    monkeypatch.setattr(transcribe, "gpu_count", lambda: 0)
    assert transcribe.resolve_device("auto") == "cpu"
    assert transcribe.resolve_device("cuda") == "cpu"            # asked for a card that is not there: still works


def test_card_failure_midway_retries_on_cpu(monkeypatch, quiet, tmp_path):
    monkeypatch.setattr(transcribe, "gpu_count", lambda: 1)
    calls = []

    def load(d, device="cpu"):
        calls.append(device)
        return _Model(fail=(device == "cuda"))
    monkeypatch.setattr(transcribe, "_load", load)
    segs, info = transcribe.run(tmp_path / "a.mp3", tmp_path, "en", "fast", lambda *a: None, device="auto")
    assert calls == ["cuda", "cpu"] and len(segs) == 2
    assert transcribe._cache["gpu_bad"] is True
    assert transcribe.resolve_device("auto") == "cpu"            # not tried again in this session
    assert segs[0]["w"][0][2] == "hello"


def test_load_falls_back_to_cpu_when_card_cannot_load(monkeypatch, quiet, tmp_path):
    import types
    tried = []

    class WM:
        def __init__(self, path, device="cpu", compute_type="int8", **k):
            tried.append((device, compute_type))
            if device == "cuda":
                raise RuntimeError("CUDA driver version is insufficient")
    monkeypatch.setitem(__import__("sys").modules, "faster_whisper", types.SimpleNamespace(WhisperModel=WM))
    m = transcribe._load(tmp_path, "cuda")
    assert tried == [("cuda", "float16"), ("cuda", "int8_float16"), ("cpu", "int8")]
    assert transcribe._cache["device"] == "cpu" and transcribe._cache["gpu_bad"] is True and m is not None


def test_words_flag_and_live_preview(monkeypatch, quiet, tmp_path):
    m = _Model()
    monkeypatch.setattr(transcribe, "_load", lambda d, device="cpu": m)
    live = []
    transcribe.run(tmp_path / "a.mp3", tmp_path, "en", "fast", lambda *a: None, words=False, on_segment=live.append)
    assert m.kw["word_timestamps"] is False and [d["text"] for d in live] == ["hello world", "second line"]
    transcribe.run(tmp_path / "a.mp3", tmp_path, "en", "fast", lambda *a: None)
    assert m.kw["word_timestamps"] is True


def test_clean_audio_filter_runs():
    """The noise/volume filter chain must be accepted by the bundled ffmpeg."""
    import shutil
    import subprocess
    ff = shutil.which("ffmpeg")
    if not ff:
        pytest.skip("no ffmpeg")
    r = subprocess.run([ff, "-v", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=1", "-af", transcribe.CLEAN_FILTER,
                        "-f", "null", "-"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


# ---------------------------------------------------------------- word-accurate speaker turns
def test_speaker_turn_inside_one_line_is_split():
    words = "yes I agree totally no wait I disagree".split()
    w = [[i * 0.5, i * 0.5 + 0.4, x, 0.93] for i, x in enumerate(words)]   # real speech models add a 4th value: how sure the word is
    s = formats.seg(0, 4, " ".join(words), None, w)
    turns = [(0.0, 2.0, 0), (2.0, 4.0, 1)]                 # voice change at 2.0 s = after "totally"
    out, n = speakers.assign([s], turns)
    assert n == 2 and len(out) == 2
    assert out[0]["text"] == "yes I agree totally" and out[0]["speaker"] == "S1"
    assert out[1]["text"] == "no wait I disagree" and out[1]["speaker"] == "S2"
    assert out[1]["start"] == pytest.approx(2.0) and out[1]["w"][0][2] == "no"


def test_tiny_blip_does_not_split_a_line():
    words = "this is one single thought spoken by one person".split()
    w = [[i * 0.5, i * 0.5 + 0.4, x] for i, x in enumerate(words)]
    s = formats.seg(0, 4.5, " ".join(words), None, w)
    out, n = speakers.assign([s], [(0.0, 4.5, 0), (1.9, 2.1, 1)])
    assert len(out) == 1


# ---------------------------------------------------------------- recorder
DSHOW_NEW = '''[dshow @ 000001] "Integrated Webcam" (video)
[dshow @ 000001]   Alternative name "@device_pnp_\\\\?\\usb#vid_1"
[dshow @ 000001] "Microphone (Realtek High Definition Audio)" (audio)
[dshow @ 000001]   Alternative name "@device_cm_{33D9A762}\\wave_{AAA}"
[dshow @ 000001] "Stereo Mix (Realtek(R) Audio)" (audio)
[dshow @ 000001]   Alternative name "@device_cm_{33D9A762}\\wave_{BBB}"
'''
DSHOW_OLD = '''[dshow @ 0000] DirectShow video devices (some may be both video and audio devices)
[dshow @ 0000]  "Integrated Webcam"
[dshow @ 0000]     Alternative name "@device_pnp_x"
[dshow @ 0000] DirectShow audio devices
[dshow @ 0000]  "Microphone Array (Intel)"
[dshow @ 0000]     Alternative name "@device_cm_{1}\\wave_{2}"
dummy: Immediate exit requested
'''


def test_parse_new_and_old_ffmpeg_layouts():
    d = recorder.parse_dshow(DSHOW_NEW)
    assert [x["name"] for x in d] == ["Microphone (Realtek High Definition Audio)", "Stereo Mix (Realtek(R) Audio)"]
    assert d[0]["id"].startswith("@device_cm_")           # the unique id is used for recording, the name for display
    d = recorder.parse_dshow(DSHOW_OLD)
    assert [x["name"] for x in d] == ["Microphone Array (Intel)"] and d[0]["id"].startswith("@device_cm_")


def test_recording_roundtrip_with_a_fake_microphone(tmp_path):
    import shutil
    if not shutil.which("ffmpeg"):
        pytest.skip("no ffmpeg")
    from zimo_scribe import engines
    r = recorder.Recorder(tmp_path)
    old = engines.ffmpeg_path
    engines.ffmpeg_path = lambda: shutil.which("ffmpeg")
    try:
        r.start(spec=("lavfi", "sine=frequency=440:sample_rate=44100"))
        time.sleep(1.6)
        st = r.state()
        assert st["recording"] and st["seconds"] >= 1 and st["level"] > -60
        with pytest.raises(Exception):
            r.start(spec=("lavfi", "sine"))                # already recording
        path = r.stop()
    finally:
        engines.ffmpeg_path = old
    assert path and path.exists() and path.suffix == ".mka"
    assert not r.state()["recording"]
    assert r.stop() is None


def test_bad_device_gives_a_clear_error(tmp_path):
    import shutil
    if not shutil.which("ffmpeg"):
        pytest.skip("no ffmpeg")
    from zimo_scribe import engines
    r = recorder.Recorder(tmp_path)
    old = engines.ffmpeg_path
    engines.ffmpeg_path = lambda: shutil.which("ffmpeg")
    try:
        with pytest.raises(Exception):
            r.start(spec=("lavfi", "nonexistent_source_xyz"))
    finally:
        engines.ffmpeg_path = old
    assert not r.state()["recording"]


def test_prune_removes_only_old_recordings(tmp_path):
    import os
    old, new = tmp_path / "Recording old.mka", tmp_path / "Recording new.mka"
    old.write_bytes(b"x"); new.write_bytes(b"x")
    os.utime(old, (time.time() - 30 * 86400,) * 2)
    recorder.prune(tmp_path)
    assert not old.exists() and new.exists()


# ---------------------------------------------------------------- confidence + inbox
def test_word_confidence_is_kept_and_bad_values_ignored():
    w = [[0, .4, "Hello", 0.93], [.5, .9, "wrld", 0.21], [1.0, 1.4, "x", 7]]
    s = formats.seg(0, 1.5, "Hello wrld x", None, w)
    assert s["w"][1][3] == 0.21 and len(s["w"][2]) == 3        # out-of-range confidence is dropped, the word stays
    assert formats.clean([s])[0]["w"][0][3] == 0.93


def test_transcribe_stores_probability(monkeypatch, tmp_path):
    class W2(_Word):
        probability = 0.4
    seg = _Seg(0, 1, "hello world")
    seg.words = [W2(0, .5, "hello"), W2(.5, 1, "world")]
    m = _Model()
    m.transcribe = lambda samples, **kw: (iter([seg]), _Info())
    monkeypatch.setattr(transcribe, "decode_pcm", lambda a, c=None, clean=False: np.zeros(16000, dtype="float32"))
    monkeypatch.setattr(transcribe, "_load", lambda d, device="cpu": m)
    segs, _ = transcribe.run(tmp_path / "a.mp3", tmp_path, "en", "fast", lambda *a: None, device="cpu")
    assert segs[0]["w"][0][3] == 0.4


def test_inbox_hands_files_to_the_running_copy(tmp_path):
    from zimo_scribe import inbox
    a, b, c = tmp_path / "a.mp3", tmp_path / "b.mp4", tmp_path / "notes.txt"
    for f in (a, b, c):
        f.write_bytes(b"x")
    box = tmp_path / "box"
    assert inbox.drop([str(a), str(tmp_path / "missing.mp3")], box) == 1
    assert inbox.drop([str(b), str(c)], box) == 2
    got = inbox.take(box)
    assert [Path(x).name for x in got] == ["a.mp3", "b.mp4"]    # only media; oldest first; not-media is ignored
    assert inbox.take(box) == []                                 # notes are consumed exactly once
    assert inbox.drop([], box) == 0


def test_inbox_ignores_stale_and_broken_notes(tmp_path):
    import os
    from zimo_scribe import inbox
    box = tmp_path / "box"
    box.mkdir()
    f = tmp_path / "a.mp3"
    f.write_bytes(b"x")
    old = box / "old.json"
    old.write_text('{"files": ["%s"]}' % str(f).replace("\\", "\\\\"))
    os.utime(old, (time.time() - 3 * 86400,) * 2)
    (box / "bad.json").write_text("{not json")
    assert inbox.take(box) == []
    assert list(box.glob("*.json")) == []
