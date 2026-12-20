# GitHub page settings (for search engines and AI answers)

## 0. First upload (one command)

In Git Bash, inside the project folder:

```bash
bash tools/publish-to-github.sh
```

It asks for the GitHub user name and the token (typed hidden, never saved), writes the user name into the links, creates the public
repository `zimo-scribe` with the description and topics below, uploads everything, turns on the website and then asks if you want
to start the one build that makes the installer and the public release. Pushing files never starts a build by itself: the two
workflows in `.github/workflows` only start on a version tag (`v*`) or when you press **Run workflow**.

Token: GitHub > Settings > Developer settings > Personal access tokens > Tokens (classic) > tick **repo** and **workflow**.
Never paste the token into a chat or a file.

## 1. About box (repository main page, gear icon next to "About")

**Description** (the script sets this for you; copy it if you ever need it again):

> Free Windows app: paste a YouTube, Instagram, TikTok or X link and get a transcript, SRT/VTT subtitles, AI summary and translation. Offline Whisper, no account.

**Website:** leave empty for now (later: your download page).

**Topics** (add all of these, they are how people find the project):

```
video-to-text  youtube-transcript  transcription  speech-to-text  whisper  faster-whisper
subtitles  srt  vtt  instagram  tiktok  twitter  yt-dlp  windows  desktop-app
offline  privacy  ai-summary  translation  transcript-generator
```

Tick **Releases** and untick **Packages** and **Deployments** if you do not use them.

## 2. Social preview image

Settings → General → **Social preview** → *Edit* → upload `assets/social-preview.png` (1280 x 640).
This is the picture shown when the link is shared in chat apps and social networks.

## 3. Releases

Create a release on the website: **Releases > Draft a new release > Choose a tag > type `v1.3.0` > Create new tag**. Publishing it creates the tag, which starts the Windows build workflow **once** and attaches the installer. Use this title and start of text so the page ranks for what people type:

> **Zimo Scribe 1.3.0: free YouTube, Instagram, TikTok and X video to text for Windows**
> Download `ZimoScribe-Setup-1.3.0.exe`. Offline Whisper transcription, SRT and VTT subtitles, AI summary, chapters and translation. No account.

## 4. Keep the README alive

* Search engines and AI assistants quote the first paragraph and the FAQ of the README. Keep them accurate and in plain English.
* Edit `tools/guide/readme.template.md` (not `README.md`) and run `node tools/guide/build.js --docs-only`.
* After changing the interface, run `node tools/guide/build.js` to retake every screenshot.

## 5. Optional later

* **A one-page website (GitHub Pages)**, already built in `docs/index.html` (structured data for Google and AI assistants, the 20 languages, screenshots). Turn it on: Settings > Pages > Deploy from a branch > `main` > `/docs` > Save. It appears at `https://zimobyte.github.io/zimo-scribe/` after a minute. After editing the README template run `python tools/make-site.py` to refresh it.
* A short demo video or GIF at the top of the README.
* Real user reviews and a "Used by" line, only when they are real.
