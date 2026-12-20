import json
import time
import urllib.error
import urllib.request

import pytest

from zimo_scribe import phone


def _server(tmp_path, got, **kw):
    s = phone.PhoneServer(tmp_path / "up", got.append, host="127.0.0.1", **kw)
    s.start()
    return s


def _post(url, name, data):
    req = urllib.request.Request(url + "/up?name=" + urllib.request.quote(name), data=data, method="POST")
    return urllib.request.urlopen(req, timeout=10)


def test_private_addresses_only():
    assert phone.is_private("192.168.1.5") and phone.is_private("10.1.2.3") and phone.is_private("172.20.0.1")
    assert phone.is_private("127.0.0.1") and phone.is_private("fe80::1%eth0")
    assert not phone.is_private("8.8.8.8") and not phone.is_private("2001:4860:4860::8888") and not phone.is_private("nonsense")


def test_names_are_made_safe():
    assert phone.safe_name("../../Windows/evil<>.mp3") == "evil__.mp3"
    assert phone.safe_name("C:\\x\\y.m4a") == "y.m4a" or phone.safe_name("C:\\x\\y.m4a").endswith("y.m4a")
    assert phone.safe_name("") == "phone-upload"


def test_upload_roundtrip_and_page(tmp_path):
    got = []
    s = _server(tmp_path, got)
    try:
        page = urllib.request.urlopen(s.url, timeout=10).read().decode()
        assert "Send to Zimo Scribe" in page and 'capture' in page
        r = _post(s.url, "Voice note.m4a", b"\x00" * 5000)
        assert json.loads(r.read())["ok"] is True
        assert len(got) == 1 and got[0].read_bytes() == b"\x00" * 5000 and got[0].name.endswith("Voice note.m4a")
        st = s.state()
        assert st["running"] and st["count"] == 1 and st["received"][0]["name"] == "Voice note.m4a"
        assert not list((tmp_path / "up").glob("*.part"))
    finally:
        s.stop()
    assert not s.state()["running"]


def test_wrong_secret_bad_type_and_size_are_refused(tmp_path):
    got = []
    s = _server(tmp_path, got, max_bytes=1000)
    try:
        base = s.url.rsplit("/", 1)[0]
        for bad in (base + "/wrongtoken", base + "/", base + "/wrongtoken/up?name=a.mp3"):
            with pytest.raises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(bad, timeout=10) if "/up" not in bad else _post(bad.split("/up")[0], "a.mp3", b"x" * 10)
            assert e.value.code == 404
        with pytest.raises(urllib.error.HTTPError) as e:
            _post(s.url, "script.exe", b"x" * 10)
        assert e.value.code == 415
        with pytest.raises(urllib.error.HTTPError) as e:
            _post(s.url, "big.mp3", b"x" * 2000)
        assert e.value.code == 413
        assert got == []
    finally:
        s.stop()


def test_persian_page_is_rtl(tmp_path):
    s = phone.PhoneServer(tmp_path, lambda p: None, lang="fa", host="127.0.0.1")
    s.start()
    try:
        page = urllib.request.urlopen(s.url, timeout=10).read().decode()
        assert 'dir="rtl"' in page and "ارسال به Zimo Scribe" in page
    finally:
        s.stop()


def test_cut_off_upload_leaves_nothing(tmp_path):
    import socket
    got = []
    s = _server(tmp_path, got)
    try:
        host, port = s.url.split("//")[1].split("/")[0].split(":")
        k = socket.create_connection((host, int(port)), timeout=5)
        k.sendall(f"POST /{s.token}/up?name=a.mp3 HTTP/1.1\r\nHost: x\r\nContent-Length: 5000\r\n\r\n".encode() + b"x" * 100)
        k.close()
        time.sleep(0.6)
        assert got == [] and not list((tmp_path / "up").glob("*"))
    finally:
        s.stop()
