"""Turns raw exceptions into short messages a normal person can act on.

The UI translates by `code` (keys err.<code>.title / why / fix); the English text here is the fallback.
"""
from __future__ import annotations


class Cancelled(Exception):
    """Raised inside a running job when the user presses Cancel."""


class FriendlyError(Exception):
    def __init__(self, code: str, message: str = "", *, details: str = ""):
        super().__init__(message or code)
        self.code = code
        self.details = details or message


CATALOG: dict[str, dict] = {
    "network": dict(title="Can't reach the internet", why="The connection failed or timed out.",
                    fix="Check your connection or VPN. If you use a proxy, set it in Settings > Network.",
                    actions=["retry", "settings:network"]),
    "yt_bot": dict(title="YouTube wants to check you're human",
                   why="YouTube blocked the request, which often happens on VPNs or shared networks.",
                   fix="In Settings > Network choose 'Use my browser sign-in' (Firefox works best), then retry.",
                   actions=["settings:network", "retry"]),
    "yt_private": dict(title="This video is private", why="Only the owner can watch it.",
                       fix="Sign in with your browser in Settings > Network if you have access.",
                       actions=["settings:network"], permanent=True),
    "yt_unavailable": dict(title="This video isn't available", why="It was removed, or the link is wrong.",
                           fix="Open the link in your browser to check it still plays.", actions=[], permanent=True),
    "yt_age": dict(title="This video is age-restricted", why="The site needs a signed-in adult account.",
                   fix="Use 'Use my browser sign-in' in Settings > Network.", actions=["settings:network"],
                   permanent=True),
    "signin": dict(title="This post needs a login", why="Instagram and some sites hide posts from visitors.",
                   fix="In Settings > Network choose 'Use my browser sign-in', then retry.",
                   actions=["settings:network", "retry"]),
    "ratelimit": dict(title="Too many requests", why="The site asked us to slow down.",
                      fix="Wait a few minutes and retry. Switching network or using a browser sign-in can help.",
                      actions=["retry"]),
    "geo": dict(title="Not available in your region", why="The video is blocked in your country.",
                fix="Try a VPN or proxy, then set it in Settings > Network.", actions=["settings:network"]),
    "forbidden": dict(title="The site refused the download", why="It blocked our request (HTTP 403).",
                      fix="Check for an update: download fixes usually arrive within hours.",
                      actions=["updates", "retry"]),
    "unsupported_url": dict(title="That link isn't supported", why="We couldn't find a video or audio on that page.",
                            fix="Paste the direct link to the video, not a search or profile page.", actions=[],
                            permanent=True),
    "engines_failed": dict(title="All download engines failed",
                           why="The site probably changed something and the downloader needs an update.",
                           fix="Press 'Check for updates'. Fixes are usually published within hours.",
                           actions=["updates", "retry", "details"]),
    "disk_full": dict(title="Your disk is full", why="There isn't enough free space to save the files.",
                      fix="Free some space or choose another output folder in Settings > General.",
                      actions=["settings:general"], permanent=True),
    "no_lan": dict(title="No Wi-Fi or network found", why="This PC isn't connected to a network, so a phone can't reach it.",
                   fix="Connect to the same Wi-Fi your phone uses, then try again.", actions=["retry"]),
    "no_audio": dict(title="No audio found", why="The file or video has no audio track we can read.",
                     fix="Try another file, or open it in a player to check it has sound.", actions=[],
                     permanent=True),
    "ffmpeg": dict(title="Audio tool missing", why="The built-in audio converter could not start.",
                   fix="Reinstall Zimo Scribe. Antivirus may have quarantined it.", actions=["details"]),
    "model_download": dict(title="Couldn't download the speech model",
                           why="The model host may be blocked or the connection dropped.",
                           fix="Retry, set a proxy, or choose a model mirror in Settings > Transcription.",
                           actions=["settings:transcription", "retry"]),
    "model_load": dict(title="The speech model won't start",
                       why="The model files may be damaged or the PC is low on memory.",
                       fix="Delete the model in Settings > Transcription and download it again, or pick a smaller one.",
                       actions=["settings:transcription", "details"]),
    "oom": dict(title="Not enough memory", why="This quality level needs more RAM than is free.",
                fix="Close other apps or choose 'Fast' or 'Balanced' quality.", actions=["retry"]),
    "ai_no_key": dict(title="AI needs a free key", why="Summaries and rewrites use an AI provider you choose.",
                      fix="Add a key in Settings > AI. Google Gemini has a free tier and takes one minute.",
                      actions=["settings:ai"]),
    "ai_auth": dict(title="The AI key was rejected", why="The provider says the key is wrong or expired.",
                    fix="Paste the key again in Settings > AI and press Test.", actions=["settings:ai"]),
    "ai_quota": dict(title="AI limit reached", why="The free quota is used up for now.",
                     fix="Wait a bit, or add a second provider in Settings > AI. We switch automatically.",
                     actions=["settings:ai"]),
    "ai_model": dict(title="AI model not found", why="The provider doesn't offer that model name any more.",
                     fix="Pick another model in Settings > AI.", actions=["settings:ai"]),
    "speakers_download": dict(title="Couldn't download the speaker models",
                              why="The two small voice models (about 35 MB) could not be downloaded.",
                              fix="Check your connection or VPN (or the download address in Settings > Network) and retry.",
                              actions=["settings:network", "retry", "details"]),
    "speakers_engine": dict(title="Speaker detection isn't available here",
                            why="The voice analysis part could not start on this computer.",
                            fix="Update Zimo Scribe, then retry. You can still label speakers by hand.", actions=["updates", "details"]),
    "speakers_audio": dict(title="There is no audio saved for this transcript",
                           why="Speaker detection listens to the audio, and this item was saved without it.",
                           fix="Turn on 'Keep the audio' in Settings, then transcribe it again.", actions=[], permanent=True),
    "ai_busy": dict(title="The AI service is busy", why="The provider's free servers are overloaded right now. This is on their side, not yours.",
                    fix="Try again in a few minutes. Adding a second free provider in Settings > AI (Mistral or OpenRouter) lets Zimo Scribe switch automatically.",
                    actions=["settings:ai", "retry", "details"]),
    "ai_failed": dict(title="The AI request failed", why="The provider didn't answer correctly.",
                      fix="Press Test in Settings > AI, or try again in a minute.",
                      actions=["settings:ai", "retry", "details"]),
    "update_required": dict(title="Update needed to download",
                            why="This version is too old to download from video sites reliably.",
                            fix="Install the update. Your files, editor and library keep working.",
                            actions=["updates"], permanent=True),
    "clip_failed": dict(title="The clip could not be saved", why="The audio of this transcript is missing or the part is invalid.",
                        fix="Turn on 'Keep audio' in Settings, transcribe again, then pick the lines.", actions=["details"],
                        permanent=True),
    "cut_failed": dict(title="The edited file could not be saved", why="The recording is missing, nothing was left to keep, or the file could not be written.",
                       fix="Check that 'Keep audio' is on (or choose the video), then try again.", actions=["details"], permanent=True),
    "burn_failed": dict(title="The video with captions could not be saved", why="The video could not be read, or this copy of Zimo Scribe cannot draw captions.",
                        fix="Try an .mp4 file. If it keeps failing, export the SRT file and add it in your video editor.", actions=["details"],
                        permanent=True),
    "subtitle_import": dict(title="That subtitle file can't be read", why="It is not a normal SRT or VTT file, or it is empty.",
                            fix="Open it in Notepad to check it has times like 00:00:01,000 --> 00:00:03,000.", actions=[],
                            permanent=True),
    "file_missing": dict(title="File not found", why="The file was moved or deleted.",
                         fix="Pick the file again.", actions=[], permanent=True),
    "cancelled": dict(title="Cancelled", why="You stopped this job.", fix="", actions=["retry"], permanent=True),
    "unknown": dict(title="Something went wrong", why="An unexpected error happened.",
                    fix="Press Copy details and send it to support. Retrying often works.",
                    actions=["retry", "details"]),
}

