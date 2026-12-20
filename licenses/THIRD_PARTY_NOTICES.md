# Third-party software

Zimo Scribe is built on these open-source projects. Each keeps its own license; see the project pages for the full text.

| Project | Used for | License |
|---|---|---|
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Finding and fetching videos and captions | Unlicense |
| [yt-dlp-ejs](https://github.com/yt-dlp/ejs) | YouTube challenge solver scripts | Unlicense |
| [Deno](https://deno.com) | JavaScript runtime used by yt-dlp for YouTube | MIT |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | Speech recognition engine | MIT |
| [CTranslate2](https://github.com/OpenNMT/CTranslate2) | Fast inference for the speech models | MIT |
| [OpenAI Whisper models](https://github.com/openai/whisper) (via Systran/faster-whisper conversions) | Speech models | MIT |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) | Voice-activity detection | MIT |
| [PyAV](https://github.com/PyAV-Org/PyAV) | Audio decoding | BSD-3-Clause |
| [Tokenizers](https://github.com/huggingface/tokenizers) | Text tokenization | Apache-2.0 |
| [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) / [FFmpeg](https://ffmpeg.org) | Audio conversion | BSD-2-Clause / LGPL-2.1+ (FFmpeg build) |
| [pywebview](https://github.com/r0x0r/pywebview) | The app window (Microsoft Edge WebView2) | BSD-3-Clause |
| [python-docx](https://github.com/python-openxml/python-docx) | Word export | MIT |
| [keyring](https://github.com/jaraco/keyring) | Safe storage of API keys | MIT |
| [cryptography](https://github.com/pyca/cryptography) | Verifying signed updates | Apache-2.0 / BSD |
| [PyInstaller](https://pyinstaller.org) | Packaging into a Windows program | GPL-2.0 with bootloader exception |
| [Inno Setup](https://jrsoftware.org/isinfo.php) | The installer | Inno Setup License |

The FFmpeg binary shipped by imageio-ffmpeg is licensed under the LGPL/GPL of FFmpeg; its source is available at ffmpeg.org.
