"""A tiny localhost-only file server so the interface can play audio (with seeking) and show thumbnails.

It only serves a few file types from inside the output folder and requires a random per-run token.
"""
from __future__ import annotations

import hmac
import mimetypes
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote

ALLOWED = {".mp3": "audio/mpeg", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
           ".webp": "image/webp"}


class MediaServer:
    def __init__(self, root_fn):
        self._root_fn = root_fn
        self.token = secrets.token_urlsafe(16)
        self._srv: ThreadingHTTPServer | None = None
        self.port = 0

    def start(self) -> None:
        outer = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):  # silence
                pass

            def _resolve(self):
                parts = self.path.split("?")[0].split("/")
                if len(parts) != 5 or parts[1] != "m" or not hmac.compare_digest(parts[2].encode("utf-8", "replace"), outer.token.encode()):
                    return None
                item, name = unquote(parts[3]), unquote(parts[4])
                if item != Path(item).name or name != Path(name).name:
                    return None
                ext = Path(name).suffix.lower()
                if ext not in ALLOWED:
                    return None
                root = Path(outer._root_fn()).resolve()
                f = (root / item / name).resolve()
                if root not in f.parents or not f.is_file():
                    return None
                return f, ALLOWED[ext]

            def _serve(self, head: bool):
                r = self._resolve()
                if not r:
                    self.send_error(404)
                    return
                f, ctype = r
                size = f.stat().st_size
                start, end, code = 0, size - 1, 200
                rng = self.headers.get("Range")
                if rng and rng.startswith("bytes="):
                    a, _, b = rng[6:].partition("-")
                    try:
                        if a == "":
                            start = max(0, size - int(b))
                        else:
                            start = int(a)
                            end = int(b) if b else size - 1
                        end = min(end, size - 1)
                        if start > end or start >= size:
                            self.send_response(416)
                            self.send_header("Content-Range", f"bytes */{size}")
                            self.send_header("Content-Length", "0")
                            self.end_headers()
                            return
                        code = 206
                    except ValueError:
                        start, end, code = 0, size - 1, 200
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(end - start + 1))
                if code == 206:
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                if head:
                    return
                try:
                    with open(f, "rb") as fh:
                        fh.seek(start)
                        left = end - start + 1
                        while left > 0:
                            chunk = fh.read(min(65536, left))
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            left -= len(chunk)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass

            def do_GET(self):
                self._serve(False)

            def do_HEAD(self):
                self._serve(True)

        self._srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self._srv.daemon_threads = True
        self.port = self._srv.server_address[1]
        threading.Thread(target=self._srv.serve_forever, daemon=True, name="media-server").start()

    def url(self, item_id: str, filename: str) -> str:
        return f"http://127.0.0.1:{self.port}/m/{self.token}/{quote(item_id, safe='')}/{quote(filename, safe='')}"

    def stop(self) -> None:
        if self._srv:
            self._srv.shutdown()


mimetypes.init()
