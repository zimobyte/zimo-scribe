"""Update 1.1 features: Persian polish, hide private details, subtitle shapes, bilingual subtitles, audio clips,
local AI, subtitle import."""
import http.server
import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import release  # noqa: E402

from zimo_scribe import ai, clips, engines, errors, formats, persian, redact  # noqa: E402
from zimo_scribe.library import Library  # noqa: E402
from zimo_scribe.settings import Settings  # noqa: E402

ZW = "‌"


# ---------------------------------------------------------------- Persian
def test_persian_letters_half_spaces_and_punctuation():
    assert persian.polish("كتاب ها ي خوب") == f"کتاب{ZW}ها ی خوب"
    assert persian.polish("او می رود و نمی داند") == f"او می{ZW}رود و نمی{ZW}داند"
    assert persian.polish("بزرگ تر و بزرگ ترین") == f"بزرگ{ZW}تر و بزرگ{ZW}ترین"
    assert persian.polish("چرا ؟ نمی دانم , شاید ;") == f"چرا؟ نمی{ZW}دانم، شاید؛"
    assert persian.polish("سلام،خوبی؟") == "سلام، خوبی؟"
    assert persian.polish("ســلام") == "سلام"                                  # kashida removed


def test_persian_polish_leaves_other_languages_and_words_alone():
    assert persian.polish("Hello, world? Yes ;") == "Hello, world? Yes ;"
    assert persian.polish("می") == "می"                                          # nothing follows: no half-space
    assert persian.polish("آب و میوه") == "آب و میوه"                            # "میوه" is not "می" + word
    assert persian.polish("") == ""


def test_persian_digits_modes():
    assert persian.polish("سال 1405 و ٤٥٦", "fa") == "سال ۱۴۰۵ و ۴۵۶"
    assert persian.polish("سال ۱۴۰۵", "en") == "سال 1405"
    assert persian.polish("سال ٤٥٦", "keep") == "سال ۴۵۶"                        # only Arabic-Indic forms are unified
    assert persian.polish("year 2026", "fa") == "year 2026"                      # no Persian letters: untouched


def test_polish_segments_keeps_word_timings_only_when_words_match():
    segs = [{"start": 0, "end": 1, "text": "ي ك", "w": [[0, .5, "ي", 1], [.5, 1, "ك", 1]]},
            {"start": 1, "end": 2, "text": "او می رود", "w": [[1, 1.3, "او", 1], [1.3, 1.6, "می", 1], [1.6, 2, "رود", 1]]}]
    out = persian.polish_segments(segs)
    assert out[0]["text"] == "ی ک" and "w" in out[0]
    assert out[1]["text"] == f"او می{ZW}رود" and "w" not in out[1]


# ---------------------------------------------------------------- hiding private details
def test_redact_finds_the_usual_private_details():
    t = ("Mail me at jane.doe@example.com or call +49 151 2345 6789. Card 4111 1111 1111 1111, "
         "IBAN DE89 3704 0044 0532 0130 00, site https://example.org/a?b=1 from 192.168.1.20.")
    out, n = redact.redact_text(t)
    for bad in ("jane.doe@", "151 2345", "4111", "DE89", "example.org", "192.168"):
        assert bad not in out
    assert all(x in out for x in ("[EMAIL]", "[PHONE]", "[CARD]", "[IBAN]", "[LINK]", "[IP]")) and n == 6


def test_redact_does_not_hide_harmless_numbers():
    t = "On 2026-12-02 version 1.10.3 cost 4500 for 12 people, card 1234 5678 9012 3456 is not valid."
    out, n = redact.redact_text(t)
    assert out == t.replace("1234 5678 9012 3456", "1234 5678 9012 3456") and n == 0


def test_redact_reads_persian_digits_and_custom_words():
    out, n = redact.redact_text("شماره ۰۹۱۲۳۴۵۶۷۸۹ و آقای Karimi", words=["karimi"])
    assert "۰۹۱۲" not in out and "[PHONE]" in out and "[HIDDEN]" in out and n == 2


def test_redact_segments_drops_word_timings_only_where_changed():
    segs = [{"start": 0, "end": 1, "text": "a@b.co", "w": [[0, 1, "a@b.co", 1]]},
            {"start": 1, "end": 2, "text": "hello", "w": [[1, 2, "hello", 1]]}]
    out, n = redact.redact_segments(segs)
    assert n == 1 and out[0]["text"] == "[EMAIL]" and "w" not in out[0] and "w" in out[1]


# ---------------------------------------------------------------- subtitle shapes and bilingual
LONG = [formats.seg(0, 6, "This is a fairly long sentence that should be wrapped into subtitle lines of a sensible length.")]


def test_layouts_change_the_shape():
    std = formats.to_srt(LONG).split("\n")
    soc = formats.to_srt(LONG, layout="social")
    assert max(len(l) for l in std[2:] if l and "-->" not in l) <= 50
    body = [l for l in soc.split("\n") if l and not l.isdigit() and "-->" not in l]
    assert max(len(l) for l in body) <= 26 and soc.count("-->") >= 3            # short lines, more subtitles
    assert all("\n" not in c for c in [b for b in body])
    assert formats.to_srt(LONG) == formats.to_srt(LONG, layout="standard") == formats.to_srt(LONG, None, "standard")


