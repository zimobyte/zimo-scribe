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

### Real screenshots from the Windows app

These four pictures were taken from the installed Windows program on first start.

#### Windows screenshot 1: welcome

<p align="center"><img src="docs/screens/real-welcome-1.png" alt="Zimo Scribe on Windows, first start: welcome" width="860"></p>

1. **Three promises.** Paste a link and get the words; speech recognition runs on your computer and nothing is uploaded; free with no account.
2. **Progress.** Four short steps. The filled part shows where you are.
3. **Skip tour.** Go straight to the app. Every choice can be changed later in Settings.
4. **Next.** Continue to the next step.

#### Windows screenshot 2: language and theme

<p align="center"><img src="docs/screens/real-welcome-2.png" alt="Zimo Scribe on Windows, first start: language and theme" width="860"></p>

1. **Interface language.** English is the default. Choose another interface language here. Transcription and translation still cover about 100 languages.
2. **Theme.** Match my PC follows the Windows light or dark setting. Or force Light or Dark.
3. **Back.** Return to the previous step.

#### Windows screenshot 3: choose a speech model

<p align="center"><img src="docs/screens/real-welcome-3.png" alt="Zimo Scribe on Windows, first start: choose a speech model" width="860"></p>

1. **Fast (145 MB).** Smallest download. Good for quick drafts and clear audio.
2. **Balanced (484 MB, recommended).** The best choice for most videos on a normal laptop.
3. **Best (1620 MB).** For hard audio, strong accents or background music. Slower and uses more memory.
4. **Downloads once, in the background.** You can start using the app right away. After the model is on your PC, transcription works offline.

#### Windows screenshot 4: optional AI key

<p align="center"><img src="docs/screens/real-welcome-4.png" alt="Zimo Scribe on Windows, first start: optional AI key" width="860"></p>

1. **Get a free key.** Opens the Google page where you create a free Gemini key in about a minute.
2. **Paste your key.** The key is stored in the Windows credential store, not in a text file.
3. **Maybe later.** Transcription never needs a key. Only summaries, chapters, translation and chat do.
4. **Start using Zimo Scribe.** Saves the key (if you pasted one) and opens the home screen.

### First start: the welcome tour

The first time Zimo Scribe opens, a four-step tour asks only what it must. You can skip it at any time; everything can be changed later in **Settings**, and you can replay it from **Settings → About → Show the welcome tour**.

#### Screenshot 1: Step 1: what Zimo Scribe is

<p align="center"><img src="docs/screens/welcome-1.png" alt="Zimo Scribe screenshot: Step 1: what Zimo Scribe is" width="860"></p>

1. **Progress dots.** Four short steps. The filled dots show where you are.
2. **Three promises.** Paste a link and get the words; everything runs on your own computer; free, with no account.
3. **Skip tour.** Skips straight to the app. Nothing is lost; you can change every choice later.
4. **Next.** Goes to the next step.

#### Screenshot 2: Step 2: language and theme

<p align="center"><img src="docs/screens/welcome-2.png" alt="Zimo Scribe screenshot: Step 2: language and theme" width="860"></p>

1. **Interface language.** Buttons and menus switch instantly. The app can still transcribe and translate about 100 languages whichever you pick.
2. **Theme.** "Match my PC" follows Windows. Or force Light or Dark.
3. **Back.** Returns to the previous step.

#### Screenshot 3: Step 3: choose a speech model

<p align="center"><img src="docs/screens/welcome-3.png" alt="Zimo Scribe screenshot: Step 3: choose a speech model" width="860"></p>

1. **Fast.** Smallest download (145 MB). Good for clear audio and quick drafts.
2. **Balanced (recommended).** 484 MB. Right for most videos, usually faster than real time on a normal laptop.
3. **Best.** 1.6 GB. For difficult audio, strong accents or background music.
4. **It downloads once.** The model downloads in the background. You can use the app (and captions-based transcripts) straight away.

#### Screenshot 4: Step 4: optional AI key

<p align="center"><img src="docs/screens/welcome-4.png" alt="Zimo Scribe screenshot: Step 4: optional AI key" width="860"></p>

