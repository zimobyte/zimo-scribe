"""Tray / background mode, push-to-talk and start-with-Windows (the parts that can be checked without a real Windows desktop)."""
import sys
import threading
import time
import types

import pytest

from zimo_scribe import background, tray as tray_mod, winutil
from zimo_scribe.settings import Settings
from test_dictation import make, wait_idle, FakeRec  # noqa: F401  (same fake microphone/paste helpers)
from zimo_scribe import dictation as dm


class FakeTray:
    def __init__(self, ok=True):
        self.ok, self.notes = ok, []

    def notify(self, title, text):
        self.notes.append((title, text))


class FakeWindow:
    def __init__(self, fail=False):
        self.calls, self.fail = [], fail

    def hide(self):
        if self.fail:
            raise RuntimeError("no")
        self.calls.append("hide")

    def show(self):
        self.calls.append("show")

    def restore(self):
        self.calls.append("restore")


def bg(tmp_path, tray_ok=True, win=None, **cfg):
    s = Settings(tmp_path / "s.json")
    s.update(cfg)
    w = win or FakeWindow()
    t = FakeTray(tray_ok)
    state = {"quit": False, "ending": False}
    b = background.Background(s, t, lambda: w, quitting_fn=lambda: state["quit"], ending_fn=lambda: state["ending"])
    return b, s, t, w, state


def test_close_quits_normally_when_background_is_off(tmp_path):
    b, *_ = bg(tmp_path)
    assert b.wanted() is False and b.on_closing() is True


def test_close_hides_when_enabled_and_tray_exists(tmp_path):
    b, s, t, w, _ = bg(tmp_path, run_in_background=True)
    assert b.on_closing() is False and w.calls == ["hide"] and b.hidden
    assert len(t.notes) == 1                                  # the one-time "still running" balloon
    b.show()
    assert w.calls[-2:] == ["show", "restore"] and not b.hidden
    b.on_closing()
    assert len(t.notes) == 1                                  # never shown a second time


def test_dictation_on_keeps_running_without_the_extra_switch(tmp_path):
    b, *_ = bg(tmp_path, dictation_on=True)
    assert b.wanted() is True


def test_never_hides_without_a_tray_icon(tmp_path):
    b, _, _, w, _ = bg(tmp_path, tray_ok=False, run_in_background=True, dictation_on=True)
    assert b.on_closing() is True and w.calls == []           # otherwise the person could lose the program


def test_real_quit_and_windows_shutdown_are_never_blocked(tmp_path):
    b, _, _, w, st = bg(tmp_path, run_in_background=True)
    st["quit"] = True
    assert b.on_closing() is True
    st["quit"], st["ending"] = False, True
    assert b.on_closing() is True and w.calls == []


def test_failed_hide_lets_the_window_close(tmp_path):
    b, *_ = bg(tmp_path, win=FakeWindow(fail=True), run_in_background=True)
    assert b.on_closing() is True


def test_tray_is_harmless_off_windows():
    t = tray_mod.Tray(lambda: None, lambda: None)
    if not winutil.IS_WIN:
        assert t.start() is False and t.ok is False
    t.set_tooltip("x"); t.notify("a", "b"); t.stop()          # none of these may raise


def test_new_settings_validate(tmp_path):
    s = Settings(tmp_path / "s.json")
    s.update({"dictation_mode": "hold", "run_in_background": 1, "start_with_windows": "yes"})
    assert s.get("dictation_mode") == "hold" and s.get("run_in_background") is True and s.get("start_with_windows") is True
    s.update({"dictation_mode": "banana"})
    assert s.get("dictation_mode") == "hold"                  # unknown values are ignored


# ---------------------------------------------------------------- push-to-talk
def test_hold_to_talk_writes_text_after_release(tmp_path, monkeypatch):
    d, pasted, beeps, _ = make(tmp_path, monkeypatch, dictation_mode="hold")
    downs = iter([True] * 30 + [False])
    d._key_down, d._hk_vk = lambda vk: next(downs, False), 0x20
    t0 = time.time()
    d._on_hotkey()                                            # returns when the key is "released"
    assert time.time() - t0 >= dm.MIN_SECONDS * 0.5
    wait_idle(d)
    assert pasted == ["hello world"]


def test_hold_too_short_is_ignored(tmp_path, monkeypatch):
    d, pasted, *_ = make(tmp_path, monkeypatch, dictation_mode="hold")
    downs = iter([True, False])
    d._key_down, d._hk_vk = lambda vk: next(downs, False), 0x20
    d._on_hotkey(); wait_idle(d)
    assert pasted == []


