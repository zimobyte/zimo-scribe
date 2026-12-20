import time
from pathlib import Path

import pytest

from zimo_scribe import dictation as dm
from zimo_scribe.errors import FriendlyError
from zimo_scribe.settings import Settings


class FakeRec:
    def __init__(self, tmp, fail=False, empty=False):
        self.tmp, self.fail, self.empty, self.started, self.stopped = tmp, fail, empty, 0, 0

    def start(self, dev):
        if self.fail:
            raise FriendlyError("unknown", "The microphone could not be opened.")
        self.started += 1
        self.dev = dev

    def stop(self):
        self.stopped += 1
        if self.empty:
            return None
        p = Path(self.tmp) / f"clip{self.stopped}.mka"
        p.write_bytes(b"x" * 2000)
        return p


class FakeAI:
    def __init__(self): self.calls = []
    def chat(self, messages, **kw):
        self.calls.append(messages)
        return "Hello, world.", "fake"


def make(tmp_path, monkeypatch, *, text=" hello   world ", rec=None, ai=None, ready=True, **cfg):
    monkeypatch.setenv("ZIMO_SCRIBE_DATA_DIR", str(tmp_path))
    s = Settings(tmp_path / "s.json")
    s.update({"dictation_on": True, **cfg})
    pasted, beeps, calls = [], [], []

    def fake_tr(audio, model_dir, lang, q, progress, cancel, **kw):
        calls.append((q, lang, kw))
        if text is None:
            raise FriendlyError("no_audio", "No speech was found in this audio.")
        return [{"text": text, "start": 0, "end": 1}], {}

    d = dm.Dictation(s, tmp_path, ai, rec=rec or FakeRec(tmp_path), transcribe_fn=fake_tr,
                     paste_fn=lambda t: pasted.append(t) or True, beep_fn=beeps.append,
                     devices_fn=lambda: [{"name": "Stereo Mix", "id": "mix"}, {"name": "Mic", "id": "mic1"}],
                     ready_fn=lambda q: ready if isinstance(ready, bool) else q in ready)
    return d, pasted, beeps, calls


def wait_idle(d, n=100):
    for _ in range(n):
        if d.state()["state"] == "idle":
            return
        time.sleep(0.02)
    raise AssertionError("never went idle")


def test_hotkey_parsing():
    assert dm.parse_hotkey("ctrl+alt+space") == (3, 0x20)
    assert dm.parse_hotkey("Ctrl + Shift + F9") == (6, 0x78)
    assert dm.parse_hotkey("win+d") == (8, ord("D"))
    for bad in ("", "a", "space", "ctrl", "ctrl+alt", "ctrl+f25", "ctrl+a+b", "ctrl+?"):
        assert dm.parse_hotkey(bad) is None, bad


def test_full_cycle_pastes_clean_text_and_skips_loopback_device(tmp_path, monkeypatch):
    d, pasted, beeps, calls = make(tmp_path, monkeypatch)
    assert d.toggle()["ok"] and d.state()["state"] == "listening"
    assert d._rec.dev == "mic1"                       # "Stereo Mix" is never picked for dictation
    time.sleep(dm.MIN_SECONDS + 0.05)
    assert d.toggle()["ok"]
    wait_idle(d)
    assert pasted == ["hello world"] and beeps == ["start", "stop"]
    assert not list(Path(tmp_path).glob("clip*.mka"))  # the recording is deleted
    assert d.state()["last"] == "hello world" and d.state()["error"] == ""
    assert calls[0][0] == "fast" and calls[0][2]["words"] is False
    d.shutdown()


def test_too_short_press_does_nothing(tmp_path, monkeypatch):
    d, pasted, _, _ = make(tmp_path, monkeypatch)
    d.toggle(); r = d.toggle()
    assert r.get("short") and d.state()["state"] == "idle" and not pasted


def test_busy_press_is_ignored_and_double_start_impossible(tmp_path, monkeypatch):
    d, _, beeps, _ = make(tmp_path, monkeypatch)
    d.start()
    assert d.start().get("busy")
    assert d._rec.started == 1
    d._state = "working"
    assert d.toggle().get("busy") and "error" in beeps


