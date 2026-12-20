"""Long-running health: the app must not pile up files, jobs or memory after weeks on."""
import os
import time

import pytest

from zimo_scribe import housekeeping, jobs, transcribe, winutil


def _age(p, days):
    t = time.time() - days * 86400
    os.utime(p, (t, t))


def test_sweep_removes_only_old_files(tmp_path):
    old, new = tmp_path / "Recording old.mka", tmp_path / "Recording new.mka"
    old.write_bytes(b"x"); new.write_bytes(b"x"); _age(old, 20)
    assert housekeeping.sweep_folder(tmp_path, 14, "Recording *") == 1
    assert not old.exists() and new.exists()


def test_sweep_work_dirs_and_missing_folders(tmp_path):
    a = tmp_path / "item-a" / "_work"; a.mkdir(parents=True); (a / "part").write_bytes(b"1")
    b = tmp_path / "item-b" / "_work"; b.mkdir(parents=True)
    _age(a, 2)
    assert housekeeping.sweep_work_dirs(tmp_path, hours=12) == 1
    assert not a.exists() and b.exists() and (tmp_path / "item-a").exists()
    assert housekeeping.sweep_work_dirs(tmp_path / "nope") == 0       # never raises
    assert housekeeping.sweep_folder(tmp_path / "nope", 1) == 0


def test_trim_old_engines_keeps_active_and_newest(tmp_path):
    import json
    for i, name in enumerate(["2024.01.01", "2024.06.01", "2025.01.01", "2025.06.01"]):
        d = tmp_path / name; d.mkdir(); _age(d, 100 - i * 10)
    (tmp_path / "current.json").write_text(json.dumps({"version": "2024.01.01"}))
    housekeeping.trim_old_engines(tmp_path, keep=2)
    left = sorted(p.name for p in tmp_path.iterdir() if p.is_dir())
    assert "2024.01.01" in left and "2025.06.01" in left and "2024.06.01" not in left


def test_housekeeping_run_never_raises(tmp_path, monkeypatch):
    monkeypatch.setenv("ZIMO_SCRIBE_DATA_DIR", str(tmp_path))
    out = housekeeping.run(tmp_path / "lib")
    assert set(out) == {"files", "work", "engines"}


def test_finished_jobs_are_capped():
    m = jobs.JobManager.__new__(jobs.JobManager)
    m._jobs = {f"j{i}": {"state": "done", "finished": i, "created": i} for i in range(80)}
    m._jobs["run"] = {"state": "running"}; m._jobs["q"] = {"state": "queued"}
    m._cancel = {k: None for k in m._jobs}
    m._trim_finished()
    done = [k for k, j in m._jobs.items() if j["state"] == "done"]
    assert len(done) == m.MAX_FINISHED and "j79" in done and "j0" not in done
    assert "run" in m._jobs and "q" in m._jobs


def test_thread_math():
    assert transcribe.threads_for("gentle", 8) == 4 and transcribe.threads_for("gentle", 2) == 1
    assert transcribe.threads_for("balanced", 8) == 6 and transcribe.threads_for("balanced", 2) == 2
    assert transcribe.threads_for("max", 12) == 12 and transcribe.threads_for("max", 32) == 16
    assert transcribe.threads_for("nonsense", 8) == 6


def test_lower_priority_is_safe_and_nests():
    # Another test's background thread (e.g. a fake dictation job) may still hold the priority for a moment on a slower
    # PC, so the count is given a few seconds to settle back to zero.
    with winutil.lower_priority():
        with winutil.lower_priority():
            pass
    for _ in range(100):                                   # wait (up to 10 s) for any other test's thread to finish
        if winutil._prio["users"] == 0:
            break
        time.sleep(0.1)
    assert winutil._prio["users"] == 0


def test_release_frees_model_reference():
    transcribe._cache.update(dir="x", model=object(), loaded_use="gentle")
    transcribe.release()
    assert transcribe._cache["model"] is None and transcribe._cache["loaded_use"] is None