def test_hold_falls_back_to_toggle_when_key_state_is_unknown(tmp_path, monkeypatch):
    monkeypatch.setattr(dm, "HOLD_GRACE", 0.1)
    d, pasted, *_ = make(tmp_path, monkeypatch, dictation_mode="hold")
    d._key_down, d._hk_vk = (lambda vk: False), 0x20          # Windows never reports the key as down
    d._on_hotkey()
    assert d.state()["state"] == "listening"                  # stays listening, like the normal toggle
    time.sleep(dm.MIN_SECONDS + 0.05); d.stop(); wait_idle(d)
    assert pasted == ["hello world"]


def test_toggle_mode_is_unchanged(tmp_path, monkeypatch):
    d, pasted, *_ = make(tmp_path, monkeypatch)
    d._on_hotkey()
    assert d.state()["state"] == "listening" and d.state()["mode"] == "toggle"
    time.sleep(dm.MIN_SECONDS + 0.05); d._on_hotkey(); wait_idle(d)
    assert pasted == ["hello world"]


def test_state_hook_reports_listening_and_idle(tmp_path, monkeypatch):
    d, *_ = make(tmp_path, monkeypatch)
    seen = []
    d.on_state = seen.append
    d.start(); time.sleep(dm.MIN_SECONDS + 0.05); d.stop(); wait_idle(d)
    assert seen[0] == "listening" and seen[-1] == "idle"


# ---------------------------------------------------------------- start with Windows
class FakeKey:
    store = {}
    def __enter__(self): return self
    def __exit__(self, *a): return False


def fake_winreg(monkeypatch):
    store = {}
    m = types.SimpleNamespace(HKEY_CURRENT_USER=1, REG_SZ=1)
    m.CreateKey = lambda root, path: FakeKey()
    m.OpenKey = lambda root, path: FakeKey()
    m.SetValueEx = lambda key, name, r, typ, val: store.__setitem__(name, val)
    def delete(key, name):
        if name not in store:
            raise FileNotFoundError
        del store[name]
    m.DeleteValue = delete
    def query(key, name):
        if name not in store:
            raise FileNotFoundError
        return store[name], 1
    m.QueryValueEx = query
    monkeypatch.setitem(sys.modules, "winreg", m)
    monkeypatch.setattr(winutil, "IS_WIN", True)
    return store


def test_autostart_writes_and_removes_the_run_entry(monkeypatch):
    store = fake_winreg(monkeypatch)
    assert winutil.set_autostart(True, exe=r"C:\Apps\ZimoScribe.exe") is True
    assert store["ZimoScribe"] == '"C:\\Apps\\ZimoScribe.exe" --background'
    assert winutil.autostart_enabled() is True
    assert winutil.set_autostart(False) is True and "ZimoScribe" not in store
    assert winutil.set_autostart(False) is True               # removing twice is fine
    assert winutil.autostart_enabled() is False


def test_autostart_refuses_when_there_is_no_program_file(monkeypatch):
    fake_winreg(monkeypatch)
    monkeypatch.delattr(sys, "frozen", raising=False)
    assert winutil.set_autostart(True) is False               # running from source


def test_api_start_with_windows_reports_unavailable(tmp_path, monkeypatch):
    monkeypatch.setenv("ZIMO_SCRIBE_DATA_DIR", str(tmp_path))
    from zimo_scribe import api as api_mod
    a = api_mod.Api()
    monkeypatch.setattr(winutil, "set_autostart", lambda *a_, **k: False)
    r = a.settings_set({"start_with_windows": True})
    assert r["ok"] is False and "installed" in r["error"]
    assert a._settings.get("start_with_windows") is False
    monkeypatch.setattr(winutil, "set_autostart", lambda *a_, **k: True)
    assert a.settings_set({"start_with_windows": True})["ok"]
    assert a.settings_set({"run_in_background": True, "dictation_mode": "hold"})["ok"]
    a.shutdown()


def test_dictation_switch_flips_the_setting(tmp_path, monkeypatch):
    monkeypatch.setenv("ZIMO_SCRIBE_DATA_DIR", str(tmp_path))
    from zimo_scribe import api as api_mod
    a = api_mod.Api()
    assert a.dictation_switch() is True and a._settings.get("dictation_on") is True
    assert a.dictation_switch() is False
    a.shutdown()


def test_bootstrap_tells_the_screen_whether_the_launcher_can_use_the_tray(tmp_path, monkeypatch):
    monkeypatch.setenv("ZIMO_SCRIBE_DATA_DIR", str(tmp_path))
    from zimo_scribe import api as api_mod
    a = api_mod.Api()
    assert a.bootstrap()["background"] is False             # an older launcher never sets it: the switches show a note instead
    a.background = object()
    assert a.bootstrap()["background"] is True
    a.shutdown()
