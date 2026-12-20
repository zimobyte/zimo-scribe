import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("ZIMO_SCRIBE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ZIMO_SCRIBE_OUT_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("ZIMO_SCRIBE_ALLOW_HTTP", "1")
    monkeypatch.delenv("ZIMO_SCRIBE_DEV", raising=False)
    yield
