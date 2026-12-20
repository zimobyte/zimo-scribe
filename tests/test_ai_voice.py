"""Translation prompt quality rules and the helpers behind the natural voice."""
import json

from zimo_scribe import ai
from zimo_scribe.ai import STYLE_NOTES, speech_text, translate, tts_chunks


class Capture:
    def __init__(self):
        self.prompts = []

    def chat(self, messages, only=None, max_tokens=None, temperature=0.3):
        self.prompts.append((messages[0]["content"], messages[-1]["content"]))
        n = int(messages[-1]["content"].split("JSON array of ")[1].split()[0])
        return json.dumps([f"X{len(self.prompts)}-{i}" for i in range(n)]), "gemini"


def test_translation_asks_for_natural_human_text_with_context():
    segs = [{"start": i, "end": i + 1, "text": f"Line number {i} of the talk."} for i in range(130)]
    c = Capture()
    out = translate(c, segs, "fa", "English", "A talk about speech")
    assert len(out) == 130 and out[0]["text"].startswith("X1-")
    system, first = c.prompts[0]
    assert "native speaker" in system and "word for word" in system
    assert "A talk about speech" in first and STYLE_NOTES["fa"] in first
    assert "do not merge or split" in first
    assert len(c.prompts) >= 3
    assert "translated like this" not in first            # nothing came before the first batch
    assert "translated like this" in c.prompts[1][1]      # later batches see the previous lines
    assert "Line number 59" in c.prompts[1][1] or "Line number" in c.prompts[1][1]


def test_chunks_respect_limit_and_keep_all_words():
    text = " ".join(f"Sentence number {i} is here." for i in range(400))
    parts = tts_chunks(text, 2300)
    assert len(parts) >= 2 and all(len(p) <= 2300 for p in parts)
    assert " ".join(parts).split() == text.split()
    assert tts_chunks("x" * 5000, 2300) and all(len(p) <= 2300 for p in tts_chunks("x" * 5000, 2300))
    assert tts_chunks("   ") == []


def test_speech_text_has_no_markdown_or_timestamps():
    t = speech_text("**TL;DR:** fine\n- [00:04] first point\n- [01:10] second `code` point\n\n# Title")
    assert "*" not in t and "[" not in t and "#" not in t and "`" not in t
    assert "first point" in t and "second code point" in t


def test_voice_list_has_six_voices():
    assert len(ai.TTS_VOICES) == 6 and ai.TTS_VOICES[0][0] == "Kore"


def _client(monkeypatch):
    import urllib.error
    from zimo_scribe import secrets_store
    monkeypatch.setattr(ai.time, "sleep", lambda s: None)
    monkeypatch.setattr(secrets_store, "has", lambda k: k == "key_gemini")
    monkeypatch.setattr(secrets_store, "get", lambda k: "k")
    c = ai.AIClient({})
    seen = []

    def err(code):
        return urllib.error.HTTPError("u", code, "x", {}, None)
    return c, seen, err


def test_busy_server_is_retried_then_sister_model_used(monkeypatch):
    c, seen, err = _client(monkeypatch)

    def post(p, m, mt, t, model=None):
        seen.append(model)
        if model == "gemini-flash-latest":
            raise err(503)
        return "hello"
    monkeypatch.setattr(c, "_post", post)
    assert c.chat([{"role": "user", "content": "x"}]) == ("hello", "gemini")
    assert seen == ["gemini-flash-latest"] * 3 + ["gemini-3.5-flash-lite"]


def test_busy_everywhere_gives_friendly_error(monkeypatch):
    import pytest
    from zimo_scribe.errors import FriendlyError
    c, seen, err = _client(monkeypatch)
    monkeypatch.setattr(c, "_post", lambda *a, **k: (_ for _ in ()).throw(err(503)))
    with pytest.raises(FriendlyError) as e:
        c.chat([{"role": "user", "content": "x"}])
    assert e.value.code == "ai_busy" and "503" in e.value.details


def test_bad_key_does_not_retry(monkeypatch):
    import pytest
    from zimo_scribe.errors import FriendlyError
    c, seen, err = _client(monkeypatch)

    def post(p, m, mt, t, model=None):
        seen.append(model)
        raise err(401)
    monkeypatch.setattr(c, "_post", post)
    with pytest.raises(FriendlyError) as e:
        c.chat([{"role": "user", "content": "x"}])
    assert e.value.code == "ai_auth" and len(seen) == 1


def test_silent_server_is_retried_once_then_next_model(monkeypatch):
    c, seen, err = _client(monkeypatch)

    def post(p, m, mt, t, model=None):
        seen.append(model)
        if model != "gemini-3.6-flash":
            raise TimeoutError("The read operation timed out")
        return "ok"
    monkeypatch.setattr(c, "_post", post)
    assert c.chat([{"role": "user", "content": "x"}])[0] == "ok"
    assert seen == ["gemini-flash-latest"] * 2 + ["gemini-3.5-flash-lite"] * 2 + ["gemini-3.6-flash"]


def test_find_audio_and_wav_header_are_handled():
    import base64
    pcm = b"\x01\x02" * 400
    wav = b"RIFF" + b"\0" * 4 + b"WAVEfmt " + b"\0" * 20 + b"data" + b"\x20\x03\0\0" + pcm
    answer = {"steps": [{"content": [{"type": "audio", "mime_type": "audio/wav", "data": base64.b64encode(wav).decode()}]}]}
    found = ai._find_audio(answer)
    raw, rate = ai._pcm_from(*found)
    assert raw == pcm and rate == 24000
    raw2, _ = ai._pcm_from(base64.b64encode(pcm).decode(), "audio/l16;rate=24000")
    assert raw2 == pcm


def test_voice_tries_next_model_when_one_is_missing_or_busy(monkeypatch):
    import urllib.error
    from zimo_scribe import secrets_store
    monkeypatch.setattr(ai.time, "sleep", lambda s: None)
    monkeypatch.setattr(secrets_store, "has", lambda k: True)
    used = []

    def req(client, model, text, voice, lang):
        used.append(model)
        if model == ai.TTS_MODELS[0]:
            raise urllib.error.HTTPError("u", 404, "x", {}, None)
        if model == ai.TTS_MODELS[1]:
            raise urllib.error.HTTPError("u", 503, "x", {}, None)
        return b"\0\0" * 100, 24000
    monkeypatch.setattr(ai, "_tts_request", req)
    pcm, rate = ai.tts_pcm(object(), "Hello there. " * 400, "Kore", "English")   # several chunks
    assert len(pcm) > 200 and rate == 24000
    assert used[0] == ai.TTS_MODELS[0] and used[1] == ai.TTS_MODELS[1] and used[4] == ai.TTS_MODELS[2]
    assert used.count(ai.TTS_MODELS[0]) == 1          # a missing model is not asked again for the next chunks
    assert used[-1] == ai.TTS_MODELS[2]


def test_voice_quota_stops_at_once(monkeypatch):
    import urllib.error
    import pytest
    from zimo_scribe import secrets_store
    from zimo_scribe.errors import FriendlyError
    monkeypatch.setattr(secrets_store, "has", lambda k: True)
    calls = []
    monkeypatch.setattr(ai, "_tts_request", lambda *a: calls.append(1) or (_ for _ in ()).throw(urllib.error.HTTPError("u", 429, "x", {}, None)))
    with pytest.raises(FriendlyError) as e:
        ai.tts_pcm(object(), "Hello.", "Kore", "English")
    assert e.value.code == "ai_quota" and len(calls) == 1