1. **Get a free key.** Opens Google's page where you create a free Gemini key in about a minute.
2. **Paste it here.** The key is stored in the Windows credential store, not in a text file.
3. **Maybe later.** Transcription never needs a key. Only summaries, translation, posts and chat do.
4. **Start using Zimo Scribe.** Saves the key (if you pasted one) and opens the home screen.

### The home screen: paste a link, get the words

Everything you do starts here. There is one big box and a few choices underneath it.

#### Screenshot 5: Start a transcript

<p align="center"><img src="docs/screens/home-1.png" alt="Zimo Scribe screenshot: Start a transcript" width="860"></p>

1. **Main sections.** **New** (this screen), **Library** (everything you made, with a counter) and **Settings**.
2. **Plain promise.** Paste a link, get the words.
3. **The link box.** Paste a YouTube, Instagram, TikTok or X link. Press Enter or the button to start. You can also just press Ctrl+V anywhere on this screen.
4. **Paste.** Takes the link from your clipboard in one click.
5. **Get transcript.** Starts. With several links it says "Get 3 transcripts".

#### Screenshot 6: The choices under the box (1/2)

<p align="center"><img src="docs/screens/home-2.png" alt="Zimo Scribe screenshot: The choices under the box (1/2)" width="860"></p>

1. **Open a file.** Pick a video or audio file from your computer, or use Open a folder to queue every audio and video file inside one. You can also drop files anywhere in the window.
2. **Spoken language.** "Detect automatically" works for most videos. Pick a language if the video mixes several or starts with silence.
3. **Quality.** Fast, Balanced or Best. Better is slower and uses more memory.
4. **Model status.** Green means the speech model is on your PC. Otherwise it shows the one-time download size; click it to download now.

#### Screenshot 7: The choices under the box (2/2)

<p align="center"><img src="docs/screens/home-2b.png" alt="Zimo Scribe screenshot: The choices under the box (2/2)" width="860"></p>

1. **AI extras.** Tick what to create automatically: Summary, Simple words, Key points, Chapters. Needs a free AI key; without one the transcript is still made and a gentle note explains.
2. **More options.** Opens source, translation and audio choices (next picture).

#### Screenshot 8: How it works and why you can trust it

<p align="center"><img src="docs/screens/home-3.png" alt="Zimo Scribe screenshot: How it works and why you can trust it" width="860"></p>

1. **Step 1.** Paste a link or drop a file.
2. **Step 2.** Captions are instant. Otherwise Zimo Scribe listens on your PC; nothing is uploaded.
3. **Step 3.** Read, edit, export or reuse the text.
4. **Trust badges.** Private, works offline, no account, free.

#### Screenshot 9: More options

<p align="center"><img src="docs/screens/home-more.png" alt="Zimo Scribe screenshot: More options" width="860"></p>

1. **Smart (default).** Uses the creator's captions when they exist (seconds), otherwise listens itself.
2. **Captions first.** Also accepts YouTube's automatic captions. Fastest, slightly less exact.
3. **Always listen.** Ignores captions and transcribes the audio locally. Slowest, most accurate.
4. **Translate into.** Also creates a translation (needs an AI key). The original is never changed.
5. **AI writes in.** The language for summaries, chat and posts. "Same as the video" by default.
6. **Keep the audio.** Saves an MP3 so you can listen while editing.
7. **Clean the audio first.** Removes hum and noise and evens out the volume before listening. Helps with noisy or quiet recordings.
8. **Who is speaking.** Off, Auto, or a number of people. Labels every line with the voice that says it, using only your PC.

#### Screenshot 10: Record with a microphone

<p align="center"><img src="docs/screens/home-record.png" alt="Zimo Scribe screenshot: Record with a microphone" width="860"></p>

1. **Choose the input.** Any microphone Windows knows. "Stereo Mix", if your sound card offers it, records what the PC itself is playing.
2. **Record button.** One click starts; the same button stops. The file is saved safely while you record.
3. **Record what the PC plays.** How to switch on Stereo Mix in Windows when it is hidden.

#### Screenshot 11: While recording

<p align="center"><img src="docs/screens/home-recording.png" alt="Zimo Scribe screenshot: While recording" width="860"></p>

