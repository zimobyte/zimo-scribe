"""Local speech recognition with faster-whisper (CPU, int8)."""
from __future__ import annotations

import gc
import os
import subprocess
import tempfile
import threading
from pathlib import Path

from . import engines, formats, log, winutil
from .errors import Cancelled, FriendlyError

_lock = threading.Lock()
_cache: dict = {"dir": None, "model": None, "device": "cpu", "gpu_bad": False, "cpu_use": "balanced", "loaded_use": None,
                "sherpa": None, "sherpa_key": None}
CLEAN_FILTER = "highpass=f=80,afftdn=nr=10:nf=-30,dynaudnorm=p=0.9:m=10"
BEAM = {"fast": 1, "balanced": 3, "best": 5, "nava": 5}
SR = 16000


def threads_for(mode: str, cores: int | None = None) -> int:
    """CPU threads for speech recognition. gentle: about half the cores; balanced (default): all but two; max: all."""
    n = cores or os.cpu_count() or 4
    if mode == "gentle":
        return max(1, min(4, n // 2))
    if mode == "max":
        return max(2, min(16, n))
    return max(2, min(8, n - 2))


def release() -> None:
    """Free the model's memory when nothing is queued."""
    with _lock:
        had = _cache["model"] is not None or _cache["sherpa"] is not None
        _cache["dir"], _cache["model"], _cache["loaded_use"] = None, None, None
        _cache["sherpa"], _cache["sherpa_key"] = None, None
    if had:
        gc.collect()


def gpu_count() -> int:
    """Number of usable NVIDIA graphics cards as seen by the speech engine (0 when none or no CUDA support)."""
    try:
        import ctranslate2
        return int(ctranslate2.get_cuda_device_count())
    except Exception:  # noqa: BLE001
        return 0


def resolve_device(pref: str) -> str:
    """'cpu' | 'cuda'. 'auto' uses the graphics card only when one is present and has not failed in this session."""
    if pref == "cpu":
        return "cpu"
    if pref == "auto" and _cache["gpu_bad"]:
        return "cpu"
    return "cuda" if gpu_count() > 0 else "cpu"


def _load(model_dir: Path, device: str = "cpu"):
    with _lock:
        if (_cache["dir"] == str(model_dir) and _cache["model"] is not None and _cache["device"] == device
                and (device == "cuda" or _cache["loaded_use"] == _cache["cpu_use"])):
            return _cache["model"]
        from faster_whisper import WhisperModel
        model = None
        used = "cpu"
        if device == "cuda":
            for ctype in ("float16", "int8_float16"):
                try:
                    model = WhisperModel(str(model_dir), device="cuda", compute_type=ctype)
                    used = "cuda"
                    break
                except Exception as e:  # noqa: BLE001
                    log.get().info("graphics card not usable (%s): %s: %s", ctype, type(e).__name__, e)
            if model is None:
                _cache["gpu_bad"] = True
        if model is None:
            try:
                threads = threads_for(_cache["cpu_use"])
                model = WhisperModel(str(model_dir), device="cpu", compute_type="int8", cpu_threads=threads)
            except MemoryError as e:
                raise FriendlyError("oom", details=str(e)) from e
            except Exception as e:  # noqa: BLE001
                raise FriendlyError("model_load", details=f"{type(e).__name__}: {e}") from e
        _cache.update(dir=str(model_dir), model=model, device=used, loaded_use=_cache["cpu_use"])
        return model


def convert_to_mp3(src: Path, dest: Path, kbps: int, cancel=None) -> Path:
    """Make a small mono MP3 (used by the player) from any audio/video file."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [engines.ffmpeg_path(), "-y", "-i", str(src), "-vn", "-ac", "1", "-b:a", f"{kbps}k", str(dest)]
    flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=flags)
    while True:
        try:
            _, err = p.communicate(timeout=0.4)
            break
        except subprocess.TimeoutExpired:
            if cancel is not None and cancel.is_set():
                p.kill()
                raise Cancelled()
    if p.returncode != 0 or not dest.exists():
        text = (err or b"").decode("utf-8", "replace")[-400:]
        if "does not contain any stream" in text or "Output file #0 does not contain" in text:
            raise FriendlyError("no_audio", details=text)
        raise FriendlyError("ffmpeg", details=text)
    return dest


def decode_pcm(src: Path, cancel=None, clean: bool = False):
    """Decode any audio/video file to 16 kHz mono float32 with the bundled ffmpeg.

    faster-whisper normally decodes through PyAV; a very new PyAV broke that call on real Windows builds
    (`open() got an unexpected keyword argument 'metadata_errors'`). Doing it here keeps the same ffmpeg that
    already makes the MP3s and removes the dependency on that part of PyAV."""
    import numpy as np
    cmd = [engines.ffmpeg_path(), "-nostdin", "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000",
           *(["-af", CLEAN_FILTER] if clean else []), "-f", "f32le", "-"]
    flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    buf = bytearray()
    with tempfile.TemporaryFile() as errf:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errf, stdin=subprocess.DEVNULL, creationflags=flags)
        try:
            while True:
                chunk = p.stdout.read(1 << 20)
                if not chunk:
                    break
                buf += chunk
                if cancel is not None and cancel.is_set():
                    raise Cancelled()
            p.wait()
        finally:
            if p.poll() is None:
                p.kill()
            p.stdout.close()
        errf.seek(0)
        text = errf.read().decode("utf-8", "replace")[-400:]
    if p.returncode != 0 and not buf:
        if "does not contain any" in text or "no streams" in text.lower() or "Output file #0 does not contain" in text:
            raise FriendlyError("no_audio", details=text)
        raise FriendlyError("ffmpeg", details=text)
    n = len(buf) // 4
    if n == 0:
        raise FriendlyError("no_audio", details=text)
    return np.frombuffer(bytes(buf[: n * 4]), dtype=np.float32)


def plan_chunks(spans, sr: int = SR, max_len: float = 14.0, min_len: float = 2.5, join_gap: float = 0.6):
    """Group speech spans (sample positions) into subtitle-sized pieces of at most `max_len` seconds.
    Very short pieces are joined to the next one when the pause between them is small."""
    out: list[list[float]] = []
    cur = None
    for sp in spans:
        s, e = sp["start"] / sr, sp["end"] / sr
        if cur is None:
            cur = [s, e]
        elif s - cur[1] <= join_gap and e - cur[0] <= max_len:
            cur[1] = e
        elif cur[1] - cur[0] < min_len and s - cur[1] <= 2.0 and e - cur[0] <= max_len + 4:
            cur[1] = e
        else:
            out.append(cur)
            cur = [s, e]
    if cur is not None:
        out.append(cur)
    return [(a, b) for a, b in out if b - a > 0.2]


def _speech_spans(samples):
    """Speech spans from the same voice detector the speech engine uses; fixed 12 s windows if it is not available."""
    try:
        from faster_whisper.vad import VadOptions, get_speech_timestamps
        spans = get_speech_timestamps(samples, VadOptions(min_silence_duration_ms=450, max_speech_duration_s=14,
                                                          speech_pad_ms=200))
        if spans:
            return spans
    except Exception as e:  # noqa: BLE001
        log.get().info("voice detector not available (%s): using fixed windows", e)
    step = 12 * SR
    return [{"start": i, "end": min(i + step, len(samples))} for i in range(0, len(samples), step)]


def _run_chunked(audio, model_dir, language, quality, progress, cancel, dev, clean_audio, on_segment):
    """For models without timestamps (Nava): cut the audio at pauses, transcribe each piece on its own, and give every
    line the start and end of its piece. This avoids Whisper's long-audio mode, which the model's authors say hurts accuracy."""
    model = _load(model_dir, dev)
    samples = decode_pcm(audio, cancel, clean_audio)
    total = len(samples) / SR
    beam = BEAM.get(quality, 5)
    segs = []
    for a, b in plan_chunks(_speech_spans(samples)):
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        piece = samples[int(max(0.0, a - 0.15) * SR): int(min(total, b + 0.15) * SR)]
        try:
            it, _info = model.transcribe(piece, language=language or "fa", without_timestamps=True, beam_size=beam,
                                         condition_on_previous_text=False, vad_filter=False)
            text = " ".join((x.text or "").strip() for x in it).strip()
        except MemoryError as e:
            raise FriendlyError("oom", details=str(e)) from e
        if text:
            d = formats.seg(a, b, text, None, None)
            segs.append(d)
            if on_segment is not None:
                try:
                    on_segment(d)
                except Exception:  # noqa: BLE001
                    pass
        progress(float(b), total)
    segs = formats.dedupe_loops(segs)
    if not segs:
        raise FriendlyError("no_audio", "No speech was found in this audio.")
    return segs, {"language": language or "fa", "probability": 1.0, "duration": total, "device": _cache.get("device", "cpu")}


def words_from_tokens(tokens, stamps, piece_end: float, offset: float = 0.0) -> list | None:
    """Word timings from sentence-piece tokens: a token that starts with "▁" begins a new word. `stamps` are seconds from the
    start of the piece. Returns [[start, end, word], ...], or None when the model gave nothing usable."""
    if not tokens or not stamps or len(tokens) != len(stamps):
        return None
    words: list[list] = []
    for tok, ts in zip(tokens, stamps):
        t = offset + float(ts)
        if tok.startswith("\u2581") or not words:
            words.append([t, t, tok.lstrip("\u2581")])
        else:
            words[-1][2] += tok
    for i, w in enumerate(words):
        nxt = words[i + 1][0] if i + 1 < len(words) else piece_end
        w[1] = max(w[0], min(nxt, w[0] + 1.5))
    return [w for w in words if w[2].strip()] or None


def _sherpa_recognizer(model_dir: Path, threads: int):
    with _lock:
        key = (str(model_dir), threads)
        if _cache["sherpa"] is not None and _cache["sherpa_key"] == key:
            return _cache["sherpa"]
        try:
            import sherpa_onnx
            d = Path(model_dir)
            rec = sherpa_onnx.OfflineRecognizer.from_transducer(
                encoder=str(d / "encoder.int8.onnx"), decoder=str(d / "decoder.int8.onnx"), joiner=str(d / "joiner.int8.onnx"),
                tokens=str(d / "tokens.txt"), num_threads=threads, sample_rate=SR, decoding_method="greedy_search",
                model_type="nemo_transducer")
        except MemoryError as e:
            raise FriendlyError("oom", details=str(e)) from e
        except Exception as e:  # noqa: BLE001
            raise FriendlyError("model_load", details=f"{type(e).__name__}: {e}") from e
        _cache.update(sherpa=rec, sherpa_key=key)
        return rec


def _run_parakeet(audio, model_dir, language, progress, cancel, clean_audio, on_segment, words=True):
    """European languages with NVIDIA Parakeet (through sherpa-onnx): cut the audio at pauses, decode each piece, keep the
    word timings. Any failure here is turned into a FriendlyError so the caller can fall back to Whisper."""
    rec = _sherpa_recognizer(model_dir, threads_for(_cache["cpu_use"]))
    samples = decode_pcm(audio, cancel, clean_audio)
    total = len(samples) / SR
    segs = []
    for a, b in plan_chunks(_speech_spans(samples)):
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        a0 = max(0.0, a - 0.15)
        piece = samples[int(a0 * SR): int(min(total, b + 0.15) * SR)]
        try:
            st = rec.create_stream()
            st.accept_waveform(SR, piece)
            rec.decode_stream(st)
            r = st.result
            text = (getattr(r, "text", "") or "").strip()
            w = words_from_tokens(list(getattr(r, "tokens", []) or []), list(getattr(r, "timestamps", []) or []), b, a0) if (words and text) else None
        except MemoryError as e:
            raise FriendlyError("oom", details=str(e)) from e
        except Exception as e:  # noqa: BLE001
            raise FriendlyError("model_load", details=f"{type(e).__name__}: {e}") from e
        if text:
            d = formats.seg(a, b, text, None, w)
            segs.append(d)
            if on_segment is not None:
                try:
                    on_segment(d)
                except Exception:  # noqa: BLE001
                    pass
        progress(float(b), total)
    segs = formats.dedupe_loops(segs)
    if not segs:
        raise FriendlyError("no_audio", "No speech was found in this audio.")
    return segs, {"language": (language or "").split("-")[0], "probability": 1.0, "duration": total, "device": "cpu"}


def run(audio: Path, model_dir: Path, language: str, quality: str, progress, cancel=None, vocab: str = "",
        device: str = "auto", words: bool = True, clean_audio: bool = False, on_segment=None, chunked: bool = False,
        cpu_use: str = "balanced", engine: str = ""):
    """Returns (segments, info) where info = {"language", "probability", "duration", "device"}.
    progress(position_seconds, duration_seconds); on_segment(segment) is called for every finished line (live preview).
    If the graphics card fails half way, the whole file is transcribed again on the processor: it never just breaks."""
    _cache["cpu_use"] = cpu_use if cpu_use in ("gentle", "balanced", "max") else "balanced"
    with winutil.lower_priority():
        if engine == "parakeet":
            return _run_parakeet(audio, model_dir, language, progress, cancel, clean_audio, on_segment, words)
        return _run_guarded(audio, model_dir, language, quality, progress, cancel, vocab, device, words, clean_audio,
                            on_segment, chunked)


def _run_guarded(audio, model_dir, language, quality, progress, cancel, vocab, device, words, clean_audio, on_segment, chunked):
    dev = resolve_device(device)
    try:
        if chunked:
            return _run_chunked(audio, model_dir, language, quality, progress, cancel, dev, clean_audio, on_segment)
        return _run(audio, model_dir, language, quality, progress, cancel, vocab, dev, words, clean_audio, on_segment)
    except (Cancelled, FriendlyError):
        raise
    except Exception as e:  # noqa: BLE001
        if dev != "cuda":
            raise
        log.get().warning("graphics card failed (%s: %s); retrying on the processor", type(e).__name__, e)
        _cache.update(dir=None, model=None, gpu_bad=True)
        if chunked:
            return _run_chunked(audio, model_dir, language, quality, progress, cancel, "cpu", clean_audio, on_segment)
        return _run(audio, model_dir, language, quality, progress, cancel, vocab, "cpu", words, clean_audio, on_segment)


def _run(audio, model_dir, language, quality, progress, cancel, vocab, dev, words, clean_audio, on_segment):
    model = _load(model_dir, dev)
    samples = decode_pcm(audio, cancel, clean_audio)
    lang = None if language in ("", "auto", None) else language
    kwargs = dict(beam_size=BEAM.get(quality, 3), vad_filter=True,
                  vad_parameters={"min_silence_duration_ms": 600}, condition_on_previous_text=False,
                  word_timestamps=bool(words))
    vocab = (vocab or "").strip()
    if vocab:
        kwargs["initial_prompt"] = "Glossary: " + vocab + "."
    try:
        it, info = model.transcribe(samples, language=lang, **kwargs)
    except ValueError:
        log.get().info("language %s not accepted by the model, using auto-detect", lang)
        it, info = model.transcribe(samples, language=None, **kwargs)
    except MemoryError as e:
        raise FriendlyError("oom", details=str(e)) from e
    duration = float(getattr(info, "duration", 0) or 0)
    segs = []
    for s in it:
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        t = (s.text or "").strip()
        if t:
            w = [[x.start, x.end, x.word, getattr(x, "probability", 1.0)] for x in (getattr(s, "words", None) or [])] if words else None
            d = formats.seg(s.start, s.end, t, None, w)
            segs.append(d)
            if on_segment is not None:
                try:
                    on_segment(d)
                except Exception:  # noqa: BLE001
                    pass
        progress(float(s.end), duration)
    segs = formats.dedupe_loops(segs)
    if not segs:
        raise FriendlyError("no_audio", "No speech was found in this audio.")
    return segs, {"language": getattr(info, "language", "") or "", "probability": float(
        getattr(info, "language_probability", 0) or 0), "duration": duration, "device": _cache.get("device", "cpu")}
