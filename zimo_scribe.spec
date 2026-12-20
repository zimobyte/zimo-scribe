# -*- mode: python ; coding: utf-8 -*-
# PyInstaller recipe. Build with:  pyinstaller --noconfirm zimo_scribe.spec
# Result: dist/ZimoScribe/ZimoScribe.exe (a folder build: starts faster and upsets antivirus less than a single file)
from PyInstaller.utils.hooks import collect_all, collect_submodules

datas, binaries, hiddenimports = [], [], []

# Packages that carry data files, native libraries or lazily-imported plugins.
for pkg in ("faster_whisper", "ctranslate2", "onnxruntime", "sherpa_onnx", "av", "tokenizers", "huggingface_hub", "imageio_ffmpeg",
            "yt_dlp", "yt_dlp_ejs", "webview", "clr_loader", "pythonnet", "keyring", "docx", "cryptography", "certifi"):
    try:
        d, b, h = collect_all(pkg)
    except Exception as exc:  # an optional package that is not installed must not break the build
        print(f"[spec] skipping {pkg}: {exc}")
        continue
    datas += d
    binaries += b
    hiddenimports += h

# keyring picks its Windows backend by name at run time
hiddenimports += collect_submodules("keyring.backends") + ["win32ctypes.pywin32", "win32ctypes.core"]
# our own package imports heavy libraries lazily, so list every module explicitly
hiddenimports += collect_submodules("zimo_scribe")
hiddenimports += ["zimo_boot", "zimo_updater", "zimo_update_config", "clr", "bottle", "proxy_tools"]

datas += [("ui", "ui"), ("assets", "assets"), ("licenses", "licenses"), ("bin", "bin")]

a = Analysis(
    ["app.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "IPython", "notebook", "pytest", "PyQt5", "PyQt6", "PySide2", "PySide6", "gi", "cefpython3"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="ZimoScribe",
    icon="assets/icon.ico",
    console=False,
    disable_windowed_traceback=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="ZimoScribe")
