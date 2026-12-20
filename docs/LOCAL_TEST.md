# Test everything on your own Windows PC

You do not need GitHub Actions to check Zimo Scribe. One script builds the program and runs the checks on your computer.

## Requirements
- Windows 10 or 11
- Python 3.12 from python.org (tick **Add python.exe to PATH**)
- Internet (turn your VPN on if downloads from GitHub or PyPI are blocked)
- About 6 GB of free disk space for the first run (packages, speech model, build)

## Run it
Open PowerShell (or Git Bash) in the project folder and run one of these:

```
powershell -ExecutionPolicy Bypass -File tools/local-test.ps1
powershell -ExecutionPolicy Bypass -File tools/local-test.ps1 -E2E
powershell -ExecutionPolicy Bypass -File tools/local-test.ps1 -E2E -AskGeminiKey
powershell -ExecutionPolicy Bypass -File tools/local-test.ps1 -E2E -Urls "https://www.youtube.com/watch?v=VIDEO_ID"
powershell -ExecutionPolicy Bypass -File tools/local-test.ps1 -Installer
```

| Option | What it adds |
| --- | --- |
| *(none)* | unit tests (they include a full update rehearsal: keys, packing, signing, a local server, an installed copy that updates itself, and a copy with the wrong key that must refuse), build, self-test of the built program |
| `-E2E` | the real end-to-end test: speech model download, transcription, video, exports, library, supported sites |
| `-AskGeminiKey` | asks for your Gemini key so the AI, translation and voice checks run too (the key is not saved anywhere) |
| `-Urls` | your own links for the site checks (separate several with spaces) |
| `-Installer` | also builds the Setup file (needs Inno Setup 6) |
| `-SkipBuild` | only the unit tests |

## Results
Everything is written to `reports-local/`. Start with `reports-local/SUMMARY.txt`. A run that ends with **ALL PASSED** is good to release.

## Before the first push: the short checklist
1. `powershell -ExecutionPolicy Bypass -File tools/local-test.ps1 -E2E -Installer` ends with **ALL PASSED**.
2. Install the Setup file it produced on your PC and check by hand: the app opens quickly, a link works, a local file works,
   the microphone button records, "From phone" shows a QR code, right-click on a video file shows *Transcribe with Zimo Scribe*.
3. Update server (after the one-time setup in `server/README.md`): `python tools/release.py publish ... --upload ...`, then
   `python tools/release.py verify`. Start the installed app and open **Settings > Updates > Check now**.
4. Only then `git push` and let the GitHub workflow run **once**.
