"""AI helpers (summary, rewrite, key points, chapters, posts, translate, cleanup, ask).

Every provider speaks the OpenAI-style /chat/completions API. The first provider that has a key is used;
if it fails (quota, outage) the next one takes over automatically.
"""
from __future__ import annotations

import base64
import json
import re
import time
import urllib.error
import urllib.request

from . import log, secrets_store
from .errors import Cancelled, FriendlyError
from .languages import name_of
from .util import fmt_clock

PROVIDERS = [
    {"id": "gemini", "name": "Google Gemini", "base": "https://generativelanguage.googleapis.com/v1beta/openai",
     "model": "gemini-flash-latest", "key_url": "https://aistudio.google.com/apikey", "free": True},
    {"id": "openrouter", "name": "OpenRouter", "base": "https://openrouter.ai/api/v1",
     "model": "meta-llama/llama-3.3-70b-instruct:free", "key_url": "https://openrouter.ai/keys", "free": True},
    {"id": "mistral", "name": "Mistral", "base": "https://api.mistral.ai/v1", "model": "mistral-small-latest",
     "key_url": "https://console.mistral.ai/api-keys", "free": True},
    {"id": "github", "name": "GitHub Models", "base": "https://models.github.ai/inference",
     "model": "openai/gpt-4o-mini", "key_url": "https://github.com/settings/personal-access-tokens", "free": True},
    {"id": "openai", "name": "OpenAI", "base": "https://api.openai.com/v1", "model": "gpt-4o-mini",
     "key_url": "https://platform.openai.com/api-keys", "free": False},
    {"id": "custom", "name": "Custom (OpenAI-compatible)", "base": "", "model": "", "key_url": "", "free": False},
    # AI that runs on this PC: free, private, no key, works without internet. Only used after "Find on this PC" turned it on.
    {"id": "ollama", "name": "Ollama (on this PC)", "base": "http://localhost:11434/v1", "model": "",
     "key_url": "https://ollama.com/download", "free": True, "local": True},
    {"id": "lmstudio", "name": "LM Studio (on this PC)", "base": "http://localhost:1234/v1", "model": "",
     "key_url": "https://lmstudio.ai", "free": True, "local": True},
]
BY_ID = {p["id"]: p for p in PROVIDERS}
# When a provider says "busy" (HTTP 503) we wait and retry, then try these sister models before giving up.
FALLBACK_MODELS = {"gemini": ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.1-flash-lite"]}
RETRY_WAITS = (3, 8)
CHUNK_CHARS = 11000
POST_KINDS = ("caption", "thread", "blog", "notes", "quiz", "script", "minutes")


class AIClient:
    def __init__(self, settings, proxy_fn=lambda: "", remote_defaults_fn=lambda: {}):
        self.settings = settings
        self._proxy = proxy_fn
        self._remote = remote_defaults_fn

    # ----- provider bookkeeping -----
    def _model(self, p) -> str:
        return (self.settings.get("ai_models") or {}).get(p["id"]) or (self._remote() or {}).get(p["id"]) or p["model"]

    def _base(self, p) -> str:
        return ((self.settings.get("ai_bases") or {}).get(p["id"]) or p["base"]).rstrip("/")

    def order(self) -> list[dict]:
        saved = [x for x in (self.settings.get("ai_order") or []) if x in BY_ID]
        ids = saved + [p["id"] for p in PROVIDERS if p["id"] not in saved]
        return [BY_ID[i] for i in ids]

    def state(self) -> list[dict]:
        disabled = set(self.settings.get("ai_disabled") or [])
        out = []
        for p in self.order():
            out.append({"id": p["id"], "name": p["name"], "model": self._model(p), "base": self._base(p),
                        "has_key": self._has_key(p), "local": bool(p.get("local")), "enabled": p["id"] not in disabled,
                        "key_url": p["key_url"], "free": p["free"], "custom": p["id"] == "custom"})
        return out

    def _local_on(self, p) -> bool:
        return bool(p.get("local")) and p["id"] in (self.settings.get("ai_local") or [])

    def _has_key(self, p) -> bool:
        return self._local_on(p) or (not p.get("local") and secrets_store.has("key_" + p["id"]))

    def usable(self) -> list[dict]:
        disabled = set(self.settings.get("ai_disabled") or [])
        return [p for p in self.order() if p["id"] not in disabled and self._has_key(p)
                and self._base(p) and self._model(p)]

    def detect_local(self) -> list[dict]:
        """Look for Ollama / LM Studio on this PC. When one answers and has a model, switch it on.
        Returns [{"id", "name", "found", "models", "model"}]."""
        out, on = [], list(self.settings.get("ai_local") or [])
        models_cfg = dict(self.settings.get("ai_models") or {})
        changed = False
        for p in PROVIDERS:
            if not p.get("local"):
                continue
            found, models = self._local_models(p)
            chosen = models_cfg.get(p["id"]) if models_cfg.get(p["id"]) in models else (pick_local_model(models) if models else "")
            if found and chosen:
                if p["id"] not in on:
                    on.append(p["id"])
                    changed = True
                if models_cfg.get(p["id"]) != chosen:
                    models_cfg[p["id"]] = chosen
                    changed = True
            out.append({"id": p["id"], "name": p["name"], "found": found, "models": models[:60], "model": chosen})
        if changed:
            self.settings.update({"ai_local": on, "ai_models": models_cfg})
        return out

    def _local_models(self, p) -> tuple[bool, list[str]]:
        base = self._base(p)
        try:
            req = urllib.request.Request(base + "/models", headers={"User-Agent": "ZimoScribe/1.0"})
            # a plain opener: this server is on this PC, a proxy must never be used for it
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=2.5) as r:
                data = json.load(r)
            ids = [m.get("id", "") for m in data.get("data", []) if m.get("id")]
            ids = [i for i in ids if not re.search(r"embed|rerank|whisper|bge-|nomic", i, re.I)]
            return True, sorted(set(ids))
        except Exception:  # noqa: BLE001
            return False, []

    def any_key(self) -> bool:
        return bool(self.usable())

    # ----- HTTP -----
    def _opener(self):
        proxy = self._proxy()
        handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy and not proxy.startswith("socks") else []
        return urllib.request.build_opener(*handlers)

    def _post(self, p, messages, max_tokens, temperature, model=None):
        body = {"model": model or self._model(p), "messages": messages, "temperature": temperature}
        if max_tokens:
            body["max_tokens"] = max_tokens
        local = bool(p.get("local"))
        req = urllib.request.Request(self._base(p) + "/chat/completions", json.dumps(body).encode("utf-8"), {
            "Content-Type": "application/json", "Authorization": "Bearer " + ("local" if local else secrets_store.get("key_" + p["id"])),
            "User-Agent": "ZimoScribe/1.0"})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({})) if local else self._opener()
        with opener.open(req, timeout=600 if local else 75) as r:
            data = json.load(r)
        return (data["choices"][0]["message"]["content"] or "").strip()

    @staticmethod
    def _err_text(e: Exception) -> tuple[str, str]:
        """(short code, message)"""
        if isinstance(e, urllib.error.HTTPError):
            try:
                body = json.loads(e.read().decode("utf-8", "replace"))
                msg = body.get("error", {}).get("message") if isinstance(body.get("error"), dict) else str(body)[:160]
            except Exception:  # noqa: BLE001
                msg = e.reason
            code = {401: "ai_auth", 403: "ai_auth", 404: "ai_model", 429: "ai_quota",
                    500: "ai_busy", 502: "ai_busy", 503: "ai_busy", 504: "ai_busy"}.get(e.code, "ai_failed")
            return code, f"HTTP {e.code}: {str(msg)[:180]}"
        if isinstance(e, (TimeoutError, urllib.error.URLError)):
            return "ai_busy", f"{type(e).__name__}: {str(e)[:160]}"
        return "ai_failed", f"{type(e).__name__}: {str(e)[:160]}"

    def chat(self, messages, only: str | None = None, max_tokens: int | None = None, temperature: float = 0.3):
        providers = [BY_ID[only]] if only else self.usable()
        if not providers or (only and not self._has_key(BY_ID[only])):
            raise FriendlyError("ai_no_key")
        errs, codes = [], []
        for p in providers:
            main = self._model(p)
            models = [main] + [m for m in FALLBACK_MODELS.get(p["id"], []) if m != main]
            for mi, model in enumerate(models):
                done = False       # True = stop trying this provider
                for attempt in range(len(RETRY_WAITS) + 1):
                    try:
                        text = self._post(p, messages, max_tokens, temperature, model)
                        if text:
                            return text, p["id"]
                        errs.append(f"{p['name']}: empty answer")
                        codes.append("ai_failed")
                        done = True
                        break
                    except Exception as e:  # noqa: BLE001
                        code, msg = self._err_text(e)
                        transient = isinstance(e, urllib.error.HTTPError) and e.code in (500, 502, 503, 504) \
                            or isinstance(e, (TimeoutError, urllib.error.URLError)) and not isinstance(e, urllib.error.HTTPError)
                        silent = not isinstance(e, urllib.error.HTTPError)   # timeout / no answer: one retry only
                        if transient and attempt < (1 if silent else len(RETRY_WAITS)):
                            time.sleep(RETRY_WAITS[attempt])
                            continue
                        log.get().info("AI %s (%s) failed: %s", p["id"], model, msg)
                        if mi == 0 or not (transient or code == "ai_model"):
                            errs.append(f"{p['name']}: {msg}")
                            codes.append(code)
                        # a busy server or an unknown model: try the next sister model; anything else (bad key, quota): stop
                        if not (transient or code == "ai_model") or mi == len(models) - 1:
                            done = True
                        break
                if done:
                    break
        code = codes[0] if len(set(codes)) == 1 else "ai_failed"
        raise FriendlyError(code, details=" | ".join(errs))

    def test(self, pid: str) -> dict:
        try:
            text, _ = self.chat([{"role": "user", "content": "Reply with the single word: ready"}], only=pid,
                                max_tokens=16, temperature=0)
            return {"ok": True, "message": text[:60]}
        except FriendlyError as e:
            return {"ok": False, "code": e.code, "message": e.details[:240]}

    def list_models(self, pid: str) -> list[str]:
        p = BY_ID[pid]
        if p.get("local"):
            return self._local_models(p)[1]
        key = secrets_store.get("key_" + pid)
        if not key or not self._base(p):
            return []
        req = urllib.request.Request(self._base(p) + "/models", headers={
            "Authorization": "Bearer " + key, "User-Agent": "ZimoScribe/1.0"})
        try:
            with self._opener().open(req, timeout=20) as r:
                data = json.load(r)
            ids = [m.get("id", "") for m in data.get("data", [])]
            return sorted({i.replace("models/", "") for i in ids if i})[:300]
        except Exception as e:  # noqa: BLE001
            log.get().info("list models failed: %s", e)
            return []


