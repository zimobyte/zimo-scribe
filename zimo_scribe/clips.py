"""Cut a part of the saved audio into its own MP3 (a quote, a podcast moment, an answer to send to someone)."""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

from . import formats
from .util import safe_name


def stamp(sec: float) -> str:
    sec = max(0, int(sec))
    return f"{sec // 3600:d}h{(sec % 3600) // 60:02d}m{sec % 60:02d}s" if sec >= 3600 else f"{sec // 60:02d}m{sec % 60:02d}s"


def cut(src: Path, start: float, end: float, dest_dir: Path, title: str, ffmpeg: str, pad: float = 0.2,
        kbps: int = 96) -> Path:
    if not Path(src).is_file():
        raise FileNotFoundError("The audio file of this transcript was not kept. Turn on 'Keep audio' in Settings.")
    if end - start < 0.3 or end - start > 4 * 3600:
        raise ValueError("Pick a part between a fraction of a second and four hours.")
    a, b = max(0.0, start - pad), end + pad
    dest_dir.mkdir(parents=True, exist_ok=True)
    out = dest_dir / f"{safe_name(title)[:60]} {stamp(start)}-{stamp(end)}.mp3"
    cmd = [ffmpeg, "-y", "-nostdin", "-v", "error", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", str(src),
           "-vn", "-c:a", "libmp3lame", "-b:a", f"{kbps}k", "-af", "afade=t=in:d=0.05,afade=t=out:st=%.3f:d=0.08" % max(0, b - a - 0.08),
           str(out)]
    flags = 0x08000000 if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
    r = subprocess.run(cmd, capture_output=True, text=True, creationflags=flags, timeout=600)
    if r.returncode != 0 or not out.exists() or out.stat().st_size < 500:
        out.unlink(missing_ok=True)
        raise RuntimeError("The clip could not be saved: " + (r.stderr.strip()[-200:] or "ffmpeg failed"))
    return out


# ======================================================================================================================
# Clean up and cut a recording by its transcript (shorten pauses, remove "um/uh", cut selected lines) and
# put the subtitles on a video. The plan (which parts to keep) is plain Python; ffmpeg only does the cutting.
# ======================================================================================================================
VIDEO_EXT = {".mp4", ".mkv", ".mov", ".webm", ".avi", ".m4v", ".wmv", ".flv", ".mpg", ".mpeg", ".ts"}
MIN_PIECE = 0.12            # a kept piece shorter than this is dropped (it would only be a click)
_NOWIN = 0x08000000 if hasattr(subprocess, "CREATE_NO_WINDOW") else 0


def _merge(ranges, gap: float = 0.0):
    out: list[list[float]] = []
    for a, b in sorted((float(a), float(b)) for a, b in ranges if b > a):
        if out and a <= out[-1][1] + gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def _subtract(keep, cuts):
    """Remove the `cuts` time spans from the `keep` spans."""
    cuts = _merge(cuts)
    out = []
    for a, b in keep:
        cur = a
        for c, d in cuts:
            if d <= cur or c >= b:
                continue
            if c > cur:
                out.append((cur, c))
            cur = max(cur, d)
        if cur < b:
            out.append((cur, b))
    return [(a, b) for a, b in out if b - a >= MIN_PIECE]


def silence_ranges(segs, max_gap: float = 0.9, keep_gap: float = 0.3):
    """The parts to keep when long pauses are shortened. A pause up to `max_gap` seconds is left alone; a longer one is cut
    down to about `keep_gap` seconds. Leading and trailing silence is trimmed. Based on the transcript's own timing."""
    pad = keep_gap / 2
    spans = [(float(s["start"]), float(s["end"])) for s in segs if str(s.get("text", "")).strip() and s["end"] > s["start"]]
    if not spans:
        return []
    out: list[list[float]] = []
    for a, b in sorted(spans):
        if out and a - out[-1][1] <= max_gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(max(0.0, a - pad), b + pad) for a, b in out]


def filler_cuts(segs, lang: str = ""):
    """Time spans of "um / uh / euh / äh ..." found through the word timings (lines without word timing are left alone)."""
    base = (lang or "").split("-")[0].lower()
    words = set(formats._FILLERS.get(base, [])) if base else set()      # noqa: SLF001
    if not base:                                                       # unknown language: only the clearest sounds
        words = {"um", "umm", "uh", "uhh", "uhm", "erm", "hmm", "euh", "äh", "ähm", "اوم", "هوم"}
    cuts = []
    for s in segs:
        for w in s.get("w") or []:
            try:
                a, b, x = float(w[0]), float(w[1]), str(w[2])
            except (TypeError, ValueError, IndexError):
                continue
            if re.sub(r"[^\w\u0600-\u06FF-]", "", x).lower() in words and 0 < b - a <= 1.5:
                cuts.append((a, b))
    return cuts


def plan_cleanup(segs, *, silence: bool = True, fillers: bool = True, remove: tuple[float, float] | None = None,
                 lang: str = "", total: float = 0.0, max_gap: float = 0.9, keep_gap: float = 0.3):
    """Which parts of the recording to keep. `remove` is a time span to cut out (the selected lines)."""
    end = max([float(total or 0)] + [float(s["end"]) for s in segs if s.get("end") is not None] + [0.0]) + 1.0
    keep = silence_ranges(segs, max_gap, keep_gap) if silence else [(0.0, end)]
    cuts = []
    if fillers:
        cuts += filler_cuts(segs, lang)
    if remove and remove[1] > remove[0]:
        cuts.append((max(0.0, remove[0] - 0.05), remove[1] + 0.05))
    return _subtract(keep, cuts) if cuts else [(a, b) for a, b in keep if b - a >= MIN_PIECE]


