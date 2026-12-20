"""Record the microphone (or any input the PC offers, such as "Stereo Mix" for what you hear) with the bundled ffmpeg.

No extra program or driver: ffmpeg's DirectShow input lists the audio devices and records them. The recording is
written as FLAC inside a Matroska file, which stays playable even if the PC loses power while recording, then goes
through the normal transcription pipeline like any other audio file."""
from __future__ import annotations

import os
import re
import subprocess
import threading
import time
from pathlib import Path

from . import engines, log
from .errors import FriendlyError

MAX_SECONDS = 6 * 3600
IS_WIN = os.name == "nt"
_NOWIN = 0x08000000 if IS_WIN else 0


def parse_dshow(text: str) -> list[dict]:
    """Read the device list that `ffmpeg -list_devices true -f dshow -i dummy` prints (works for the old and the new layout)."""
    devices: list[dict] = []
    section = ""
    last = None
    for raw in (text or "").splitlines():
        line = re.sub(r"^\[[^\]]*\]\s*", "", raw).strip()
        if not line:
            continue
        low = line.lower()
        if "directshow audio devices" in low:
            section = "audio"
            continue
        if "directshow video devices" in low:
            section = "video"
            continue
        m_alt = re.match(r'^Alternative name\s+"(.+)"$', line)
        if m_alt:
            if last is not None:
                last["id"] = m_alt.group(1)
            continue
        m = re.match(r'^"(.+?)"(?:\s+\((audio|video|none)[^)]*\))?$', line)
        if not m:
            continue
        kind = m.group(2)
        is_audio = (kind == "audio") or (kind is None and section == "audio")
        if kind == "none" and section == "audio":
            is_audio = True
        last = None
        if is_audio and m.group(1) not in [d["name"] for d in devices]:
            last = {"name": m.group(1), "id": m.group(1)}
            devices.append(last)
    return devices


def list_devices() -> list[dict]:
    if not IS_WIN:
        return []
    try:
        p = subprocess.run([engines.ffmpeg_path(), "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
                           capture_output=True, text=True, timeout=25, creationflags=_NOWIN, encoding="utf-8", errors="replace")
        return parse_dshow(p.stderr or "")
    except Exception as e:  # noqa: BLE001
        log.get().info("could not list audio devices: %s", e)
        return []


def prune(folder: Path, days: int = 14, pattern: str = "Recording *.mka") -> None:
    """Old raw recordings are not kept forever (the transcribed copy lives in the library)."""
    try:
        limit = time.time() - days * 86400
        for f in Path(folder).glob(pattern):
            if f.stat().st_mtime < limit:
                f.unlink()
    except OSError:
        pass


def dshow_supported() -> bool:
    """True if this ffmpeg can record from DirectShow devices at all."""
    try:
        p = subprocess.run([engines.ffmpeg_path(), "-hide_banner", "-devices"], capture_output=True, text=True, timeout=20,
                           creationflags=_NOWIN, errors="replace")
        return "dshow" in (p.stdout or "")
    except Exception:  # noqa: BLE001
        return False


class Recorder:
    def __init__(self, out_dir: Path):
        self.out_dir = Path(out_dir)
        self._proc: subprocess.Popen | None = None
        self._t0 = 0.0
        self._level = -90.0
        self._path: Path | None = None
        self._lock = threading.Lock()
        self._err = None
        self.device = ""

    # ---- state
    def state(self) -> dict:
        p = self._proc
        rec = bool(p and p.poll() is None)
        if p and not rec and self._err is None and self._path is not None and p.returncode not in (0, None):
            self._err = f"ffmpeg stopped with code {p.returncode}"
        return {"recording": rec, "seconds": int(time.time() - self._t0) if rec else 0, "level": round(self._level, 1),
                "device": self.device, "error": self._err, "path": str(self._path) if self._path else ""}

    # ---- control
    def start(self, device_id: str = "", spec: tuple | None = None) -> Path:
        with self._lock:
            if self._proc and self._proc.poll() is None:
                raise FriendlyError("unknown", "Already recording.")
            if spec is None:
                if not IS_WIN:
                    raise FriendlyError("unknown", "Recording is available on Windows.")
                if not device_id:
                    raise FriendlyError("unknown", "Choose a microphone first.")
                spec = ("dshow", f"audio={device_id}")
            self.out_dir.mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("%Y-%m-%d %H-%M-%S")
            self._path = self.out_dir / f"Recording {stamp}.mka"
            n = 2
            while self._path.exists():
                self._path = self.out_dir / f"Recording {stamp} ({n}).mka"
                n += 1
            graph = ("[0:a]asplit=2[rec][lvl];[lvl]asetnsamples=n=4800,astats=metadata=1:reset=1,"
                     "ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-:direct=1,anullsink")
            cmd = [engines.ffmpeg_path(), "-hide_banner", "-nostats", "-loglevel", "error", "-y", *(["-re"] if spec[0] == "lavfi" else []), "-f", spec[0], "-i", spec[1],
                   "-t", str(MAX_SECONDS), "-filter_complex", graph, "-map", "[rec]", "-ac", "1", "-ar", "16000",
                   "-c:a", "flac", "-f", "matroska", str(self._path)]
            self._err, self._level, self._t0, self.device = None, -90.0, time.time(), device_id
            self._proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                          creationflags=_NOWIN)
            threading.Thread(target=self._read_levels, args=(self._proc,), daemon=True).start()
            threading.Thread(target=self._read_errors, args=(self._proc,), daemon=True).start()
            time.sleep(0.6)                                   # an unusable device makes ffmpeg exit at once
            if self._proc.poll() is not None:
                msg = self._err or "The microphone could not be opened."
                self._proc = None
                raise FriendlyError("unknown", msg)
            return self._path

    def _read_levels(self, proc) -> None:
        try:
            for raw in iter(proc.stdout.readline, b""):
                m = re.search(rb"RMS_level=(-?[\d.]+|-inf)", raw)
                if m:
                    v = m.group(1)
                    self._level = -90.0 if v == b"-inf" else max(-90.0, float(v))
        except Exception:  # noqa: BLE001
            pass

    def _read_errors(self, proc) -> None:
        try:
            tail = proc.stderr.read().decode("utf-8", "replace").strip()
            if tail and proc.returncode not in (0, None):
                self._err = tail[-300:]
            elif tail and self._err is None and proc.poll() not in (0, None):
                self._err = tail[-300:]
        except Exception:  # noqa: BLE001
            pass

    def stop(self) -> Path | None:
        """Finish the file properly and return its path (None if nothing was recorded)."""
        with self._lock:
            p, path = self._proc, self._path
            if p is None:
                return None
            try:
                if p.poll() is None:
                    try:
                        p.stdin.write(b"q\n")
                        p.stdin.flush()
                    except OSError:
                        pass
                    try:
                        p.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        p.kill()
                        p.wait(timeout=5)
            finally:
                self._proc = None
            if path and path.exists() and path.stat().st_size > 1024:
                return path
            return None