# ---------- prompt helpers ----------
def pick_local_model(models: list[str]) -> str:
    """A sensible default among the models someone installed: multilingual instruction models first, small ones last."""
    prefs = ("qwen3", "qwen2.5", "gemma3", "gemma2", "llama3.3", "llama3.2", "llama3.1", "mistral", "phi4", "phi3")
    for pref in prefs:
        for m in models:
            if m.lower().startswith(pref) or ("/" in m and pref in m.lower()):
                return m
    return models[0] if models else ""


def blocks(segs, max_chars: int = 320) -> list[tuple[float, str]]:
    """Merge segments into timestamped blocks to keep prompts compact."""
    out: list[list] = []
    for s in segs:
        if out and len(out[-1][1]) + len(s["text"]) < max_chars:
            out[-1][1] += " " + s["text"]
        else:
            out.append([s["start"], s["text"]])
    return [(a, b) for a, b in out]


def render(bl, with_time: bool = True) -> str:
    return "\n".join((f"[{fmt_clock(a)}] {t}" if with_time else t) for a, t in bl)


def chunks(bl, max_chars: int = CHUNK_CHARS) -> list[list[tuple[float, str]]]:
    out, cur, n = [], [], 0
    for a, t in bl:
        if cur and n + len(t) > max_chars:
            out.append(cur)
            cur, n = [], 0
        cur.append((a, t))
        n += len(t) + 10
    if cur:
        out.append(cur)
    return out


