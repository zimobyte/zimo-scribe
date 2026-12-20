"""Send audio or video from a phone to the app over the home Wi-Fi: no cable, no account, no cloud.

The app opens a tiny web page on this PC (reachable only with a random secret link, only from devices on your own
network). The phone opens it by scanning a QR code, records or picks a file, and the file goes straight into the queue.
The page closes by itself after a while or when the window is closed."""
from __future__ import annotations

import html
import ipaddress
import json
import re
import hmac
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import log
from .watcher import MEDIA_EXTS

MAX_BYTES = 4 * 1024 ** 3
IDLE_SECONDS = 30 * 60

_TEXT = {
    "en": {"title": "Send to Zimo Scribe", "rec": "Record audio", "vid": "Record video", "pick": "Choose a file",
           "sent": "Sent. It is being transcribed on the PC.", "fail": "Could not send. Stay on the same Wi-Fi as the PC and try again.",
           "up": "Sending…", "bad": "This kind of file is not supported.", "note": "Stay on this page until it says Sent."},
    "fa": {"title": "ارسال به Zimo Scribe", "rec": "ضبط صدا", "vid": "ضبط ویدیو", "pick": "انتخاب فایل",
           "sent": "فرستاده شد. روی کامپیوتر در حال تبدیل به متن است.", "fail": "ارسال نشد. به همان وای‌فای کامپیوتر وصل بمان و دوباره امتحان کن.",
           "up": "در حال ارسال…", "bad": "این نوع فایل پشتیبانی نمی‌شود.", "note": "تا وقتی «فرستاده شد» نوشت در این صفحه بمان."},
}


def is_private(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip.split("%")[0])
    except ValueError:
        return False
    return a.is_loopback or a.is_private or a.is_link_local


def lan_ip() -> str:
    """The address other devices on the Wi-Fi can reach this PC at ('' when there is no network)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))                       # no packet is sent; it only picks the right network card
        ip = s.getsockname()[0]
        s.close()
        return "" if ip.startswith("127.") else ip
    except OSError:
        return ""


def safe_name(name: str) -> str:
    base = re.sub(r"[\x00-\x1f<>:\"/\\|?*]", "_", Path(name or "").name).strip(" .")[:120]
    return base or "phone-upload"


class PhoneServer:
    def __init__(self, folder: Path, on_file, lang: str = "en", host: str = "0.0.0.0", max_bytes: int = MAX_BYTES):
        self.folder, self.on_file, self.lang, self.host, self.max_bytes = Path(folder), on_file, lang, host, max_bytes
        self.token = secrets.token_urlsafe(9)
        self.received: list[dict] = []
        self.active = 0
        self.url = ""
        self._srv: ThreadingHTTPServer | None = None
        self._last = time.time()
        self._lock = threading.Lock()

    # ------------------------------------------------------------ control
    def start(self) -> str:
        if self._srv:
            return self.url
        ip = lan_ip() if self.host == "0.0.0.0" else self.host
        if not ip:
            raise OSError("no network")
        self.folder.mkdir(parents=True, exist_ok=True)
        outer = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            server_version = "Zimo Scribe"

            def log_message(self, *a):  # noqa: D401
                return

            def _ok_client(self) -> bool:
                return is_private(self.client_address[0])

            def _send(self, code: int, body: bytes, ctype: str = "text/plain; charset=utf-8") -> None:
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                if ctype.startswith("text/html"):
                    self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):  # noqa: N802
                p = urlparse(self.path).path
                if not self._ok_client() or not hmac.compare_digest(p.rstrip("/").encode("utf-8", "replace"), ("/" + outer.token).encode()):
                    return self._send(404, b"not found")
                outer._last = time.time()
                self._send(200, outer._page().encode("utf-8"), "text/html; charset=utf-8")

            def _refuse(self, code: int, body: bytes) -> None:
                # Read (and throw away) a small request body first. Replying while the client is still sending makes Windows
                # reset the connection, so the phone would see a broken connection instead of a clear "not allowed".
                try:
                    left = min(int(self.headers.get("Content-Length", "0") or 0), 1 << 20)
                    while left > 0:
                        chunk = self.rfile.read(min(65536, left))
                        if not chunk:
                            break
                        left -= len(chunk)
                except (ValueError, OSError):
                    pass
                self.close_connection = True
                self._send(code, body)

            def do_POST(self):  # noqa: N802
                u = urlparse(self.path)
                if not self._ok_client() or not hmac.compare_digest(u.path.encode("utf-8", "replace"), f"/{outer.token}/up".encode()):
                    return self._refuse(404, b"not found")
                try:
                    n = int(self.headers.get("Content-Length", "-1"))
                except ValueError:
                    n = -1
                name = safe_name((parse_qs(u.query).get("name") or [""])[0])
                if n <= 0 or n > outer.max_bytes:
                    return self._refuse(413, b"size")
                if Path(name).suffix.lower() not in MEDIA_EXTS:
                    return self._refuse(415, b"type")
                outer._last = time.time()
                dest = outer.folder / f"{time.strftime('%H%M%S')}-{secrets.token_hex(2)}-{name}"
                tmp = dest.with_suffix(dest.suffix + ".part")
                with outer._lock:
                    outer.active += 1
                try:
                    left = n
                    with open(tmp, "wb") as f:
                        while left > 0:
                            chunk = self.rfile.read(min(1 << 20, left))
                            if not chunk:
                                raise ConnectionError("upload cut off")
                            f.write(chunk)
                            left -= len(chunk)
                            outer._last = time.time()
                    tmp.replace(dest)
                except Exception as e:  # noqa: BLE001
                    log.get().info("phone upload failed: %s", e)
                    try:
                        tmp.unlink()
                    except OSError:
                        pass
                    self.close_connection = True
                    return
                finally:
                    with outer._lock:
                        outer.active -= 1
                with outer._lock:
                    outer.received.append({"name": name, "size": n, "path": str(dest)})
                try:
                    outer.on_file(dest)
                except Exception as e:  # noqa: BLE001
                    log.get().warning("phone upload could not be queued: %s", e)
                self._send(200, b'{"ok":true}', "application/json")

        self._srv = ThreadingHTTPServer((self.host, 0), H)
        self._srv.daemon_threads = True
        self.url = f"http://{ip}:{self._srv.server_address[1]}/{self.token}"
        threading.Thread(target=self._srv.serve_forever, daemon=True, name="phone-server").start()
        threading.Thread(target=self._watchdog, daemon=True, name="phone-idle").start()
        return self.url

    def _watchdog(self) -> None:
        while self._srv:
            time.sleep(5)
            if self.active == 0 and time.time() - self._last > IDLE_SECONDS:
                self.stop()

    def stop(self) -> None:
        s, self._srv = self._srv, None
        if s:
            try:
                s.shutdown()
                s.server_close()
            except Exception:  # noqa: BLE001
                pass

    def state(self) -> dict:
        return {"running": bool(self._srv), "url": self.url if self._srv else "", "active": self.active,
                "received": [{"name": r["name"], "size": r["size"]} for r in self.received[-20:]], "count": len(self.received)}

    # ------------------------------------------------------------ the page the phone sees
    def _page(self) -> str:
        t = _TEXT.get(self.lang, _TEXT["en"])
        rtl = ' dir="rtl"' if self.lang == "fa" else ""
        js_t = json.dumps({k: t[k] for k in ("sent", "fail", "up", "bad")}, ensure_ascii=False)
        e = {k: html.escape(v) for k, v in t.items()}
        return f"""<!doctype html><html lang="{self.lang}"{rtl}><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e['title']}</title>