def test_no_microphone_and_failed_start_recover(tmp_path, monkeypatch):
    d, _, beeps, _ = make(tmp_path, monkeypatch, rec=FakeRec(tmp_path, fail=True))
    r = d.start()
    assert not r["ok"] and d.state()["state"] == "idle" and "microphone" in d.state()["error"] and beeps == ["error"]
    d2, *_ = make(tmp_path, monkeypatch)
    d2._devices = lambda: []
    assert not d2.start()["ok"] and d2.state()["state"] == "idle"


def test_silence_reports_nothing_and_recovers(tmp_path, monkeypatch):
    d, pasted, _, _ = make(tmp_path, monkeypatch, text=None)
    d.start(); time.sleep(dm.MIN_SECONDS + 0.05); d.stop(); wait_idle(d)
    assert not pasted and d.state()["error"]
    d._transcribe = lambda *a, **k: ([{"text": "  "}], {})
    d.start(); time.sleep(dm.MIN_SECONDS + 0.05); d.stop(); wait_idle(d)
    assert d.state()["error"] == "nothing"


def test_missing_model_falls_back_to_any_ready_one_or_errors(tmp_path, monkeypatch):
    d, pasted, _, calls = make(tmp_path, monkeypatch, ready={"balanced"})
    d.start(); time.sleep(dm.MIN_SECONDS + 0.05); d.stop(); wait_idle(d)
    assert calls[0][0] == "balanced" and pasted
    d2, p2, *_ = make(tmp_path, monkeypatch, ready=False)
    d2.start(); time.sleep(dm.MIN_SECONDS + 0.05); d2.stop(); wait_idle(d2)
    assert not p2 and d2.state()["error"] == "model_missing"


def test_persian_uses_nava_when_ready(tmp_path, monkeypatch):
    d, _, _, calls = make(tmp_path, monkeypatch, dictation_language="fa", ready={"nava", "fast"})
    d.start(); time.sleep(dm.MIN_SECONDS + 0.05); d.stop(); wait_idle(d)
    assert calls[0][0] == "nava" and calls[0][2]["chunked"] is True


def test_ai_cleanup_is_optional_and_never_blocks_text(tmp_path, monkeypatch):
    ai = FakeAI()
    d, pasted, *_ = make(tmp_path, monkeypatch, ai=ai, dictation_ai=False)
    d.start(); time.sleep(dm.MIN_SECONDS + 0.05); d.stop(); wait_idle(d)
    assert pasted == ["hello world"] and not ai.calls                 # switch off: raw text, AI untouched
    d2, p2, *_ = make(tmp_path, monkeypatch, ai=ai, dictation_ai=True)
    d2.start(); time.sleep(dm.MIN_SECONDS + 0.05); d2.stop(); wait_idle(d2)
    assert p2 == ["Hello, world."] and ai.calls
    boom = FakeAI(); boom.chat = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down"))
    d3, p3, *_ = make(tmp_path, monkeypatch, ai=boom, dictation_ai=True)
    d3.start(); time.sleep(dm.MIN_SECONDS + 0.05); d3.stop(); wait_idle(d3)
    assert p3 == ["hello world"]


def test_paste_failure_is_reported(tmp_path, monkeypatch):
    d, *_ = make(tmp_path, monkeypatch)
    d._paste = lambda t: False
    d.start(); time.sleep(dm.MIN_SECONDS + 0.05); d.stop(); wait_idle(d)
    assert d.state()["error"] == "paste_failed"


def test_apply_settings_off_and_bad_key_do_not_crash(tmp_path, monkeypatch):
    d, *_ = make(tmp_path, monkeypatch, dictation_hotkey="oops")
    d.apply_settings()
    assert d.state()["error"] in ("bad_hotkey", "unsupported") and not d.state()["hotkey_ok"]
    d._s.update({"dictation_on": False}); d.apply_settings(); d.shutdown()


def test_api_exposes_dictation_and_accepts_the_ai_switch(tmp_path, monkeypatch):
    monkeypatch.setenv("ZIMO_SCRIBE_DATA_DIR", str(tmp_path))
    from zimo_scribe import api as api_mod
    a = api_mod.Api()
    assert a.dictation_state()["enabled"] is False
    assert a.settings_set({"dictation_ai": True})["ok"]
    assert a.settings_set({"dictation_quality": "best"})["ok"]
    a.shutdown()
