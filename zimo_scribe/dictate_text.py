"""Offline text clean-up for dictation (free, no AI needed): filler sounds, stutters and the person's own word fixes.
When the language is known the app's multi-language filler list (formats.remove_fillers) does the work; when it is "auto"
only the clearest English-looking sounds are removed, so real words in other languages ("um" in German) are never touched."""
from __future__ import annotations

import re

from . import formats

MAX_FIXES = 100

# Sounds that are never real words in English. "um" is a real German word, so it is only removed when the language is English.
_SOUNDS = r"(?:uh+|uhm+|umm+|erm+|hmm+|mmm+|ah+m|eh+m)"
_FILLER_EN_ONLY = r"(?:um)"
# Little words people repeat when they start a sentence ("I I think"). Only exact doubles of these are collapsed.
_STUTTER = r"(?:i|the|a|an|to|and|of|in|it|we|you|he|she|they|so|but|my|is|was)"


def tidy(text: str, lang: str = "auto") -> str:
    """Remove filler sounds, doubled little words and stray spaces. Safe on any language: letters of other scripts are untouched."""
    t = text or ""
    base = (lang or "auto").split("-")[0].lower()
    if base not in ("", "auto"):
        # the language is known: use the app's multi-language filler list (the same one the transcript editor offers)
        segs, _removed = formats.remove_fillers([{"text": t}], base)
        t = segs[0]["text"] if segs else ""
    english = base in ("en", "english")
    looks_english = base in ("", "auto") and bool(re.search(r"[A-Za-z]{3}", t)) and not re.search(r"[^\x00-\x7F]", t)
    en_like = english or looks_english
    if en_like:
        sounds = _SOUNDS + ("|" + _FILLER_EN_ONLY if english else "")
        t = re.sub(r"(?i)(?<![\w'])(?:" + sounds + r")(?![\w'])[,.…]*\s*", "", t)
        t = re.sub(r"(?i)(?<![\w'])(" + _STUTTER + r")(?:[,\s]+\1)+(?![\w'])", r"\1", t)
    t = re.sub(r"\s+([,.;:!?])", r"\1", t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    if t and en_like and t != text.strip():
        t = t[0].upper() + t[1:] if text.strip()[:1].isupper() else t
    return t


def parse_fixes(spec: str) -> list[tuple[str, str]]:
    """One fix per line: "what is heard => what to write" (also accepts ->, =, or a tab). Blank and bad lines are skipped."""
    out: list[tuple[str, str]] = []
    for line in str(spec or "").splitlines():
        m = re.match(r"^\s*(.+?)\s*(?:=>|->|→|\t|=)\s*(.*?)\s*$", line)
        if not m or not m.group(1).strip():
            continue
        out.append((m.group(1).strip()[:80], m.group(2).strip()[:200]))
        if len(out) >= MAX_FIXES:
            break
    return out


def apply_fixes(text: str, spec: str) -> str:
    """Replace whole words/phrases, ignoring capital letters in what was heard. Longer phrases are tried first."""
    t = text or ""
    for src, dst in sorted(parse_fixes(spec), key=lambda p: -len(p[0])):
        pat = r"(?<!\w)" + r"\s+".join(re.escape(w) for w in src.split()) + r"(?!\w)"
        t = re.sub(pat, lambda _m, d=dst: d, t, flags=re.IGNORECASE)
    return t
