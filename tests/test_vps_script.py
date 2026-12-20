"""The nginx setup script for the VPS, run against fake nginx/certbot/curl programs (Linux/macOS only)."""
import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "server" / "vps-setup-nginx.sh"
pytestmark = pytest.mark.skipif(os.name == "nt" or not shutil.which("bash") or os.geteuid() != 0,
                                reason="needs bash and root (it checks 'sudo'); runs on Linux CI only")

FAKES = {
    "nginx": '#!/bin/bash\necho "nginx $*" >> "$LOGF"\n[ "$1" = "-t" ] && [ -f "$FAILFLAG" ] && { echo "[emerg] test failure" >&2; exit 1; }\nexit 0\n',
    "curl": '#!/bin/bash\ncase "$*" in *ifconfig.me*) echo "$FAKE_MYIP";; *http_code*) echo 404;; *) echo ok;; esac\n',
    "getent": '#!/bin/bash\necho "$FAKE_DNSIP      STREAM $2"\n',
    "certbot": '#!/bin/bash\necho "certbot $*" >> "$LOGF"; d=""; while [ $# -gt 0 ]; do [ "$1" = "-d" ] && d="$2"; shift; done\nmkdir -p "$LE_DIR/live/$d"; : > "$LE_DIR/live/$d/fullchain.pem"\n',
    "systemctl": '#!/bin/bash\necho "systemctl $*" >> "$LOGF"\n',
    "apt-get": '#!/bin/bash\nexit 0\n',
}


@pytest.fixture()
def env(tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    for name, body in FAKES.items():
        f = bin_ / name
        f.write_text(body)
        f.chmod(f.stat().st_mode | stat.S_IEXEC)
    (tmp_path / "nginx" / "conf.d").mkdir(parents=True)
    (tmp_path / "nginx" / "nginx.conf").write_text("http { include /etc/nginx/conf.d/*.conf; }\n")
    return {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "LOGF": str(tmp_path / "log"), "FAILFLAG": str(tmp_path / "fail"),
            "NGINX_DIR": str(tmp_path / "nginx"), "LE_DIR": str(tmp_path / "le"), "ROOT_DIR": str(tmp_path / "www"),
            "FAKE_MYIP": "1.2.3.4", "FAKE_DNSIP": "1.2.3.4", "SUDO_USER": "root"}, tmp_path


def run(env, domain="clipscript.example.org", **extra):
    return subprocess.run(["bash", str(SCRIPT), domain], env={**env, **extra}, capture_output=True, text=True, timeout=60)


def test_happy_path_writes_only_its_own_file(env):
    e, tmp = env
    r = run(e)
    assert r.returncode == 0, r.stdout + r.stderr
    assert [p.name for p in (tmp / "nginx" / "conf.d").iterdir()] == ["zimo-scribe-updates.conf"]
    conf = (tmp / "nginx" / "conf.d" / "zimo-scribe-updates.conf").read_text()
    assert "listen 443 ssl" in conf and "server_name clipscript.example.org" in conf and "no-store" in conf and "immutable" in conf
    assert "certbot certonly --webroot" in (tmp / "log").read_text()
    assert (tmp / "www" / "clipscript" / "files").is_dir()
    assert (tmp / "nginx" / "nginx.conf").read_text().startswith("http {")      # the main config is untouched


def test_second_run_does_not_ask_for_a_new_certificate(env):
    e, tmp = env
    assert run(e).returncode == 0
    (tmp / "log").write_text("")
    assert run(e).returncode == 0
    assert "certbot certonly" not in (tmp / "log").read_text()


def test_stops_when_dns_points_elsewhere(env):
    e, tmp = env
    r = run(e, FAKE_DNSIP="9.9.9.9")
    assert r.returncode == 3 and "DNS only" in r.stderr
    assert not list((tmp / "nginx" / "conf.d").iterdir())


def test_rolls_back_when_nginx_rejects_the_config(env):
    e, tmp = env
    (tmp / "fail").write_text("x")
    r = run(e)
    assert r.returncode == 3 and "removed it" in r.stderr
    assert not list((tmp / "nginx" / "conf.d").iterdir())


def test_rejects_a_bad_domain(env):
    e, _ = env
    assert run(e, domain="bad domain;rm -rf").returncode == 2