def _system(reply_lang: str) -> str:
    rule = (f"Write your answer in {name_of(reply_lang)}." if reply_lang and reply_lang != "auto"
            else "Write your answer in the same language as the transcript.")
    return ("You are Zimo Scribe's assistant. You work only from the video transcript the user gives you. "
            "Be accurate and never invent facts that are not in the transcript. " + rule)


def extract_json(text: str):
    t = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", text.strip())
    for opener, closer in (("[", "]"), ("{", "}")):
        a, b = t.find(opener), t.rfind(closer)
        if a != -1 and b > a:
            try:
                return json.loads(t[a:b + 1])
            except ValueError:
                continue
    raise ValueError("No JSON found")


def _ask(client: AIClient, system: str, user: str, **kw) -> str:
    return client.chat([{"role": "system", "content": system}, {"role": "user", "content": user}], **kw)[0]


def _long(client, segs, reply_lang, map_prompt, reduce_prompt, final_prompt, with_time):
    """Single call for short transcripts; map-reduce for long ones."""
    bl = blocks(segs)
    cs = chunks(bl)
    sys_ = _system(reply_lang)
    if len(cs) == 1:
        return _ask(client, sys_, final_prompt + "\n\nTRANSCRIPT:\n" + render(bl, with_time))
    partial = []
    for i, c in enumerate(cs, 1):
        partial.append(f"Part {i}:\n" + _ask(client, sys_, map_prompt + "\n\nTRANSCRIPT PART:\n" + render(c, with_time)))
    return _ask(client, sys_, reduce_prompt + "\n\nNOTES FROM EACH PART:\n" + "\n\n".join(partial))