<style>*{{box-sizing:border-box}}body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#0b0f24;color:#eef0ff;font:16px system-ui,sans-serif;padding:20px}}
main{{width:min(420px,100%);display:grid;gap:14px}}h1{{font-size:22px;margin:0 0 4px}}
label.b{{display:flex;align-items:center;justify-content:center;gap:10px;padding:18px;border-radius:16px;font-weight:700;font-size:18px;cursor:pointer;background:linear-gradient(135deg,#7c5cff,#2fd4ff);color:#fff}}
label.b.o{{background:#1a2147;border:1px solid #3a4580}}input{{display:none}}.st{{min-height:1.5em;color:#b8bfe8}}.bar{{height:8px;border-radius:9px;background:#1a2147;overflow:hidden}}.bar i{{display:block;height:100%;width:0;background:#2fd4ff;transition:width .2s}}
.ok{{color:#6ee7a8}}.er{{color:#ff8fa3}}p{{margin:0;color:#8f98cc;font-size:14px}}</style></head><body><main>
<h1>{e['title']}</h1>
<label class="b">● {e['rec']}<input type="file" id="a" accept="audio/*" capture></label>
<label class="b o">{e['vid']}<input type="file" id="v" accept="video/*" capture></label>
<label class="b o">{e['pick']}<input type="file" id="f" accept="audio/*,video/*" multiple></label>
<div class="bar"><i id="p"></i></div><div class="st" id="s"></div><p>{e['note']}</p></main>
<script>
const T={js_t},s=document.getElementById('s'),p=document.getElementById('p');
const EXT={{'audio/mp4':'m4a','audio/x-m4a':'m4a','audio/aac':'aac','audio/mpeg':'mp3','audio/wav':'wav','audio/x-wav':'wav','audio/webm':'webm','audio/ogg':'ogg','video/mp4':'mp4','video/quicktime':'mov','video/webm':'webm','video/3gpp':'3gp'}};
function nm(f){{let n=f.name||'recording';if(!/\\.[A-Za-z0-9]{{2,4}}$/.test(n)){{n+='.'+(EXT[(f.type||'').split(';')[0]]||'m4a')}}return n}}
function send(files,i){{if(i>=files.length)return;const f=files[i],x=new XMLHttpRequest();
x.open('POST',location.pathname.replace(/\\/$/,'')+'/up?name='+encodeURIComponent(nm(f)));
x.upload.onprogress=e=>{{if(e.lengthComputable)p.style.width=(100*e.loaded/e.total)+'%'}};
s.className='st';s.textContent=T.up;
x.onload=()=>{{if(x.status==200){{s.className='st ok';s.textContent=T.sent;p.style.width='100%';send(files,i+1)}}else{{s.className='st er';s.textContent=x.status==415?T.bad:T.fail}}}};
x.onerror=()=>{{s.className='st er';s.textContent=T.fail}};x.send(f)}}
for(const id of['a','v','f'])document.getElementById(id).onchange=e=>{{if(e.target.files.length)send([...e.target.files],0);e.target.value=''}};
</script></body></html>"""
