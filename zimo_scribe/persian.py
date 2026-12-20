"""Clean-up for Persian / Arabic text, offline, no AI.

Speech models and copy-pasted text mix Arabic and Persian letters, forget the half-space (ZWNJ) and leave Latin
punctuation. This fixes the things readers notice, and nothing else:
  * Arabic ي / ك  ->  Persian ی / ک, stretched letters (kashida) removed
  * half-space after می / نمی and before ها / های / تر / ترین
  * Persian punctuation (، ؛ ؟) and correct spacing around it
  * digits as you prefer: keep, Persian (۱۲۳) or Western (123)
"""
from __future__ import annotations

import re

PL = "ء-غف-يپچژکگیۀ"   # Persian/Arabic letters
ZWNJ = "‌"
_HAS = re.compile("[" + PL + "]")
_LETTERS = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "ـ": "", "ە": "ه"})
_TO_FA = str.maketrans("0123456789٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹۰۱۲۳۴۵۶۷۸۹")
_TO_EN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹")

_MI = re.compile(r"(?<![" + PL + r"])(ن?می) +(?=[" + PL + "])")
_SUFFIX = re.compile(r"(?<=[" + PL + r"]) +(ها|های|هایی|تر|ترین)(?![" + PL + "])")
_SP_BEFORE = re.compile(r"\s+([،؛؟!:.,;?])")
_SP_AFTER = re.compile(r"([،؛؟])(?=[" + PL + "])")
_COMMA = re.compile(r"(?<=[" + PL + r"0-9۰-۹]),")
_QMARK = re.compile(r"(?<=[" + PL + r"0-9۰-۹])\?")
_SEMI = re.compile(r"(?<=[" + PL + r"0-9۰-۹]);")
_SPACES = re.compile(r"[ \t]{2,}")


def has_persian(text: str) -> bool:
    return bool(_HAS.search(text or ""))


def polish(text: str, digits: str = "keep") -> str:
    """Clean one piece of text. Text without Persian/Arabic letters is returned unchanged."""
    if not text or not has_persian(text):
        return text
    t = text.translate(_LETTERS)
    t = _MI.sub(r"\1" + ZWNJ, t)
    t = _SUFFIX.sub(ZWNJ + r"\1", t)
    t = _SP_BEFORE.sub(r"\1", t)
    t = _COMMA.sub("،", t)
    t = _QMARK.sub("؟", t)
    t = _SEMI.sub("؛", t)
    t = _SP_AFTER.sub(r"\1 ", t)
    t = _SPACES.sub(" ", t).strip()
    if digits == "fa":
        t = t.translate(_TO_FA)
    elif digits == "en":
        t = t.translate(_TO_EN)
    else:
        t = t.translate(_ARABIC_DIGITS)          # Arabic-Indic 456 differ from Persian ۴۵۶: unify only these
    return t


def polish_segments(segs: list[dict], digits: str = "keep") -> list[dict]:
    """Polish every line. The per-word timings are kept when the number of words did not change."""
    out = []
    for s in segs:
        t = polish(s.get("text", ""), digits)
        if t == s.get("text"):
            out.append(s)
            continue
        d = dict(s, text=t)
        if d.get("w") and len(t.split()) != len(d["w"]):
            d.pop("w", None)
        out.append(d)
    return out