def test_bilingual_srt_puts_both_languages_in_every_subtitle():
    segs = [formats.seg(0, 2, "Hello everyone."), formats.seg(2, 4, "Welcome to the show.")]
    trans = [formats.seg(0, 2, "Hallo zusammen."), formats.seg(2, 4, "Willkommen zur Show.")]
    srt = formats.to_srt_bilingual(segs, trans)
    blocks = srt.strip().split("\n\n")
    assert len(blocks) == 2
    assert "Hello everyone.\nHallo zusammen." in blocks[0] and "Welcome to the show.\nWillkommen zur Show." in blocks[1]
    assert formats.to_vtt_bilingual(segs, trans).startswith("WEBVTT")


def test_bilingual_pairs_by_time_when_counts_differ_and_splits_long_lines():
    segs = [formats.seg(0, 6, "This is a fairly long sentence that should be wrapped into subtitle lines of sensible length."),
            formats.seg(6, 8, "Short one.")]
    trans = [formats.seg(0, 3, "Das ist ein ziemlich langer Satz"), formats.seg(3, 6, "der in Zeilen umbrochen wird."),
             formats.seg(6, 8, "Kurz.")]
    cues = formats.bilingual_cues(segs, trans)
    assert len(cues) >= 3
    joined = " ".join(c[2] for c in cues)
    assert "Das ist ein ziemlich langer Satz" in joined.replace("\n", " ") and "Kurz." in cues[-1][2]
    assert all(c[1] > c[0] for c in cues)


# ---------------------------------------------------------------- library export with options
@pytest.fixture()
def lib(tmp_path, monkeypatch):
    monkeypatch.setenv("ZIMO_SCRIBE_DATA_DIR", str(tmp_path / "data"))
    s = Settings(tmp_path / "s.json")
    s.update({"output_dir": str(tmp_path / "out")})
    L = Library(s)
    f = L.new_folder("Interview", "x")
    L.write_transcript(f, {"title": "Interview with Karimi", "language": "en"},
                       [formats.seg(0, 3, "Write to boss@corp.com please."), formats.seg(3, 6, "My name is Karimi.")], {})
    (f / "translations").mkdir()
    (f / "translations" / "de.json").write_text(json.dumps({"segments": [
        formats.seg(0, 3, "Schreiben Sie an boss@corp.com."), formats.seg(3, 6, "Ich heisse Karimi.")]}), encoding="utf-8")
    return L, f.name, s


def test_export_with_bilingual_and_hidden_details(lib):
    L, iid, s = lib
    p = L.export(iid, "srt", opts={"bilingual": "de"})
    text = p.read_text(encoding="utf-8")
    assert "Write to boss@corp.com please.\nSchreiben Sie an boss@corp.com." in text and ".de" in p.name
    h = L.export(iid, "srt", opts={"bilingual": "de", "redact": {"kinds": ["email"], "words": ["Karimi"]}})
    t = h.read_text(encoding="utf-8")
    assert "boss@" not in t and "Karimi" not in t and "[EMAIL]" in t and "[HIDDEN]" in t and ".hidden" in h.name
    md = L.export(iid, "md", opts={"redact": {"kinds": ["email"], "words": ["Karimi"]}}).read_text(encoding="utf-8")
    assert "Karimi" not in md and "boss@" not in md
    plain = L.export(iid, "srt").read_text(encoding="utf-8")
    assert "boss@corp.com" in plain                                              # normal export is untouched
    assert "[EMAIL]" in L.text_for_copy(iid, opts={"redact": {"kinds": ["email"]}})


def test_new_persian_transcripts_are_polished_and_this_can_be_switched_off(tmp_path, monkeypatch):
    monkeypatch.setenv("ZIMO_SCRIBE_DATA_DIR", str(tmp_path / "d"))
    s = Settings(tmp_path / "s.json")
    s.update({"output_dir": str(tmp_path / "o")})
    L = Library(s)
    f = L.new_folder("fa", "a")
    L.write_transcript(f, {"title": "fa"}, [formats.seg(0, 2, "او می رود , كتاب ها")], {})
    assert (f / "transcript.txt").read_text(encoding="utf-8").strip() == f"او می{ZW}رود، کتاب{ZW}ها"
    s.update({"fa_polish": False})
    g = L.new_folder("fb", "b")
    L.write_transcript(g, {"title": "fb"}, [formats.seg(0, 2, "او می رود")], {})
    assert (g / "transcript.txt").read_text(encoding="utf-8").strip() == "او می رود"


def test_import_subtitle_file_becomes_an_item(lib, tmp_path):
    L, _, _ = lib
    srt = tmp_path / "talk.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:03,000\nHello there\n\n2\n00:00:03,500 --> 00:00:05,000\nSecond line\n", encoding="utf-8")
    r = L.import_segments("talk", str(srt), formats.parse_any(srt))
    got = L.get(r["id"])
    assert [s["text"] for s in got["segments"]] == ["Hello there", "Second line"] and got["meta"]["method"] == "imported subtitles"


