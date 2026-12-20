"""The real release tool end to end: init -> pack-app -> publish -> serve -> an installed copy updates itself.

Runs the same commands you will run for a real release, against a throw-away copy of the project, a throw-away key
folder and a local web server. Nothing outside the temp folder is touched.
"""
import http.server
import os
import shutil
import subprocess
import sys
import threading
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = shutil.ignore_patterns("docs", "tests", "node_modules", ".venv*", "dist", "build", "reports*", "release",
                              "__pycache__", "*.pyc", ".pytest_cache", ".ruff_cache", "assets", "installer", "licenses",
                              "bin", ".git")


def _run(cwd, env, *args):
    r = subprocess.run([sys.executable, *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, f"{args} failed:\n{r.stdout}\n{r.stderr}"
    return r.stdout


def test_full_release_and_update(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("ZIMO_SCRIBE_DATA_DIR", None)
    dev, installed = tmp_path / "dev", tmp_path / "installed"
    shutil.copytree(ROOT, dev, ignore=SKIP)
    (dev / "assets").mkdir()

    # 1. keys + address (the address must be https, exactly like the real thing)
    _run(dev, env, "tools/release.py", "init", "--url", "https://127.0.0.1:8765/zimo_scribe/", "--no-backup")
    cfg = (dev / "zimo_update_config.py").read_text()
    assert "PUBLIC_KEYS = [\"" in cfg
    vf = dev / "zimo_scribe" / "version.py"                  # the story below starts at 1.0.0 whatever the real version is
    import re as _re
    vf.write_text(_re.sub(r'__version__ = "[^"]+"', '__version__ = "1.0.0"', vf.read_text()))
    shutil.copytree(dev, installed)                       # the copy a user already has (old version, same keys)
    cfg_http = cfg.replace("https://127", "http://127")   # only for this test: plain http on localhost
    (installed / "zimo_update_config.py").write_text(cfg_http)

    # 2. the developer makes version 1.0.1 and publishes it
    v = dev / "zimo_scribe" / "version.py"
    v.write_text(v.read_text().replace('__version__ = "1.0.0"', '__version__ = "1.0.1"'))
    (dev / "wn.txt").write_text("# comment\nFaster start | Opens quicker.\n- Better downloads | New engine.\n", encoding="utf-8")
    _run(dev, env, "tools/release.py", "pack-app")
    _run(dev, env, "tools/release.py", "publish", "--title", "Test", "--why", "pipeline test", "--min-version", "1.0.1", "--whats-new", "wn.txt")
    out = _run(dev, env, "tools/release.py", "verify")
    assert "valid" in out.lower()

    # 3. serve the release folder exactly as the VPS would (…/zimo_scribe/manifest.json)
    srv_root = tmp_path / "srv"
    shutil.copytree(dev / "release", srv_root / "zimo_scribe")
    handler = partial(http.server.SimpleHTTPRequestHandler, directory=str(srv_root))
    handler.log_message = lambda *a, **k: None
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        port = httpd.server_address[1]
        (installed / "zimo_update_config.py").write_text(cfg_http.replace(":8765/", f":{port}/"))
        data = tmp_path / "userdata"
        env2 = {**env, "ZIMO_SCRIBE_DATA_DIR": str(data), "ZIMO_SCRIBE_ALLOW_HTTP": "1"}
        code = (
            "import json, zimo_updater as up, zimo_boot as boot\n"
            "u = up.Updater(lambda: {'app': '1.0.0'})\n"
            "assert u.configured()\n"
            "c = u.check(); assert c['available'] and not c['error'], c\n"
            "assert c['required'] and not c['locked'] and c['days_left'] == 10, c   # day 0: reminder, 10 days left\n"
            "assert [n['title'] for n in c['release']['notes']['en']] == ['Faster start', 'Better downloads'], c['release']\n"
            "import time\n"
            "u2 = up.Updater(lambda: {'app': '1.0.0'}); u2._now = lambda: time.time() + 5 * 86400\n"
            "c5 = u2.check(); assert c5['required'] and not c5['locked'] and c5['days_left'] == 5, c5\n"
            "u3 = up.Updater(lambda: {'app': '1.0.0'}); u3._now = lambda: time.time() + 11 * 86400\n"
            "c11 = u3.check(); assert c11['locked'], c11    # day 11: the program asks for the update before use\n"
            "r = u.apply(); assert r['installed'] == ['app'], r\n"
            "assert boot.current_version('app') == '1.0.1'\n"
            "print(json.dumps(boot.activate_components()))\n"
            "import zimo_scribe.version as v; print(v.__version__, v.__file__)\n"
        )
        out = _run(installed, env2, "-c", code)
        assert "1.0.1" in out.splitlines()[-1]
        assert str(data) in out.splitlines()[-1]          # the running code now comes from the downloaded update

        # 4. a copy with somebody else's key must refuse the same update
        other = tmp_path / "other"
        shutil.copytree(installed, other, ignore=shutil.ignore_patterns("__pycache__"))
        home2 = tmp_path / "home2"
        home2.mkdir()
        env3 = {**env, "HOME": str(home2), "USERPROFILE": str(home2)}
        _run(other, env3, "tools/release.py", "init", "--url", "https://127.0.0.1:8765/zimo_scribe/", "--no-backup")
        cfg2 = (other / "zimo_update_config.py").read_text().replace("https://127", "http://127").replace(":8765/", f":{port}/")
        (other / "zimo_update_config.py").write_text(cfg2)
        env4 = {**env2, "ZIMO_SCRIBE_DATA_DIR": str(tmp_path / "data2")}
        code2 = ("import zimo_updater as up\n"
                 "u = up.Updater(lambda: {'app': '1.0.0'}); c = u.check()\n"
                 "assert not c.get('available') and c.get('error'), c\n")
        _run(other, env4, "-c", code2)
    finally:
        httpd.shutdown()
