"""The audio decoder used before Whisper (replaces PyAV decoding, which broke on a new PyAV release)."""
import subprocess
import threading

import pytest

from zimo_scribe import engines, transcribe
from zimo_scribe.errors import Cancelled, FriendlyError


def _tone(path, seconds=2):
    subprocess.run([engines.ffmpeg_path(), "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
                    str(path)], check=True)


def test_decode_audio_to_16k_mono(tmp_path):
    f = tmp_path / "a.wav"
    _tone(f, 2)
    pcm = transcribe.decode_pcm(f)
    assert pcm.dtype.name == "float32"
    assert abs(len(pcm) - 32000) < 400          # 2 s at 16 kHz
    assert float(abs(pcm).max()) > 0.1


def test_decode_video_file(tmp_path):
    f = tmp_path / "v.mp4"
    subprocess.run([engines.ffmpeg_path(), "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=1",
                    "-f", "lavfi", "-i", "color=c=blue:s=64x64:d=1", "-shortest", "-pix_fmt", "yuv420p", str(f)], check=True)
    assert len(transcribe.decode_pcm(f)) > 10000


def test_decode_bad_file(tmp_path):
    f = tmp_path / "x.mp3"
    f.write_bytes(b"not audio")
    with pytest.raises(FriendlyError):
        transcribe.decode_pcm(f)


def test_decode_cancel(tmp_path):
    f = tmp_path / "a.wav"
    _tone(f, 3)
    ev = threading.Event()
    ev.set()
    with pytest.raises(Cancelled):
        transcribe.decode_pcm(f, ev)