# ---------- tasks ----------
def summary(client, segs, reply_lang=""):
    fmt = ("Use exactly this Markdown structure:\n**TL;DR:** one or two sentences.\n\n## Key points\n"
           "5 to 8 short bullets.\n\n## Takeaway\nOne sentence on what to remember or do. Omit this section if there is none.")
    return _long(client, segs, reply_lang,
                 "Write concise bullet notes of what this part covers.",
                 "Combine these notes into one summary. " + fmt,
                 "Summarize the transcript. " + fmt, with_time=False)


def simple(client, segs, reply_lang=""):
    rule = ("Rewrite the content in simple, plain language that a 12-year-old could follow. Short sentences, no jargon "
            "(explain a hard term in a few words if needed). Keep the original order of ideas. Use short paragraphs. "
            "Do not add information.")
    return _long(client, segs, reply_lang, rule, "Join these rewritten parts into one smooth text. " + rule,
                 rule, with_time=False)


def points(client, segs, reply_lang=""):
    rule = ("List the key points. Every line must start with '- ' and a timestamp in square brackets copied from the "
            "transcript, like '- [03:15] The point.' Give 6 to 15 lines, one line each, in time order.")
    return _long(client, segs, reply_lang, rule, "Merge these lists into one list of at most 15 lines. " + rule, rule,
                 with_time=True)


def chapters(client, segs, reply_lang="", duration: float = 0):
    n = "4 to 6" if duration < 900 else "6 to 12" if duration < 3600 else "10 to 20"
    prompt = (f"Split the video into {n} chapters. Return ONLY a JSON array like "
              '[{"t": 0, "title": "Intro"}, {"t": 95, "title": "..."}] where t is the start time in seconds '
              "(an integer taken from the transcript timestamps, starting at 0) and title is 2 to 6 words.")
    bl = blocks(segs, 500)
    text = _ask(client, _system(reply_lang), prompt + "\n\nTRANSCRIPT:\n" + render(bl, True))
    data = extract_json(text)
    out = []
    for c in data:
        try:
            out.append({"t": max(0, int(float(c["t"]))), "title": str(c["title"]).strip()[:80]})
        except (KeyError, TypeError, ValueError):
            continue
    out.sort(key=lambda c: c["t"])
    if not out:
        raise FriendlyError("ai_failed", "The AI did not return chapters.")
    return out


