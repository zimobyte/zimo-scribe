"""CSV / HTML exports and the personal word list."""
import csv
import io

from zimo_scribe import formats, settings, transcribe


SEGS = [{"start": 0.0, "end": 2.5, "text": "Hello <b>world</b> & friends", "speaker": "S1"},
        {"start": 2.5, "end": 5.0, "text": "=cmd|' /C calc'!A0", "speaker": None},
        {"start": 5.0, "end": 6.0, "text": "سلام، دنیا", "speaker": None}]
META = {"title": "Talk <1>", "url": "https://example.com/v", "language": "fa", "duration": 6}


def test_csv_is_valid_and_formula_safe():
    rows = list(csv.reader(io.StringIO(formats.to_csv(SEGS, {"S1": "Ann"}))))
    assert rows[0] == ["start", "end", "speaker", "text"]
    assert rows[1][2] == "Ann" and rows[1][3].startswith("Hello")
    assert rows[2][3].startswith("'=")          # never starts with a formula character
    assert rows[3][3] == "سلام، دنیا"


def test_html_is_escaped_self_contained_and_rtl():
    h = formats.to_html(META, SEGS, {"summary": "A <script>alert(1)</script> summary"}, {"S1": "Ann"}, True)
    assert "<script" not in h.lower().replace("<script>alert", "") and "&lt;script&gt;" in h
    assert "&lt;b&gt;world&lt;/b&gt; &amp; friends" in h and "Talk &lt;1&gt;" in h
    assert 'dir="rtl"' in h and "http://" not in h.replace("https://example.com", "")
    assert "<link" not in h and "src=" not in h


def test_vocab_setting_is_cleaned(tmp_path):
    s = settings.Settings(tmp_path / "s.json")
    s.update({"vocab": " Zimo Scribe ,, Whisper\nDr. Karimi؛ \n"})
    assert s.get("vocab") == "Zimo Scribe, Whisper, Dr. Karimi؛"
    s.update({"vocab": "x" * 2000})
    assert len(s.get("vocab")) <= 600


def test_vocab_is_sent_to_the_model(monkeypatch, tmp_path):
    import numpy as np
    seen = {}

    class Info:
        language, language_probability, duration = "en", 1.0, 1.0

    class Model:
        def transcribe(self, samples, **kw):
            seen.update(kw)
            return iter([]), Info()

    monkeypatch.setattr(transcribe, "_load", lambda d, *a: Model())
    monkeypatch.setattr(transcribe, "decode_pcm", lambda a, c=None, *x: np.zeros(16000, dtype="float32"))
    try:
        transcribe.run(tmp_path / "a.mp3", tmp_path, "en", "fast", lambda *a: None, vocab="Zimo Scribe, Whisper")
    except Exception:  # no speech found: expected with the empty fake
        pass
    assert "Zimo Scribe, Whisper" in seen.get("initial_prompt", "")
    seen.clear()
    try:
        transcribe.run(tmp_path / "a.mp3", tmp_path, "en", "fast", lambda *a: None)
    except Exception:
        pass
    assert "initial_prompt" not in seen


def test_folder_listing_finds_media_only(tmp_path):
    from zimo_scribe.api import list_media_files
    (tmp_path / "sub").mkdir()
    for n in ("a.mp3", "sub/b.MP4", "notes.txt", ".hidden.mp3", "sub/c.jpg"):
        (tmp_path / n).write_bytes(b"x")
    got = [p.replace("\\", "/").rsplit("/", 1)[-1] for p in list_media_files(tmp_path)]
    assert got == ["a.mp3", "b.MP4"]
    assert list_media_files(tmp_path / "missing") == []
    assert len(list_media_files(tmp_path, limit=1)) == 1
