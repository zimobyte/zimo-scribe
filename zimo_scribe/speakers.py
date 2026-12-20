"""Automatic "who is speaking" labels, fully offline.

Built from open-source parts (no account, no PyTorch, runs on the CPU):
  * sherpa-onnx (k2-fsa, Apache-2.0) runs the models;
  * pyannote-segmentation-3.0 (MIT) finds where speech starts, stops and changes speaker;
  * 3D-Speaker CAM++ (Apache-2.0, trained on Chinese and English speech) turns each stretch of voice into a
    fingerprint, and a clustering step groups equal voices.
The two small models (about 35 MB) are downloaded once, from the same place and with the same mirror/proxy
settings as the speech models. Zimo Scribe then gives every transcript line to the voice that covers most of its time.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from . import log, models, paths
from .errors import Cancelled, FriendlyError

SEG = {"repo": "csukuangfj/sherpa-onnx-pyannote-segmentation-3-0", "file": "model.onnx", "min": 4_000_000, "max": 9_000_000}
EMB = {"repo": "csukuangfj/speaker-embedding-models", "file": "3dspeaker_speech_campplus_sv_zh_en_16k-common_advanced.onnx",
       "min": 20_000_000, "max": 45_000_000}
TOTAL_BYTES = 34_500_000
MAX_SPEAKERS = 10


def folder() -> Path:
    return paths.data_dir() / "models" / "speakers"


def available() -> bool:
    try:
        import sherpa_onnx  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def is_ready() -> bool:
    d = folder()
    return (d / ".complete").exists() and (d / SEG["file"]).exists() and (d / EMB["file"]).exists()


def _ok_size(p: Path, spec: dict) -> bool:
    try:
        return spec["min"] <= p.stat().st_size <= spec["max"]
    except OSError:
        return False


def ensure(progress=lambda d, t: None, cancel=None, endpoint: str = "", proxy: str = "", mirrors=None) -> Path:
    """Download the two speaker models once. progress(done_bytes, total_bytes)."""
    d = folder()
    if is_ready():
        return d
    d.mkdir(parents=True, exist_ok=True)
    opener = models._opener(proxy)  # noqa: SLF001
    endpoints = [endpoint] if endpoint else [models.DEFAULT_ENDPOINT] + [m for m in (mirrors or []) if isinstance(m, str)]
    errs = []
    for ep in endpoints:
        done = {"n": 0}

        def on_bytes(n, done=done):
            done["n"] += n
            progress(min(done["n"], TOTAL_BYTES), TOTAL_BYTES)

        try:
            for spec in (SEG, EMB):
                dest = d / spec["file"]
                if dest.exists() and _ok_size(dest, spec):
                    done["n"] += dest.stat().st_size
                    continue
                dest.unlink(missing_ok=True)
                url = f"{ep.rstrip('/')}/{spec['repo']}/resolve/main/{spec['file']}"
                models._fetch_file(opener, url, dest, cancel, on_bytes, required=True)  # noqa: SLF001
                if not _ok_size(dest, spec):
                    dest.unlink(missing_ok=True)
                    raise RuntimeError(f"{spec['file']} has an unexpected size")
            (d / ".complete").write_text(json.dumps({"time": time.time()}))
            progress(TOTAL_BYTES, TOTAL_BYTES)
            return d
        except Cancelled:
            raise
        except Exception as e:  # noqa: BLE001
            log.get().warning("speaker model download from %s failed: %s", ep, e)
            errs.append(f"{ep}: {e}")
    raise FriendlyError("speakers_download", details=" | ".join(errs))


def diarize(audio: Path, num_speakers: int = 0, progress=lambda f: None, cancel=None) -> list[tuple[float, float, int]]:
    """Returns [(start, end, speaker_index)] sorted by start. num_speakers 0 = work it out automatically."""
    try:
        import sherpa_onnx
    except Exception as e:  # noqa: BLE001
        raise FriendlyError("speakers_engine", details=f"{type(e).__name__}: {e}") from e
    if not is_ready():
        raise FriendlyError("speakers_download", "The speaker models are not downloaded yet.")
    from . import transcribe
    samples = transcribe.decode_pcm(Path(audio), cancel)            # 16 kHz mono float32, same ffmpeg as everything else
    if len(samples) < 16000:
        return []
    threads = max(1, min(4, (os.cpu_count() or 4) - 1))
    d = folder()
    try:
        cfg = sherpa_onnx.OfflineSpeakerDiarizationConfig(
            segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
                pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(model=str(d / SEG["file"])),
                num_threads=threads),
            embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(d / EMB["file"]), num_threads=threads),
            clustering=sherpa_onnx.FastClusteringConfig(num_clusters=int(num_speakers) if num_speakers else -1,
                                                        threshold=0.5),
            min_duration_on=0.3, min_duration_off=0.5)
        if not cfg.validate():
            raise RuntimeError("the speaker configuration was rejected")
        sd = sherpa_onnx.OfflineSpeakerDiarization(cfg)
        if int(sd.sample_rate) != 16000:
            import numpy as np
            n = int(len(samples) * int(sd.sample_rate) / 16000)
            samples = np.interp(np.linspace(0, len(samples) - 1, n), np.arange(len(samples)), samples).astype("float32")

        def cb(done, total):
            progress(min(1.0, done / max(total, 1)))
            return 1 if (cancel is not None and cancel.is_set()) else 0

        result = sd.process(samples, callback=cb).sort_by_start_time()
    except FriendlyError:
        raise
    except Exception as e:  # noqa: BLE001
        raise FriendlyError("speakers_engine", details=f"{type(e).__name__}: {e}") from e
    if cancel is not None and cancel.is_set():
        raise Cancelled()
    return [(float(r.start), float(r.end), int(r.speaker)) for r in result]


# ------------------------------------------------------------------ pure logic (tested without any model)
def assign(segs: list[dict], turns: list[tuple[float, float, int]], max_speakers: int = MAX_SPEAKERS) -> tuple[list[dict], int]:
    """Give every transcript line the voice that is speaking for most of its time.
    Speakers are numbered S1, S2 ... in the order they first talk. Returns (segments, number_of_speakers)."""
    if not turns or not segs:
        return [dict(s) for s in segs], 0
    # keep the busiest voices when the clustering returns too many
    talk: dict[int, float] = {}
    for a, b, k in turns:
        talk[k] = talk.get(k, 0.0) + max(0.0, b - a)
    keep = {k for k, _ in sorted(talk.items(), key=lambda kv: -kv[1])[:max_speakers]}
    turns = [t for t in turns if t[2] in keep]

    segs = _split_on_turns(segs, turns)
    raw: list[int | None] = []
    for s in segs:
        if s.get("_k") is not None:
            raw.append(s["_k"])
            continue
        votes: dict[int, float] = {}
        for a, b, k in turns:
            ov = min(s["end"], b) - max(s["start"], a)
            if ov > 0:
                votes[k] = votes.get(k, 0.0) + ov
        if votes:
            raw.append(max(votes.items(), key=lambda kv: (kv[1], -kv[0]))[0])
            continue
        mid = (s["start"] + s["end"]) / 2                      # no overlap: the closest turn within 1.5 s
        near = min(turns, key=lambda t: min(abs(mid - t[0]), abs(mid - t[1])))
        raw.append(near[2] if min(abs(mid - near[0]), abs(mid - near[1])) <= 1.5 else None)

    # a very short line between two lines of the same voice almost always belongs to that voice
    for i in range(1, len(raw) - 1):
        s = segs[i]
        if (s["end"] - s["start"]) < 1.2 and raw[i - 1] is not None and raw[i - 1] == raw[i + 1] and raw[i] != raw[i - 1]:
            raw[i] = raw[i - 1]
    last = None                                               # unknown lines continue the previous voice
    for i, v in enumerate(raw):
        if v is None:
            raw[i] = last
        else:
            last = v
    first = next((v for v in raw if v is not None), None)
    raw = [v if v is not None else first for v in raw]

    order: dict[int, str] = {}
    out = []
    for s, v in zip(segs, raw):
        if v is not None and v not in order:
            order[v] = f"S{len(order) + 1}"
        d = dict(s, speaker=order.get(v))
        d.pop("_k", None)
        out.append(d)
    return out, len(order)


def _word_speaker(a: float, b: float, turns) -> int | None:
    votes: dict[int, float] = {}
    for x, y, k in turns:
        ov = min(b, y) - max(a, x)
        if ov > 0:
            votes[k] = votes.get(k, 0.0) + ov
    if votes:
        return max(votes.items(), key=lambda kv: (kv[1], -kv[0]))[0]
    mid = (a + b) / 2
    near = min(turns, key=lambda t: min(abs(mid - t[0]), abs(mid - t[1])))
    return near[2] if min(abs(mid - near[0]), abs(mid - near[1])) <= 1.0 else None


def _split_on_turns(segs: list[dict], turns, min_words: int = 2, min_secs: float = 0.7) -> list[dict]:
    """A line that contains a change of voice is cut at the exact word where the other person starts.
    Needs word timings; very short blips (a cough, an 'mm-hm') never cut a line."""
    out: list[dict] = []
    for s in segs:
        w = s.get("w")
        if not w or len(w) < 2 * min_words or len(s["text"].split()) != len(w):
            out.append(s)
            continue
        who = [_word_speaker(a, b, turns) for a, b, *_ in w]
        known = [v for v in who if v is not None]
        if not known or len(set(known)) < 2:
            out.append(s)
            continue
        last = next(v for v in who if v is not None)         # unknown words continue the previous voice
        for i, v in enumerate(who):
            who[i] = last if v is None else v
            last = who[i]
        runs: list[list] = []                                # [voice, first_index, last_index]
        for i, v in enumerate(who):
            if runs and runs[-1][0] == v:
                runs[-1][2] = i
            else:
                runs.append([v, i, i])
        changed = True
        while changed and len(runs) > 1:                      # fold tiny runs into the neighbour that talks longer
            changed = False
            for j, r in enumerate(runs):
                n = r[2] - r[1] + 1
                dur = w[r[2]][1] - w[r[1]][0]
                if n < min_words or dur < min_secs:
                    nb = j - 1 if j > 0 else j + 1
                    if 0 < j < len(runs) - 1:
                        a, b = runs[j - 1], runs[j + 1]
                        nb = j - 1 if (a[2] - a[1]) >= (b[2] - b[1]) else j + 1
                    t = runs[nb]
                    t[1], t[2] = min(t[1], r[1]), max(t[2], r[2])
                    del runs[j]
                    merged: list[list] = []
                    for x in runs:                            # neighbours with the same voice become one run again
                        if merged and merged[-1][0] == x[0]:
                            merged[-1][2] = x[2]
                        else:
                            merged.append(x)
                    runs = merged
                    changed = True
                    break
        if len(runs) < 2:
            out.append(dict(s, _k=runs[0][0] if runs else None))
            continue
        for v, a, b in runs:
            ws = w[a:b + 1]
            out.append({"start": round(ws[0][0], 3), "end": round(max(ws[0][0], ws[-1][1]), 3),
                        "text": " ".join(x[2] for x in ws), "speaker": None, "w": ws, "_k": v})
    return out


def names(n: int, prefix: str = "Speaker") -> dict[str, str]:
    return {f"S{i}": f"{prefix} {i}" for i in range(1, n + 1)}
