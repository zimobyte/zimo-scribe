"""Parakeet (European languages) engine: choice rules, download check, the sherpa-onnx wiring (faked) and the Whisper fallback."""
import sys
import threading
import types

import numpy as np
import pytest

from zimo_scribe import models, transcribe
from zimo_scribe.errors import Cancelled, FriendlyError


def test_model_is_registered_with_real_file_names():
    m = models.MODELS["parakeet"]
    assert m["repo"] == "csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8"
    assert set(m["files"]) == {"encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt"}
    assert len(models.PARAKEET_LANGS) == 25 and "fa" not in models.PARAKEET_LANGS and "de" in models.PARAKEET_LANGS
    assert "parakeet" in {x["key"] for x in models.status()}


def test_pick_engine_uses_parakeet_only_when_installed_and_language_named(monkeypatch):
    monkeypatch.setattr(models, "is_ready", lambda q: q == "parakeet")
    assert models.pick_engine("balanced", "de") == "parakeet"
    assert models.pick_engine("best", "en-US") == "parakeet"
    assert models.pick_engine("balanced", "auto") == "balanced"        # never guessed from "auto": it could be Arabic
    assert models.pick_engine("balanced", "") == "balanced"
    assert models.pick_engine("balanced", "ja") == "balanced"          # not one of the 25
    assert models.pick_engine("balanced", "de", "nava", "whisper") == "balanced"   # switched off in Settings
    monkeypatch.setattr(models, "is_ready", lambda q: False)
    assert models.pick_engine("balanced", "de") == "balanced"          # no surprise 671 MB download


def test_is_ready_looks_for_the_encoder_file(tmp_path, monkeypatch):
    monkeypatch.setenv("ZIMO_SCRIBE_DATA_DIR", str(tmp_path))
    d = models.model_dir("parakeet")
    d.mkdir(parents=True)
    (d / ".complete").write_text("{}")
    assert models.is_ready("parakeet") is False
    (d / "encoder.int8.onnx").write_bytes(b"x")
    assert models.is_ready("parakeet") is True


def test_download_fetches_the_four_files_and_rejects_a_cut_off_encoder(tmp_path, monkeypatch):
    monkeypatch.setenv("ZIMO_SCRIBE_DATA_DIR", str(tmp_path))
    got = []

    def fake_fetch(opener, url, dest, cancel, on_bytes, required):
        got.append(url.rsplit("/", 1)[1])
        dest.write_bytes(b"x" * 10)
        return True

    monkeypatch.setattr(models, "_fetch_file", fake_fetch)
    with pytest.raises(FriendlyError):                                   # tiny encoder = incomplete download
        models.ensure("parakeet", lambda a, b: None)
    assert got[:4] == ["encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt"]
    assert not models.is_ready("parakeet")
    # a Whisper model still asks for its own file list
    assert models._files("fast")[0] == models.REQUIRED


def test_words_from_tokens():
    w = transcribe.words_from_tokens(["\u2581Hel", "lo", "\u2581wor", "ld", "."], [0.0, 0.2, 0.6, 0.8, 1.0], piece_end=1.4, offset=10.0)
    assert [x[2] for x in w] == ["Hello", "world."]
    assert w[0][0] == 10.0 and w[1][0] == pytest.approx(10.6) and w[1][1] <= 11.5
    assert transcribe.words_from_tokens([], [], 1) is None
    assert transcribe.words_from_tokens(["a"], [0.1, 0.2], 1) is None


def install_fake_sherpa(monkeypatch, texts, record):
    m = types.ModuleType("sherpa_onnx")

    class Stream:
        def __init__(self): self.result = None
        def accept_waveform(self, sr, x): record["sr"] = sr; record["lens"].append(len(x))

    class Rec:
        i = 0
        def create_stream(self): return Stream()
        def decode_stream(self, st):
            t = texts[Rec.i % len(texts)]; Rec.i += 1
            st.result = types.SimpleNamespace(text=t, tokens=["\u2581" + w for w in t.split()],
                                              timestamps=[0.1 * k for k in range(len(t.split()))])

    class OfflineRecognizer:
        @staticmethod
        def from_transducer(**kw):
            record["kw"] = kw
            return Rec()

    m.OfflineRecognizer = OfflineRecognizer
    monkeypatch.setitem(sys.modules, "sherpa_onnx", m)


def setup_audio(monkeypatch, seconds=20):
    monkeypatch.setattr(transcribe, "decode_pcm", lambda a, c=None, clean=False: np.zeros(seconds * 16000, dtype=np.float32))
    monkeypatch.setattr(transcribe, "_speech_spans", lambda s: [{"start": 16000, "end": 6 * 16000}, {"start": 10 * 16000, "end": 15 * 16000}])
    transcribe.release()


def test_run_parakeet_wires_up_sherpa_and_returns_lines_with_words(tmp_path, monkeypatch):
    rec = {"lens": []}
    install_fake_sherpa(monkeypatch, ["guten tag zusammen", "wie geht es"], rec)
    setup_audio(monkeypatch)
    prog, live = [], []
    segs, info = transcribe.run(tmp_path / "a.mp3", tmp_path, "de", "parakeet", lambda p, d: prog.append((p, d)),
                                on_segment=live.append, engine="parakeet")
    kw = rec["kw"]
    assert kw["model_type"] == "nemo_transducer" and kw["encoder"].endswith("encoder.int8.onnx") and kw["tokens"].endswith("tokens.txt")
    assert rec["sr"] == 16000 and len(rec["lens"]) == 2
    assert [s["text"] for s in segs] == ["guten tag zusammen", "wie geht es"] and len(live) == 2
    assert segs[0]["start"] == 1.0 and segs[0]["end"] == 6.0
    assert [w[2] for w in segs[0]["w"]] == ["guten", "tag", "zusammen"] and segs[0]["w"][0][0] == pytest.approx(0.85)
    assert info["language"] == "de" and prog[-1][0] == 15.0
    transcribe.release()