POST_PROMPTS = {
    "caption": "Write an engaging social media caption (Instagram / Reels / TikTok) about this video: a strong first "
               "line hook, 2 to 4 short lines, a call to action, then 8 relevant hashtags.",
    "thread": "Write a thread of 6 to 8 short posts for X / Threads about the most valuable ideas in this video. "
              "Number them 1/, 2/, ... The first post must hook the reader.",
    "blog": "Write a blog post based on this video: a catchy title, a short intro, 3 to 5 sections with headings, and a "
            "conclusion. Use Markdown.",
    "notes": "Write clear study notes: headings, bullet points, and a short glossary of important terms. Use Markdown.",
    "quiz": "Write 6 quiz questions with answers to test understanding of this video. Mix multiple choice and short "
            "answer. Put the answers at the end.",
    "minutes": "Write meeting minutes from this recording: a one-line purpose, who took part (if names are said), the "
               "decisions made, then a table of action items (task | owner | deadline when mentioned), then open "
               "questions. Only use what was actually said; write 'not mentioned' instead of guessing. Use Markdown.",
    "script": "Write a punchy 45-second short-form video script based on the best idea here: hook (first 3 seconds), "
              "body, closing line. Add on-screen text suggestions in brackets.",
}


def post(client, segs, kind: str, reply_lang=""):
    if kind not in POST_PROMPTS:
        raise FriendlyError("unknown", f"Unknown kind {kind}")
    rule = POST_PROMPTS[kind]
    return _long(client, segs, reply_lang, "Write concise bullet notes of what this part covers.",
                 "Using these notes, do the following. " + rule, rule, with_time=False)


def _parse_lines(text: str, n: int):
    try:
        arr = extract_json(text)
        if isinstance(arr, list) and len(arr) == n:
            return [str(x) for x in arr]
    except ValueError:
        pass
    found = dict()
    for m in re.finditer(r"^\s*(\d+)[\].):\-]\s*(.*)$", text, re.M):
        found[int(m.group(1))] = m.group(2).strip()
    if len(found) == n and all(i in found for i in range(1, n + 1)):
        return [found[i] for i in range(1, n + 1)]
    return None


