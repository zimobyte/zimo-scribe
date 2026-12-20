<!-- This file is generated from tools/guide/readme.template.md by: node tools/guide/build.js --docs-only. Edit the template, not README.md. -->
<p align="center"><img src="assets/icon.svg" width="110" alt="Zimo Scribe logo: free video to text transcriber for Windows"></p>

<h1 align="center">Zimo Scribe</h1>

<p align="center"><b>Free video to text for YouTube, Instagram, TikTok and X.</b><br>
Offline Whisper speech recognition, subtitles (SRT, VTT), AI summary and translation. No account. No upload. No paid tier.</p>

<p align="center">
  <a href="https://github.com/zimobyte/zimo-scribe/releases/latest/download/ZimoScribe-Setup.exe"><img alt="Download for Windows" src="https://img.shields.io/badge/%E2%AC%87%20%20Download%20for%20Windows-installer%20.exe-7c3aed?style=for-the-badge&labelColor=4f46e5"></a>
  <a href="https://github.com/zimobyte/zimo-scribe/releases/latest"><img alt="All downloads and portable zip" src="https://img.shields.io/badge/Portable%20zip%20%26%20all%20versions-releases-0891b2?style=for-the-badge"></a>
</p>

<p align="center">
  <a href="https://github.com/zimobyte/zimo-scribe/releases/latest"><img alt="Latest version" src="https://img.shields.io/github/v/release/zimobyte/zimo-scribe?style=flat-square&color=7c3aed&label=version"></a>
  <a href="https://github.com/zimobyte/zimo-scribe/releases"><img alt="Downloads" src="https://img.shields.io/github/downloads/zimobyte/zimo-scribe/total?style=flat-square&color=0891b2&label=downloads"></a>
  <a href="https://github.com/zimobyte/zimo-scribe/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/zimobyte/zimo-scribe?style=flat-square&color=eab308"></a>
  <img alt="Windows 10 and 11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078d4?style=flat-square&logo=windows&logoColor=white">
  <img alt="100% free, no account, works offline" src="https://img.shields.io/badge/100%25%20free-no%20account%20%C2%B7%20offline-22c55e?style=flat-square">
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-22c55e?style=flat-square"></a>
</p>

<p align="center">
  <a href="#download-and-install"><b>Install</b></a> ·
  <a href="#how-to-transcribe-a-youtube-video-to-text-in-3-steps"><b>3 steps</b></a> ·
  <a href="#screenshot-tour-every-screen-explained"><b>Screenshots</b></a> ·
  <a href="#frequently-asked-questions"><b>FAQ</b></a> ·
  <a href="https://github.com/zimobyte/zimo-scribe/issues"><b>Report a problem</b></a>
</p>

**Zimo Scribe is a free Windows app that turns a video link into text.** Paste a YouTube, Instagram, TikTok or X (Twitter) link,
or drop any audio or video file, and get a clean transcript with timestamps, subtitles (SRT, VTT), a summary, key points,
chapters and translations. Speech recognition runs **on your own PC** with OpenAI Whisper (via faster-whisper), so your videos are
not uploaded anywhere and you do not need an account. Every feature is free.

<p align="center"><img src="docs/screens/home-1.png" alt="Zimo Scribe home screen: paste a video link and get the transcript" width="860"></p>

