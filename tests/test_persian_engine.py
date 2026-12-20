"""Nava (Persian-only model): which model is picked, how audio is cut into pieces, and that every piece is transcribed alone."""
import sys
import threading
import types

import numpy as np

from zimo_scribe import models, transcribe

SR = 16000


def test_plan_chunks_joins_small_gaps_and_respects_the_limit():
    sp = lambda a, b: {"start": int(a * SR), "end": int(b * SR)}  # noqa: E731
    out = transcribe.plan_chunks([sp(0, 5), sp(5.3, 9), sp(9.4, 15), sp(20, 24), sp(30, 31)])
    assert out[0] == (0.0, 9.0)                      # joined: pause 0.3 s, still under 14 s
    assert out[1] == (9.4, 15.0)                     # adding it would pass 14 s
    assert out[2] == (20.0, 24.0)
    assert out[3] == (30.0, 31.0)                    # a lone short piece is kept (nothing to join it to)
    assert transcribe.plan_chunks([]) == []


def test_plan_chunks_attaches_a_very_short_piece_to_the_next():
    sp = lambda a, b: {"start": int(a * SR), "end": int(b * SR)}  # noqa: E731
    out = transcribe.plan_chunks([sp(0, 1.0), sp(2.5, 8)])
    assert out == [(0.0, 8.0)]


def test_pick_engine(monkeypatch):
    monkeypatch.setattr(models, "is_ready", lambda q: False)
    assert models.pick_engine("balanced", "fa") == "balanced"       # not installed, small quality: no 1.6 GB surprise
    assert models.pick_engine("best", "fa") == "nava"               # same size as the normal best model
    assert models.pick_engine("best", "en") == "best"
    assert models.pick_engine("best", "fa", "whisper") == "best"    # user turned it off
    monkeypatch.setattr(models, "is_ready", lambda q: q == "nava")
    assert models.pick_engine("fast", "fa") == "nava"               # installed on purpose
    assert models.pick_engine("fast", "") == "fast"


def test_nava_is_in_the_model_list():
    assert "nava" in models.MODELS and models.MODELS["nava"]["repo"] == "Nimruz/Nava-ct2"
    assert {m["key"] for m in models.status()} >= {"fast", "balanced", "best", "nava"}


class _Seg:
    def __init__(self, text):
        self.text = text


class _Model:
    def __init__(self):
        self.calls = []
        self.texts = iter(["سلام دنیا", "این یک آزمایش است", "تمام"])

    def transcribe(self, piece, **kw):
        self.calls.append((len(piece) / SR, kw))
        return iter([_Seg(next(self.texts))]), None


def test_run_chunked_transcribes_each_piece_alone_with_its_times(monkeypatch, tmp_path):
    vad = types.ModuleType("faster_whisper.vad")
    vad.VadOptions = lambda **kw: kw
    vad.get_speech_timestamps = lambda samples, opts=None, **kw: [
        {"start": 1 * SR, "end": 5 * SR}, {"start": 10 * SR, "end": 15 * SR}, {"start": 40 * SR, "end": 44 * SR}]
    pkg = types.ModuleType("faster_whisper")
    monkeypatch.setitem(sys.modules, "faster_whisper", pkg)
    monkeypatch.setitem(sys.modules, "faster_whisper.vad", vad)
    model = _Model()
    monkeypatch.setattr(transcribe, "_load", lambda d, dev: model)
    monkeypatch.setattr(transcribe, "decode_pcm", lambda a, c=None, clean=False: np.zeros(50 * SR, dtype=np.float32))
    seen, prog = [], []
    segs, info = transcribe._run_chunked(tmp_path / "a.mp3", tmp_path, "fa", "nava", lambda p, d: prog.append((p, d)),
                                         threading.Event(), "cpu", False, seen.append)
    assert [s["text"] for s in segs] == ["سلام دنیا", "این یک آزمایش است", "تمام"]
    assert [round(s["start"], 1) for s in segs] == [1.0, 10.0, 40.0]
    assert [round(s["end"], 1) for s in segs] == [5.0, 15.0, 44.0]
    assert all(kw["without_timestamps"] is True and kw["language"] == "fa" and kw["vad_filter"] is False for _, kw in model.calls)
    assert info["language"] == "fa" and info["duration"] == 50.0
    assert len(seen) == 3 and prog[-1] == (44.0, 50.0)
    assert all(s.get("words") in (None, []) for s in segs)


def test_run_chunked_stops_when_cancelled(monkeypatch, tmp_path):
    import pytest
    from zimo_scribe.errors import Cancelled
    vad = types.ModuleType("faster_whisper.vad")
    vad.VadOptions = lambda **kw: kw
    vad.get_speech_timestamps = lambda s, o=None, **kw: [{"start": 0, "end": 3 * SR}]
    monkeypatch.setitem(sys.modules, "faster_whisper", types.ModuleType("faster_whisper"))
    monkeypatch.setitem(sys.modules, "faster_whisper.vad", vad)
    monkeypatch.setattr(transcribe, "_load", lambda d, dev: _Model())
    monkeypatch.setattr(transcribe, "decode_pcm", lambda a, c=None, clean=False: np.zeros(5 * SR, dtype=np.float32))
    ev = threading.Event()
    ev.set()
    with pytest.raises(Cancelled):
        transcribe._run_chunked(tmp_path / "a.mp3", tmp_path, "fa", "nava", lambda p, d: None, ev, "cpu", False, None)
