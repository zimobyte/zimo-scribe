# Roadmap (after the first launch)

Ideas that are deliberately **not** in 1.0 so the first version can be tested and released:

1. **Language info before you download.** After pasting a link, show "Spoken in: English. Captions available in: English, Spanish, German" so people can choose what to receive. It needs one extra request per link and a small panel under the link box. (Today the finished transcript already shows the spoken language, and the Translate tab offers about 100 target languages.)
2. **Automatic "who said what"** (speaker detection): done (offline, 35 MB models; manual labels still work). Next: voice profiles that remember a person across recordings.
3. **More interface languages.** One file per language (see README, "Adding a language").
4. **Code-signing certificate** to remove the Windows SmartScreen warning. Options checked in Nov 2026: *SignPath Foundation* signs open-source projects for free (needs an OSI license, a public repository, automated builds, manual approval per release, a code-signing policy on the download page and "verifiable reputation", so apply after the project has some users); Microsoft *Artifact Signing* costs $9.99/month but accepts only organizations in the USA and Canada for now; a normal paid certificate also works. Until then the README explains "More info > Run anyway" with a picture.
5. **Watch folder:** done in v1.0 (Settings > General). Next step: choose per-folder options (language, quality).
6. **Landing page** (GitHub Pages) reusing the README text and screenshots.
7. **Optional backup download service (opt-in).** A setting where you can point Zimo Scribe to your own small server (or a trusted service) that fetches a video when your PC is blocked by a site. It would always ask first, because the link would be sent to that server.
8. **More site-specific helpers** (for example a gallery-dl style fallback for Instagram and X posts) once they can be tested on real Windows machines.
9. **Subtitle polish:** smarter line breaking per language, and reading-speed checks.

10. **Burn subtitles into a video** (a ready-to-post MP4) with proper right-to-left shaping; needs a bundled font and a test on real Windows.
11. **Command line** (`ZimoScribe.exe transcribe file.mp3 --srt`) for scripts and batch jobs.
12. **Live captions of the microphone** while recording, using the same speech model in short chunks.

## Done in 1.1

* Local AI (Ollama, LM Studio), Arabic-script text tidy-up, subtitle shapes, subtitle import.
* Downloader: nightly yt-dlp as a last source, and a page scan that finds the media address a page plays from (static scan, then a hidden browser window).
* Two-language subtitles, hide private details, audio clips and meeting minutes (all free).

* 1.3: Zimo Scribe is completely free (no paid tier). Dictation in the tray (background, hold to talk, start with Windows), your own word fixes, Parakeet for European languages (beta), clean up and cut by transcript, subtitles on video.

## Next ideas

* Channel / playlist monitor, a macOS and Linux build (the Python code is portable; WebView2, the installer and the Windows-only helpers are not).
