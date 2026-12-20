"""The Python side of the interface. Every public method is callable from JavaScript (pywebview js_api).

Everything that is not meant for the interface starts with an underscore.
"""
from __future__ import annotations

import os
import platform
import shutil
import sys
import threading
import time
import wave
from pathlib import Path

from . import ai as ai_mod
from . import inbox, phone, qr
from . import clips, dictation, engines, errors, formats, housekeeping, log, redact as redact_mod, models, paths, recorder, secrets_store, speakers, transcribe, winutil
from .jobs import JobManager, ModelDownloads
from .library import Library
from .languages import name_of
from .media_server import MediaServer
from .settings import Settings
from .util import extract_urls, safe_name
from .version import API_VERSION, __version__
from .watcher import Watcher, media_files

try:  # the shell modules live next to the exe, outside this package
    import zimo_boot
    import zimo_updater
except Exception:  # noqa: BLE001
    zimo_boot = zimo_updater = None

AUDIO_VIDEO_TYPES = ("Audio and video files (*.mp3;*.m4a;*.wav;*.flac;*.ogg;*.opus;*.aac;*.wma;*.mp4;*.mkv;*.mov;"
                     "*.webm;*.avi;*.m4v;*.flv)", "All files (*.*)")


def list_media_files(folder, limit: int = 300) -> list:
    return [str(p) for p in media_files(folder, limit)]