# ---------------------------------------------------------------- clips
def test_clip_cuts_the_chosen_part(tmp_path):
    src = tmp_path / "audio.mp3"
    subprocess.run([engines.ffmpeg_path(), "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=10", str(src)], check=True)
    out = clips.cut(src, 2.0, 5.0, tmp_path / "clips", "My: talk?", engines.ffmpeg_path())
    assert out.suffix == ".mp3" and out.stat().st_size > 2000 and "02s-" in out.name and ":" not in out.name
    dur = subprocess.run([engines.ffmpeg_path(), "-i", str(out)], capture_output=True, text=True).stderr
    import re
    m = re.search(r"Duration: 00:00:0(\d\.\d+)", dur)
    assert m and 3.0 <= float(m.group(1)) <= 3.8
    with pytest.raises(FileNotFoundError):
        clips.cut(tmp_path / "none.mp3", 0, 3, tmp_path, "x", engines.ffmpeg_path())
    with pytest.raises(ValueError):
        clips.cut(src, 3, 3.1, tmp_path, "x", engines.ffmpeg_path())


# ---------------------------------------------------------------- the Api (everything is free)
@pytest.fixture()
def api(tmp_path, monkeypatch, lib):
    from zimo_scribe.api import Api
    L, iid, s = lib
    a = Api.__new__(Api)
    a._settings, a._lib = s, L
    import logging
    a._log = logging.getLogger("t")
    a._iid = iid
    return a


def test_export_options_are_all_free(api):
    assert api._export_opts({"layout": "social"}) == {"layout": "social"}
    assert api._export_opts({"bilingual": "de", "hide": True})["redact"]["kinds"]
    r = api.export_file(api._iid, "srt", {"bilingual": "de", "hide": True, "ask": False, "reveal": False})
    assert r["ok"] and Path(r["path"]).exists()
    # copying never fails because of an export option
    assert "boss@corp.com" in api.text_for_copy(api._iid, {"hide": False})


def test_import_subtitles_through_the_api(api, tmp_path):
    srt = tmp_path / "a.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:03,000\nHi\n", encoding="utf-8")
    assert api.import_subtitles(str(srt))["ok"]
    bad = tmp_path / "b.txt"
    bad.write_text("x")
    assert api.import_subtitles(str(bad))["error"]["code"] == "subtitle_import"
    empty = tmp_path / "c.srt"
    empty.write_text("nothing")
    assert api.import_subtitles(str(empty))["error"]["code"] == "subtitle_import"


# ---------------------------------------------------------------- local AI
@pytest.fixture()
def fake_ollama():
    seen = {"auth": None}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"data": [{"id": "nomic-embed-text"}, {"id": "llama3.2:3b"}, {"id": "qwen3:8b"}]}).encode())

        def do_POST(self):
            seen["auth"] = self.headers.get("Authorization")
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n))
            seen["model"] = body["model"]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"choices": [{"message": {"content": "local answer"}}]}).encode())

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv, seen
    srv.shutdown()


def test_local_ai_is_found_switched_on_and_used_without_a_key(tmp_path, monkeypatch, fake_ollama):
    monkeypatch.setenv("ZIMO_SCRIBE_DATA_DIR", str(tmp_path / "d"))
    monkeypatch.setattr("zimo_scribe.secrets_store.has", lambda name: False)
    srv, seen = fake_ollama
    s = Settings(tmp_path / "s.json")
    c = ai.AIClient(s)
    assert not c.any_key()                                        # nothing switched on yet: no surprise calls to localhost
    with pytest.raises(errors.FriendlyError) as e:
        c.chat([{"role": "user", "content": "hi"}])
    assert e.value.code == "ai_no_key"
    s.update({"ai_bases": {"ollama": f"http://127.0.0.1:{srv.server_port}/v1", "lmstudio": "http://127.0.0.1:9/v1"}})
    found = {f["id"]: f for f in c.detect_local()}
    assert found["ollama"]["found"] and found["ollama"]["model"] == "qwen3:8b"
    assert "nomic-embed-text" not in found["ollama"]["models"]
    assert not found["lmstudio"]["found"]
    assert c.any_key() and [p["id"] for p in c.usable()] == ["ollama"]
    text, who = c.chat([{"role": "user", "content": "hi"}])
    assert (text, who) == ("local answer", "ollama") and seen["model"] == "qwen3:8b" and seen["auth"] == "Bearer local"
    assert c.test("ollama")["ok"]


def test_pick_local_model_prefers_multilingual_instruct_models():
    assert ai.pick_local_model(["tinyllama", "gemma3:4b", "llama3.2:1b"]) == "gemma3:4b"
    assert ai.pick_local_model(["something-else"]) == "something-else"
    assert ai.pick_local_model([]) == ""


def test_minutes_preset_exists():
    assert "minutes" in ai.POST_KINDS and "action items" in ai.POST_PROMPTS["minutes"]