1. **Timer.** How long you have been recording (up to six hours).
2. **Level meter.** Moves with your voice. If it stays flat, the wrong input is selected or it is muted.
3. **Stop and transcribe.** Finishes the file and puts it into the queue with your current choices.
4. **Discard.** Throws the recording away.

#### Screenshot 12: Send from your phone

<p align="center"><img src="docs/screens/home-phone.png" alt="Zimo Scribe screenshot: Send from your phone" width="860"></p>

1. **Scan this.** Your phone camera reads it and opens a private page served by this PC, over your own Wi-Fi.
2. **Three steps.** Same Wi-Fi, scan, then record a voice note or pick a video.
3. **Received files.** Each file appears here and goes straight into the queue. Nothing leaves your home network.

#### Screenshot 13: Choosing a language

<p align="center"><img src="docs/screens/home-lang.png" alt="Zimo Scribe screenshot: Choosing a language" width="860"></p>

1. **Search.** Type part of the name in English or in the language itself.
2. **Recent and all languages.** Languages you used lately come first, then everything alphabetically.

#### Screenshot 14: Several links at once

<p align="center"><img src="docs/screens/home-multi.png" alt="Zimo Scribe screenshot: Several links at once" width="860"></p>

1. **Waiting links.** Paste a whole list (one per line or separated by spaces). Each link becomes a chip; click the × to remove one.
2. **One click.** The button now says "Get 3 transcripts" and they run one after another.

#### Screenshot 15: Clipboard detection

<p align="center"><img src="docs/screens/home-clip.png" alt="Zimo Scribe screenshot: Clipboard detection" width="860"></p>

1. **Video link on your clipboard.** When you come back to Zimo Scribe with a video link copied, it offers to use it. The link never leaves your PC. Turn this off in Settings → General.
2. **Use it.** Puts the link in the box.

#### Screenshot 16: Playlists

<p align="center"><img src="docs/screens/home-playlist.png" alt="Zimo Scribe screenshot: Playlists" width="860"></p>

1. **Only this video.** A link inside a playlist can mean one video or the whole list. This takes just the one.
2. **Select all / none.** Quickly tick or untick the whole playlist.
3. **Pick videos.** Untick the ones you do not want.
4. **Add to the queue.** The button shows how many are selected.

#### Screenshot 17: Drag and drop

<p align="center"><img src="docs/screens/home-drop.png" alt="Zimo Scribe screenshot: Drag and drop" width="860"></p>

1. **Drop anywhere.** Drag a video, an audio file or a link from your browser over the window. It works on every screen.

### While it works: the queue

Each link or file becomes a card. They run one at a time, in order.

#### Screenshot 18: A job in progress

<p align="center"><img src="docs/screens/queue-running.png" alt="Zimo Scribe screenshot: A job in progress" width="860"></p>

1. **What it is.** The video title and thumbnail appear as soon as the site answers.
2. **Steps.** Find → Transcribe → AI extras → Audio. Finished steps turn green, the current one fills up.
3. **Progress.** A real percentage once the listening starts, with a time estimate.
4. **Plain-language status.** "Listening and writing… 48%", "Reading the captions…", "Downloading the speech model (one time only)…".
5. **Cancel.** Stops this job and cleans up its temporary files.
6. **Waiting its turn.** Queued jobs wait in order. Cancel works on them too.

#### Screenshot 19: When something goes wrong

<p align="center"><img src="docs/screens/queue-error.png" alt="Zimo Scribe screenshot: When something goes wrong" width="860"></p>

