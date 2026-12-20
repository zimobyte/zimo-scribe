"""Builds docs/index.html (a one-page website for GitHub Pages) from the README template, so the text never drifts.

    python tools/make-site.py

Turn it on once: repository Settings > Pages > Deploy from a branch > main > /docs.
The page carries the same keywords as the README, structured data (SoftwareApplication + FAQPage) for Google and AI
assistants, and the short descriptions in 20 languages with proper lang attributes (English first).
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = (ROOT / "tools" / "guide" / "readme.template.md").read_text(encoding="utf-8")
SITE = "https://zimobyte.github.io/zimo-scribe/"
REPO = "https://github.com/zimobyte/zimo-scribe"
TITLE = "Zimo Scribe: free video to text for YouTube, Instagram, TikTok and X (offline Whisper, SRT, AI summary)"
DESC = ("Free Windows app: paste a YouTube, Instagram, TikTok or X link and get a transcript, SRT/VTT subtitles, "
        "AI summary and translation. Offline Whisper, no account.")

LANG_CODES = {"English": "en", "Español": "es", "Português (Brasil)": "pt-BR", "Français": "fr", "Deutsch": "de", "Italiano": "it",
              "Nederlands": "nl", "Polski": "pl", "Türkçe": "tr", "Русский": "ru", "Українська": "uk", "العربية": "ar", "हिन्दी": "hi",
              "Bahasa Indonesia": "id", "Tiếng Việt": "vi", "ไทย": "th", "日本語": "ja", "한국어": "ko", "简体中文": "zh-Hans",
              "繁體中文": "zh-Hant"}


def strip_md(s: str) -> str:
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s).strip()


def languages() -> list[tuple[str, str, str]]:
    sec = TEMPLATE.split("## Zimo Scribe in other languages", 1)[1].split("\n## ", 1)[0]
    out = []
    for m in re.finditer(r"^- \*\*(.+?):?\*\*\s*:?\s*(.+)$", sec, re.M):
        name = m.group(1).strip().rstrip(":：")
        text = strip_md(m.group(2)).lstrip(":：").strip()
        out.append((name, LANG_CODES.get(name, "en"), text))
    return out


def faq() -> list[tuple[str, str]]:
    sec = TEMPLATE.split("## Frequently asked questions", 1)[1].split("\n## ", 1)[0]
    out = []
    for q, a in re.findall(r"^### (.+?)\n(.+?)(?=\n### |\Z)", sec, re.S | re.M):
        out.append((strip_md(q), strip_md(" ".join(a.split()))))
    return out


def build() -> str:
    langs, qa = languages(), faq()
    ld = [
        {"@context": "https://schema.org", "@type": "SoftwareApplication", "name": "Zimo Scribe", "url": SITE,
         "applicationCategory": "MultimediaApplication", "operatingSystem": "Windows 10, Windows 11", "description": DESC,
         "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "downloadUrl": REPO + "/releases",
         "inLanguage": [c for _, c, _ in langs], "license": REPO + "/blob/main/LICENSE",
         "featureList": ["YouTube, Instagram, TikTok and X video to text", "Offline Whisper speech recognition", "SRT and VTT subtitles",
                         "AI summary, chapters and translation", "Speaker detection", "Microphone and meeting recording",
                         "Phone upload by QR code", "No account, no upload of your files"]},
        {"@context": "https://schema.org", "@type": "FAQPage",
         "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]},
    ]
    shots = [("home-1.png", "Zimo Scribe home screen: paste a video link"), ("ws-1.png", "Transcript editor with timestamps and word highlighting"),
             ("as-summary.png", "AI summary and key points"), ("as-translated.png", "Translated transcript"),
             ("home-record.png", "Record the microphone or a meeting"), ("home-phone.png", "Send a recording from your phone with a QR code")]
    shots = [s for s in shots if (ROOT / "docs" / "screens" / s[0]).exists()]
    figs = "\n".join(f'<figure><img src="screens/{f}" alt="{html.escape(a)}" loading="lazy" width="860"><figcaption>{html.escape(a)}</figcaption></figure>' for f, a in shots)
    lang_html = "\n".join(f'<p lang="{c}"{" dir=\"rtl\"" if c in ("ar", "fa") else ""}><strong>{html.escape(n)}</strong> {html.escape(t)}</p>' for n, c, t in langs)
    faq_html = "\n".join(f"<h3>{html.escape(q)}</h3><p>{html.escape(a)}</p>" for q, a in qa)
    alt = "\n".join(f'<link rel="alternate" hreflang="{c}" href="{SITE}">' for _, c, _ in langs[:1])
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(TITLE)}</title>
<meta name="description" content="{html.escape(DESC)}">
<meta name="keywords" content="video to text, YouTube transcript generator, Instagram Reel transcript, TikTok transcript, X Twitter video to text, offline Whisper, SRT subtitle generator, AI video summary, speech to text for Windows, free transcription software">
<link rel="canonical" href="{SITE}">
{alt}
<link rel="icon" href="icon.svg" type="image/svg+xml">
<meta property="og:type" content="website"><meta property="og:title" content="{html.escape(TITLE)}">
<meta property="og:description" content="{html.escape(DESC)}"><meta property="og:url" content="{SITE}">
<meta property="og:image" content="{SITE}social-preview.png">
<meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>
:root{{color-scheme:light dark;--bg:#fff;--fg:#14162b;--mut:#5b6080;--acc:#4f46e5;--card:#f4f5fb}}
@media(prefers-color-scheme:dark){{:root{{--bg:#0b1030;--fg:#eef0ff;--mut:#a9afd6;--acc:#8b8dff;--card:#141a45}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 system-ui,Segoe UI,Roboto,sans-serif}}
main{{max-width:920px;margin:0 auto;padding:32px 16px}}
h1{{font-size:clamp(26px,5vw,40px);line-height:1.15}} h2{{margin-top:40px}} a{{color:var(--acc)}}
.btn{{display:inline-block;background:var(--acc);color:#fff;padding:12px 22px;border-radius:12px;text-decoration:none;font-weight:600}}
figure{{margin:24px 0}} img{{max-width:100%;height:auto;border-radius:12px;border:1px solid var(--card)}} figcaption{{color:var(--mut);font-size:14px}}
.lang p{{background:var(--card);padding:10px 14px;border-radius:10px;margin:8px 0}}
</style>
</head>
<body><main>
<img src="icon.svg" width="72" height="72" alt="Zimo Scribe logo" style="border:0">
<h1>{html.escape(TITLE)}</h1>
<p>{html.escape(DESC)} Speech recognition runs on your own PC, so your videos are not uploaded anywhere.</p>
<p><a class="btn" href="{REPO}/releases">Download for Windows 10 / 11</a> &nbsp; <a href="{REPO}">Source code on GitHub</a></p>
<h2>Windows shows a blue box when installing? That is normal.</h2>
<figure><img src="screens/install-help.png" alt="Windows SmartScreen blue box: click More info, then Run anyway to install Zimo Scribe" loading="lazy" width="860"><figcaption>Click &quot;More info&quot;, then &quot;Run anyway&quot;. It appears for every new program without a paid publisher certificate.</figcaption></figure>
{figs}
<h2>Zimo Scribe in other languages (video to text)</h2>
<div class="lang">
{lang_html}
</div>
<h2>Frequently asked questions</h2>
{faq_html}
<p><a href="{REPO}">GitHub</a> · <a href="{REPO}/blob/main/LICENSE">MIT license</a> · <a href="GUIDE.md">Screenshot guide</a></p>
</main></body></html>
"""


if __name__ == "__main__":
    out = ROOT / "docs" / "index.html"
    out.write_text(build(), encoding="utf-8")
    (ROOT / "docs" / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}sitemap.xml\n", encoding="utf-8")
    (ROOT / "docs" / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>{SITE}</loc></url></urlset>\n',
        encoding="utf-8")
    print("written:", out)