_RULES: list[tuple[tuple[str, ...], str]] = [
    (("not a bot", "sign in to confirm"), "yt_bot"),
    (("private video",), "yt_private"),
    (("confirm your age", "age-restricted", "age restricted", "inappropriate for some users"), "yt_age"),
    (("video unavailable", "this video is not available", "has been removed", "no longer available",
      "video has been removed", "this video is unavailable", "does not exist"), "yt_unavailable"),
    (("login required", "log in", "login or signup", "rate-limit reached or login", "requires login",
      "empty media response", "cookies"), "signin"),
    (("http error 429", "too many requests"), "ratelimit"),
    (("not available in your country", "geo restrict", "geo-restrict", "blocked it in your country",
      "geographic"), "geo"),
    (("http error 403", "forbidden"), "forbidden"),
    (("unsupported url", "no video formats", "no video could be found", "unable to extract"), "unsupported_url"),
    (("no space left", "disk full", "errno 28"), "disk_full"),
    (("does not contain any stream", "no audio", "stream map"), "no_audio"),
    (("getaddrinfo", "name or service not known", "timed out", "timeout", "connection reset", "connection refused",
      "connection aborted", "network is unreachable", "temporary failure in name resolution", "ssl",
      "remote end closed", "urlopen error", "max retries exceeded", "proxyerror"), "network"),
]


def classify_code(exc: BaseException) -> str:
    if isinstance(exc, FriendlyError):
        return exc.code
    if isinstance(exc, Cancelled):
        return "cancelled"
    if isinstance(exc, MemoryError):
        return "oom"
    if isinstance(exc, FileNotFoundError):
        return "file_missing"
    if isinstance(exc, OSError) and getattr(exc, "errno", None) == 28:
        return "disk_full"
    low = str(exc).lower()
    for needles, code in _RULES:
        if any(n in low for n in needles):
            return code
    return "unknown"


def to_dict(exc: BaseException) -> dict:
    code = classify_code(exc)
    entry = CATALOG.get(code, CATALOG["unknown"])
    if isinstance(exc, FriendlyError):
        details = exc.details or str(exc)
    else:
        details = f"{type(exc).__name__}: {exc}"
    return {"code": code, "title": entry["title"], "why": entry["why"], "fix": entry["fix"],
            "actions": list(entry["actions"]), "permanent": bool(entry.get("permanent")),
            "details": details[:2000]}