1. **A clear message, never a stack trace.** Says what happened, why, and what to try. Here YouTube asked to confirm the visitor is human, which happens on shared networks and VPNs.
2. **The fix is one click away.** Opens exactly the setting that helps (here: use your browser's sign-in).
3. **Try again.** Runs the same job again.
4. **Remove.** Dismisses the card.
5. **Copy details.** Copies the technical text so you can send it to support.

#### Screenshot 20: Finished jobs

<p align="center"><img src="docs/screens/queue-done.png" alt="Zimo Scribe screenshot: Finished jobs" width="860"></p>

1. **Open.** Opens the finished transcript.
2. **Gentle warnings.** The transcript is ready; only the optional AI part could not run (here: no AI key yet), with a button to fix it.
3. **Clear finished.** Removes finished and failed cards from the queue. Transcripts stay in the library.
4. **Recent.** Your latest transcripts, one click away.

### The workspace: read, listen, edit

Open any transcript to get the workspace: the text on the left, the assistant on the right, the audio player underneath.

#### Screenshot 21: The header

<p align="center"><img src="docs/screens/ws-1.png" alt="Zimo Scribe screenshot: The header" width="860"></p>

1. **Back.** Returns to the library.
2. **Title.** Click the title to rename it. Press Enter to save.
3. **Facts.** Where it came from (click to open the page), channel, length, language, how it was made (from captions or transcribed here) and the word count.
4. **Copy.** Copy the text, with or without timestamps, or the summary.
5. **Export.** Save as Word, plain text, Markdown, SRT, VTT or JSON.
6. **More.** Show in folder, open the original page, delete.

#### Screenshot 22: The editing toolbar (1/2)

<p align="center"><img src="docs/screens/ws-2.png" alt="Zimo Scribe screenshot: The editing toolbar (1/2)" width="860"></p>

1. **Undo / Redo.** Ctrl+Z and Ctrl+Y: text edits, splits, joins, speaker changes and replace-all can all be undone.
2. **Find.** Search the transcript and replace words (Ctrl+F).
3. **Speakers.** Show a name tag on each line to mark who is talking.
4. **Tidy up with AI.** Fixes punctuation and obvious slips. Your words and timestamps stay, and it can be undone.

#### Screenshot 23: The editing toolbar (2/2)

<p align="center"><img src="docs/screens/ws-2b.png" alt="Zimo Scribe screenshot: The editing toolbar (2/2)" width="860"></p>

1. **Original / translations.** Appears once you have a translation. Switch the whole text to it.
2. **Text size.** Make the text smaller or larger.
3. **Timestamps.** Show or hide the times next to each line (this also affects exports).
4. **Follow the audio.** When on, the text scrolls to keep up with the player.
5. **Saved.** Every change is saved automatically a moment after you stop typing.

#### Screenshot 24: Lines and player

<p align="center"><img src="docs/screens/ws-3.png" alt="Zimo Scribe screenshot: Lines and player" width="860"></p>

1. **Timestamp.** Click it to play from exactly this line.
2. **The text.** Click and type to fix a word. Enter splits a line at the cursor; Backspace at the start of a line joins it to the one before.
3. **Play / pause.** Ctrl+Space works from anywhere in the transcript.
4. **10 seconds back / forward.** Or Ctrl+[ and Ctrl+] for 5 seconds.
5. **Seek bar.** The little ticks are the chapters.
6. **Speed.** 0.75× to 2×.

#### Screenshot 25: The text follows the audio

<p align="center"><img src="docs/screens/ws-playing.png" alt="Zimo Scribe screenshot: The text follows the audio" width="860"></p>

1. **The line being spoken.** Highlighted and kept in view while the audio plays.
2. **Current time.** Matches the timestamps in the text.
3. **Follow.** Switch off if you prefer to scroll by yourself.

#### Screenshot 26: Find and replace

<p align="center"><img src="docs/screens/ws-find.png" alt="Zimo Scribe screenshot: Find and replace" width="860"></p>

1. **Find.** Matches light up in the text; the current one is brighter.
2. **Count.** "3 of 7". Enter jumps to the next match, Shift+Enter to the previous.
3. **Match case.** Off by default.
4. **Replace with.** Type the new word.
5. **Replace all.** Changes every match in one go. Undo brings them back.
6. **Close.** Or press Esc.

#### Screenshot 27: Find who is speaking

<p align="center"><img src="docs/screens/ws-detect.png" alt="Zimo Scribe screenshot: Find who is speaking" width="860"></p>

1. **How many people?.** Leave it on Auto, or tell Zimo Scribe how many people talk. That is usually more accurate.
2. **Find speakers.** Listens to the voices on your PC (the first time it downloads a small 35 MB voice model). One click on Undo brings the old labels back.

#### Screenshot 28: Review the words the model was unsure about

<p align="center"><img src="docs/screens/ws-review.png" alt="Zimo Scribe screenshot: Review the words the model was unsure about" width="860"></p>

1. **Unsure words.** Shows how many words the speech model was not sure about. Click it, or press F8, to jump to the next one.
2. **Wavy underline.** Unsure words are underlined. Fix them and the mark disappears.

#### Screenshot 29: Speaker labels

<p align="center"><img src="docs/screens/ws-speakers.png" alt="Zimo Scribe screenshot: Speaker labels" width="860"></p>

1. **Speakers on.** Adds a name tag to each line.
2. **Who is speaking?.** Click a tag to pick a speaker for this line.
3. **Menu.** Choose a speaker, add a new one, apply it to all following lines, rename speakers (the name changes everywhere), or clear the tag. Names appear in exports.

#### Screenshot 30: Export

<p align="center"><img src="docs/screens/ws-export.png" alt="Zimo Scribe screenshot: Export" width="860"></p>

1. **Word document.** A tidy .docx with headings and, if you like, timestamps. Right-to-left languages are set up correctly.
2. **Subtitles.** SRT and VTT for video editors and players.
3. **Data.** Everything, for developers.
4. **Audio.** Shows where the MP3 is saved.

#### Screenshot 31: Tidy up with AI

<p align="center"><img src="docs/screens/ws-clean.png" alt="Zimo Scribe screenshot: Tidy up with AI" width="860"></p>

1. **What it does.** Only punctuation and obvious mistakes are fixed. Words and timestamps are kept.
2. **Tidy up.** Runs it. A toast offers **Undo** afterwards.

### The assistant panel

The right-hand side turns a transcript into useful things. Each tab shows a small dot once its result exists. On narrow windows the **Transcript / Assistant** switch at the top flips between the two sides.

#### Screenshot 32: Summary

<p align="center"><img src="docs/screens/as-summary.png" alt="Zimo Scribe screenshot: Summary" width="860"></p>

1. **Tabs.** Summary, Simple, Key points, Chapters, Translate, Create, Ask. Dots mean "already made".
2. **Clickable times.** Every time in a result is a button: click it to hear that moment.
3. **Copy.** Copies the formatted text.
4. **Redo.** Writes it again if you want another take.

#### Screenshot 33: Not made yet? One click

<p align="center"><img src="docs/screens/as-generate.png" alt="Zimo Scribe screenshot: Not made yet? One click" width="860"></p>

1. **Explains what you get.** Every tab says in one sentence what it will create.
2. **Create.** Makes it now. Needs a free AI key (Settings → AI); if it is missing, a clear message says so.

#### Screenshot 34: Chapters

<p align="center"><img src="docs/screens/as-chapters.png" alt="Zimo Scribe screenshot: Chapters" width="860"></p>

1. **A chapter.** Click to jump there. The chapter being played is highlighted.
2. **Copy as YouTube chapters.** Copies "0:00 Intro" lines that you can paste into a video description.
3. **Ticks on the seek bar.** The same chapters shown on the timeline. If the creator already added chapters, those are used, free.

#### Screenshot 35: Translate

<p align="center"><img src="docs/screens/as-translate.png" alt="Zimo Scribe screenshot: Translate" width="860"></p>

1. **Language.** Any of ~100 languages. Recent ones are at the top.
2. **Translate.** Translates the whole transcript, line by line, keeping the timing.
3. **Ready translations.** Each finished translation is kept. "View" shows it in the transcript.

#### Screenshot 36: Reading the translation

<p align="center"><img src="docs/screens/as-translated.png" alt="Zimo Scribe screenshot: Reading the translation" width="860"></p>

1. **Showing: Spanish.** The transcript switches to the translation. Pick "Original" to go back.
2. **Read-only.** Translations are not edited by hand, so the original stays the single source of truth. Copy and Export follow the language you are viewing.

#### Screenshot 37: Listen: choose what to read and who reads it

<p align="center"><img src="docs/screens/as-listen-1.png" alt="Zimo Scribe screenshot: Listen: choose what to read and who reads it" width="860"></p>

1. **What to read.** The original transcript, any translation you made, or the summary. A Spanish translation is read in natural Spanish.
2. **Pick a voice.** Six natural voices. Each one reads every language.
3. **Make audio.** Creates an MP3 with a natural, human-sounding voice instead of a robotic one. Long texts are made in parts.

#### Screenshot 38: Listen: play, save or delete the audio

<p align="center"><img src="docs/screens/as-listen-2.png" alt="Zimo Scribe screenshot: Listen: play, save or delete the audio" width="860"></p>

1. **Play it here.** Listen right away without leaving the app.
2. **Save a copy.** Puts an MP3 in the exports folder and shows it, ready to share or upload.
3. **Delete.** Removes this audio. You can make another with a different voice.

#### Screenshot 39: Create: turn it into something to post

<p align="center"><img src="docs/screens/as-create.png" alt="Zimo Scribe screenshot: Create: turn it into something to post" width="860"></p>

1. **Six formats.** Social caption, thread, blog post, study notes, quiz, 60-second script.
2. **Done already.** A tick shows which ones you have made.
3. **Copy.** Paste it wherever you publish.

#### Screenshot 40: Ask this video

<p align="center"><img src="docs/screens/as-ask-1.png" alt="Zimo Scribe screenshot: Ask this video" width="860"></p>

1. **Suggestions.** Tap one to start.
2. **Your question.** Ask anything about what was said.

#### Screenshot 41: Answers with proof

<p align="center"><img src="docs/screens/as-ask-2.png" alt="Zimo Scribe screenshot: Answers with proof" width="860"></p>

1. **You.** Your question.
2. **Answer.** Based only on this transcript. Times in the answer are clickable so you can hear the source.
3. **Clear chat.** Starts fresh. The chat is saved with the transcript.

### The library

Everything you transcribe lives on your computer, in a folder you choose, and in this searchable list.

#### Screenshot 42: Your transcripts

<p align="center"><img src="docs/screens/lib-1.png" alt="Zimo Scribe screenshot: Your transcripts" width="860"></p>

1. **Search.** Searches titles **and everything that was said** inside every transcript.
2. **Starred.** Shows only the transcripts you starred. Star one with the star on its card.
3. **Sort.** Newest, title A–Z or longest.
4. **Export all.** Saves every listed transcript into one ZIP file, in the format you pick (TXT, Word, HTML, CSV, SRT and more).
5. **Open folder.** Opens the folder on your PC that holds all the files.
6. **A transcript.** Thumbnail, length, date, language, how it was made, word count and badges for what you have created.
7. **More.** Open, star, rename, show in folder, delete.

#### Screenshot 43: Search inside what was said

<p align="center"><img src="docs/screens/lib-search.png" alt="Zimo Scribe screenshot: Search inside what was said" width="860"></p>

1. **The matching sentence.** Search finds the words even if they are not in the title, and shows the sentence with the match highlighted.

#### Screenshot 44: Card menu

<p align="center"><img src="docs/screens/lib-menu.png" alt="Zimo Scribe screenshot: Card menu" width="860"></p>

1. **Actions.** Delete asks for confirmation and removes the files from your computer.

#### Screenshot 45: An empty library

<p align="center"><img src="docs/screens/lib-empty.png" alt="Zimo Scribe screenshot: An empty library" width="860"></p>

1. **New transcript.** Goes back to the home screen.

### Settings

Six sections. Changes are saved the moment you make them.

#### Screenshot 46: General

<p align="center"><img src="docs/screens/set-general.png" alt="Zimo Scribe screenshot: General" width="860"></p>

1. **Sections.** General, Speech, AI, Network, Updates, About. A dot shows when an update is waiting.
2. **Language.** Interface language.
3. **Theme.** Match my PC / Light / Dark.
4. **Text size.** For the transcript editor.
5. **Timestamps.** Show them by default.
6. **Where transcripts are saved.** Change the folder. Existing ones stay where they are.
7. **Clipboard links.** Offer to use a copied video link.

#### Screenshot 47: Speech

<p align="center"><img src="docs/screens/set-speech.png" alt="Zimo Scribe screenshot: Speech" width="860"></p>

1. **Default language.** Used when you start a new transcript.
2. **Where the text comes from.** Smart, captions first, or always listen.
3. **Models.** Each model shows its size and whether it is on your PC. Download or delete them here.
4. **Download address (mirror).** If the usual host is blocked where you live, paste a mirror address here and downloads go through it.

#### Screenshot 48: Downloading a model

<p align="center"><img src="docs/screens/set-speech-dl.png" alt="Zimo Scribe screenshot: Downloading a model" width="860"></p>

1. **Progress.** A resumable download: if the connection drops it continues where it stopped.
2. **Cancel.** Stops the download.

#### Screenshot 49: Dictation anywhere

<p align="center"><img src="docs/screens/set-dictation.png" alt="Zimo Scribe screenshot: Dictation anywhere" width="860"></p>

1. **Turn it on.** Press the shortcut in any program, speak, press it again: the words are typed where your cursor is. Zimo Scribe must be open (it can be minimised).
2. **Shortcut.** Click and press the keys you prefer.
3. **Accuracy.** Fast is usually enough for short phrases.
4. **Tidy with AI.** Adds punctuation and removes filler words with your own AI before typing.

#### Screenshot 50: Speed, accuracy and speakers

<p align="center"><img src="docs/screens/set-speed.png" alt="Zimo Scribe screenshot: Speed, accuracy and speakers" width="860"></p>

1. **Graphics card.** Automatic uses an NVIDIA card when the PC has one that works, and quietly falls back to the processor if it does not.
2. **What was found.** Tells you whether a usable card was detected.
3. **Time every word.** Lets you jump to any word, follows the spoken word while playing, and cuts subtitles exactly.
4. **Find speakers.** Switch on to label voices in every new transcript.

#### Screenshot 51: AI

<p align="center"><img src="docs/screens/set-ai.png" alt="Zimo Scribe screenshot: AI" width="860"></p>

1. **Status.** Green when at least one provider has a key.
2. **AI writes in.** Which language summaries, chat and posts use.
3. **Get a free key.** Opens the provider's key page.
4. **Your key.** Stored in the Windows credential store. Shown only as dots.
5. **List models.** Asks the provider which models you can use, so a retired model name never blocks you.
6. **Test.** Checks the key with a tiny request.
7. **Order.** Providers are tried top to bottom. If one runs out of free quota, the next takes over automatically.

#### Screenshot 52: Network

<p align="center"><img src="docs/screens/set-network.png" alt="Zimo Scribe screenshot: Network" width="860"></p>

1. **Proxy.** If your internet needs a proxy or VPN tool to reach video sites, enter its address (for example http://127.0.0.1:10809).
2. **Browser sign-in.** Lets Zimo Scribe borrow the sign-in of a browser where you are logged in. Fixes "sign in to confirm you're not a bot", private posts and age checks. Firefox works best.
3. **Cookies file.** Advanced alternative: a cookies.txt exported from your browser.
4. **Privacy.** The sign-in stays on this PC and is only used to fetch the video you asked for.

#### Screenshot 53: Updates

<p align="center"><img src="docs/screens/set-updates.png" alt="Zimo Scribe screenshot: Updates" width="860"></p>

1. **Status.** Tells you plainly whether you are up to date, an update is ready, or one is required (with the days left).
2. **Update now.** Installs everything that is waiting.
3. **Check now.** The app also checks by itself once a day.
4. **Versions.** The app, the small launcher and the download engine.
5. **Auto-update the engine.** Small silent fixes that keep video sites working.
6. **Install from a file.** Got a .zimoscribeupdate file (for example via Telegram)? Install it here without any internet access to the update server.
7. **Extra addresses.** Optional backup update addresses.

#### Screenshot 54: About

<p align="center"><img src="docs/screens/set-about.png" alt="Zimo Scribe screenshot: About" width="860"></p>

1. **Privacy in four lines.** What stays on your PC and what (optionally) leaves it.
2. **Keyboard shortcuts.** Press F1 anywhere to see them.
3. **Copy diagnostics.** Versions and settings (never keys or transcripts) for a support request.
4. **Open logs folder.** Log files for troubleshooting.
5. **Welcome tour.** Replays the first-run tour.

### Updates from your own server

Zimo Scribe can be updated **after install, from the owner's own server**, whichever way people got the app (installer, portable zip or source code). A copy only ever accepts updates signed with the owner's key. If an update is *required*, every person gets **10 days, counted from the first time their own copy sees it**, and one friendly explanation per day.

#### Screenshot 55: A quiet hint

<p align="center"><img src="docs/screens/upd-pill.png" alt="Zimo Scribe screenshot: A quiet hint" width="860"></p>

1. **Update ready.** Optional updates (like a new download engine) are just a small pill in the side bar. Click it to see what is new.

#### Screenshot 56: The daily dialog: why, and how long

<p align="center"><img src="docs/screens/upd-daily.png" alt="Zimo Scribe screenshot: The daily dialog: why, and how long" width="860"></p>

1. **Countdown.** The 10 days start the first time **this** copy sees the update, so nobody is cut off all at once. Shown once per day.
2. **Why and what is new.** Written by you for every release: a short "why" and a few bullet points.
3. **Update now.** Downloads (resumable, checked against the signature) and installs.
4. **Remind me tomorrow.** Closes the box until tomorrow.
5. **Always available.** The same dialog opens from the side bar any time.

#### Screenshot 57: Installing

<p align="center"><img src="docs/screens/upd-progress.png" alt="Zimo Scribe screenshot: Installing" width="860"></p>

1. **Progress.** Downloads each part, verifies its fingerprint, then installs.

#### Screenshot 58: Restart to finish

<p align="center"><img src="docs/screens/upd-restart.png" alt="Zimo Scribe screenshot: Restart to finish" width="860"></p>

1. **Restart now.** The app closes and opens again by itself. If the new version fails to start twice, the previous version is restored automatically.
2. **Later.** Keeps working; a "Restart to finish" pill waits in the side bar.

#### Screenshot 59: After the 10 days

<p align="center"><img src="docs/screens/upd-locked.png" alt="Zimo Scribe screenshot: After the 10 days" width="860"></p>

1. **Downloads paused.** Only downloading from video sites is switched off. Transcribing your own files, the editor and the library all keep working.
2. **Continue without downloading.** Closes the box so you can keep working.
3. **Update now.** Brings downloads back immediately.

#### Screenshot 60: The locked state on the home screen

<p align="center"><img src="docs/screens/upd-locked-home.png" alt="Zimo Scribe screenshot: The locked state on the home screen" width="860"></p>

1. **Banner.** A permanent but calm reminder with the update button.
2. **Files still work.** Everything that does not need a video site keeps working.
3. **Side-bar pill.** Red while paused.

### Light theme and small windows

The interface adapts to every window size and every language; nothing overlaps or gets cut off.

#### Screenshot 61: Light theme

<p align="center"><img src="docs/screens/look-light.png" alt="Zimo Scribe screenshot: Light theme" width="860"></p>

1. **Same app, light colors.** Choose Light, Dark or "Match my PC" in Settings → General.

#### Screenshot 62: Light theme: workspace

<p align="center"><img src="docs/screens/look-light-ws.png" alt="Zimo Scribe screenshot: Light theme: workspace" width="860"></p>

1. **Comfortable reading.** High contrast text; timestamps and badges keep their meaning in both themes.

#### Screenshot 63: A transcript in another language

<p align="center"><img src="docs/screens/look-other-lang.png" alt="Zimo Scribe screenshot: A transcript in another language" width="860"></p>

1. **Text direction is automatic.** Each line follows its own language. A Spanish transcript reads left-to-right and an Arabic or Hebrew one reads right-to-left, even inside an English interface.
2. **Detected language.** The language badge shows what was spoken, so you always know what you are reading.

#### Screenshot 64: A small window

<p align="center"><img src="docs/screens/look-small.png" alt="Zimo Scribe screenshot: A small window" width="860"></p>

1. **Compact side bar.** Below about 1060 px the side bar shrinks to icons.
2. **Everything reflows.** Text wraps instead of being cut off.

#### Screenshot 65: A very narrow window

<p align="center"><img src="docs/screens/look-phone.png" alt="Zimo Scribe screenshot: A very narrow window" width="860"></p>

1. **Transcript / Assistant.** In a narrow window the two sides become two pages you flip between.
2. **Navigation at the bottom.** The side bar moves to the bottom edge.

#### Screenshot 66: Keyboard shortcuts (F1)

<p align="center"><img src="docs/screens/look-shortcuts.png" alt="Zimo Scribe screenshot: Keyboard shortcuts (F1)" width="860"></p>

1. **All shortcuts.** Press F1 at any time. Esc closes any box.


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
