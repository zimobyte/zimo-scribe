"""Hide private details in a transcript before sharing it (offline, no AI): e-mails, phone numbers, bank cards,
IBANs, web links, IP addresses and any names or words you list. Matches are replaced with [EMAIL], [PHONE] ...

Honest limit: this finds details that were written as digits or normal text. A phone number the speaker said in
words ("oh nine one two ...") is not recognised, so read the result before you publish it.
"""
from __future__ import annotations

import re

KINDS = ("email", "url", "ip", "card", "iban", "phone")      # a phone number is the loosest pattern, so it goes last
LABEL = {"email": "[EMAIL]", "phone": "[PHONE]", "card": "[CARD]", "iban": "[IBAN]", "url": "[LINK]", "ip": "[IP]",
         "word": "[HIDDEN]"}
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")   # same length: positions stay valid

_RX = {
    "email": re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    "url": re.compile(r"(?:https?://|www\.)[^\s<>\"']+", re.I),
    "ip": re.compile(r"(?<!\d)(?<!\d\.)(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?!\d)(?!\.\d)"),
    "iban": re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,4})?\b"),
    "card": re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)"),
    "phone": re.compile(r"(?<![\w])\+?\(?\d[\d\s().-]{6,18}\d(?!\w)"),
}


def _luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        n = int(ch)
        if alt:
            n = n * 2 - 9 if n * 2 > 9 else n * 2
        total += n
        alt = not alt
    return total % 10 == 0


def _iban_ok(s: str) -> bool:
    s = s.replace(" ", "")
    if not 15 <= len(s) <= 34:
        return False
    moved = s[4:] + s[:4]
    num = "".join(str(int(c, 36)) for c in moved)
    return int(num) % 97 == 1


def find(text: str, kinds=KINDS, words: list[str] | None = None) -> list[tuple[int, int, str]]:
    """Non-overlapping (start, end, kind) spans, earlier kinds in KINDS win."""
    norm = text.translate(_DIGITS)
    spans: list[tuple[int, int, str]] = []

    def free(a, b):
        return all(b <= x or a >= y for x, y, _ in spans)

    for kind in KINDS:
        if kind not in kinds:
            continue
        # cards before phones: a card number is also a long digit run
        src = norm.upper() if kind == "iban" else norm
        for m in _RX[kind].finditer(src):
            a, b = m.span()
            raw = m.group(0)
            if kind == "card":
                d = re.sub(r"\D", "", raw)
                if not (13 <= len(d) <= 19 and _luhn(d)):
                    continue
            elif kind == "iban" and not _iban_ok(raw):
                continue
            elif kind == "phone":
                d = re.sub(r"\D", "", raw)
                if not 8 <= len(d) <= 15 or re.fullmatch(r"\d{1,4}[.-]\d{1,2}[.-]\d{1,4}", raw):   # dates, versions
                    continue
            if free(a, b):
                spans.append((a, b, kind))
    for w in words or []:
        w = w.strip()
        if len(w) < 2:
            continue
        for m in re.finditer(r"(?<![\w])" + re.escape(w) + r"(?![\w])", text, re.I):
            if free(*m.span()):
                spans.append((*m.span(), "word"))
    return sorted(spans)


def redact_text(text: str, kinds=KINDS, words: list[str] | None = None) -> tuple[str, int]:
    spans = find(text, kinds, words)
    out, last = [], 0
    for a, b, k in spans:
        out.append(text[last:a])
        out.append(LABEL[k])
        last = b
    out.append(text[last:])
    return "".join(out), len(spans)


def redact_segments(segs: list[dict], kinds=KINDS, words: list[str] | None = None) -> tuple[list[dict], int]:
    total, out = 0, []
    for s in segs:
        t, n = redact_text(s.get("text", ""), kinds, words)
        if n:
            d = dict(s, text=t)
            d.pop("w", None)              # word timings no longer match the hidden text
            out.append(d)
            total += n
        else:
            out.append(s)
    return out, total


def split_words(raw: str) -> list[str]:
    return [x.strip() for x in re.split(r"[,\n;،]+", raw or "") if x.strip()]
