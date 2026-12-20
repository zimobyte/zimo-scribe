"""Transcript formats: segments <-> TXT / SRT / VTT / JSON3 / Markdown / DOCX.

A segment is a dict: {"start": float, "end": float, "text": str, "speaker": str | None}.
"""
from __future__ import annotations

import csv
import html
import io
import json
import re
from pathlib import Path

from .util import RTL_LANGS, fmt_clock, fmt_stamp

SENTENCE_END = re.compile(r"[.!?؟。！？…]+[\"')\]»”]*$")
_SPLIT_SENT = re.compile(r"(?<=[.!?؟。！？…])\s+")
_TAG = re.compile(r"<[^>]+>")


def _squash(t: str) -> str:
    return re.sub(r"\s+", "", t or "")


def clean_words(text: str, w) -> list | None:
    """Word timings [[start, end, "word"], ...] are kept only while they still spell exactly the line's text,
    so an edited line silently falls back to line-level timing instead of showing wrong highlights."""
    if not isinstance(w, list) or not w:
        return None
    out = []
    for it in w:
        try:
            a, b, x = float(it[0]), float(it[1]), str(it[2]).strip()
        except (TypeError, ValueError, IndexError):
            return None
        if x:
            row = [round(a, 2), round(max(a, b), 2), x]
            try:
                pr = float(it[3])                               # how sure the speech model was about this word (0..1)
                if 0 <= pr <= 1:
                    row.append(round(pr, 2))
            except (TypeError, ValueError, IndexError):
                pass
            out.append(row)
    if not out or _squash("".join(x[2] for x in out)) != _squash(text):
        return None
    return out


def seg(start: float, end: float, text: str, speaker: str | None = None, words=None) -> dict:
    d = {"start": round(float(start), 3), "end": round(float(max(end, start)), 3),
         "text": re.sub(r"\s+", " ", text or "").strip(), "speaker": speaker}
    w = clean_words(d["text"], words)
    if w:
        d["w"] = w
    return d


def clean(segs: list[dict]) -> list[dict]:
    out = []
    for s in segs:
        t = re.sub(r"\s+", " ", str(s.get("text", ""))).strip()
        if not t:
            continue
        out.append(seg(s.get("start", 0), s.get("end", 0), t, s.get("speaker"), s.get("w")))
    return out


# ---------- text ----------
def to_text(segs, timestamps: bool = False, speakers: dict | None = None) -> str:
    lines = []
    for s in segs:
        prefix = ""
        if timestamps:
            prefix += f"[{fmt_clock(s['start'])}] "
        sp = s.get("speaker")
        if sp:
            prefix += f"{(speakers or {}).get(sp, sp)}: "
        lines.append(prefix + s["text"])
    return "\n".join(lines)


# ---------- cues (subtitles) ----------
def _pack(text: str, max_chars: int) -> list[str]:
    """Split text into pieces of at most max_chars, preferring sentence, then clause, then word boundaries."""
    text = text.strip()
    if len(text) <= max_chars:
        return [text]
    pieces: list[str] = []
    for sent in _SPLIT_SENT.split(text):
        if len(sent) <= max_chars:
            pieces.append(sent)
            continue
        parts = re.split(r"(?<=[,;:،؛、])\s+", sent)
        buf = ""
        for p in parts:
            if len(p) > max_chars:
                if buf:
                    pieces.append(buf)
                    buf = ""
                words = p.split(" ")
                if len(words) == 1:  # no spaces (CJK, Thai): hard cut
                    pieces.extend(p[i:i + max_chars] for i in range(0, len(p), max_chars))
                    continue
                cur = ""
                for w in words:
                    if cur and len(cur) + 1 + len(w) > max_chars:
                        pieces.append(cur)
                        cur = w
                    else:
                        cur = (cur + " " + w).strip()
                if cur:
                    pieces.append(cur)
            elif buf and len(buf) + 1 + len(p) > max_chars:
                pieces.append(buf)
                buf = p
            else:
                buf = (buf + " " + p).strip()
        if buf:
            pieces.append(buf)
    # glue very short leftovers to their neighbour
    merged: list[str] = []
    for p in pieces:
        if merged and len(p) < 12 and len(merged[-1]) + 1 + len(p) <= max_chars:
            merged[-1] += " " + p
        else:
            merged.append(p)
    return merged


