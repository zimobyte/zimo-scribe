"""Speech models (Whisper, converted for faster-whisper): download with progress, resume and mirrors.

We download the few needed files ourselves instead of using huggingface_hub, so we can show real progress,
resume after a dropped connection, honour a proxy, and use a mirror when the main host is blocked.
"""
from __future__ import annotations

import json
import os
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import log, paths
from .errors import Cancelled, FriendlyError

MODELS: dict[str, dict] = {
    "fast": {"name": "Fast", "dir": "whisper-base", "repo": "Systran/faster-whisper-base", "bytes": 145_000_000},
    "balanced": {"name": "Balanced", "dir": "whisper-small", "repo": "Systran/faster-whisper-small",
                 "bytes": 484_000_000},
    "best": {"name": "Best", "dir": "whisper-large-v3-turbo",
             "repo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo", "bytes": 1_620_000_000},
    # A Persian-only model (MIT licence, fine-tuned from Whisper large-v3-turbo). Used only when the language is Persian.
    "nava": {"name": "Persian (Nava)", "dir": "nava", "repo": "Nimruz/Nava-ct2", "bytes": 1_620_000_000},
    # NVIDIA Parakeet TDT v3 (CC-BY-4.0), run through sherpa-onnx. 25 European languages, much faster than Whisper on a
    # normal processor, with word timing. Beta: used only when installed on purpose, and any problem falls back to Whisper.
    "parakeet": {"name": "European languages (Parakeet, beta)", "dir": "parakeet-tdt-v3-int8",
                 "repo": "csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8", "bytes": 671_000_000,
                 "files": ["encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt"],
                 "ready_file": "encoder.int8.onnx", "min_bytes": {"encoder.int8.onnx": 300_000_000, "tokens.txt": 1_000}},
}
# The languages Parakeet TDT v3 understands (ISO 639-1).
PARAKEET_LANGS = frozenset("bg hr cs da nl en et fi fr de el hu it lv lt mt pl pt ro sk sl es sv ru uk".split())
REQUIRED = ["config.json", "model.bin", "tokenizer.json"]
OPTIONAL = ["preprocessor_config.json", "vocabulary.json", "vocabulary.txt"]
DEFAULT_ENDPOINT = "https://huggingface.co"
UA = "ZimoScribe/1.0 (+model-downloader)"


def pick_engine(quality: str, language: str, setting: str = "nava", european: str = "parakeet") -> str:
    """Which model to use. Persian goes to Nava when it is installed, or when the user asked for 'best' (same size as the
    default best model, so no extra download). Everything else keeps the quality the user chose."""
    if language == "fa" and setting != "whisper" and (is_ready("nava") or quality == "best"):
        return "nava"
    # Parakeet only when the language is named and supported (never guessed from "auto") and the model is installed.
    if (language or "").split("-")[0].lower() in PARAKEET_LANGS and european != "whisper" and is_ready("parakeet"):
        return "parakeet"
    return quality


def model_dir(q: str) -> Path:
    return paths.data_dir() / "models" / MODELS[q]["dir"]


def is_ready(q: str) -> bool:
    d = model_dir(q)
    return (d / ".complete").exists() and (d / MODELS[q].get("ready_file", "model.bin")).exists()


def _files(q: str) -> tuple[list[str], list[str]]:
    m = MODELS[q]
    return (list(m["files"]), []) if "files" in m else (REQUIRED, OPTIONAL)


def status() -> list[dict]:
    return [{"key": k, "name": m["name"], "mb": round(m["bytes"] / 1e6), "ready": is_ready(k),
             "path": str(model_dir(k))} for k, m in MODELS.items()]


def delete(q: str) -> None:
    shutil.rmtree(model_dir(q), ignore_errors=True)


def _opener(proxy: str):
    handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    return urllib.request.build_opener(*handlers)


def _fetch_file(opener, url: str, dest: Path, cancel, on_bytes, required: bool) -> bool:
    part = dest.with_name(dest.name + ".part")
    for attempt in range(4):
        start = part.stat().st_size if part.exists() else 0
        headers = {"User-Agent": UA}
        if start:
            headers["Range"] = f"bytes={start}-"
        try:
            resp = opener.open(urllib.request.Request(url, headers=headers), timeout=30)
        except urllib.error.HTTPError as e:
            if e.code == 404 and not required:
                return False
            if e.code == 416 and start:  # we already have everything
                os.replace(part, dest)
                return True
            if e.code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(2 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, OSError):
            if attempt < 3:
                time.sleep(2 * (attempt + 1))
                continue
            raise
        try:
            resumed = start > 0 and resp.status == 206
            if start and not resumed:
                start = 0
            on_bytes(start)
            with resp, open(part, "ab" if resumed else "wb") as f:
                while True:
                    if cancel is not None and cancel.is_set():
                        raise Cancelled()
                    chunk = resp.read(262144)
                    if not chunk:
                        break
                    f.write(chunk)
                    on_bytes(len(chunk))
            os.replace(part, dest)
            return True
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            if isinstance(e, Cancelled):
                raise
            if attempt < 3:
                log.get().info("model download interrupted (%s), resuming", e)
                time.sleep(2 * (attempt + 1))
                continue
            raise
    return False


def ensure(q: str, progress, cancel=None, endpoint: str = "", proxy: str = "", mirrors=None) -> Path:
    """Make sure model `q` is on disk. progress(done_bytes, total_bytes)."""
    if q not in MODELS:
        raise FriendlyError("model_load", f"Unknown model {q}")
    d = model_dir(q)
    if is_ready(q):
        return d
    d.mkdir(parents=True, exist_ok=True)
    opener = _opener(proxy)
    endpoints = [endpoint] if endpoint else [DEFAULT_ENDPOINT] + [m for m in (mirrors or []) if isinstance(m, str)]
    guess = MODELS[q]["bytes"]
    errs = []
    for ep in endpoints:
        done = {"n": 0}

        def on_bytes(n, done=done):
            done["n"] += n
            progress(done["n"], max(guess, done["n"] + 1))

        try:
            req, opt = _files(q)
            for name in req + opt:
                dest = d / name
                if dest.exists():
                    done["n"] += dest.stat().st_size
                    continue
                url = f"{ep.rstrip('/')}/{MODELS[q]['repo']}/resolve/main/{name}"
                _fetch_file(opener, url, dest, cancel, on_bytes, required=name in req)
            if not all((d / n).exists() for n in req):
                raise RuntimeError("Some model files are missing after download.")
            for name, least in (MODELS[q].get("min_bytes") or {}).items():          # a cut-off download must never count as ready
                if (d / name).stat().st_size < least:
                    (d / name).unlink(missing_ok=True)
                    raise RuntimeError(f"{name} looks incomplete.")
            (d / ".complete").write_text(json.dumps({"time": time.time(), "repo": MODELS[q]["repo"]}))
            progress(guess, guess)
            return d
        except Cancelled:
            raise
        except Exception as e:  # noqa: BLE001
            log.get().warning("model download from %s failed: %s", ep, e)
            errs.append(f"{ep}: {e}")
    raise FriendlyError("model_download", details=" | ".join(errs))
