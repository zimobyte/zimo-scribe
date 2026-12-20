from zimo_scribe import dictate_text as dt
from zimo_scribe.settings import Settings
from test_dictation import make, wait_idle
import time
from zimo_scribe import dictation as dm


def test_removes_filler_sounds_and_stutters_in_english():
    assert dt.tidy("Um, so I I think, uh, we should go", "en") == "So I think, we should go"
    assert dt.tidy("uh hello world", "auto") == "hello world"
    assert dt.tidy("Hello , world .", "en") == "Hello, world."


def test_other_languages_are_left_alone():
    assert dt.tidy("um die Ecke", "de") == "um die Ecke"           # "um" is a real German word
    assert dt.tidy("سلام اِ این خوب است", "fa") == "سلام اِ این خوب است"
    assert dt.tidy("Um so I think", "auto") == "Um so I think"      # "um" only goes when English is certain


def test_real_words_survive():
    assert dt.tidy("The human hummed an umbrella song", "en") == "The human hummed an umbrella song"
    assert dt.tidy("That that is fine", "en") == "That that is fine"


def test_fixes_parse_and_apply():
    spec = "clip script => Zimo Scribe\nbad line\n  foo = bar \n\n→ nothing\nmy email -> me@example.com"
    assert dt.parse_fixes(spec) == [("clip script", "Zimo Scribe"), ("foo", "bar"), ("my email", "me@example.com")]
    out = dt.apply_fixes("I use clip script and Clip   Script daily, clipscribes not. Send my email now. foo!", spec)
    assert out == "I use Zimo Scribe and Zimo Scribe daily, clipscribes not. Send me@example.com now. bar!"


def test_fixes_are_limited():
    spec = "\n".join(f"w{i} => x{i}" for i in range(500))
    assert len(dt.parse_fixes(spec)) == dt.MAX_FIXES


def test_dictation_applies_tidy_then_fixes(tmp_path, monkeypatch):
    d, pasted, *_ = make(tmp_path, monkeypatch, text=" Um, I I use clip script ", dictation_language="en",
                         dictation_fixes="clip script => Zimo Scribe")
    d.start(); time.sleep(dm.MIN_SECONDS + 0.05); d.stop(); wait_idle(d)
    assert pasted == ["I use Zimo Scribe"]


def test_tidy_can_be_switched_off(tmp_path, monkeypatch):
    d, pasted, *_ = make(tmp_path, monkeypatch, text="uh hello", dictation_language="en", dictation_tidy=False)
    d.start(); time.sleep(dm.MIN_SECONDS + 0.05); d.stop(); wait_idle(d)
    assert pasted == ["uh hello"]


def test_fixes_setting_is_cleaned(tmp_path):
    s = Settings(tmp_path / "s.json")
    s.update({"dictation_fixes": "  a => b  \n\n c => d \n"})
    assert s.get("dictation_fixes") == "a => b\nc => d"
