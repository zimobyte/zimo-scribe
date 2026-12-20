"""The work queue: link or file -> transcript (+ optional AI extras), one job at a time."""
from __future__ import annotations

import shutil
import threading
import time
from collections import OrderedDict
from pathlib import Path

from . import ai as ai_mod
from . import engines, errors, log, models, speakers, transcribe
from .errors import Cancelled, FriendlyError
from .languages import name_of
from .library import Library
from .util import platform_of

STEP_WEIGHTS = {"fetch": 8, "transcript": 62, "ai": 15, "audio": 15}


class ModelDownloads:
    """One model download at a time, shared by the first-run wizard, Settings and running jobs."""

    def __init__(self, settings, mirrors_fn=lambda: []):
        self.settings = settings
        self._mirrors = mirrors_fn
        self._lock = threading.Lock()
        self._cancel = threading.Event()
        self.state = {"quality": "", "state": "idle", "pct": 0, "done": 0, "total": 0, "error": None}
        self.rev = 0

    def _set(self, **k):
        self.state.update(k)
        self.rev += 1

    def ensure(self, q: str, progress=None, cancel=None) -> Path:
        if models.is_ready(q):
            return models.model_dir(q)
        with self._lock:
            if models.is_ready(q):
                return models.model_dir(q)
            self._cancel.clear()
            self._set(quality=q, state="running", pct=0, done=0, total=0, error=None)

            class Either:
                def is_set(s):  # noqa: N805
                    return self._cancel.is_set() or (cancel is not None and cancel.is_set())

            def cb(done, total):
                self._set(pct=int(min(99, done * 100 / max(total, 1))), done=done, total=total)
                if progress:
                    progress(done, total)

            try:
                p = models.ensure(q, cb, Either(), self.settings.get("hf_endpoint"), self.settings.get("proxy"),
                                  self._mirrors())
                self._set(state="done", pct=100)
                return p
            except Cancelled:
                self._set(state="idle", pct=0)
                raise
            except Exception as e:  # noqa: BLE001
                self._set(state="error", error=errors.to_dict(e))
                raise

    def start(self, q: str) -> bool:
        if self.state["state"] == "running" or models.is_ready(q):
            return False

        def run():
            try:
                self.ensure(q)
            except Exception as e:  # noqa: BLE001
                log.get().info("background model download ended: %s", e)

        threading.Thread(target=run, daemon=True, name="model-download").start()
        return True

    def cancel(self) -> None:
        self._cancel.set()