def map_lines(client, lines: list[str], system: str, instruction, max_chars: int = 4500) -> list[str]:
    """Run `instruction` over many short lines and get the same number of lines back.
    `instruction` is text, or a function (first_index, done_so_far) -> text so each batch can carry context."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        batch, size = [], 0
        while i + len(batch) < len(lines) and (not batch or size + len(lines[i + len(batch)]) < max_chars) \
                and len(batch) < 60:
            size += len(lines[i + len(batch)]) + 8
            batch.append(lines[i + len(batch)])
        ins = instruction(i, out) if callable(instruction) else instruction
        res = _map_batch(client, batch, system, ins)
        out.extend(res)
        i += len(batch)
    return out


def _map_batch(client, batch, system, instruction):
    payload = json.dumps(batch, ensure_ascii=False)
    prompt = (f"{instruction}\nYou receive a JSON array of {len(batch)} strings. Return ONLY a JSON array with exactly "
              f"{len(batch)} strings, in the same order, one output per input.\n\n{payload}")
    try:
        text = _ask(client, system, prompt, temperature=0.2)
        res = _parse_lines(text, len(batch))
        if res is not None:
            return res
    except FriendlyError:
        raise
    except Exception as e:  # noqa: BLE001
        log.get().info("batch parse failed: %s", e)
    if len(batch) == 1:
        return batch  # give up gracefully: keep the original line
    mid = len(batch) // 2
    return _map_batch(client, batch[:mid], system, instruction) + _map_batch(client, batch[mid:], system, instruction)


# Short, per-language writing guidance (English notes for the model). Unlisted languages use the general rules.
STYLE_NOTES = {
    "fa": "Use simple, modern, natural Persian as an educated person speaks it, not stiff or bookish. Write with correct Persian letters and half-spaces (ZWNJ) in compound words.",
    "ar": "Use clear Modern Standard Arabic that sounds natural, not stiff. Avoid word-for-word calques.",
    "es": "Use neutral Latin-American Spanish that every Spanish speaker understands. Address the audience as 'tú' unless the speaker is formal.",
    "pt": "Use natural Brazilian Portuguese.",
    "fr": "Use natural, contemporary French; 'vous' unless the speaker is clearly casual.",
    "de": "Use natural, contemporary German; keep compound words readable.",
    "it": "Use natural, contemporary Italian.",
    "ru": "Use natural, contemporary Russian.",
    "tr": "Use natural, contemporary Turkish.",
    "hi": "Use everyday Hindi (Hinglish loanwords are fine where people really use them).",
    "ja": "Use natural polite Japanese (desu/masu) unless the speaker is clearly casual.",
    "ko": "Use natural polite Korean (haeyo style) unless the speaker is clearly casual.",
    "zh": "Use natural Simplified Chinese as spoken in videos, not literary Chinese.",
    "id": "Use natural, everyday Indonesian.",
}
TRANSLATE_SYSTEM = (
    "You are an expert human translator and subtitle writer. You translate the way a fluent native speaker of the "
    "target language would naturally SAY it: clear, simple, warm, and easy to read aloud. Never translate word for "
    "word. Turn idioms and figures of speech into natural equivalents. Keep the speaker's tone, humour and "
    "intent. Keep names, brands, numbers, units and technical terms correct. Do not add or drop information. "
    "Never add comments or notes.")


def translate(client, segs, target_code: str, source_name: str = "", title: str = ""):
    """Natural translation, line for line (so subtitles stay in sync). Later batches see the previous lines and
    their translation so names and terms stay consistent."""
    target = name_of(target_code)
    base = target_code.split("-")[0].lower()
    src = [s["text"] for s in segs]

    def ins(i, done):
        parts = [f"Translate each string{(' from ' + source_name) if source_name else ''} into {target}."]
        if title:
            parts.append(f"The video is titled: {title!r}. Use it to understand the topic.")
        if STYLE_NOTES.get(base):
            parts.append(STYLE_NOTES[base])
        parts.append("Each string is one subtitle line: keep one output line per input line, do not merge or split "
                     "lines. The lines are consecutive speech, so a sentence may continue into the next line; "
                     "translate each line so the pieces read smoothly together.")
        if done:
            k = min(4, len(done))
            ctx = [{"source": src[i - k + j], "translation": done[-k + j]} for j in range(k)]
            parts.append("For consistent wording, the lines just before these were translated like this: "
                         + json.dumps(ctx, ensure_ascii=False))
        return " ".join(parts)

    res = map_lines(client, src, TRANSLATE_SYSTEM, ins, max_chars=3800)
    return [dict(s, text=(t.strip() or s["text"])) for s, t in zip(segs, res)]


def cleanup(client, segs, lang_name: str = ""):
    sys_ = "You are a careful transcript editor. Never change the meaning and never translate."
    ins = ("Fix punctuation, capitalization and obvious speech-recognition mistakes in each string. Remove filler "
           "words and stutters. Keep the same language" + (f" ({lang_name})" if lang_name else "") + ".")
    res = map_lines(client, [s["text"] for s in segs], sys_, ins)
    return [dict(s, text=(t.strip() or s["text"])) for s, t in zip(segs, res)]


def _tokens(s: str) -> set[str]:
    return {w for w in re.findall(r"\w+", s.lower()) if len(w) > 2}


def ask(client, segs, question: str, history=None, reply_lang=""):
    bl = blocks(segs, 400)
    text = render(bl, True)
    if len(text) > 14000:
        q = _tokens(question)
        wins = []
        for i in range(0, len(bl), 5):
            w = bl[i:i + 5]
            wins.append((len(q & _tokens(" ".join(t for _, t in w))), i, w))
        top = sorted(wins, key=lambda x: -x[0])[:6]
        picked = {0} | {i for _, i, _ in top}
        text = "\n...\n".join(render(w, True) for _, i, w in sorted(wins, key=lambda x: x[1]) if i in picked)
    sys_ = (_system(reply_lang) + " Answer the question using only the transcript excerpts. If the answer is not in "
            "them, say so plainly. When you state a fact, add the timestamp in square brackets like [03:15].")
    msgs = [{"role": "system", "content": sys_ + "\n\nTRANSCRIPT:\n" + text}]
    for h in (history or [])[-6:]:
        if h.get("role") in ("user", "assistant") and h.get("content"):
            msgs.append({"role": h["role"], "content": str(h["content"])[:2000]})
    msgs.append({"role": "user", "content": question[:1500]})
    return client.chat(msgs)[0]


# --------------------------------------------------------------------------- natural voice (Gemini text-to-speech)
TTS_VOICES = [("Kore", "Clear and steady"), ("Charon", "Calm and informative"), ("Puck", "Upbeat"),
              ("Aoede", "Light and breezy"), ("Zephyr", "Bright"), ("Fenrir", "Warm and lively")]
TTS_MODELS = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts", "gemini-3.1-flash-tts-preview",
              "gemini-2.5-flash-preview-tts"]
TTS_CHUNK = 2300
TTS_BASE = "https://generativelanguage.googleapis.com/v1beta"


def speech_text(text: str) -> str:
    """Plain text that sounds right when read aloud: no markdown, no timestamps, no bullets."""
    t = re.sub(r"\[\d{1,2}:\d{2}(?::\d{2})?\]", "", text)
    t = re.sub(r"[*_`#>]+", "", t)
    t = re.sub(r"^\s*[-•]\s+", "", t, flags=re.M)
    t = re.sub(r"\s*\n\s*", " ", t)
    return re.sub(r"\s{2,}", " ", t).strip()


def tts_chunks(text: str, max_chars: int = TTS_CHUNK) -> list[str]:
    """Split on sentence ends so each request stays well under the provider's audio length limit."""
    sents = re.split(r"(?<=[.!?؟。！？…])\s+", text.strip())
    out, cur = [], ""
    for sn in sents:
        while len(sn) > max_chars:  # a very long sentence: cut at a space
            cut = sn.rfind(" ", 0, max_chars) or max_chars
            cut = cut if cut > 200 else max_chars
            if cur:
                out.append(cur)
                cur = ""
            out.append(sn[:cut].strip())
            sn = sn[cut:].strip()
        if cur and len(cur) + 1 + len(sn) > max_chars:
            out.append(cur)
            cur = sn
        else:
            cur = (cur + " " + sn).strip()
    if cur:
        out.append(cur)
    return [c for c in out if c]


