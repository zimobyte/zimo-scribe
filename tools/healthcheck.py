#!/usr/bin/env python3
"""Zimo Scribe health check. Run it on YOUR computer or your VPS (not on GitHub: video sites block data-center addresses).

  python tools/healthcheck.py                    check everything, print a report
  python tools/healthcheck.py --telegram         also send the report to Telegram when something is wrong

What it checks
  1. Your update server answers, the manifest is signed by your key and has not expired.
  2. The newest download engine can still read a few sample links (YouTube, Instagram, TikTok, X).

If a site changed and the engine broke, a newer yt-dlp is usually the fix:
  python tools/release.py pack-engine && python tools/release.py publish --upload user@server:/var/www/updates/clipscript/

Settings (environment variables, all optional)
  ZIMO_SCRIBE_TG_TOKEN, ZIMO_SCRIBE_TG_CHAT   Telegram bot token and chat id for alerts
  ZIMO_SCRIBE_HEALTH_LINKS             path to a JSON file: {"youtube": "https://...", "tiktok": "https://..."}
"""
from __future__ import annotations

import argparse
import calendar
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Short, stable, public videos. Replace them with your own in a JSON file if one disappears.
DEFAULT_LINKS = {
    "youtube": "https://www.youtube.com/watch?v=jNQXAC9IVRw",   # "Me at the zoo", the first YouTube video
    "youtube-short-form": "https://www.youtube.com/shorts/aqz-KE-bpKQ",
}


def check_update_server() -> list[str]:
    problems: list[str] = []
    import zimo_update_config as cfg
    import zimo_updater
    if not cfg.PUBLIC_KEYS:
        return ["No public keys in zimo_update_config.py (run: python tools/release.py init)"]
    for base in cfg.UPDATE_URLS:
        try:
            def get(name):
                req = urllib.request.Request(f"{base}{name}?t={int(time.time())}", headers={"User-Agent": "zimo-scribe-healthcheck"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    return r.read()
            raw, sig = get("manifest.json"), get("manifest.json.sig").decode().strip()
            if not zimo_updater.verify_signature(raw, sig, cfg.PUBLIC_KEYS):
                problems.append(f"{base}: manifest signature is NOT valid")
                continue
            m = json.loads(raw)
            exp = m.get("expires")
            if exp and calendar.timegm(time.strptime(exp, "%Y-%m-%dT%H:%M:%SZ")) < time.time() + 3 * 86400:
                problems.append(f"{base}: manifest expires soon or already expired")
            for name, info in (m.get("components") or {}).items():
                try:
                    req = urllib.request.Request(base + info["file"], method="HEAD", headers={"User-Agent": "zimo-scribe-healthcheck"})
                    urllib.request.urlopen(req, timeout=20).close()
                except Exception as e:  # noqa: BLE001
                    problems.append(f"{base}: file for '{name}' cannot be downloaded ({e})")
        except Exception as e:  # noqa: BLE001
            problems.append(f"{base}: cannot reach the update server ({e})")
    return problems


def check_links(links: dict[str, str]) -> list[str]:
    problems: list[str] = []
    from zimo_scribe import engines
    from zimo_scribe.settings import Settings
    st = Settings()
    for name, url in links.items():
        try:
            info, eng = engines.extract_info(url, st)
            if not info.get("title"):
                problems.append(f"{name}: engine answered but returned no title")
            else:
                print(f"  ok   {name}: {info.get('title')[:50]!r} via {eng['name']}")
        except Exception as e:  # noqa: BLE001
            problems.append(f"{name}: {str(e)[:200]}")
    return problems


def telegram(text: str) -> None:
    token, chat = os.environ.get("ZIMO_SCRIBE_TG_TOKEN"), os.environ.get("ZIMO_SCRIBE_TG_CHAT")
    if not (token and chat):
        print("Telegram is not configured (set ZIMO_SCRIBE_TG_TOKEN and ZIMO_SCRIBE_TG_CHAT).")
        return
    data = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data, timeout=20).close()
        print("Alert sent to Telegram.")
    except Exception as e:  # noqa: BLE001
        print("Could not send the Telegram alert:", e)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--telegram", action="store_true", help="send an alert when something fails")
    a = ap.parse_args()
    links = dict(DEFAULT_LINKS)
    if os.environ.get("ZIMO_SCRIBE_HEALTH_LINKS"):
        links = json.loads(Path(os.environ["ZIMO_SCRIBE_HEALTH_LINKS"]).read_text(encoding="utf-8"))
    print("Checking the update server...")
    problems = check_update_server()
    print("Checking sample links...")
    problems += check_links(links)
    if problems:
        report = "Zimo Scribe health check found problems:\n- " + "\n- ".join(problems)
        print("\n" + report)
        if a.telegram:
            telegram(report)
        return 1
    print("\nAll good.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