def cues(segs, max_chars: int = 84, max_dur: float = 7.0) -> list[tuple[float, float, str]]:
    out: list[tuple[float, float, str]] = []
    for s in segs:
        text, a, b = s["text"], float(s["start"]), float(s["end"])
        if not text:
            continue
        n_by_dur = int((b - a) // max_dur) + 1 if b - a > max_dur else 1
        pieces = _pack(text, max_chars)
        if len(pieces) < n_by_dur and len(text) > 20:
            pieces = _pack(text, max(20, len(text) // n_by_dur + 8))
        w = s.get("w")
        if w and len(pieces) > 1 and sum(len(p.split()) for p in pieces) == len(w) == len(text.split()):
            k = 0                                              # real word timings: cut exactly where the words are
            for p in pieces:
                n = len(p.split())
                out.append((w[k][0], max(w[k][0], w[k + n - 1][1]), p))
                k += n
            continue
        total = sum(len(p) for p in pieces) or 1
        t = a
        for p in pieces:
            d = (b - a) * len(p) / total
            out.append((t, min(b, t + d), p))
            t += d
    return out


def wrap2(text: str, width: int = 42) -> str:
    if len(text) <= width or " " not in text:
        return text
    mid = len(text) // 2
    best = None
    for i, ch in enumerate(text):
        if ch == " " and (best is None or abs(i - mid) < abs(best - mid)):
            best = i
    return text[:best] + "\n" + text[best + 1:]


def _join(a: dict, b: dict) -> dict:
    """Two neighbouring lines as one (keeps the word timings only when both have them)."""
    d = dict(a, end=b["end"], text=a["text"] + " " + b["text"])
    d.pop("w", None)
    if a.get("w") and b.get("w"):
        d["w"] = a["w"] + b["w"]
    return d


def tidy_short(segs, min_dur: float = 1.4, min_chars: int = 30, max_chars: int = 84, max_dur: float = 7.0,
               gap: float = 0.8) -> list[dict]:
    """Join flashing one-second subtitles (typical of automatic captions) into readable ones, the way a
    subtitle editor would: only very short neighbours with the same speaker and a tiny pause between them."""
    out: list[dict] = []
    for s in segs:
        if out:
            p = out[-1]
            merged = len(p["text"]) + 1 + len(s["text"])
            short = (p["end"] - p["start"]) < min_dur or len(p["text"]) < min_chars \
                or (s["end"] - s["start"]) < min_dur or len(s["text"]) < min_chars
            if short and p.get("speaker") == s.get("speaker") and s["start"] - p["end"] <= gap \
                    and merged <= max_chars and s["end"] - p["start"] <= max_dur:
                out[-1] = _join(p, s)
                continue
        out.append(dict(s))
    return out


# Subtitle shapes: (characters per line, lines per subtitle, longest time on screen)
LAYOUTS = {"standard": (42, 2, 7.0), "social": (24, 1, 3.5), "wide": (60, 2, 8.0)}


def _label_speakers(segs, speakers):
    return [dict(s, text=(f"{(speakers or {}).get(s['speaker'], s['speaker'])}: " if s.get("speaker") else "") + s["text"])
            for s in segs]


def _shaped(segs, speakers, layout: str):
    width, lines, max_dur = LAYOUTS.get(layout, LAYOUTS["standard"])
    mx = width * lines
    segs = tidy_short(segs, max_chars=mx, max_dur=max_dur)
    segs = _label_speakers(segs, speakers)
    return [(a, b, wrap2(t, width) if lines > 1 else t) for a, b, t in cues(segs, max_chars=mx, max_dur=max_dur)]


def to_srt(segs, speakers: dict | None = None, layout: str = "standard") -> str:
    out = []
    for i, (a, b, t) in enumerate(_shaped(segs, speakers, layout), 1):
        out.append(f"{i}\n{fmt_stamp(a)} --> {fmt_stamp(b)}\n{t}\n")
    return "\n".join(out)


def to_vtt(segs, speakers: dict | None = None, layout: str = "standard") -> str:
    out = ["WEBVTT\n"]
    for a, b, t in _shaped(segs, speakers, layout):
        out.append(f"{fmt_stamp(a, False)} --> {fmt_stamp(b, False)}\n{t}\n")
    return "\n".join(out)


def _pair_translation(segs, trans) -> list[str]:
    """The translated text that belongs to each original line (same count: one to one; otherwise by time)."""
    if len(trans) == len(segs):
        return [t.get("text", "") for t in trans]
    out = []
    for s in segs:
        parts = [t["text"] for t in trans if s["start"] <= (t["start"] + t["end"]) / 2 < s["end"] and t.get("text")]
        out.append(" ".join(parts))
    return out


def _split_like(text: str, weights: list[int]) -> list[str]:
    """Cut text into len(weights) pieces whose word counts follow the weights."""
    words = text.split()
    if len(weights) <= 1 or len(words) < len(weights):
        return [text] + [""] * (len(weights) - 1)
    total, parts, k, acc = sum(weights) or 1, [], 0, 0
    for i, w in enumerate(weights):
        acc += w
        end = len(words) if i == len(weights) - 1 else max(k + 1, round(len(words) * acc / total))
        parts.append(" ".join(words[k:end]))
        k = end
    return parts


def bilingual_cues(segs, trans, speakers: dict | None = None, layout: str = "standard"):
    """(start, end, original-lines + translated-lines) for every subtitle: two languages on screen at once."""
    width, lines, max_dur = LAYOUTS.get(layout, LAYOUTS["standard"])
    mx = width * lines
    segs = _label_speakers(segs, speakers)
    tr = _pair_translation(segs, trans)
    out = []
    for s, t in zip(segs, tr):
        pieces = cues([s], max_chars=mx, max_dur=max_dur)
        if not pieces:
            continue
        tparts = _split_like(t, [len(p[2]) for p in pieces])
        for (a, b, text), tp in zip(pieces, tparts):
            body = wrap2(text, width) if lines > 1 else text
            if tp.strip():
                body += "\n" + (wrap2(tp.strip(), width) if lines > 1 else tp.strip())
            out.append((a, b, body))
    return out


def to_srt_bilingual(segs, trans, speakers: dict | None = None, layout: str = "standard") -> str:
    return "\n".join(f"{i}\n{fmt_stamp(a)} --> {fmt_stamp(b)}\n{t}\n"
                     for i, (a, b, t) in enumerate(bilingual_cues(segs, trans, speakers, layout), 1))


def to_vtt_bilingual(segs, trans, speakers: dict | None = None, layout: str = "standard") -> str:
    return "\n".join(["WEBVTT\n"] + [f"{fmt_stamp(a, False)} --> {fmt_stamp(b, False)}\n{t}\n"
                                     for a, b, t in bilingual_cues(segs, trans, speakers, layout)])


def _ts(s: str) -> float:
    s = s.strip().replace(",", ".")
    parts = s.split(":")
    sec = 0.0
    for p in parts:
        sec = sec * 60 + float(p)
    return sec


def parse_srt(text: str) -> list[dict]:
    out = []
    for block in re.split(r"\n\s*\n", text.replace("\r", "").strip()):
        lines = [l for l in block.split("\n") if l.strip()]
        for i, l in enumerate(lines):
            if "-->" in l:
                a, b = [x.strip().split(" ")[0] for x in l.split("-->")]
                try:
                    out.append(seg(_ts(a), _ts(b), " ".join(lines[i + 1:])))
                except ValueError:
                    pass
                break
    return clean(out)


def parse_vtt(text: str) -> list[dict]:
    """Parse WebVTT, removing the repeated lines that YouTube's rolling auto-captions produce."""
    out: list[dict] = []
    prev_lines: list[str] = []
    for block in re.split(r"\n\s*\n", text.replace("\r", "").strip()):
        lines = block.split("\n")
        idx = next((i for i, l in enumerate(lines) if "-->" in l), None)
        if idx is None:
            continue
        a, b = [x.strip().split(" ")[0] for x in lines[idx].split("-->")]
        try:
            start, end = _ts(a), _ts(b)
        except ValueError:
            continue
        cur = [html.unescape(_TAG.sub("", l)).strip() for l in lines[idx + 1:]]
        cur = [l for l in cur if l]
        fresh = [l for l in cur if l not in prev_lines]
        prev_lines = cur or prev_lines
        if fresh:
            out.append(seg(start, end, " ".join(fresh)))
    # a rolling caption keeps the previous end as the new start; trim overlaps
    for i in range(len(out) - 1):
        if out[i]["end"] > out[i + 1]["start"]:
            out[i]["end"] = out[i + 1]["start"]
    return clean(out)


def parse_json3(text: str) -> list[dict]:
    data = json.loads(text)
    out = []
    for ev in data.get("events", []):
        segs_ = ev.get("segs")
        if not segs_ or ev.get("aAppend"):
            continue
        t = "".join(x.get("utf8", "") for x in segs_).replace("\n", " ")
        if not t.strip():
            continue
        a = ev.get("tStartMs", 0) / 1000.0
        d = ev.get("dDurationMs", 0) / 1000.0
        out.append(seg(a, a + d, t))
    for i in range(len(out) - 1):
        if out[i]["end"] > out[i + 1]["start"]:
            out[i]["end"] = out[i + 1]["start"]
    return clean(out)


def parse_any(path: Path) -> list[dict]:
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    name = str(path).lower()
    if name.endswith(".json3") or name.endswith(".json"):
        return parse_json3(text)
    if name.endswith(".srt"):
        return parse_srt(text)
    return parse_vtt(text)


def merge_for_reading(segs, max_chars: int = 220, max_dur: float = 12.0, gap: float = 1.6) -> list[dict]:
    """Caption lines are tiny; merge them into readable lines (sentence-ish)."""
    out: list[dict] = []
    for s in clean(segs):
        if out:
            p = out[-1]
            joined = len(p["text"]) + 1 + len(s["text"])
            if (s["start"] - p["end"] <= gap and joined <= max_chars and s["end"] - p["start"] <= max_dur
                    and not SENTENCE_END.search(p["text"])):
                out[-1] = _join(p, s)
                continue
        out.append(dict(s))
    return out


def dedupe_loops(segs, limit: int = 3) -> list[dict]:
    """Drop runaway repeats that speech models sometimes produce."""
    out, run, last = [], 0, None
    for s in segs:
        key = s["text"].strip().lower()
        if key == last:
            run += 1
            if run >= limit:
                continue
        else:
            run, last = 0, key
        out.append(s)
    return out


# ---------- markdown / docx ----------
def to_markdown(meta: dict, segs, ai: dict | None = None, speakers: dict | None = None) -> str:
    ai = ai or {}
    lines = [f"# {meta.get('title', 'Transcript')}", ""]
    info = []
    if meta.get("url"):
        info.append(f"Source: {meta['url']}")
    if meta.get("language"):
        info.append(f"Language: {meta['language']}")
    if meta.get("duration"):
        info.append(f"Duration: {fmt_clock(meta['duration'])}")
    if info:
        lines += ["  \n".join(info), ""]
    if ai.get("summary"):
        lines += ["## Summary", "", ai["summary"].strip(), ""]
    if ai.get("points"):
        lines += ["## Key points", "", ai["points"].strip(), ""]
    chapters = ai.get("chapters") or []
    if chapters:
        lines += ["## Chapters", ""] + [f"- [{fmt_clock(c['t'])}] {c['title']}" for c in chapters] + [""]
    lines += ["## Transcript", ""]
    for s in segs:
        sp = s.get("speaker")
        who = f"**{(speakers or {}).get(sp, sp)}:** " if sp else ""
        lines.append(f"`{fmt_clock(s['start'])}` {who}{s['text']}  ")
    return "\n".join(lines) + "\n"


def _csv_safe(v: str) -> str:
    """Spreadsheet programs run text that starts with = + - @ as a formula: neutralise it."""
    v = str(v or "")
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def to_csv(segs, speakers: dict | None = None) -> str:
    """start, end, speaker, text. A byte-order mark is added by the caller so Excel reads Persian/Arabic correctly."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(["start", "end", "speaker", "text"])
    for s in segs:
        sp = s.get("speaker")
        w.writerow([f"{float(s['start']):.3f}", f"{float(s['end']):.3f}", _csv_safe((speakers or {}).get(sp, sp) if sp else ""),
                    _csv_safe(s["text"])])
    return buf.getvalue()


def to_html(meta: dict, segs, ai: dict | None = None, speakers: dict | None = None, timestamps: bool = True) -> str:
    """One self-contained page (no scripts, no external files): opens anywhere, prints cleanly, works right-to-left."""
    ai = ai or {}
    e = html.escape
    rtl = (meta.get("language") or "").split("-")[0].lower() in RTL_LANGS
    info = []
    if meta.get("url"):
        info.append(e(meta["url"]))
    if meta.get("language"):
        info.append("Language: " + e(str(meta["language"])))
    if meta.get("duration"):
        info.append("Duration: " + fmt_clock(meta["duration"]))
    parts = [f"<h1>{e(str(meta.get('title', 'Transcript')))}</h1>"]
    if info:
        parts.append('<p class="meta">' + " &middot; ".join(info) + "</p>")

    def block(title, text):
        paras = "".join(f"<p>{e(x.strip())}</p>" for x in str(text).split("\n") if x.strip())
        return f"<h2>{title}</h2>{paras}"

    if ai.get("summary"):
        parts.append(block("Summary", ai["summary"]))
    if ai.get("points"):
        parts.append(block("Key points", ai["points"]))
    chapters = ai.get("chapters") or []
    if chapters:
        parts.append("<h2>Chapters</h2><ul>" + "".join(
            f"<li><span class=\"t\">{fmt_clock(c['t'])}</span> {e(str(c['title']))}</li>" for c in chapters) + "</ul>")
    rows = []
    for s in segs:
        sp = s.get("speaker")
        who = f'<b class="who">{e(str((speakers or {}).get(sp, sp)))}:</b> ' if sp else ""
        ts = f'<span class="t">{fmt_clock(s["start"])}</span>' if timestamps else ""
        rows.append(f'<p class="seg">{ts}{who}{e(s["text"])}</p>')
    parts.append("<h2>Transcript</h2>" + "".join(rows))
    css = ("body{font:16px/1.7 system-ui,Segoe UI,Tahoma,sans-serif;max-width:46rem;margin:2rem auto;padding:0 1rem;color:#1b1f2a;background:#fff}"
           "h1{font-size:1.6rem;margin:.2rem 0}h2{font-size:1.1rem;margin:1.8rem 0 .4rem;border-bottom:1px solid #dde;padding-bottom:.2rem}"
           ".meta{color:#667;font-size:.9rem;word-break:break-all}.seg{margin:.35rem 0}.t{display:inline-block;min-width:3.6rem;color:#667;"
           "font:.8rem ui-monospace,Consolas,monospace;direction:ltr}.who{color:#3b4cca}"
           "@media(prefers-color-scheme:dark){body{background:#11131a;color:#e7e9f2}h2{border-color:#2a2e3f}.meta,.t{color:#9aa0b8}.who{color:#8fa0ff}}"
           "@media print{body{margin:0}}")
    return (f'<!doctype html><html lang="{e(str(meta.get("language") or "en"))}" dir="{"rtl" if rtl else "ltr"}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(str(meta.get("title", "Transcript")))}</title>'
            f"<style>{css}</style></head><body>{''.join(parts)}</body></html>")


# ---- offline clean-up: filler words and stutters (no AI, no internet) ----
_FILLERS = {
    "en": ["um", "umm", "uh", "uhh", "uhm", "er", "erm", "hmm", "mhm", "uh-huh"],
    "es": ["eh", "ehh", "em", "mmm"],
    "fr": ["euh", "heu", "hum", "bah"],
    "de": ["äh", "ähm", "öh", "hm", "hmm"],
    "pt": ["hã", "hum", "né"],
    "it": ["ehm", "mmm", "eee"],
    "nl": ["eh", "uhm", "ehm"],
    "tr": ["ııı", "eee", "hmm"],
    "ru": ["э", "эм", "мм"],
    "fa": ["اِم", "اوم", "هوم", "اِه"],
    "ar": ["ااا", "امم", "إيه"],
}
_KEEP_REPEAT = {"no", "yes", "so", "ha", "oh", "bye", "wow", "very", "la", "na", "ja", "nein", "non", "sí", "si", "da", "go", "now",
                "that", "had", "is", "do", "tick", "well", "yeah", "ok", "okay", "hey", "hi", "really", "more", "many"}


def remove_fillers(segs, lang: str = "", stutters: bool = True) -> tuple[list[dict], int]:
    """Take out hesitation sounds (um, uh, euh, äh ...) and accidental word repeats ("the the").
    Only unambiguous sounds for the spoken language are removed, never real words. Returns (segments, removed)."""
    base = (lang or "").split("-")[0].lower()
    words = _FILLERS.get(base, []) if base else sum(_FILLERS.values(), [])
    # a few of these are real words in other languages: when the language is unknown keep only the clearest sounds
    if not base:
        words = [w for w in words if w in ("um", "umm", "uh", "uhh", "uhm", "erm", "hmm", "euh", "äh", "ähm", "اوم", "هوم")]
    removed = 0
    out = []
    fill_re = None
    if words:
        alt = "|".join(re.escape(w) for w in sorted(set(words), key=len, reverse=True))
        fill_re = re.compile(r"(?<![\w\u064B-\u0652])(?:" + alt + r")(?![\w\u064B-\u0652])[,.…؟?!؛;،]*\s*", re.IGNORECASE)
    rep_re = re.compile(r"\b(\w{1,3})(?:\s+\1\b)+", re.IGNORECASE | re.UNICODE)
    for s in segs:
        text = s["text"]
        orig = text
        if fill_re:
            def _drop(m):
                nonlocal removed
                removed += 1
                return ""
            text = fill_re.sub(_drop, text)
        if stutters:
            def _rep(m):
                nonlocal removed
                w = m.group(1)
                if w.lower() in _KEEP_REPEAT or w.isdigit():
                    return m.group(0)
                removed += len(re.findall(r"\s+", m.group(0)))
                return w
            text = rep_re.sub(_rep, text)
        if text != orig:
            text = re.sub(r"\s+", " ", text)
            text = re.sub(r"\s+([,.;:!?…،؛؟])", r"\1", text)
            text = re.sub(r"([,;،])\s*([,.;!?])", r"\2", text)
            text = re.sub(r"^[\s,;،.…-]+", "", text).strip()
            if orig[:1].isupper() and text[:1].islower():
                text = text[:1].upper() + text[1:]
        out.append(dict(s, text=text))
    return [s for s in out if s["text"].strip()], removed


def to_docx(path: Path, meta: dict, segs, ai: dict | None = None, speakers: dict | None = None,
            timestamps: bool = True) -> None:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.shared import Pt, RGBColor

    ai = ai or {}
    rtl = (meta.get("language") or "").split("-")[0].lower() in RTL_LANGS
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(11)

    def bidi(p):
        if not rtl:
            return
        ppr = p._p.get_or_add_pPr()
        el = OxmlElement("w:bidi")
        ppr.append(el)
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        for r in p.runs:
            rpr = r._r.get_or_add_rPr()
            rtl_el = OxmlElement("w:rtl")
            rpr.append(rtl_el)

    def para(text="", bold=False, color=None, size=None):
        p = doc.add_paragraph()
        r = p.add_run(text)
        r.bold = bold
        if color:
            r.font.color.rgb = RGBColor(*color)
        if size:
            r.font.size = Pt(size)
        bidi(p)
        return p

    h = doc.add_heading(meta.get("title", "Transcript"), level=0)
    bidi(h)
    bits = [b for b in (meta.get("url"), meta.get("language") and f"Language: {meta['language']}",
                        meta.get("duration") and f"Duration: {fmt_clock(meta['duration'])}") if b]
    if bits:
        para("  |  ".join(bits), color=(110, 110, 130), size=9)

    def md_block(title, text):
        bidi(doc.add_heading(title, level=1))
        for ln in text.strip().splitlines():
            ln = ln.strip()
            if not ln:
                continue
            ln = re.sub(r"\*\*(.+?)\*\*", r"\1", ln)
            if ln.startswith("## "):
                bidi(doc.add_heading(ln[3:], level=2))
            elif ln.startswith(("- ", "* ")):
                p = doc.add_paragraph(ln[2:], style="List Bullet")
                bidi(p)
            else:
                para(ln)

    if ai.get("summary"):
        md_block("Summary", ai["summary"])
    if ai.get("points"):
        md_block("Key points", ai["points"])
    if ai.get("chapters"):
        bidi(doc.add_heading("Chapters", level=1))
        for c in ai["chapters"]:
            para(f"{fmt_clock(c['t'])}  {c['title']}")
    bidi(doc.add_heading("Transcript", level=1))
    for s in segs:
        p = doc.add_paragraph()
        if timestamps:
            r = p.add_run(f"{fmt_clock(s['start'])}  ")
            r.font.size = Pt(8.5)
            r.font.color.rgb = RGBColor(130, 130, 150)
        sp = s.get("speaker")
        if sp:
            r = p.add_run(f"{(speakers or {}).get(sp, sp)}: ")
            r.bold = True
        p.add_run(s["text"])
        bidi(p)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
