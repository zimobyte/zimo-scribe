"""Automatic speaker labels: the pure assignment logic, the model download and the wiring to sherpa-onnx (faked)."""
import sys
import threading
import types

import numpy as np
import pytest

from zimo_scribe import formats, models, speakers, transcribe
from zimo_scribe.errors import Cancelled, FriendlyError


def S(a, b, text="x"):
    return formats.seg(a, b, text)


def test_assign_uses_the_voice_with_most_overlap_and_numbers_by_first_appearance():
    segs = [S(0, 4), S(4, 9), S(9, 12), S(12, 20)]
    turns = [(0, 4.2, 7), (4.2, 12.5, 3), (12.5, 20, 7)]
    out, n = speakers.assign(segs, turns)
    assert n == 2 and [s["speaker"] for s in out] == ["S1", "S2", "S2", "S1"]


def test_assign_smooths_tiny_interruptions_and_fills_gaps():
    segs = [S(0, 5), S(5, 5.8), S(5.8, 10), S(30, 33)]
    turns = [(0, 5, 0), (5, 5.8, 1), (5.8, 10, 0)]
    out, n = speakers.assign(segs, turns)
    assert [s["speaker"] for s in out] == ["S1", "S1", "S1", "S1"] and n == 1     # a 0.8 s blip is not a new speaker; the last line continues


def test_assign_handles_empty_inputs_and_caps_the_number_of_voices():
    assert speakers.assign([S(0, 1)], []) == ([S(0, 1)], 0)
    segs = [S(i * 2, i * 2 + 2) for i in range(14)]
    turns = [(i * 2, i * 2 + 2, i) for i in range(14)]
    out, n = speakers.assign(segs, turns, max_speakers=10)
    assert n == 10 and all(s["speaker"] for s in out)


def test_names_use_the_prefix():
    assert speakers.names(2, "گوینده") == {"S1": "گوینده 1", "S2": "گوینده 2"}


def fake_fetch(sizes):
    def fetch(opener, url, dest, cancel, on_bytes, required):
        n = sizes[dest.name]
        dest.write_bytes(b"\0" * n)
        on_bytes(n)
        return True
    return fetch