class Api:
    def __init__(self):
        self._log = log.setup()
        self._settings = Settings()
        self._lib = Library(self._settings)
        self._media = MediaServer(lambda: self._settings.output_dir())
        self._media.start()
        self._remote: dict = {}
        self._ai = ai_mod.AIClient(self._settings, lambda: self._settings.get("proxy"),
                                   lambda: (self._remote.get("ai_defaults") or {}))
        self._downloads = ModelDownloads(self._settings, lambda: self._remote.get("model_mirrors") or [])
        self._ver_cache: dict = {"app": __version__, "yt-dlp": "unknown"}
        self._updater = None
        if zimo_updater is not None:
            try:
                self._updater = zimo_updater.Updater(self._versions, lambda: self._settings.get("proxy"),
                                                     lambda: self._settings.get("extra_update_urls") or [], log=self._log.info)
            except Exception as e:  # noqa: BLE001
                self._log.warning("updater unavailable: %s", e)
        self._jobs = JobManager(self._settings, self._lib, self._ai, self._downloads, self._locked)
        self._dropped: list[str] = []
        self._jobs.on_finished = self._on_job_finished
        self._watcher = Watcher(self._settings, lambda ps: self._jobs.enqueue_files(ps, {}))
        self._watcher.start()
        self._recorder = recorder.Recorder(paths.data_dir() / "recordings")
        self._dictation = dictation.Dictation(self._settings, paths.data_dir() / "dictation", self._ai)
        try:
            self._dictation.apply_settings()
        except Exception as e:  # noqa: BLE001
            self._log.warning("dictation hotkey not started: %s", e)
        recorder.prune(paths.data_dir() / "recordings")
        recorder.prune(paths.data_dir() / "phone", pattern="*")
        self._phone: phone.PhoneServer | None = None
        self._window = None
        self.background = None                     # set by app.py once the tray icon exists
        self._upd_task = {"state": "idle", "name": "", "done": 0, "total": 0, "error": None, "result": None}
        self._voice_task = {"state": "idle", "item_id": "", "key": "", "done": 0, "total": 0, "error": None}
        self._voice_cancel = threading.Event()
        self._quitting = False
        self._win_timer: threading.Timer | None = None
        threading.Thread(target=self._warm, daemon=True, name="warm").start()
        threading.Thread(target=self._update_loop, daemon=True, name="update-loop").start()

    # ------------------------------------------------------------ internals
    def _warm(self) -> None:
        try:
            self._ver_cache["yt-dlp"] = engines.yt() and engines.version()
        except Exception as e:  # noqa: BLE001
            self._log.warning("yt-dlp could not be loaded: %s", e)
            if zimo_boot is not None and zimo_boot.current_version("yt-dlp"):
                zimo_boot.rollback("yt-dlp", "import failed")
                try:
                    engines._mod = None  # noqa: SLF001
                    self._ver_cache["yt-dlp"] = engines.yt() and engines.version()
                except Exception:  # noqa: BLE001
                    pass

    def _versions(self) -> dict:
        return dict(self._ver_cache)

    def _locked(self) -> bool:
        try:
            return bool(self._updater and self._updater.status().get("locked"))
        except Exception:  # noqa: BLE001
            return False

    def _set_window(self, window) -> None:
        self._window = window

    def _files_dropped(self, paths_: list[str]) -> None:
        self._dropped.extend(p for p in paths_ if p)

    def _view_job(self, j: dict) -> dict:
        j = dict(j)
        j["thumb_url"] = self._media.url(j["item_id"], j["thumb"]) if j.get("item_id") and j.get("thumb") else ""
        j.pop("created", None)
        j.pop("_tail", None)
        return j

    def _view_item(self, it: dict) -> dict:
        it = dict(it)
        it["thumb_url"] = self._media.url(it["id"], it["thumb"]) if it.get("thumb") else ""
        if it.get("has_audio"):
            it["audio_url"] = self._media.url(it["id"], "audio.mp3")
        voices = {}
        try:
            for f in sorted(Path(it["folder"]).glob("voice-*.mp3")):
                voices[f.stem[len("voice-"):]] = self._media.url(it["id"], f.name)
        except (OSError, KeyError):
            pass
        it["voices"] = voices
        return it

    def _apply_remote(self) -> None:
        if not self._updater:
            return
        self._remote = self._updater.remote_config()
        if self._remote.get("engines"):
            engines.set_remote_engines(self._remote["engines"])

    def _do_check(self) -> dict:
        if not self._updater or not self._updater.configured():
            return self._updater.status() if self._updater else {"configured": False}
        st = self._updater.check()
        self._apply_remote()
        try:
            if self._settings.get("auto_update_engines") and any(c["kind"] == "engine" for c in st.get("components", [])):
                self._updater.apply("engine")
                self._ver_cache["yt-dlp"] = "updating"
                threading.Thread(target=self._refresh_ytdlp_version, daemon=True).start()
                st = self._updater.status()
        except Exception as e:  # noqa: BLE001
            self._log.warning("engine auto-update failed: %s", e)
        return st

    def _refresh_ytdlp_version(self) -> None:
        # a running job keeps the old module; the next job picks up the new one
        try:
            if not self._jobs.running():
                engines.yt()
            self._ver_cache["yt-dlp"] = engines.version()
        except Exception as e:  # noqa: BLE001
            self._log.warning("engine reload failed: %s", e)
            if zimo_boot is not None:
                zimo_boot.rollback("yt-dlp", "reload failed")

    def _update_loop(self) -> None:
        time.sleep(4)
        while not self._quitting:
            try:
                self._do_check()
            except Exception as e:  # noqa: BLE001
                self._log.info("update check failed: %s", e)
            try:
                housekeeping.run(self._lib.root())
            except Exception as e:  # noqa: BLE001
                self._log.info("housekeeping failed: %s", e)
            for _ in range(24 * 6):  # once a day
                if self._quitting:
                    return
                time.sleep(600)

    # ------------------------------------------------------------ start-up
    def bootstrap(self) -> dict:
        if zimo_boot is not None:
            threading.Timer(6.0, zimo_boot.mark_good).start()
        return {"version": __version__, "api_version": API_VERSION,
                "shell": getattr(zimo_boot, "SHELL_VERSION", __version__), "platform": sys.platform,
                "frozen": paths.is_frozen(), "settings": self._settings.all(), "out_dir": str(self._lib.root()),
                "models": models.status(), "ai": self._ai.state(), "ai_kinds": list(ai_mod.POST_KINDS),
                "update": self._update_view(), "first_run": not self._settings.get("welcome_done"),
                "background": self.background is not None}      # only a launcher (installer) from 1.3.0 on can keep the app in the tray

    def poll(self) -> dict:
        dropped, self._dropped = self._dropped, []
        opened = 0
        try:
            got = inbox.take()
            if got:
                opened = len(self._jobs.enqueue_files(got, {}))
        except Exception as e:  # noqa: BLE001
            self._log.warning("could not read files handed over from outside: %s", e)
        return {"opened": opened, "jobs": [self._view_job(j) for j in self._jobs.snapshot()], "model_dl": dict(self._downloads.state),
                "update": self._update_view(), "update_task": dict(self._upd_task), "voice_task": dict(self._voice_task), "dropped": dropped,
                "busy": self._jobs.running()}

    def _update_view(self) -> dict:
        if not self._updater:
            return {"configured": False, "available": False, "locked": False, "required": False,
                    "current": {"app": __version__}}
        try:
            return self._updater.status()
        except Exception as e:  # noqa: BLE001
            self._log.warning("update status failed: %s", e)
            return {"configured": False, "available": False, "locked": False, "required": False,
                    "current": {"app": __version__}}

    # ------------------------------------------------------------ settings
    def settings_get(self) -> dict:
        return self._settings.all()

    def settings_set(self, patch: dict) -> dict:
        patch = dict(patch or {})
        if patch.get("watch_folder"):
            if not Path(str(patch["watch_folder"])).is_dir():
                return {"ok": False, "error": "That folder does not exist."}
        if patch.get("watch_on") and not (patch.get("watch_folder") or self._settings.get("watch_folder")):
            return {"ok": False, "error": "Choose the folder to watch first."}
        if patch.get("output_dir"):
            try:
                d = Path(patch["output_dir"])
                d.mkdir(parents=True, exist_ok=True)
                probe = d / ".zimo-scribe-write-test"
                probe.write_text("ok")
                probe.unlink()
            except OSError as e:
                return {"ok": False, "error": f"Can't write to that folder: {e}"}
        if "start_with_windows" in patch:
            want = bool(patch["start_with_windows"])
            if not winutil.set_autostart(want):
                self._settings.update({"start_with_windows": False})
                return {"ok": False, "error": "Starting with Windows is only available in the installed version of Zimo Scribe."
                        if want else "Windows did not allow that change."}
        new = self._settings.update(patch)
        if any(k.startswith("dictation_") for k in patch):
            try:
                self._dictation.apply_settings()
            except Exception as e:  # noqa: BLE001
                self._log.warning("dictation: %s", e)
        if "watch_on" in patch or "watch_folder" in patch:
            try:
                self._watcher.scan_once()          # takes the "already there" baseline right now, not 8 seconds later
            except Exception as e:  # noqa: BLE001
                self._log.warning("watch folder: %s", e)
        return {"ok": True, "settings": new, "out_dir": str(self._lib.root())}

    def window_state(self, w: int, h: int, x=None, y=None, maximized: bool = False) -> None:
        win = {"w": int(w), "h": int(h), "max": bool(maximized)}
        if x is not None:
            win.update(x=int(x), y=int(y))
        if self._win_timer:
            self._win_timer.cancel()
        self._win_timer = threading.Timer(1.0, lambda: self._settings.update({"window": win}))
        self._win_timer.start()

    # ------------------------------------------------------------ queue
    def inspect_link(self, url: str) -> dict:
        urls = extract_urls(url)
        if not urls:
            return {"ok": False, "error": errors.to_dict(errors.FriendlyError("unsupported_url"))}
        try:
            return {"ok": True, **engines.inspect(urls[0], self._settings)}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": errors.to_dict(e)}

    def enqueue_links(self, items: list, options: dict | None = None) -> dict:
        clean = []
        for it in items or []:
            u = (it.get("url") if isinstance(it, dict) else str(it)).strip()
            if u.lower().startswith(("http://", "https://")):
                clean.append({"url": u, "title": (it.get("title") if isinstance(it, dict) else "") or u})
        if not clean:
            return {"ok": False, "error": errors.to_dict(errors.FriendlyError("unsupported_url"))}
        try:
            return {"ok": True, "ids": self._jobs.enqueue_urls(clean, options or {})}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": errors.to_dict(e)}

    def enqueue_paths(self, file_paths: list, options: dict | None = None) -> dict:
        ok = [p for p in file_paths or [] if Path(p).is_file()]
        if not ok:
            return {"ok": False, "error": errors.to_dict(errors.FriendlyError("file_missing"))}
        return {"ok": True, "ids": self._jobs.enqueue_files(ok, options or {})}

    def job_cancel(self, jid: str) -> bool:
        self._jobs.cancel(jid)
        return True

    def job_cancel_all(self) -> bool:
        self._jobs.cancel_all()
        return True

    def job_retry(self, jid: str) -> dict:
        try:
            self._jobs.retry(jid)
            return {"ok": True}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": errors.to_dict(e)}

    def job_remove(self, jid: str) -> bool:
        self._jobs.remove(jid)
        return True

    def jobs_clear_finished(self) -> bool:
        self._jobs.clear_finished()
        return True

    def clipboard_url(self) -> str:
        if not self._settings.get("clipboard_watch"):
            return ""
        try:
            urls = extract_urls(winutil.clipboard_text()[:4000])
            return urls[0] if urls else ""
        except Exception:  # noqa: BLE001
            return ""

    def clipboard_text(self) -> str:
        try:
            return winutil.clipboard_text()[:20000]
        except Exception:  # noqa: BLE001
            return ""

    # ------------------------------------------------------------ dialogs
    def _dialog(self, kind: str, **kw):
        import webview
        fd = getattr(webview, "FileDialog", None)
        mode = {"open": getattr(fd, "OPEN", None) or getattr(webview, "OPEN_DIALOG", None),
                "folder": getattr(fd, "FOLDER", None) or getattr(webview, "FOLDER_DIALOG", None),
                "save": getattr(fd, "SAVE", None) or getattr(webview, "SAVE_DIALOG", None)}[kind]
        win = self._window or webview.windows[0]
        return win.create_file_dialog(mode, **kw)

    def pick_files(self) -> list:
        try:
            r = self._dialog("open", allow_multiple=True, file_types=AUDIO_VIDEO_TYPES)
            return [str(x) for x in (r or [])]
        except Exception as e:  # noqa: BLE001
            self._log.warning("file dialog failed: %s", e)
            return []

    def pick_folder(self) -> str:
        try:
            r = self._dialog("folder")
            return str(r[0]) if r else ""
        except Exception:  # noqa: BLE001
            return ""

    def pick_media_folder(self) -> list:
        """Choose a folder; returns every audio/video file inside it (sub-folders too, at most 300 files)."""
        folder = self.pick_folder()
        return list_media_files(folder) if folder else []

    def pick_cookies_file(self) -> str:
        try:
            r = self._dialog("open", file_types=("Cookies file (*.txt)", "All files (*.*)"))
            return str(r[0]) if r else ""
        except Exception:  # noqa: BLE001
            return ""

    # ------------------------------------------------------------ library
    def _on_job_finished(self, job: dict, ok: bool) -> None:
        if self._settings.get("alert_done") and winutil.window_in_background():
            winutil.flash_taskbar(sound=ok)

    def library_list(self, query: str = "", sort: str = "newest", starred_only: bool = False) -> list:
        return [self._view_item(i) for i in self._lib.list(query, sort, bool(starred_only))]

    def library_star(self, item_id: str, value: bool = True) -> bool:
        return self._lib.set_starred(item_id, bool(value))

    def library_export_zip(self, item_ids: list, fmt: str = "txt", lang: str = "") -> dict:
        """One ZIP with an export of every listed transcript (asks where to save it)."""
        try:
            fmt = fmt if fmt in ("txt", "srt", "vtt", "md", "docx", "csv", "html", "json") else "txt"
            ids = [str(i) for i in (item_ids or []) if isinstance(i, str)]
            if not ids:
                return {"ok": False, "error": errors.to_dict(errors.FriendlyError("file_missing"))}
            stamp = time.strftime("%Y-%m-%d")
            dest = None
            try:
                r = self._dialog("save", directory=str(self._lib.root()), save_filename=f"Zimo Scribe transcripts {stamp}.zip",
                                 file_types=("ZIP file (*.zip)", "All files (*.*)"))
                if r:
                    dest = Path(r[0] if isinstance(r, (list, tuple)) else r)
                    if dest.suffix.lower() != ".zip":
                        dest = dest.with_name(dest.name + ".zip")
            except Exception as e:  # noqa: BLE001
                self._log.warning("save dialog failed: %s", e)
            if dest is None:
                return {"ok": False, "cancelled": True}
            n = self._lib.export_zip(ids, fmt, dest, lang)
            if not n:
                return {"ok": False, "error": errors.to_dict(errors.FriendlyError("file_missing"))}
            return {"ok": True, "path": str(dest), "count": n}
        except Exception as e:  # noqa: BLE001
            self._log.warning("zip export failed: %s", e)
            return {"ok": False, "error": errors.to_dict(e)}

    def gpu_status(self) -> dict:
        from . import transcribe
        n = transcribe.gpu_count()
        return {"cards": n, "using": transcribe.resolve_device(str(self._settings.get("device") or "auto")) == "cuda"}

    # ---- send from a phone (QR code on the home Wi-Fi)
    def phone_start(self) -> dict:
        try:
            if self._phone:
                self._phone.stop()
            self._phone = phone.PhoneServer(paths.data_dir() / "phone", lambda p: self._jobs.enqueue_files([str(p)], {}),
                                            lang=str(self._settings.get("ui_language") or "en"))
            url = self._phone.start()
            d, side = qr.to_svg_path(qr.encode(url))
            return {"ok": True, "url": url, "qr": d, "side": side}
        except OSError as e:
            self._log.info("phone link not available: %s", e)
            return {"ok": False, "error": errors.to_dict(errors.FriendlyError("no_lan", details=str(e)))}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": errors.to_dict(e)}

    def phone_state(self) -> dict:
        return self._phone.state() if self._phone else {"running": False, "url": "", "active": 0, "received": [], "count": 0}

    def phone_stop(self) -> dict:
        if self._phone:
            self._phone.stop()
        return {"ok": True}

    # ---- microphone recording
    def record_devices(self) -> dict:
        ok = recorder.dshow_supported() if recorder.IS_WIN else False
        return {"supported": ok, "devices": recorder.list_devices() if ok else []}

    def record_start(self, device_id: str) -> dict:
        try:
            p = self._recorder.start(str(device_id or ""))
            return {"ok": True, "path": str(p)}
        except Exception as e:  # noqa: BLE001
            self._log.warning("recording could not start: %s", e)
            return {"ok": False, "error": errors.to_dict(e)}

    def record_state(self) -> dict:
        return self._recorder.state()

    def record_stop(self, transcribe_it: bool = True, options: dict | None = None) -> dict:
        """Finish the recording; by default it is queued like any file the user drops into the app."""
        try:
            path = self._recorder.stop()
            if not path:
                return {"ok": False, "error": errors.to_dict(errors.FriendlyError("no_audio", "Nothing was recorded."))}
            if transcribe_it:
                self._jobs.enqueue_files([str(path)], options or {})
            return {"ok": True, "path": str(path)}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": errors.to_dict(e)}

    # ---- dictation (global hotkey, text typed where the cursor is)
    def dictation_state(self) -> dict:
        return self._dictation.state()

    def dictation_switch(self) -> bool:
        """Turn dictation itself on or off (used by the tray menu)."""
        on = not self._settings.get("dictation_on")
        self._settings.update({"dictation_on": on})
        try:
            self._dictation.apply_settings()
        except Exception as e:  # noqa: BLE001
            self._log.warning("dictation: %s", e)
        return on

    def dictation_toggle(self) -> dict:
        """The same as pressing the hotkey (for the test button in Settings)."""
        return self._dictation.toggle()

    def speakers_status(self) -> dict:
        return {"engine": speakers.available(), "models": speakers.is_ready(), "mb": round(speakers.TOTAL_BYTES / 1e6)}

    def detect_speakers(self, item_id: str, num_speakers: int = 0, prefix: str = "") -> dict:
        """Label who speaks each line of a saved transcript. Returns the new lines; the editor applies and saves them."""
        try:
            item = self._lib.get(item_id)
            if not item:
                return {"ok": False, "error": errors.to_dict(errors.FriendlyError("file_missing"))}
            audio = self._lib.path_of(item_id) / "audio.mp3"
            if not audio.exists():
                return {"ok": False, "error": errors.to_dict(errors.FriendlyError("speakers_audio"))}
            s = self._settings
            speakers.ensure(lambda d, t: None, None, s.get("hf_endpoint"), s.get("proxy"),
                            self._remote.get("model_mirrors") or [])
            n = max(0, min(10, int(num_speakers or 0)))
            turns = speakers.diarize(audio, n)
            out, count = speakers.assign(item["segments"], turns)
            if not count:
                return {"ok": True, "segments": item["segments"], "speakers": item.get("speakers") or {}, "count": 0}
            label = (prefix or s.get("speaker_prefix") or "Speaker")[:24]
            return {"ok": True, "segments": out, "speakers": speakers.names(count, label), "count": count}
        except Exception as e:  # noqa: BLE001
            self._log.warning("speaker detection failed: %s", e)
            return {"ok": False, "error": errors.to_dict(e)}

    def tidy_fillers(self, segments: list, language: str = "") -> dict:
        """Offline clean-up of hesitation sounds and accidental repeats."""
        try:
            segs = formats.clean([s for s in (segments or []) if isinstance(s, dict)])
            out, n = formats.remove_fillers(segs, language)
            return {"ok": True, "segments": out, "removed": n}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": errors.to_dict(e)}

    def library_get(self, item_id: str):
        it = self._lib.get(item_id)
        return self._view_item(it) if it else None

    def library_rename(self, item_id: str, title: str) -> bool:
        return self._lib.rename(item_id, title)

    def library_delete(self, item_id: str) -> bool:
        return self._lib.delete(item_id)

    def save_segments(self, item_id: str, segments: list, speakers: dict | None = None) -> dict:
        ok = self._lib.save_edits(item_id, segments, speakers or {})
        return {"ok": ok, "saved_at": time.time()}

    def _export_opts(self, opts: dict) -> dict:
        """What the person asked for in an export (layout, second language, hidden private details, digits)."""
        out: dict = {}
        if opts.get("layout") in formats.LAYOUTS:
            out["layout"] = opts["layout"]
        if opts.get("bilingual"):
            out["bilingual"] = str(opts["bilingual"])
        if opts.get("hide"):
            out["redact"] = {"kinds": list(self._settings.get("redact_kinds") or redact_mod.KINDS),
                             "words": redact_mod.split_words(self._settings.get("redact_words"))}
        if opts.get("digits") in ("keep", "fa", "en"):
            out["digits"] = opts["digits"]
        return out

    def export_file(self, item_id: str, fmt: str, opts: dict | None = None) -> dict:
        opts = opts or {}
        try:
            p = self._lib.export(item_id, fmt, opts.get("lang", ""), opts.get("timestamps", True),
                                 opts.get("speakers", True), self._export_opts(opts))
            if self._settings.get("export_ask_where", True) and opts.get("ask", True):
                dest = self._save_copy(p)
                if dest:
                    return {"ok": True, "path": str(dest), "saved_as": True}
            if opts.get("reveal", True):
                winutil.reveal(p)
            return {"ok": True, "path": str(p)}
        except Exception as e:  # noqa: BLE001
            self._log.warning("export failed: %s", e)
            return {"ok": False, "error": errors.to_dict(e)}

    def _save_copy(self, src: Path) -> Path | None:
        """Ask where to save a copy (the normal Windows 'Save as' window). None = the person cancelled."""
        try:
            ext = src.suffix.lstrip(".")
            r = self._dialog("save", directory=str(self._lib.root()), save_filename=src.name,
                             file_types=(f"{ext.upper()} file (*.{ext})", "All files (*.*)"))
        except Exception as e:  # noqa: BLE001
            self._log.warning("save dialog failed: %s", e)
            return None
        if not r:
            return None
        dest = Path(r[0] if isinstance(r, (list, tuple)) else r)
        if dest.suffix.lower() != src.suffix.lower():
            dest = dest.with_name(dest.name + src.suffix)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        return dest

    def reveal_path(self, path: str) -> bool:
        try:
            p = Path(path or "")
            ok = p.is_absolute() and p.is_file()
        except (OSError, ValueError, TypeError):
            ok = False
        if ok:
            winutil.reveal(p)
            return True
        return False

    def text_for_copy(self, item_id: str, opts: dict | None = None) -> str:
        opts = opts or {}
        try:
            eo = self._export_opts(opts)
        except errors.FriendlyError:
            eo = {}                       # copying never fails: an export-only option is simply ignored here
        return self._lib.text_for_copy(item_id, opts.get("lang", ""), opts.get("timestamps", False),
                                       opts.get("speakers", True), eo)

    def reveal(self, item_id: str) -> bool:
        p = self._lib.path_of(item_id)
        if p:
            winutil.reveal(p)
        return bool(p)

    def open_output_folder(self) -> bool:
        winutil.open_path(self._lib.root())
        return True

    # ------------------------------------------------------------ clips, imports
    def qr_svg(self, text: str) -> dict:
        """A QR code for a short text (a wallet address) as an SVG path."""
        d, side = qr.to_svg_path(qr.encode(str(text or "")[:200]))
        return {"d": d, "side": side}

    def clip_export(self, item_id: str, start: float, end: float) -> dict:
        try:
            item = self._lib.get(item_id)
            if not item:
                raise errors.FriendlyError("file_missing")
            src = Path(item["folder"]) / "audio.mp3"
            out = clips.cut(src, float(start), float(end), Path(item["folder"]) / "clips", item["title"], engines.ffmpeg_path())
            winutil.reveal(out)
            return {"ok": True, "path": str(out)}
        except errors.FriendlyError as e:
            return {"ok": False, "error": errors.to_dict(e)}
        except Exception as e:  # noqa: BLE001
            self._log.info("clip failed: %s", e)
            return {"ok": False, "error": errors.to_dict(errors.FriendlyError("clip_failed", details=str(e)))}

    @staticmethod
    def _clean_segments(segments) -> list[dict]:
        out = []
        for s in segments or []:
            try:
                a, b = float(s["start"]), float(s["end"])
            except (KeyError, TypeError, ValueError):
                continue
            if b > a and str(s.get("text", "")).strip():
                out.append({"start": a, "end": b, "text": str(s["text"]), "w": s.get("w") if isinstance(s.get("w"), list) else None})
        return out

    def _recording_for(self, item: dict, want_video: bool) -> tuple[Path, bool]:
        """The file to cut: the original video when asked for and still there, otherwise the saved audio."""
        src = str((item.get("meta") or {}).get("source") or "")
        if want_video and src and clips.is_video(src) and Path(src).is_file():
            return Path(src), True
        return Path(item["folder"]) / "audio.mp3", False

    def cleanup_export(self, item_id: str, segments: list, options: dict | None = None) -> dict:
        """Save the recording with long pauses shortened, "um/uh" taken out and/or the selected lines cut out."""
        o = options or {}
        try:
            item = self._lib.get(item_id)
            if not item:
                raise errors.FriendlyError("file_missing")
            segs = self._clean_segments(segments)
            rm = o.get("remove") if isinstance(o.get("remove"), dict) else None
            span = (float(rm["start"]), float(rm["end"])) if rm else None
            silence, fillers = bool(o.get("silence", True)), bool(o.get("fillers", True))
            if not segs or not (silence or fillers or span):
                raise ValueError("Choose what to clean up.")
            src, video = self._recording_for(item, bool(o.get("video")))
            keep = clips.plan_cleanup(segs, silence=silence, fillers=fillers, remove=span,
                                      lang=str((item.get("meta") or {}).get("language") or ""),
                                      max_gap=max(0.3, min(5.0, float(o.get("max_gap") or 0.9))))
            out = clips.output_path(Path(item["folder"]) / "edited", item["title"], "cut" if span and not (silence or fillers) else "cleaned",
                                    ".mp4" if video else ".mp3")
            clips.render_cut(src, keep, out, engines.ffmpeg_path(), video=video)
            total = max(s["end"] for s in segs)
            kept = sum(b - a for a, b in keep)
            winutil.reveal(out)
            return {"ok": True, "path": str(out), "video": video, "saved_seconds": max(0, round(total - kept))}
        except errors.FriendlyError as e:
            return {"ok": False, "error": errors.to_dict(e)}
        except Exception as e:  # noqa: BLE001
            self._log.info("cleanup export failed: %s", e)
            return {"ok": False, "error": errors.to_dict(errors.FriendlyError("cut_failed", details=str(e)))}

    def pick_video_file(self) -> str:
        try:
            r = self._dialog("open", file_types=("Video files (*.mp4;*.mkv;*.mov;*.webm;*.avi;*.m4v)", "All files (*.*)"))
            return str(r[0]) if r else ""
        except Exception as e:  # noqa: BLE001
            self._log.warning("file dialog failed: %s", e)
            return ""

    def burn_export(self, item_id: str, segments: list, video_path: str = "", options: dict | None = None) -> dict:
        """Put the subtitles on the picture of a video. With no path it uses the original video if there is one;
        otherwise it answers need_video so the screen can ask for the file."""
        o = options or {}
        try:
            item = self._lib.get(item_id)
            if not item:
                raise errors.FriendlyError("file_missing")
            segs = self._clean_segments(segments)
            if not segs:
                raise ValueError("There are no subtitle lines.")
            video = str(video_path or "")
            if not video:
                src, is_vid = self._recording_for(item, True)
                if not is_vid:
                    return {"ok": False, "need_video": True}
                video = str(src)
            out = clips.output_path(Path(item["folder"]) / "edited", item["title"], "captions", ".mp4")
            clips.burn_captions(Path(video), segs, out, engines.ffmpeg_path(), size=int(o.get("size") or 22),
                                position=str(o.get("position") or "bottom"), layout=str(o.get("layout") or self._settings.get("sub_layout") or "standard"))
            winutil.reveal(out)
            return {"ok": True, "path": str(out)}
        except errors.FriendlyError as e:
            return {"ok": False, "error": errors.to_dict(e)}
        except Exception as e:  # noqa: BLE001
            self._log.info("burn-in failed: %s", e)
            return {"ok": False, "error": errors.to_dict(errors.FriendlyError("burn_failed", details=str(e)))}

    def pick_subtitle_file(self) -> str:
        try:
            r = self._dialog("open", file_types=("Subtitle files (*.srt;*.vtt)", "All files (*.*)"))
            return str(r[0]) if r else ""
        except Exception as e:  # noqa: BLE001
            self._log.warning("file dialog failed: %s", e)
            return ""

    def import_subtitles(self, path: str) -> dict:
        """Open an existing SRT/VTT file as a transcript, so it can be edited, translated, summarised or exported again."""
        try:
            p = Path(path or "")
            if not p.is_file() or p.suffix.lower() not in (".srt", ".vtt"):
                raise errors.FriendlyError("subtitle_import", "Choose an .srt or .vtt file.")
            if p.stat().st_size > 20_000_000:
                raise errors.FriendlyError("subtitle_import", "The file is larger than 20 MB.")
            segs = formats.parse_any(p)
            if len([s for s in segs if s.get("text")]) < 1:
                raise errors.FriendlyError("subtitle_import", "No lines found in the file.")
            item = self._lib.import_segments(p.stem, str(p), segs)
            return {"ok": True, **item}
        except Exception as e:  # noqa: BLE001
            self._log.info("subtitle import failed: %s", e)
            return {"ok": False, "error": errors.to_dict(e if isinstance(e, errors.FriendlyError) else errors.FriendlyError("subtitle_import", details=str(e)))}

    def ai_detect_local(self) -> dict:
        """Look for Ollama / LM Studio on this PC; switches one on when it is running and has a model."""
        found = self._ai.detect_local()
        return {"ok": True, "found": found, "ai": self._ai.state()}

    # ------------------------------------------------------------ AI
    def ai_state(self) -> list:
        return self._ai.state()

    def ai_save(self, pid: str, data: dict) -> list:
        if pid not in ai_mod.BY_ID:
            return self._ai.state()
        if data.get("key") is not None:
            secrets_store.set("key_" + pid, data["key"])
        models_ = dict(self._settings.get("ai_models") or {})
        bases = dict(self._settings.get("ai_bases") or {})
        disabled = set(self._settings.get("ai_disabled") or [])
        if "model" in data:
            m = (data["model"] or "").strip()
            if m and m != ai_mod.BY_ID[pid]["model"]:
                models_[pid] = m
            else:
                models_.pop(pid, None)
        if "base" in data and pid == "custom":
            bases[pid] = (data["base"] or "").strip()
        if "enabled" in data:
            (disabled.discard if data["enabled"] else disabled.add)(pid)
        self._settings.update({"ai_models": models_, "ai_bases": bases, "ai_disabled": sorted(disabled)})
        return self._ai.state()

    def ai_set_order(self, ids: list) -> list:
        self._settings.update({"ai_order": [i for i in ids if i in ai_mod.BY_ID]})
        return self._ai.state()

    def ai_test(self, pid: str) -> dict:
        return self._ai.test(pid)

    def ai_models(self, pid: str) -> list:
        return self._ai.list_models(pid)

    def ai_run(self, item_id: str, task: str, opts: dict | None = None) -> dict:
        opts = opts or {}
        item = self._lib.get(item_id)
        if not item:
            return {"ok": False, "error": errors.to_dict(errors.FriendlyError("file_missing"))}
        segs = item["segments"]
        rl = opts.get("reply_language") or self._settings.get("reply_language") or ""
        try:
            c = self._ai
            if task in ("summary", "simple", "points"):
                text = getattr(ai_mod, task)(c, segs, rl)
                self._lib.save_ai(item_id, task, text)
                return {"ok": True, "text": text}
            if task == "chapters":
                ch = ai_mod.chapters(c, segs, rl, item.get("duration") or 0)
                self._lib.save_ai(item_id, "chapters", ch)
                return {"ok": True, "chapters": ch}
            if task == "post":
                kind = opts.get("kind", "")
                text = ai_mod.post(c, segs, kind, rl)
                self._lib.save_ai(item_id, f"post:{kind}", text)
                return {"ok": True, "text": text, "kind": kind}
            if task == "translate":
                code = opts.get("lang", "")
                src = segs if not opts.get("from_lang") else item["ai"]["translations"].get(opts["from_lang"], segs)
                out = ai_mod.translate(c, src, code, opts.get("source_name", ""), item.get("title", ""))
                self._lib.save_ai(item_id, f"translation:{code}", out)
                return {"ok": True, "segments": out, "lang": code}
            if task == "cleanup":
                out = ai_mod.cleanup(c, segs, opts.get("lang_name", ""))
                return {"ok": True, "segments": out}
            return {"ok": False, "error": errors.to_dict(errors.FriendlyError("unknown", f"Unknown task {task}"))}
        except Exception as e:  # noqa: BLE001
            self._log.info("AI task %s failed: %s", task, e)
            return {"ok": False, "error": errors.to_dict(e)}

    def ai_ask(self, item_id: str, question: str, history: list | None = None) -> dict:
        item = self._lib.get(item_id)
        if not item:
            return {"ok": False, "error": errors.to_dict(errors.FriendlyError("file_missing"))}
        try:
            text = ai_mod.ask(self._ai, item["segments"], question, history or [],
                              self._settings.get("reply_language") or "")
            chat = list(history or []) + [{"role": "user", "content": question}, {"role": "assistant", "content": text}]
            self._lib.save_ai(item_id, "chat", chat[-40:])
            return {"ok": True, "text": text}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": errors.to_dict(e)}

    # ------------------------------------------------------------ natural voice (text to speech)
    def voice_options(self) -> dict:
        return {"voices": [{"id": v, "note": n} for v, n in ai_mod.TTS_VOICES],
                "has_key": secrets_store.has("key_gemini")}

    def _voice_source(self, item: dict, source: str) -> tuple[str, str]:
        """(text to read, language name) for source = original | summary | translation:<code>"""
        if source.startswith("translation:"):
            code = source.split(":", 1)[1]
            segs = (item["ai"]["translations"] or {}).get(code)
            if not segs:
                raise errors.FriendlyError("unknown", "That translation does not exist yet.")
            return " ".join(x["text"] for x in segs), name_of(code)
        if source == "summary":
            if not item["ai"].get("summary"):
                raise errors.FriendlyError("unknown", "Make the summary first.")
            return item["ai"]["summary"], name_of(self._settings.get("reply_language") or item.get("language") or "en")
        return " ".join(x["text"] for x in item["segments"]), name_of(item.get("language") or "en")

    def voice_make(self, item_id: str, source: str, voice: str) -> dict:
        item = self._lib.get(item_id)
        if not item:
            return {"ok": False, "error": errors.to_dict(errors.FriendlyError("file_missing"))}
        if self._voice_task["state"] == "running":
            return {"ok": False, "error": errors.to_dict(errors.FriendlyError("unknown", "A voice is already being made."))}
        if voice not in dict(ai_mod.TTS_VOICES):
            voice = ai_mod.TTS_VOICES[0][0]
        try:
            text, lang_name = self._voice_source(item, source)
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": errors.to_dict(e)}
        key = f"{source.replace(':', '-')}-{voice}"
        self._voice_cancel.clear()
        self._voice_task = {"state": "running", "item_id": item_id, "key": key, "done": 0,
                            "total": len(ai_mod.tts_chunks(ai_mod.speech_text(text))), "error": None}

        def prog(a, b):
            self._voice_task.update(done=a, total=b)

        def run():
            try:
                pcm, rate = ai_mod.tts_pcm(self._ai, text, voice, lang_name, prog, self._voice_cancel)
                folder = Path(item["folder"])
                tmp = folder / f"voice-{key}.wav"
                with wave.open(str(tmp), "wb") as w:
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(rate)
                    w.writeframes(pcm)
                try:
                    transcribe.convert_to_mp3(tmp, folder / f"voice-{key}.mp3", 96)
                finally:
                    tmp.unlink(missing_ok=True)
                self._voice_task.update(state="done")
            except errors.Cancelled:
                self._voice_task.update(state="idle")
            except Exception as e:  # noqa: BLE001
                self._log.info("voice failed: %s", e)
                self._voice_task.update(state="error", error=errors.to_dict(e))

        threading.Thread(target=run, daemon=True, name="voice").start()
        return {"ok": True, "key": key}

    def voice_cancel(self) -> bool:
        self._voice_cancel.set()
        return True

    def voice_delete(self, item_id: str, key: str) -> bool:
        it = self._lib.get(item_id)
        if not it or key != Path(key).name:
            return False
        (Path(it["folder"]) / f"voice-{key}.mp3").unlink(missing_ok=True)
        return True

    def voice_export(self, item_id: str, key: str) -> dict:
        it = self._lib.get(item_id)
        if not it or key != Path(key).name:
            return {"ok": False, "error": errors.to_dict(errors.FriendlyError("file_missing"))}
        src = Path(it["folder"]) / f"voice-{key}.mp3"
        if not src.is_file():
            return {"ok": False, "error": errors.to_dict(errors.FriendlyError("file_missing"))}
        out = Path(it["folder"]) / "exports"
        out.mkdir(exist_ok=True)
        dest = out / f"{safe_name(it['title'])}.{key}.mp3"
        shutil.copyfile(src, dest)
        winutil.reveal(dest)
        return {"ok": True, "path": str(dest)}

    def ai_chat_clear(self, item_id: str) -> bool:
        return self._lib.save_ai(item_id, "chat", [])

    # ------------------------------------------------------------ speech models
    def models_status(self) -> list:
        return models.status()

    def model_download(self, quality: str) -> bool:
        return self._downloads.start(quality)

    def model_cancel(self) -> bool:
        self._downloads.cancel()
        return True

    def model_delete(self, quality: str) -> list:
        if quality in models.MODELS:
            transcribe.release()
            models.delete(quality)
        return models.status()

    # ------------------------------------------------------------ updates
    def update_check(self) -> dict:
        return self._do_check()

    def engine_refresh(self) -> dict:
        """Settings > Updates: fetch the newest official downloader (yt-dlp) right now."""
        res = engines.refresh_downloader(self._settings, force=True)
        if res.get("installed"):
            self._ver_cache["yt-dlp"] = engines.version()
        return res

    def update_ack(self) -> bool:
        if self._updater:
            self._updater.ack_reminder()
        return True

    def update_apply(self) -> bool:
        """Install the app update in the background; the interface watches update_task from poll()."""
        if not self._updater or self._upd_task["state"] == "running":
            return False

        def run():
            self._upd_task.update(state="running", name="", done=0, total=0, error=None, result=None)
            try:
                def prog(name, a, b):
                    self._upd_task.update(name=name, done=a, total=b)
                st = self._updater.status()
                if st.get("needs_installer"):
                    path = self._updater.download_installer(prog)
                    self._upd_task.update(state="done", result={"installer": True})
                    self._updater.launch_installer(path)
                    threading.Timer(1.5, lambda: os._exit(0)).start()  # noqa: SLF001
                    return
                res = self._updater.apply("all", prog)
                self._ver_cache["yt-dlp"] = engines.version() if "yt-dlp" in res["installed"] else self._ver_cache["yt-dlp"]
                self._upd_task.update(state="done", result=res)
            except Exception as e:  # noqa: BLE001
                self._log.warning("update failed: %s", e)
                self._upd_task.update(state="error", error=str(e)[:300])

        threading.Thread(target=run, daemon=True, name="update-apply").start()
        return True

    def update_install_file(self, path: str) -> dict:
        if not self._updater:
            return {"ok": False, "error": "Updates are not available in this build."}
        try:
            return {"ok": True, **self._updater.install_offline(Path(path))}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)[:300]}

    def update_pick_file(self) -> str:
        try:
            r = self._dialog("open", file_types=("Zimo Scribe update (*.zimoscribeupdate)", "All files (*.*)"))
            return str(r[0]) if r else ""
        except Exception:  # noqa: BLE001
            return ""

    def restart_app(self) -> bool:
        winutil.restart_self()
        threading.Timer(0.6, lambda: os._exit(0)).start()  # noqa: SLF001
        return True

    def quit_app(self) -> bool:
        self._quitting = True
        try:
            import webview
            webview.windows[0].destroy()
        except Exception:  # noqa: BLE001
            os._exit(0)  # noqa: SLF001
        return True

    # ------------------------------------------------------------ misc
    def open_url(self, url: str) -> bool:
        if isinstance(url, str) and url.startswith("https://"):
            winutil.open_url(url)
            return True
        return False

    def open_logs(self) -> bool:
        winutil.open_path(paths.logs_dir())
        return True

    def diagnostics(self) -> str:
        v = self._versions()
        st = self._update_view()
        lines = [f"Zimo Scribe {__version__} (shell {getattr(zimo_boot, 'SHELL_VERSION', '?')})",
                 f"yt-dlp {v.get('yt-dlp')} | python {platform.python_version()} | {platform.platform()}",
                 f"frozen={paths.is_frozen()} | deno={engines.find_deno() or 'not found'}",
                 f"ffmpeg={engines.ffmpeg_path()}",
                 "models: " + ", ".join(f"{m['key']}={'ready' if m['ready'] else 'missing'}" for m in models.status()),
                 "ai: " + ", ".join(f"{p['id']}={'key' if p['has_key'] else '-'}" for p in self._ai.state()),
                 f"output: {self._lib.root()}",
                 f"update: configured={st.get('configured')} required={st.get('required')} locked={st.get('locked')} "
                 f"error={st.get('error', '')}",
                 f"proxy={'set' if self._settings.get('proxy') else '-'} cookies={self._settings.get('cookies_browser') or '-'}",
                 "", "--- last log lines ---", log.tail(80)]
        return "\n".join(lines)

    def shutdown(self) -> None:
        self._quitting = True
        try:
            self._recorder.stop()
            self._dictation.shutdown()
            if self._phone:
                self._phone.stop()
        except Exception:  # noqa: BLE001
            pass
        self._jobs.cancel_all()
        self._media.stop()
