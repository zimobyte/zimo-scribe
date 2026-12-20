"""Page sniffer: finds the media address a page plays from, then saves it with ffmpeg."""
import http.server
import json
import subprocess
import threading

import pytest

from zimo_scribe import engines, sniffer
from zimo_scribe.settings import Settings


def test_rank_prefers_audio_and_playlists_and_drops_junk():
    urls = ["https://x.com/seg-001.ts", "https://x.com/ads/pre.mp4", "blob:https://x.com/abc",
            "https://x.com/v/master.m3u8", "https://x.com/clip.mp4", "https://x.com/talk.mp3",
            "https://x.com/thumb/a.mp4", "https://x.com/hls/chunk_12.m3u8", "https://x.com/talk.mp3"]
    r = sniffer.rank(urls)
    assert r[0] == "https://x.com/talk.mp3"
    assert r.index("https://x.com/v/master.m3u8") < r.index("https://x.com/clip.mp4")
    assert r.count("https://x.com/talk.mp3") == 1
    for bad in ("https://x.com/seg-001.ts", "https://x.com/ads/pre.mp4", "blob:https://x.com/abc", "https://x.com/thumb/a.mp4"):
        assert bad not in r
    assert r[-1] == "https://x.com/hls/chunk_12.m3u8"          # looks like a segment list: last choice


def test_html_scan_reads_escaped_and_relative_addresses():
    html = ('<script>var a={"u":"https:\\/\\/cdn.example.com\\/v\\/index.m3u8?t=1\\u0026k=2"};</script>'
            '<video src="/media/a.mp4"></video><meta property="og:video" content="https://e.com/x.webm">')
    c = sniffer.candidates_from_html(html, "https://site.com/page")
    assert "https://cdn.example.com/v/index.m3u8?t=1&k=2" in c
    assert "https://site.com/media/a.mp4" in c
    assert "https://e.com/x.webm" in c


@pytest.fixture()
def hls_site(tmp_path):
    root = tmp_path / "site"
    (root / "media").mkdir(parents=True)
    subprocess.run([engines.ffmpeg_path(), "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=400:duration=5",
                    "-c:a", "aac", "-f", "hls", "-hls_time", "2", "-hls_list_size", "0",
                    str(root / "media" / "index.m3u8")], check=True)

    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(root), **k)

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    port = srv.server_port
    (root / "page.html").write_text(
        '<html><body><script>var cfg = {"stream": "http:\\/\\/127.0.0.1:%d\\/media\\/index.m3u8"};</script></body></html>' % port,
        encoding="utf-8")
    (root / "empty.html").write_text("<html><body>nothing here</body></html>", encoding="utf-8")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{port}"
    srv.shutdown()


def test_static_scan_then_ffmpeg_saves_the_stream(hls_site, tmp_path):
    seen = []
    out = sniffer.fetch(hls_site + "/page.html", tmp_path / "w", Settings(tmp_path / "s.json"),
                        lambda p, e: seen.append(p), engines.ffmpeg_path(), live=False)
    assert out.name == "audio.mp3" and out.stat().st_size > 2000 and seen[-1] == 1.0


def test_page_without_media_gives_a_clear_error(hls_site, tmp_path):
    with pytest.raises(RuntimeError, match="No playable media"):
        sniffer.fetch(hls_site + "/empty.html", tmp_path / "w", Settings(tmp_path / "s.json"), lambda p, e: None,
                      engines.ffmpeg_path(), live=False)


def test_download_audio_uses_the_page_scan_after_ytdlp_fails(hls_site, tmp_path, monkeypatch):
    s = Settings(tmp_path / "s.json")
    monkeypatch.setattr(engines, "base_opts", lambda settings, extra=None: {})
    monkeypatch.setattr(engines, "_run_engines", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("Unable to extract")))
    monkeypatch.setattr(sniffer, "live_scan", lambda *a, **k: [])
    steps = []
    out = engines.download_audio(hls_site + "/page.html", tmp_path / "w", s, None, lambda p, e: None,
                                 say=lambda n, i, t: steps.append(n))
    assert out.exists() and "page scan" in steps
    s.update({"page_sniffer": False})
    with pytest.raises(Exception):
        engines.download_audio(hls_site + "/page.html", tmp_path / "w2", s, None, lambda p, e: None)


def test_live_collector_script_sees_requests_and_video_tags(hls_site):
    """Runs the exact script the hidden window uses inside a real Chromium page."""
    sync = pytest.importorskip("playwright.sync_api")
    with sync.sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page()
        pg.set_content('<video src="http://127.0.0.1:1/a.mp4"></video><video><source src="blob:x"></video>'
                       '<meta property="og:video" content="https://e.com/og.mp4">'
                       '<script type="application/ld+json">{"contentUrl": "https://e.com/ld.mp4"}</script>')
        urls = json.loads(pg.evaluate(sniffer.COLLECT_JS))
        b.close()
    assert "http://127.0.0.1:1/a.mp4" in urls and "https://e.com/og.mp4" in urls and "https://e.com/ld.mp4" in urls
    assert not any(u.startswith("blob:") for u in urls)


def test_only_web_links_are_scanned_and_playlists_cannot_read_local_files(tmp_path):
    with pytest.raises(RuntimeError, match="Only web links"):
        sniffer.fetch("file:///etc/passwd", tmp_path / "w", Settings(tmp_path / "s.json"), lambda p, e: None, engines.ffmpeg_path())
    secret = tmp_path / "secret.mp3"
    subprocess.run([engines.ffmpeg_path(), "-y", "-v", "error", "-f", "lavfi", "-i", "sine=duration=3", str(secret)], check=True)
    root = tmp_path / "evil"
    root.mkdir()
    (root / "x.m3u8").write_text("#EXTM3U\n#EXT-X-TARGETDURATION:3\n#EXTINF:3,\n%s\n#EXT-X-ENDLIST\n" % secret.as_uri(), encoding="utf-8")

    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(root), **k)

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with pytest.raises(RuntimeError):
            sniffer.ffmpeg_fetch(f"http://127.0.0.1:{srv.server_port}/x.m3u8", "http://x/", tmp_path / "o", engines.ffmpeg_path(), 64, lambda p, e: None)
    finally:
        srv.shutdown()