def test_ensure_downloads_both_models_once_and_checks_sizes(tmp_path, monkeypatch):
    monkeypatch.setattr(models, "_fetch_file", fake_fetch({speakers.SEG["file"]: 6_000_000, speakers.EMB["file"]: 28_000_000}))
    seen = []
    d = speakers.ensure(lambda a, b: seen.append((a, b)))
    assert speakers.is_ready() and (d / ".complete").exists() and seen[-1][0] == seen[-1][1]
    monkeypatch.setattr(models, "_fetch_file", lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not download again")))
    speakers.ensure()


def test_ensure_rejects_a_wrong_sized_file_and_reports_a_friendly_error(tmp_path, monkeypatch):
    monkeypatch.setattr(models, "_fetch_file", fake_fetch({speakers.SEG["file"]: 100, speakers.EMB["file"]: 28_000_000}))
    with pytest.raises(FriendlyError) as e:
        speakers.ensure()
    assert e.value.code == "speakers_download" and not speakers.is_ready()


def install_fake_sherpa(monkeypatch, turns, record):
    m = types.ModuleType("sherpa_onnx")

    class Cfg:
        def __init__(self, **kw):
            record["cfg"] = kw

        def validate(self):
            return True

    class Obj:
        def __init__(self, **kw):
            self.kw = kw

    class SD:
        sample_rate = 16000

        def __init__(self, cfg):
            pass

        def process(self, samples, callback=None):
            record["samples"] = len(samples)
            for i in range(1, 4):
                record.setdefault("cb", []).append(callback(i, 3))
            res = [types.SimpleNamespace(start=a, end=b, speaker=k) for a, b, k in turns]
            return types.SimpleNamespace(sort_by_start_time=lambda: res)

    m.OfflineSpeakerDiarizationConfig = Cfg
    m.OfflineSpeakerSegmentationModelConfig = Obj
    m.OfflineSpeakerSegmentationPyannoteModelConfig = Obj
    m.SpeakerEmbeddingExtractorConfig = Obj
    m.FastClusteringConfig = Obj
    m.OfflineSpeakerDiarization = SD
    monkeypatch.setitem(sys.modules, "sherpa_onnx", m)


def ready_models(monkeypatch):
    monkeypatch.setattr(models, "_fetch_file", fake_fetch({speakers.SEG["file"]: 6_000_000, speakers.EMB["file"]: 28_000_000}))
    speakers.ensure()


def test_diarize_wires_up_sherpa_and_returns_turns(tmp_path, monkeypatch):
    ready_models(monkeypatch)
    rec = {}
    install_fake_sherpa(monkeypatch, [(0.0, 3.0, 0), (3.0, 6.0, 1)], rec)
    monkeypatch.setattr(transcribe, "decode_pcm", lambda a, c=None: np.zeros(16000 * 6, dtype="float32"))
    prog = []
    out = speakers.diarize(tmp_path / "a.mp3", 2, prog.append)
    assert out == [(0.0, 3.0, 0), (3.0, 6.0, 1)] and rec["samples"] == 96000 and prog[-1] == 1.0 and rec["cb"] == [0, 0, 0]
    assert rec["cfg"]["clustering"].kw == {"num_clusters": 2, "threshold": 0.5}
    speakers.diarize(tmp_path / "a.mp3", 0)
    assert rec["cfg"]["clustering"].kw["num_clusters"] == -1


def test_diarize_cancel_and_missing_engine(tmp_path, monkeypatch):
    ready_models(monkeypatch)
    install_fake_sherpa(monkeypatch, [(0, 1, 0)], {})
    monkeypatch.setattr(transcribe, "decode_pcm", lambda a, c=None: np.zeros(32000, dtype="float32"))
    ev = threading.Event()
    ev.set()
    with pytest.raises(Cancelled):
        speakers.diarize(tmp_path / "a.mp3", 0, cancel=ev)
    monkeypatch.setitem(sys.modules, "sherpa_onnx", None)
    with pytest.raises(FriendlyError) as e:
        speakers.diarize(tmp_path / "a.mp3", 0)
    assert e.value.code == "speakers_engine"


def test_job_labels_speakers_and_survives_failures(tmp_path, monkeypatch):
    import test_pipeline as tp
    s, lib, jm = tp.setup(tmp_path, monkeypatch)
    monkeypatch.setattr(speakers, "ensure", lambda *a, **k: tmp_path)
    monkeypatch.setattr(speakers, "diarize", lambda audio, n, prog, cancel: [(0, 4.5, 0), (4.5, 14, 1)])
    ids = jm.enqueue_urls([{"url": "https://youtu.be/abc"}], {"source": "whisper", "speakers": 1})
    j = tp.wait(jm, ids[0])
    assert j["state"] == "done", j["error"]
    item = lib.get(j["item_id"])
    assert [x["speaker"] for x in item["segments"]] == ["S1", "S2", "S2"]
    assert item["speakers"] == {"S1": "Speaker 1", "S2": "Speaker 2"}

    def boom(*a, **k):
        raise FriendlyError("speakers_engine", "no engine")
    monkeypatch.setattr(speakers, "diarize", boom)
    ids = jm.enqueue_urls([{"url": "https://youtu.be/def"}], {"source": "whisper", "speakers": 1})
    j = tp.wait(jm, ids[0])
    assert j["state"] == "done" and j.get("speaker_note") == "speakers_engine"
    assert all(x["speaker"] is None for x in lib.get(j["item_id"])["segments"])


def test_api_detect_speakers(tmp_path, monkeypatch):
    import test_pipeline as tp
    from zimo_scribe.api import Api
    s, lib, jm = tp.setup(tmp_path, monkeypatch)
    ids = jm.enqueue_urls([{"url": "https://youtu.be/abc"}], {"source": "whisper"})
    item_id = tp.wait(jm, ids[0])["item_id"]
    a = Api.__new__(Api)
    a._settings, a._lib, a._remote = s, lib, {}
    a._log = __import__("logging").getLogger("t")
    monkeypatch.setattr(speakers, "ensure", lambda *x, **k: tmp_path)
    monkeypatch.setattr(speakers, "diarize", lambda audio, n: [(0, 4.5, 0), (4.5, 14, 1)])
    r = a.detect_speakers(item_id, 2, "گوینده")
    assert r["ok"] and r["count"] == 2 and r["speakers"]["S2"] == "گوینده 2" and r["segments"][1]["speaker"] == "S2"
    (lib.path_of(item_id) / "audio.mp3").unlink()
    r = a.detect_speakers(item_id, 0)
    assert not r["ok"] and r["error"]["code"] == "speakers_audio"
    assert not a.detect_speakers("nope")["ok"]