def is_video(path) -> bool:
    return Path(str(path or "")).suffix.lower() in VIDEO_EXT


def _run_ffmpeg(cmd, cwd=None, timeout=4 * 3600):
    r = subprocess.run(cmd, capture_output=True, text=True, creationflags=_NOWIN, timeout=timeout, cwd=cwd)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[-300:] or "ffmpeg failed")


def render_cut(src: Path, keep, out: Path, ffmpeg: str, *, video: bool = False, kbps: int = 128) -> Path:
    """Join the `keep` parts of `src` into `out` (MP3, or MP4 when `video`). Each join gets a tiny fade so it does not click."""
    if not Path(src).is_file():
        raise FileNotFoundError("The recording of this transcript is not on this PC (turn on 'Keep audio' in Settings).")
    keep = [(a, b) for a, b in keep if b - a >= MIN_PIECE]
    if not keep:
        raise ValueError("Nothing is left to keep after the cut.")
    if len(keep) > 4000:
        raise ValueError("Too many pieces to join. Try a larger pause limit.")
    f, n = 0.012, len(keep)
    lines = []
    for i, (a, b) in enumerate(keep):
        d = b - a
        lines.append(f"[0:a]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS,afade=t=in:d={f},afade=t=out:st={max(0, d - f):.3f}:d={f}[a{i}]")
        if video:
            lines.append(f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS[v{i}]")
    ins = "".join(f"[v{i}][a{i}]" if video else f"[a{i}]" for i in range(n))
    lines.append(f"{ins}concat=n={n}:v={1 if video else 0}:a=1{'[v][a]' if video else '[a]'}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        script = Path(td) / "cut.txt"
        script.write_text(";\n".join(lines), encoding="utf-8")
        tail = []
        if video:
            tail = ["-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)]
        else:
            tail = ["-map", "[a]", "-c:a", "libmp3lame", "-b:a", f"{kbps}k", str(out)]
        # Newer ffmpeg (7+) reads the graph with "-/filter_complex FILE" and has dropped "-filter_complex_script";
        # older ffmpeg only knows the second form. Try the new one first, fall back to the old one.
        last = None
        for opt in ("-/filter_complex", "-filter_complex_script"):
            cmd = [ffmpeg, "-y", "-nostdin", "-v", "error", "-i", str(src), opt, str(script)] + tail
            try:
                _run_ffmpeg(cmd)
                last = None
                break
            except RuntimeError as e:
                last = e
                out.unlink(missing_ok=True)
                if "nrecognized option" not in str(e) and "Option not found" not in str(e) and "Error splitting the argument list" not in str(e):
                    break
        if last is not None:
            raise RuntimeError("The edited file could not be saved: " + str(last)) from last
    if not out.exists() or out.stat().st_size < 500:
        out.unlink(missing_ok=True)
        raise RuntimeError("The edited file could not be saved.")
    return out


def has_filter(ffmpeg: str, name: str) -> bool:
    try:
        r = subprocess.run([ffmpeg, "-hide_banner", "-filters"], capture_output=True, text=True, creationflags=_NOWIN, timeout=30)
        return bool(re.search(rf"\s{re.escape(name)}\s", r.stdout))
    except Exception:  # noqa: BLE001
        return False


def burn_captions(video: Path, segs, out: Path, ffmpeg: str, *, size: int = 22, position: str = "bottom", layout: str = "standard") -> Path:
    """Draw the subtitles on the picture (open captions): for videos that are posted where subtitles cannot be switched on."""
    if not Path(video).is_file():
        raise FileNotFoundError("Choose the video file.")
    if not has_filter(ffmpeg, "subtitles"):
        raise RuntimeError("This copy of ffmpeg cannot draw captions on video.")
    size = max(10, min(48, int(size)))
    align = {"bottom": 2, "middle": 10, "top": 6}.get(position, 2)
    style = f"FontSize={size},Outline=2,Shadow=0,MarginV=28,Alignment={align},BorderStyle=1"
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        (Path(td) / "subs.srt").write_text(formats.to_srt(segs, None, layout), encoding="utf-8")
        cmd = [ffmpeg, "-y", "-nostdin", "-v", "error", "-i", str(Path(video).resolve()), "-vf", f"subtitles=subs.srt:force_style='{style}'",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart",
               str(Path(out).resolve())]
        try:
            _run_ffmpeg(cmd, cwd=td)                           # relative file name: no Windows path escaping inside the filter
        except RuntimeError as e:
            out.unlink(missing_ok=True)
            raise RuntimeError("The video with captions could not be saved: " + str(e)) from e
    if not out.exists() or out.stat().st_size < 500:
        out.unlink(missing_ok=True)
        raise RuntimeError("The video with captions could not be saved.")
    return out


def output_path(dest_dir: Path, title: str, suffix: str, ext: str) -> Path:
    base = f"{safe_name(title)[:60]} ({suffix})"
    p = Path(dest_dir) / f"{base}{ext}"
    n = 2
    while p.exists():
        p = Path(dest_dir) / f"{base} {n}{ext}"
        n += 1
    return p