def test_run_parakeet_can_be_cancelled(tmp_path, monkeypatch):
    install_fake_sherpa(monkeypatch, ["a b"], {"lens": []})
    setup_audio(monkeypatch)
    ev = threading.Event(); ev.set()
    with pytest.raises(Cancelled):
        transcribe.run(tmp_path / "a.mp3", tmp_path, "de", "parakeet", lambda p, d: None, cancel=ev, engine="parakeet")
    transcribe.release()


def test_missing_or_broken_sherpa_becomes_a_friendly_error(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "sherpa_onnx", None)
    setup_audio(monkeypatch)
    with pytest.raises(FriendlyError) as e:
        transcribe.run(tmp_path / "a.mp3", tmp_path, "de", "parakeet", lambda p, d: None, engine="parakeet")
    assert e.value.code == "model_load"


def test_no_speech_is_reported(tmp_path, monkeypatch):
    install_fake_sherpa(monkeypatch, [""], {"lens": []})
    setup_audio(monkeypatch)
    with pytest.raises(FriendlyError) as e:
        transcribe.run(tmp_path / "a.mp3", tmp_path, "de", "parakeet", lambda p, d: None, engine="parakeet")
    assert e.value.code == "no_audio"
    transcribe.release()


# ---------------------------------------------------------------- fallback to Whisper
def test_job_falls_back_to_whisper_when_parakeet_breaks(tmp_path, monkeypatch):
    from test_pipeline import setup, wait, SEGS
    s, lib, jm = setup(tmp_path, monkeypatch)
    monkeypatch.setattr(models, "is_ready", lambda q: True)
    calls = []

    def fake_run(audio, md, lang, q, prog, cancel=None, **k):
        calls.append((q, k.get("engine")))
        if q == "parakeet":
            raise FriendlyError("model_load", details="sherpa too old")
        prog(14, 14)
        return [dict(x) for x in SEGS], {"language": "de", "probability": 0.9, "duration": 14.0}

    monkeypatch.setattr(transcribe, "run", fake_run)
    ids = jm.enqueue_urls([{"url": "https://youtu.be/abc"}], {"source": "whisper", "lang": "de", "quality": "balanced"})
    j = wait(jm, ids[0])
    assert j["state"] == "done", j["error"]
    assert calls == [("parakeet", "parakeet"), ("balanced", "")]


def test_job_uses_parakeet_when_it_works(tmp_path, monkeypatch):
    from test_pipeline import setup, wait, SEGS
    s, lib, jm = setup(tmp_path, monkeypatch)
    calls = []

    def fake_run(audio, md, lang, q, prog, cancel=None, **k):
        calls.append((q, k.get("engine")))
        prog(14, 14)
        return [dict(x) for x in SEGS], {"language": "de", "probability": 0.9, "duration": 14.0}

    monkeypatch.setattr(transcribe, "run", fake_run)
    ids = jm.enqueue_urls([{"url": "https://youtu.be/abc"}], {"source": "whisper", "lang": "de", "quality": "balanced"})
    assert wait(jm, ids[0])["state"] == "done"
    assert calls == [("parakeet", "parakeet")]


def test_job_does_not_retry_when_there_is_simply_no_speech(tmp_path, monkeypatch):
    from test_pipeline import setup, wait
    s, lib, jm = setup(tmp_path, monkeypatch)
    calls = []

    def fake_run(audio, md, lang, q, prog, cancel=None, **k):
        calls.append(q)
        raise FriendlyError("no_audio", "No speech was found in this audio.")

    monkeypatch.setattr(transcribe, "run", fake_run)
    ids = jm.enqueue_urls([{"url": "https://youtu.be/abc"}], {"source": "whisper", "lang": "de", "quality": "balanced"})
    assert wait(jm, ids[0])["state"] == "error"
    assert calls == ["parakeet"]


# ---------------------------------------------------------------- dictation
def test_dictation_prefers_parakeet_and_falls_back(tmp_path, monkeypatch):
    import time
    from test_dictation import make, wait_idle
    from zimo_scribe import dictation as dm
    d, pasted, beeps, _ = make(tmp_path, monkeypatch, dictation_language="de", ready={"parakeet", "fast"})
    calls = []

    def tr(audio, md, lang, q, prog, cancel, **kw):
        calls.append((q, kw.get("engine")))
        if q == "parakeet":
            raise FriendlyError("model_load", details="broken")
        return [{"text": "hallo welt", "start": 0, "end": 1}], {}

    d._transcribe = tr
    d.start(); time.sleep(dm.MIN_SECONDS + 0.05); d.stop(); wait_idle(d)
    assert calls == [("parakeet", "parakeet"), ("fast", None)] and pasted == ["hallo welt"]


def test_dictation_ignores_parakeet_for_auto_language(tmp_path, monkeypatch):
    from test_dictation import make
    d, *_ = make(tmp_path, monkeypatch, ready={"parakeet", "fast"})
    assert d._model()[0] == "fast"