def _tts_prompt(text: str, lang_name: str) -> str:
    return (f"Say this in {lang_name}, in a warm, natural, conversational voice, like a thoughtful person "
            f"talking to a friend, with natural pauses and no robotic rhythm: {text}")


def _post_json(client: AIClient, url: str, body: dict) -> dict:
    req = urllib.request.Request(url, json.dumps(body).encode("utf-8"), {
        "Content-Type": "application/json", "x-goog-api-key": secrets_store.get("key_gemini"),
        "User-Agent": "ZimoScribe/1.0"})
    with client._opener().open(req, timeout=180) as r:  # noqa: SLF001
        return json.load(r)


def _find_audio(node):
    """Find the first long base64 'data' string next to an audio mime type, anywhere in a JSON answer."""
    if isinstance(node, dict):
        data = node.get("data")
        mime = str(node.get("mime_type") or node.get("mimeType") or "")
        if isinstance(data, str) and len(data) > 200 and (mime.startswith("audio") or not mime):
            return data, mime
        for v in node.values():
            r = _find_audio(v)
            if r:
                return r
    elif isinstance(node, list):
        for v in node:
            r = _find_audio(v)
            if r:
                return r
    return None


def _pcm_from(data_b64: str, mime: str):
    raw = base64.b64decode(data_b64)
    m = re.search(r"rate=(\d+)", mime)
    rate = int(m.group(1)) if m else 24000
    if raw[:4] == b"RIFF":                       # a WAV file: keep only the sound data
        i = raw.find(b"data")
        raw = raw[i + 8:] if i > 0 else raw[44:]
    return raw, rate