**Contents:**
[What it does](#what-it-does) ·
[How to transcribe a YouTube video in 3 steps](#how-to-transcribe-a-youtube-video-to-text-in-3-steps) ·
[Screenshot tour](#screenshot-tour-every-screen-explained) ·
[Why Zimo Scribe](#why-zimo-scribe) ·
[FAQ](#frequently-asked-questions) ·
[Other languages](#zimo-scribe-in-other-languages-video-to-text) ·
[Install](#download-and-install) ·
[Build from source](#build-from-source) ·
[License](#license)

## What it does

| Need | How Zimo Scribe handles it |
|---|---|
| **YouTube video to text** | Uses the creator's captions when they exist (text in seconds). If there are none, it listens to the audio itself with offline Whisper speech-to-text. Playlists are supported. |
| **Instagram Reel, TikTok and X video transcript** | Paste the link. If a site asks for a sign-in, a clear message explains the fix. |
| **Audio or video file to text** | Open a file or drag it onto the window: common video and audio formats such as MP4, MP3, WAV and M4A. |
| **Record a microphone or what the PC plays** | One button records any input Windows offers (a microphone, or "Stereo Mix" when the sound card has it) and sends the recording to transcription. The file is saved safely while recording. |
| **Send audio or video from your phone** | Scan a QR code, record a voice note or pick a video on the phone, and it lands in the queue over your own Wi-Fi. Nothing goes through the internet. |
| **Who is speaking (speaker diarization)** | Finds the voices and labels every line, even when two people talk inside one sentence. Works offline; the first use downloads a small 35 MB voice model. |
| **Word-level timing and review mode** | Every word has its own time: Ctrl+click a word to jump to it, watch the spoken word light up while playing, and step through the words the model was unsure about with F8. |
| **NVIDIA graphics card support** | Faster transcription on an NVIDIA GPU (CUDA 12). If the card cannot be used, Zimo Scribe quietly falls back to the processor. |
| **Clean audio first** | Optional noise and volume clean-up before recognition for poor recordings. |
| **Live text while it works** | Watch the transcript appear line by line during transcription. |
| **Right-click in Explorer** | "Transcribe with Zimo Scribe" on any audio or video file (optional during setup). |
| **Subtitles and captions** | Export SRT and VTT subtitle files, with timestamps. |
| **Editable transcript with player** | Click a line to jump to that moment. Find and replace, undo and redo, split and merge lines, speaker labels, autosave. |
| **AI summary, key points, chapters** | Optional. Uses your own free API key (Google Gemini by default; other providers can be added as a fallback). |
| **Translate a video transcript** | Natural, human-sounding translation into about 100 languages, line by line so the timing stays. The prompt asks for how a native speaker would say it, adds the video title as context and keeps names and terms consistent. |
| **Listen: natural voice audio** | Turn the transcript, a translation or the summary into an MP3 read by a natural, human-sounding AI voice (six voices, uses your free Gemini key). |
| **Repurpose a video** | Turn a transcript into a social caption, thread, blog post, show notes, quiz or short script. |
| **Ask the video** | Ask questions about the transcript and get answers with timestamps you can click. |
| **AI on your own PC (Ollama, LM Studio)** | Press "Find on this PC": summaries, translation and rewrites run with a local model, free, private and without internet. No key needed. |
| **Arabic-script text tidy-up** | Normalises Arabic letters, spacing, punctuation and digits for right-to-left languages, offline. |
| **Subtitle shapes** | Standard (2 lines), short one-line subtitles for vertical social videos, or wide. |
| **Open an existing subtitle file** | Import an SRT or VTT file to edit it, translate it, summarise it or export it again. |
| **Self-healing downloader** | If a site changes, Zimo Scribe tries several YouTube clients, the newest official yt-dlp (also the nightly channel) and finally reads the media address the page itself plays from. |
| **Two-language subtitles** | Original and translation together in one SRT or VTT file. |
| **Hide private details** | Blank out e-mails, phone numbers, bank cards, IBANs, links and names you list before you share a transcript. |
| **Audio clips** | Right-click lines and save that part as its own MP3. |
| **Clean up and cut** | Shorten long pauses, remove "um" and "uh", or cut chosen lines out of the audio (or the original video), straight from the transcript. |
| **Subtitles on video** | Draw the subtitles onto the picture of a video, for places where viewers cannot switch subtitles on. |
| **Meeting minutes** | Decisions and action items from a recording. |
| **Dictation anywhere** | Press a shortcut in any Windows program, speak, press it again: the words are typed where your cursor is. Offline, with the same speech models. |
| **Hold to talk** | Dictation can work like a walkie-talkie: hold the shortcut while you speak, let go to write. |
| **Runs in the tray** | Closing the window keeps Zimo Scribe next to the clock so dictation and the watch folder keep working; it can also start quietly with Windows. |
| **Your own word fixes** | A list of "what is heard => what to write" for names and brands, plus automatic removal of "uh" and "hmm", offline and free. |
| **Faster European languages (beta)** | Optional NVIDIA Parakeet model for 25 European languages, much faster than Whisper on a normal PC; Whisper takes over if anything goes wrong. |
| **AI-tidy dictation** | Punctuation added and filler words removed by your own AI before the text is typed. |
| **Light on your PC** | Choose Gentle, Balanced or Maximum computer load; speech recognition runs at lower priority so other programs stay smooth, animations pause when the window is hidden, and old temporary files are cleaned up automatically. |
| **Export formats** | TXT, Word (.docx), Markdown, HTML page, CSV spreadsheet, SRT, VTT, JSON, plus an MP3 of the audio. |
| **Your own word list** | Add names, brands and technical terms in Settings so the speech model spells them correctly. |
| **Whole folders** | Pick a folder and Zimo Scribe queues every audio and video file inside it. |
| **Watch folder** | Switch it on and every new audio or video file that lands in a folder is transcribed automatically (files already there are left alone). |
| **Starred library and bulk export** | Star your favourites, filter them, and export a whole list as one ZIP in any format. |
| **Offline clean-up** | One click removes filler sounds (um, uh, euh, äh) and accidental repeats without any AI or internet. |
| **Ready alert** | The taskbar flashes and a soft sound plays when a transcript finishes while you are in another window. |
| **Searchable library** | Every transcript is stored on your PC and searchable, including the words that were spoken. |
| **Private by design** | Local speech recognition. API keys are kept in the Windows credential store. No account and no tracking of your videos. |
| **Downloads that fix themselves** | Several download methods are tried one after another. If every method fails because a site changed, Zimo Scribe fetches the newest official downloader (yt-dlp) from PyPI or GitHub, checks the file's checksum and tries again. A direct audio or video file link works too. |
| **Automatic updates** | Signed updates keep the video-site downloader working when sites change. |

## How to transcribe a YouTube video to text in 3 steps

1. **Copy the video link** from your browser (YouTube, Instagram, TikTok or X).
2. **Paste it into Zimo Scribe** and press **Get transcript**. (You can also press Ctrl+V anywhere on the home screen.)
3. **Read, edit and export.** Click any line to jump to that moment, fix a word, then export Word, SRT, VTT, Markdown or plain text.

The first time you transcribe audio that has no captions, Zimo Scribe downloads a speech model once (145 MB to 1.6 GB, you choose).
After that it works offline.

## Screenshot tour: every screen explained

Every picture below is the real interface. Numbered yellow arrows point to the part that is explained right under the picture.
{{TOUR}}

## Why Zimo Scribe

* **Free and private.** No account, no upload of your videos, no watermark, no minute limits.
* **Fast when it can be.** Captions are used first, so many YouTube videos are done in seconds.
* **Accurate when it has to be.** Larger Whisper models run locally for hard audio, accents and background music.
* **Made to edit, not just to read.** A synced player, find and replace and speaker labels turn a raw transcript into something you can publish.
* **Reusable.** One click from transcript to summary, chapters, translation or a blog post draft.
* **Built to last.** If a video site changes, a signed update from the project's own server fixes the downloader without a new installer.

## Frequently asked questions

### How do I convert a YouTube video to text for free?
Install Zimo Scribe, paste the YouTube link and press **Get transcript**. If the video has captions you get the text in seconds; otherwise Zimo Scribe transcribes the audio on your PC with offline Whisper. You can export it as TXT, Word, Markdown, SRT or VTT.

### Can I get a transcript of an Instagram Reel, a TikTok or an X (Twitter) video?
Yes. Paste the link like any other. Some links need you to be signed in to that site; in that case Settings → Network lets Zimo Scribe use your browser's sign-in, and the app tells you exactly what to do when it is needed.

### Does Zimo Scribe upload my videos or audio?
No. Speech recognition runs on your computer. The only things that leave your PC are the request to the video site to download the video you asked for, and, only if you turn on AI extras, the transcript text sent to the AI provider whose key you entered.

### Can it read a translation aloud with a natural voice?
Yes. Open the **Listen** tab, choose what to read (original, a translation or the summary) and a voice, then press **Make audio**. The result is an MP3 you can play in the app or save. It uses Google's Gemini text-to-speech through your own free key, so quality is far less robotic than built-in computer voices. Quality depends on the language, and the free plan only allows a few voice requests per day.

### What if YouTube, Instagram, TikTok or X stops working?
Video sites change often, so Zimo Scribe does not rely on one method. It tries several download profiles (standard, TV, mobile web, embedded and more). If all of them fail for a reason a newer downloader could fix, it fetches the newest official yt-dlp release from PyPI (with GitHub as backup), verifies the checksum and retries once, with no new installer needed. You can also press **Settings → Updates → Check now** yourself. If a site needs a sign-in (Instagram often does) choose **Settings → Network → Use my browser sign-in**. As a last resort, any audio or video file on your PC (or a direct link to one) can always be transcribed.

### Can it tell who is speaking in a recording?
Yes. **Find speakers** (or the "Who is speaking" choice on the New page) labels each line with the person who says it, fully offline, using a small speaker-recognition model that is downloaded once (about 35 MB). If you know how many people talk, tell it for better results. You can rename each speaker, and the names appear in every export.

### Can I record my microphone or a meeting?
Yes. The **Record** button on the home page records any audio input Windows lists. To capture what the PC itself plays (a meeting or a video), choose "Stereo Mix" if your sound card offers it; the dialog explains how to switch it on when it is hidden. You can also send a voice note from your phone with **From phone** (QR code, same Wi-Fi).

### Does it use my graphics card?
On an NVIDIA graphics card with the CUDA 12 libraries installed, Zimo Scribe can use it for much faster transcription (Settings > Speech > Graphics card). If the card or libraries are missing, or anything fails, it silently uses the processor, so transcription never breaks.

### Does it work offline?
Transcribing files that are already on your PC works fully offline once a speech model is downloaded. Downloading from video sites, AI extras (summary, translation, natural voice) and update checks need the internet.

### Is it really free? Is there an account?
Yes, it is completely free and open source (MIT license). There is no account, no paid tier, no watermark and no limit. Everything in the app works for everyone: transcription, editing, subtitles (also two languages at once and burned onto a video), translation, cutting and cleaning recordings, hiding private details, dictation, all exports and updates.

### What is Whisper, and how accurate is it?
Whisper is OpenAI's open speech-recognition model. Zimo Scribe runs it through faster-whisper. Clear speech is usually very accurate; names, jargon and noisy audio are harder, which is why the editor has find and replace and the **Best** quality option.

### Which languages are supported?
Speech recognition and translation cover about 100 languages, with automatic language detection. The interface is in English, with right-to-left layout support and a simple way to add more interface languages (see [Adding a language](#adding-a-language)).

### Can I download subtitles (SRT or VTT) from a video?
Yes. Export **SRT** or **VTT** from the Export menu. Zimo Scribe uses the creator's captions when they exist or builds timed subtitles from its own transcript.

### How is this different from online YouTube transcript websites?
Online tools upload your link or file to a server, often limit length or require a sign-up. Zimo Scribe runs on your PC, handles long videos and local files, and gives you an editor, a library and AI extras in one place.

### Does it work on Mac or Linux?
The installer and the tested builds are for **Windows 10 and 11**. The code is cross-platform Python and web technology, so running it from source on other systems may work, but it is not tested or supported yet.

### Why does Windows SmartScreen warn me?
Windows SmartScreen shows the blue "Windows protected your PC" box for any new program that has no paid publisher certificate, however safe it is. Click **More info**, then **Run anyway** (see the picture in [Download and install](#download-and-install)). Zimo Scribe is open source (MIT license): the installer is built from the public code in this repository, and the speech recognition runs on your PC. The warning fades as more people install the same file.

### Can I use it for any video?
Use it for content you have the right to process: your own videos, licensed material, or personal study notes. You are responsible for following each site's terms and your local law.

## Download and install

1. Open the **[Releases page](https://github.com/zimobyte/zimo-scribe/releases)** and download `ZimoScribe-Setup-X.Y.Z.exe` (installer) or the portable `.zip`.
2. Run it. The installer is per-user and does not need administrator rights.
3. Start **Zimo Scribe** and follow the short welcome tour.

**Windows shows a blue "Windows protected your PC" box?** That is normal for new programs without a paid publisher certificate, and it is safe to continue: click **More info**, then **Run anyway**.

![Windows SmartScreen blue box: click More info, then Run anyway to install Zimo Scribe](docs/screens/install-help.png)

*Step 1: click "More info" under the text. Step 2: click "Run anyway". Your Windows may look slightly different.*

Requirements: Windows 10 or 11 (64-bit), a few GB of free disk space for the app and a speech model (more memory helps with the Balanced and Best models), and the Microsoft Edge WebView2 Runtime (built into current Windows).

## Build from source

```bash
python -m venv .venv && .venv\Scripts\activate        # Windows
pip install -r requirements-dev.txt
# put deno.exe into bin/ (see bin/README.md), then:
python app.py
```

To look at the interface in a browser with fake data, open `ui/index.html?demo` in Chrome.

### Build the Windows installer

Push the project to GitHub and open **Actions → Build Windows app → Run workflow**. After a few minutes you can download
`ZimoScribe-Setup-X.Y.Z.exe` and a portable `.zip`. The workflow also runs the tests and a self-test of the built program.
Locally: `pyinstaller --noconfirm zimo_scribe.spec`, then `iscc /DAppVersion=1.0.0 installer\zimo_scribe.iss`.
Pushing a tag such as `v1.0.0` creates a GitHub Release with the files.

### Updates from your own server

The installed app checks the project's own update address once a day (`zimo_update_config.py`), never GitHub. Updates are
signed and verified, and the app rolls back by itself if a new version fails to start twice.
If an update is marked as required, each user gets **10 days** counted from the first time *their* copy sees it, with one friendly
explanation per day. After that only video-site downloads pause; local files, the editor and the library keep working.
Instructions: [server/README.md](server/README.md).

### Project map

```
app.py, zimo_boot.py, zimo_updater.py, zimo_update_config.py   the small, stable launcher
zimo_scribe/        the application (Python): jobs, engines, transcription, AI, library, API for the window
ui/          the interface (HTML, CSS, JS, no build step) + i18n/ (interface languages)
tools/       release.py (sign and publish updates), healthcheck.py, screenshot and guide generator
tests/       pytest (backend, updater) and tests/ui (browser checks)
server/      how to host updates on a VPS
installer/   Inno Setup script;   zimo_scribe.spec = PyInstaller recipe
```

### Adding a language

1. Copy `ui/i18n/en.js` to `ui/i18n/xx.js` and translate the values (keep `{placeholders}`).
2. Add `<script src="i18n/xx.js">` to `ui/index.html` and the language to `UI_LANGS` in `ui/js/core.js`.
3. Run `node tests/ui/check_ui.js` to catch missing keys and layout problems.

### Tests

```bash
python -m pytest -q                         # backend + updater
npm i -D playwright && npx playwright install chromium
node tests/ui/check_ui.js                   # every screen x 7 window sizes x light/dark x languages
node tests/ui/flows.js                      # click-through of the main journeys
node tools/guide/build.js                   # rebuild all screenshots + docs/GUIDE.md + this README
```

## Zimo Scribe in other languages (video to text)

Zimo Scribe transcribes speech in about 100 languages. Here is what it is, in the languages people search in:

- **English:** free video to text for Windows. Turn a YouTube, Instagram, TikTok or X link, or any audio or video file, into a transcript with timestamps, SRT/VTT subtitles, an AI summary and translations. Offline Whisper, no account.
- **Español:** convierte vídeos de YouTube, Instagram, TikTok y X en texto. Transcripción de vídeo a texto gratis y sin conexión, con subtítulos SRT, resumen con IA y traducción.
- **Português (Brasil):** transforma vídeos do YouTube, Instagram, TikTok e X em texto. Transcrição de vídeo para texto grátis e offline, com legendas SRT, resumo com IA e tradução.
- **Français :** transforme une vidéo YouTube, Instagram, TikTok ou X en texte. Transcription vidéo gratuite et hors ligne, sous-titres SRT, résumé par IA et traduction.
- **Deutsch:** wandelt Videos von YouTube, Instagram, TikTok und X in Text um. Kostenlose Video-zu-Text-Transkription ohne Internet, mit SRT-Untertiteln, KI-Zusammenfassung und Übersetzung.
- **Italiano:** trasforma i video di YouTube, Instagram, TikTok e X in testo. Trascrizione video gratuita e offline, con sottotitoli SRT, riassunto con IA e traduzione.
- **Nederlands:** zet video's van YouTube, Instagram, TikTok en X om in tekst. Gratis video-naar-tekst transcriptie zonder internet, met SRT-ondertitels, AI-samenvatting en vertaling.
- **Polski:** zamienia filmy z YouTube, Instagram, TikTok i X na tekst. Darmowa transkrypcja wideo offline, napisy SRT, streszczenie z AI i tłumaczenie.
- **Türkçe:** YouTube, Instagram, TikTok ve X videolarını metne çevirir. Ücretsiz, çevrimdışı videodan metne dönüştürme; SRT altyazı, yapay zekâ özeti ve çeviri.
- **Русский:** превращает видео из YouTube, Instagram, TikTok и X в текст. Бесплатная расшифровка видео офлайн, субтитры SRT, краткое содержание с ИИ и перевод.
- **Українська:** перетворює відео з YouTube, Instagram, TikTok та X на текст. Безкоштовна розшифровка відео офлайн, субтитри SRT, стислий переказ за допомогою ШІ та переклад.
- **العربية:** يحوّل فيديوهات يوتيوب وإنستغرام وتيك توك وX إلى نص. تفريغ صوتي مجاني للفيديو بدون إنترنت، مع ترجمات SRT وملخص بالذكاء الاصطناعي وترجمة.
- **हिन्दी:** YouTube, Instagram, TikTok और X के वीडियो को टेक्स्ट में बदलता है। मुफ़्त, ऑफ़लाइन वीडियो-से-टेक्स्ट ट्रांसक्रिप्शन, SRT सबटाइटल, AI सारांश और अनुवाद।
- **Bahasa Indonesia:** mengubah video YouTube, Instagram, TikTok, dan X menjadi teks. Transkripsi video ke teks gratis dan offline, dengan subtitle SRT, ringkasan AI, dan terjemahan.
- **Tiếng Việt:** chuyển video YouTube, Instagram, TikTok và X thành văn bản. Gỡ băng video miễn phí, không cần internet, kèm phụ đề SRT, tóm tắt bằng AI và bản dịch.
- **ไทย:** แปลงวิดีโอจาก YouTube, Instagram, TikTok และ X เป็นข้อความ ถอดเสียงวิดีโอฟรีแบบออฟไลน์ พร้อมซับไตเติล SRT สรุปด้วย AI และการแปล
- **日本語:** YouTube・Instagram・TikTok・X の動画をテキストに変換。無料・オフラインの動画文字起こし、SRT字幕、AI要約、翻訳に対応。
- **한국어:** YouTube, Instagram, TikTok, X 영상을 텍스트로 변환합니다. 무료 오프라인 영상 받아쓰기, SRT 자막, AI 요약, 번역을 지원합니다.
- **简体中文：** 将 YouTube、Instagram、TikTok 和 X 的视频转为文字。免费、离线的视频转文字，支持 SRT 字幕、AI 摘要和翻译。
- **繁體中文：** 將 YouTube、Instagram、TikTok 和 X 的影片轉為文字。免費、離線的影片轉文字，支援 SRT 字幕、AI 摘要與翻譯。

## Keywords

video to text, YouTube transcript generator, natural text to speech, translate video transcript, YouTube video to text, Instagram Reel transcript, TikTok transcript, X Twitter video to text,
speech to text for Windows, offline transcription, Whisper desktop app, faster-whisper GUI, SRT subtitle generator, VTT subtitles,
video summarizer, AI video summary, translate video subtitles, audio to text converter, podcast transcription, meeting recording transcript,
yt-dlp GUI, free transcription software, private transcription, no account.

## Responsible use

Zimo Scribe is for transcribing content you have the right to use. You are responsible for following each site's terms and local law.
Third-party components are listed in [licenses/THIRD_PARTY_NOTICES.md](licenses/THIRD_PARTY_NOTICES.md).

## License

MIT, see [LICENSE](LICENSE).
