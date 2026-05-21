# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec — portable Windows build with bundled FFmpeg."""

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules

block_cipher = None
root = Path(SPECPATH)

vendor = root / "vendor" / "ffmpeg"
ffmpeg_exe = vendor / "ffmpeg.exe"
ffprobe_exe = vendor / "ffprobe.exe"

if not ffmpeg_exe.is_file() or not ffprobe_exe.is_file():
    raise SystemExit(
        "缺少 vendor/ffmpeg/ffmpeg.exe 或 ffprobe.exe，请先运行: python build.py --prepare"
    )

datas = [
    (str(ffmpeg_exe), "."),
    (str(ffprobe_exe), "."),
]
binaries = []
hiddenimports = collect_submodules("PyQt6.QtMultimedia")

for pkg in ("PyQt6.QtCore", "PyQt6.QtGui", "PyQt6.QtWidgets", "PyQt6.QtMultimedia"):
    tmp = collect_all(pkg)
    datas += tmp[0]
    binaries += tmp[1]
    hiddenimports += tmp[2]

a = Analysis(
    ["main.py"],
    pathex=[str(root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FLAC2MP3",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="FLAC2MP3",
)