def _tts_interactions(client: AIClient, model: str, text: str, voice: str, lang_name: str):
    """The newer Gemini 3.x speech models use the Interactions API."""
    body = {"model": model,
            "input": [{"type": "user_input", "content": [{"type": "text", "text": _tts_prompt(text, lang_name)}]}],
            "response_format": {"type": "audio", "mime_type": "audio/l16", "sample_rate": 24000},
            "generation_config": {"speech_config": [{"voice": voice}]}}
    found = _find_audio(_post_json(client, f"{TTS_BASE}/interactions", body))
    if not found:
        raise RuntimeError("The voice service returned no audio.")
    return _pcm_from(*found)


def _tts_generate_content(client: AIClient, model: str, text: str, voice: str, lang_name: str):
    """The older speech models (Gemini 2.5) use generateContent."""
    body = {"contents": [{"parts": [{"text": _tts_prompt(text, lang_name)}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    found = _find_audio(_post_json(client, f"{TTS_BASE}/models/{model}:generateContent", body))
    if not found:
        raise RuntimeError("The voice service returned no audio.")
    return _pcm_from(*found)


def _tts_request(client: AIClient, model: str, text: str, voice: str, lang_name: str):
    if "gemini-3" in model:
        try:
            return _tts_interactions(client, model, text, voice, lang_name)
        except urllib.error.HTTPError as e:
            if e.code not in (400, 404):
                raise
            # this model may still answer the older way
    return _tts_generate_content(client, model, text, voice, lang_name)


def tts_pcm(client: AIClient, text: str, voice: str, lang_name: str, progress=None, cancel=None):
    """Returns (pcm_bytes, sample_rate): 16-bit mono. progress(done_chunks, total_chunks)."""
    if not secrets_store.has("key_gemini"):
        raise FriendlyError("ai_no_key")
    chunks = tts_chunks(speech_text(text))
    if not chunks:
        raise FriendlyError("unknown", "There is no text to read aloud.")
    pcm, rate, model_ix = [], 24000, 0
    for n, ch in enumerate(chunks):
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        last, tries = None, 0
        while model_ix < len(TTS_MODELS):
            try:
                audio, rate = _tts_request(client, TTS_MODELS[model_ix], ch, voice, lang_name)
                pcm.append(audio)
                last = None
                break
            except Exception as e:  # noqa: BLE001
                last = e
                code = e.code if isinstance(e, urllib.error.HTTPError) else 0
                log.get().info("voice model %s failed: %s", TTS_MODELS[model_ix], AIClient._err_text(e)[1])  # noqa: SLF001
                if code == 429:
                    break                              # quota: another model will not help right now
                busy = code in (500, 502, 503, 504) or isinstance(e, (TimeoutError, RuntimeError)) or \
                    (isinstance(e, urllib.error.URLError) and not isinstance(e, urllib.error.HTTPError))
                if busy and tries < 2:
                    tries += 1
                    time.sleep(3 * tries)              # a busy server: wait and ask the same model again
                    continue
                if model_ix + 1 < len(TTS_MODELS) and code != 401:
                    model_ix += 1                      # renamed, no access, or still busy: try the next voice model
                    tries = 0
                    continue
                break
        if last is not None:
            c, msg = AIClient._err_text(last)  # noqa: SLF001
            raise FriendlyError(c, details=f"Voice request failed on part {n + 1} of {len(chunks)}: {msg}")
        if progress:
            progress(n + 1, len(chunks))
        if n + 1 < len(chunks):
            pcm.append(b"\x00\x00" * int(rate * 0.35))  # a short breath between parts
    return b"".join(pcm), rate