class JobManager:
    def __init__(self, settings, library: Library, ai_client, downloads: ModelDownloads, is_locked=lambda: False):
        self.settings = settings
        self.lib = library
        self.ai = ai_client
        self.downloads = downloads
        self.is_locked = is_locked
        self._jobs: "OrderedDict[str, dict]" = OrderedDict()
        self._cancel: dict[str, threading.Event] = {}
        self._cv = threading.Condition()
        self._seq = 0
        self.rev = 0
        self._started = False

    # ----- public -----
    def snapshot(self) -> list[dict]:
        with self._cv:
            return [dict(j, steps=[dict(s) for s in j["steps"]], warnings=list(j["warnings"])) for j in self._jobs.values()]

    def running(self) -> bool:
        with self._cv:
            return any(j["state"] in ("queued", "running") for j in self._jobs.values())

    def _opts(self, o: dict) -> dict:
        s = self.settings
        ex = dict(s.get("extras") or {})
        ex.update({k: bool(v) for k, v in (o.get("extras") or {}).items()})
        return {"lang": o.get("lang") or s.get("default_language") or "auto",
                "quality": o.get("quality") or s.get("quality"), "source": o.get("source") or s.get("source"),
                "keep_audio": bool(o.get("keep_audio", s.get("keep_audio"))), "extras": ex,
                "translate_to": o.get("translate_to", s.get("translate_to")) or "",
                "reply_language": o.get("reply_language", s.get("reply_language")) or "",
                "clean_audio": bool(o.get("clean_audio", s.get("clean_audio", False))),
                "speakers": int(o.get("speakers", s.get("detect_speakers_default", 0)) or 0)}   # 0 = off, 1 = auto, N>=2 = N voices

    def _new(self, kind: str, source: str, title: str, options: dict) -> dict:
        self._seq += 1
        jid = f"j{int(time.time())}{self._seq}"
        opts = self._opts(options)
        steps = [{"id": "fetch", "state": "pending", "pct": 0}, {"id": "transcript", "state": "pending", "pct": 0}]
        if any(opts["extras"].values()) or opts["translate_to"]:
            steps.append({"id": "ai", "state": "pending", "pct": 0})
        if opts["keep_audio"]:
            steps.append({"id": "audio", "state": "pending", "pct": 0})
        job = {"id": jid, "kind": kind, "source": source, "title": title or source, "state": "queued",
               "steps": steps, "pct": 0, "phase": "queued", "message": "Waiting", "detail": "", "eta": None,
               "duration": None, "engine": "", "error": None, "item_id": None, "thumb": "", "ready": False,
               "warnings": [], "options": opts, "platform": platform_of(source) if kind == "url" else "file",
               "created": time.time()}
        self._jobs[jid] = job
        self._cancel[jid] = threading.Event()
        return job

    def enqueue_urls(self, items: list[dict], options: dict) -> list[str]:
        if self.is_locked():
            raise FriendlyError("update_required")
        ids = []
        with self._cv:
            for it in items:
                ids.append(self._new("url", it["url"], it.get("title") or it["url"], options)["id"])
            self._ensure_thread()
            self._touch()
            self._cv.notify_all()
        return ids

    def enqueue_files(self, paths: list[str], options: dict) -> list[str]:
        ids = []
        with self._cv:
            for p in paths:
                ids.append(self._new("file", p, Path(p).stem, options)["id"])
            self._ensure_thread()
            self._touch()
            self._cv.notify_all()
        return ids

    def cancel(self, jid: str) -> None:
        with self._cv:
            j = self._jobs.get(jid)
            if not j:
                return
            self._cancel[jid].set()
            if j["state"] == "queued":
                j["state"], j["message"], j["phase"] = "cancelled", "Cancelled", "cancelled"
            self._touch()

    def cancel_all(self) -> None:
        for jid in list(self._jobs):
            self.cancel(jid)

    def remove(self, jid: str) -> None:
        with self._cv:
            j = self._jobs.get(jid)
            if j and j["state"] not in ("running",):
                self._jobs.pop(jid, None)
                self._cancel.pop(jid, None)
                self._touch()

    def clear_finished(self) -> None:
        with self._cv:
            for jid in [k for k, j in self._jobs.items() if j["state"] in ("done", "error", "cancelled")]:
                self._jobs.pop(jid)
                self._cancel.pop(jid, None)
            self._touch()

    def retry(self, jid: str) -> None:
        if self.is_locked() and self._jobs.get(jid, {}).get("kind") == "url":
            raise FriendlyError("update_required")
        with self._cv:
            j = self._jobs.get(jid)
            if not j or j["state"] in ("running", "queued", "done"):
                return
            self._cancel[jid] = threading.Event()
            j.update(state="queued", error=None, pct=0, phase="queued", message="Waiting", warnings=[], ready=False,
                     item_id=None)
            for s in j["steps"]:
                s.update(state="pending", pct=0)
            self._touch()
            self._ensure_thread()
            self._cv.notify_all()

    # ----- internals -----
    MAX_FINISHED = 50

    def _touch(self) -> None:
        self.rev += 1

    def _trim_finished(self) -> None:
        """Keep the list short on a machine that stays on for weeks (caller holds the lock). Oldest finished go first."""
        done = [(j.get("finished") or j.get("created") or 0, k) for k, j in self._jobs.items()
                if j["state"] in ("done", "error", "cancelled")]
        if len(done) > self.MAX_FINISHED:
            for _, k in sorted(done)[:len(done) - self.MAX_FINISHED]:
                self._jobs.pop(k, None)
                self._cancel.pop(k, None)

    def _ensure_thread(self) -> None:
        if not self._started:
            self._started = True
            threading.Thread(target=self._loop, daemon=True, name="job-worker").start()

    def _loop(self) -> None:
        while True:
            with self._cv:
                job = None
                while job is None:
                    job = next((j for j in self._jobs.values() if j["state"] == "queued"), None)
                    if job is None:
                        self._cv.wait(timeout=30)
                        if not any(j["state"] == "running" for j in self._jobs.values()):
                            transcribe.release()
                job["state"], job["started"] = "running", time.time()
                self._touch()
            try:
                self._process(job)
                with self._cv:
                    job["state"], job["pct"], job["phase"], job["message"] = "done", 100, "done", "Done"
                    for s in job["steps"]:
                        s.update(state="done" if s["state"] != "skipped" else "skipped", pct=100)
                self._announce(job, True)
            except Cancelled:
                with self._cv:
                    job.update(state="cancelled", phase="cancelled", message="Cancelled")
            except Exception as e:  # noqa: BLE001
                log.get().error("job %s failed: %s", job["id"], e, exc_info=True)
                with self._cv:
                    job.update(state="error", phase="error", message=errors.to_dict(e)["title"], error=errors.to_dict(e))
                self._announce(job, False)
            finally:
                with self._cv:
                    job["finished"] = time.time()
                    self._trim_finished()
                    self._touch()

    def _announce(self, job, ok: bool) -> None:
        """Tell the app a job ended (it flashes the taskbar if the window is in the background)."""
        cb = getattr(self, "on_finished", None)
        if cb:
            try:
                cb({"id": job.get("id"), "title": job.get("title", ""), "item_id": job.get("item_id")}, ok)
            except Exception as e:  # noqa: BLE001
                log.get().info("finish hook failed: %s", e)

    # progress helpers ---------------------------------------------------
    def _step(self, job, sid: str, frac: float = 0.0, phase: str = "", message: str = "", detail: str = None):
        with self._cv:
            order = [s["id"] for s in job["steps"]]
            for s in job["steps"]:
                if order.index(s["id"]) < order.index(sid) and s["state"] in ("pending", "active"):
                    s.update(state="done", pct=100)
                if s["id"] == sid:
                    s.update(state="active", pct=int(max(0, min(1, frac)) * 100))
            total = sum(STEP_WEIGHTS[s["id"]] for s in job["steps"])
            got = sum(STEP_WEIGHTS[s["id"]] * (1 if s["state"] in ("done", "skipped") else s["pct"] / 100)
                      for s in job["steps"])
            job["pct"] = int(min(99, got * 100 / total))
            if phase:
                job["phase"] = phase
            if message:
                job["message"] = message
            if detail is not None:
                job["detail"] = detail
            self._touch()

    def _skip(self, job, sid: str) -> None:
        with self._cv:
            for s in job["steps"]:
                if s["id"] == sid:
                    s.update(state="skipped", pct=100)

    def _set(self, job, **kw) -> None:
        with self._cv:
            job.update(kw)
            self._touch()

    # the pipeline -------------------------------------------------------
    def _process(self, job: dict) -> None:
        cancel = self._cancel[job["id"]]
        o, s = job["options"], self.settings
        lang = o["lang"]
        folder: Path | None = None
        keep = None
        try:
            info: dict = {}
            engine_name = None
            if job["kind"] == "file":
                src = Path(job["source"])
                if not src.is_file():
                    raise FriendlyError("file_missing", str(src))
                self._skip(job, "fetch")
                folder = self.lib.new_folder(src.stem, str(src))
                title = src.stem
                meta = {"title": title, "source": str(src), "source_type": "file", "platform": "file"}
            else:
                url = job["source"]
                self._step(job, "fetch", 0.1, "contacting", "Contacting the site")

                def say(name, i, n):
                    self._step(job, "fetch", 0.1 + 0.8 * (i / max(n, 1)), "engine" if i <= 1 else "engine_retry",
                               f"Trying {name}", f"{name} ({i}/{n})" if n else name)

                info, eng = engines.extract_info(url, s, say, cancel)
                engine_name = eng["name"]
                title = info.get("title") or job["title"]
                self._set(job, title=title, duration=info.get("duration"), engine=engine_name)
                folder = self.lib.new_folder(title, url)
                meta = {"title": title, "source": url, "url": info.get("webpage_url") or url, "source_type": "url",
                        "platform": platform_of(url), "uploader": info.get("uploader") or info.get("channel") or "",
                        "duration": info.get("duration") or 0}
                thumb = engines.download_thumbnail(info, folder, s)
                if thumb:
                    meta["thumbnail"] = thumb
                    self._set(job, thumb=thumb)
            self._set(job, item_id=folder.name)
            self._step(job, "fetch", 1.0)

            segs, method, det_lang, duration = self._transcript(job, info, folder, lang, engine_name, cancel)
            meta.update({"language": det_lang or (lang if lang != "auto" else ""), "method": method,
                         "quality": o["quality"] if method == "whisper" else "", "duration": duration or meta.get("duration", 0)})
            self.lib.write_transcript(folder, meta, segs, job.get("_speakers") or None)
            keep = True
            self._set(job, ready=True)

            # creator chapters (free, no AI needed)
            creator = [{"t": int(c.get("start_time", 0)), "title": str(c.get("title", ""))[:80]}
                       for c in (info.get("chapters") or []) if c.get("title")]
            if creator:
                self.lib.save_ai(folder.name, "chapters", creator)

            self._ai_extras(job, folder, segs, meta, bool(creator), cancel)

            # audio for the player
            if "audio" in [x["id"] for x in job["steps"]]:
                self._audio(job, folder, info, engine_name, cancel)
        finally:
            if folder is not None:
                shutil.rmtree(folder / "_work", ignore_errors=True)
                if not keep and not (folder / "segments.json").exists():
                    shutil.rmtree(folder, ignore_errors=True)
                    self._set(job, item_id=None)

    def _transcript(self, job, info, folder: Path, lang: str, engine_name, cancel):
        o, s = job["options"], self.settings
        self._step(job, "transcript", 0.0, "preparing", "Preparing")
        # 1) captions first (instant)
        if job["kind"] == "url" and o["source"] in ("smart", "captions"):
            pick = engines.pick_caption(info, lang, allow_auto=(o["source"] == "captions"))
            if pick:
                key, kind = pick
                self._step(job, "transcript", 0.3, "captions", "Reading the video's captions", key)
                try:
                    segs = engines.fetch_captions(job["source"], key, kind, folder / "_work", s, engine_name, None, cancel)
                    code = key.split("-")[0]
                    return segs, ("captions" if kind == "manual" else "captions-auto"), code, info.get("duration") or segs[-1]["end"]
                except Cancelled:
                    raise
                except Exception as e:  # noqa: BLE001
                    log.get().info("captions unusable, falling back to speech recognition: %s", e)
        # 2) speech recognition
        if job["kind"] == "url":
            def prog_dl(p, eta):
                self._step(job, "transcript", 0.25 * p, "downloading_audio", "Downloading audio",
                           f"{int(p * 100)}%")

            def say(name, i, n):
                self._step(job, "transcript", 0.0, "engine", f"Downloading with {name}", f"{name} ({i}/{n})" if n else name)

            audio = engines.download_audio(job["source"], folder / "_work", s, engine_name, prog_dl, say, cancel)
        else:
            audio = Path(job["source"])
        q = models.pick_engine(o["quality"], lang, str(s.get("persian_engine") or "nava"), str(s.get("european_engine") or "parakeet"))
        if not models.is_ready(q):
            def prog_m(done, total):
                self._step(job, "transcript", 0.25 + 0.10 * min(1, done / max(total, 1)), "downloading_model",
                           "Downloading the speech model (one time)",
                           f"{done // 1_000_000} / {total // 1_000_000} MB")
            self._step(job, "transcript", 0.25, "downloading_model", "Downloading the speech model (one time)")
            self.downloads.ensure(q, prog_m, cancel)
        self._step(job, "transcript", 0.35, "loading_model", "Loading the speech model")
        t0 = time.time()

        def prog_t(pos, dur):
            frac = min(1.0, pos / dur) if dur else 0
            eta = None
            if frac > 0.03:
                eta = int((time.time() - t0) * (1 - frac) / frac)
            self._step(job, "transcript", 0.35 + 0.65 * frac, "transcribing", "Transcribing", f"{int(frac * 100)}%")
            self._set(job, eta=eta)

        def live(d):
            tail = job.setdefault("_tail", [])
            tail.append(d["text"])
            del tail[:-3]
            job["preview"] = " ".join(tail)[-320:]

        def transcribe_with(qq):
            return transcribe.run(audio, models.model_dir(qq), lang, qq, prog_t, cancel, vocab=str(s.get("vocab") or ""),
                                  device=str(s.get("device") or "auto"), words=bool(s.get("word_timing", True)),
                                  clean_audio=bool(o.get("clean_audio", s.get("clean_audio", False))), on_segment=live,
                                  chunked=(qq == "nava"), cpu_use=str(s.get("cpu_use") or "balanced"),
                                  engine="parakeet" if qq == "parakeet" else "")

        try:
            segs, info2 = transcribe_with(q)
        except Cancelled:
            raise
        except Exception as e:  # noqa: BLE001
            if q != "parakeet" or (isinstance(e, FriendlyError) and e.code == "no_audio"):
                raise
            log.get().warning("Parakeet failed (%s: %s); using Whisper instead", type(e).__name__, e)   # beta engine: never leave a job stuck
            q = o["quality"]
            if not models.is_ready(q):
                self._step(job, "transcript", 0.25, "downloading_model", "Downloading the speech model (one time)")
                self.downloads.ensure(q, lambda done, total: None, cancel)
            segs, info2 = transcribe_with(q)
        job["preview"] = ""
        if info2.get("device") == "cuda":
            job["device"] = "cuda"
        self._set(job, eta=None)
        if o.get("speakers"):
            segs = self._label_speakers(job, audio, segs, int(o["speakers"]) if int(o["speakers"]) > 1 else 0, cancel)
        # keep the downloaded audio for the player
        if job["kind"] == "url" and job["options"]["keep_audio"]:
            try:
                dest = folder / "audio.mp3"
                if audio.suffix.lower() == ".mp3":
                    shutil.move(str(audio), dest)
                else:
                    transcribe.convert_to_mp3(audio, dest, int(s.get("audio_kbps") or 64), cancel)
                self._skip(job, "audio")
            except Cancelled:
                raise
            except Exception as e:  # noqa: BLE001
                log.get().info("could not keep audio: %s", e)
        return segs, "whisper", info2.get("language", ""), info2.get("duration") or segs[-1]["end"]

    def _label_speakers(self, job, audio: Path, segs, n: int, cancel):
        """Optional step: who is speaking. Any failure only means 'no labels': the transcript itself is never lost."""
        s = self.settings
        try:
            self._step(job, "transcript", 0.97, "speakers", "Finding out who is speaking")
            speakers.ensure(lambda d, t: None, cancel, s.get("hf_endpoint"), s.get("proxy"), self.downloads._mirrors())  # noqa: SLF001
            turns = speakers.diarize(audio, n, lambda f: None, cancel)
            out, count = speakers.assign(segs, turns)
            if count:
                job["_speakers"] = speakers.names(count, str(s.get("speaker_prefix") or "Speaker"))
                return out
        except Cancelled:
            raise
        except Exception as e:  # noqa: BLE001
            log.get().warning("speaker detection skipped: %s", e)
            job["speaker_note"] = errors.to_dict(e)["code"]
        return segs

    def _ai_extras(self, job, folder: Path, segs, meta: dict, have_creator_chapters: bool, cancel) -> None:
        o = job["options"]
        ex = o["extras"]
        tasks = [k for k in ("summary", "simple", "points") if ex.get(k)]
        if ex.get("chapters") and not have_creator_chapters:
            tasks.append("chapters")
        if o["translate_to"]:
            tasks.append("translate")
        if not tasks:
            self._skip(job, "ai")
            return
        if not self.ai.any_key():
            job["warnings"].append(errors.to_dict(FriendlyError("ai_no_key")))
            self._skip(job, "ai")
            return
        item_id, rl = folder.name, o["reply_language"]
        for i, t in enumerate(tasks):
            if cancel.is_set():
                raise Cancelled()
            self._step(job, "ai", i / len(tasks), t if t != "translate" else "translating", f"Writing {t}")
            try:
                if t == "summary":
                    self.lib.save_ai(item_id, t, ai_mod.summary(self.ai, segs, rl))
                elif t == "simple":
                    self.lib.save_ai(item_id, t, ai_mod.simple(self.ai, segs, rl))
                elif t == "points":
                    self.lib.save_ai(item_id, t, ai_mod.points(self.ai, segs, rl))
                elif t == "chapters":
                    self.lib.save_ai(item_id, t, ai_mod.chapters(self.ai, segs, rl, meta.get("duration") or 0))
                elif t == "translate":
                    code = o["translate_to"]
                    out = ai_mod.translate(self.ai, segs, code, name_of(meta.get("language", "")), meta.get("title", ""))
                    self.lib.save_ai(item_id, f"translation:{code}", out)
            except Cancelled:
                raise
            except Exception as e:  # noqa: BLE001
                d = errors.to_dict(e)
                d["task"] = t
                with self._cv:
                    job["warnings"].append(d)
                log.get().info("AI task %s failed: %s", t, e)
                if d["code"] in ("ai_no_key", "ai_auth", "ai_quota"):
                    break
        self._step(job, "ai", 1.0)

    def _audio(self, job, folder: Path, info, engine_name, cancel) -> None:
        s = self.settings
        sid = next((x for x in job["steps"] if x["id"] == "audio"), None)
        if sid and sid["state"] == "skipped":
            return
        if (folder / "audio.mp3").exists():
            self._skip(job, "audio")
            return
        self._step(job, "audio", 0.0, "saving_audio", "Saving audio for the player")
        try:
            if job["kind"] == "url":
                def prog(p, eta):
                    self._step(job, "audio", p, "saving_audio", "Saving audio for the player", f"{int(p * 100)}%")
                a = engines.download_audio(job["source"], folder / "_work", s, engine_name, prog, None, cancel)
                dest = folder / "audio.mp3"
                if a.suffix.lower() == ".mp3":
                    shutil.move(str(a), dest)
                else:
                    transcribe.convert_to_mp3(a, dest, int(s.get("audio_kbps") or 64), cancel)
            else:
                self._step(job, "audio", 0.3, "converting", "Preparing audio for the player")
                transcribe.convert_to_mp3(Path(job["source"]), folder / "audio.mp3", int(s.get("audio_kbps") or 64), cancel)
        except Cancelled:
            raise
        except Exception as e:  # noqa: BLE001
            d = errors.to_dict(e)
            d["task"] = "audio"
            job["warnings"].append(d)
            log.get().info("audio step failed (non-fatal): %s", e)
            self._skip(job, "audio")
