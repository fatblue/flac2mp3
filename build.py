#!/usr/bin/env python3
"""Build portable Windows package (PyInstaller + bundled FFmpeg)."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENDOR = ROOT / "vendor" / "ffmpeg"
DIST_DIR = ROOT / "dist" / "FLAC2MP3"
ZIP_PATH = ROOT / "dist" / "FLAC2MP3-Portable-win64.zip"

# gyan.dev essentials — widely used Windows static build
FFMPEG_URL = (
    "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
)


def run(cmd: list[str], **kwargs) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True, **kwargs)


def copy_from_path() -> bool:
    for name in ("ffmpeg", "ffprobe"):
        found = shutil.which(name)
        if not found:
            return False
    VENDOR.mkdir(parents=True, exist_ok=True)
    for name in ("ffmpeg", "ffprobe"):
        src = Path(shutil.which(name) or "")
        dest = VENDOR / (name + ".exe")
        shutil.copy2(src, dest)
        print(f"已复制 {src} -> {dest}")
    return True


def download_ffmpeg() -> None:
    import urllib.request
    import tempfile

    VENDOR.mkdir(parents=True, exist_ok=True)
    print(f"正在下载 FFmpeg: {FFMPEG_URL}")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        archive = tmp_path / "ffmpeg-essentials.zip"
        urllib.request.urlretrieve(FFMPEG_URL, archive)
        extract_dir = tmp_path / "extract"
        extract_dir.mkdir()
        shutil.unpack_archive(str(archive), extract_dir)
        bins = list(extract_dir.rglob("ffmpeg.exe"))
        if not bins:
            raise RuntimeError("压缩包中未找到 ffmpeg.exe")
        bin_dir = bins[0].parent
        for name in ("ffmpeg.exe", "ffprobe.exe"):
            src = bin_dir / name
            if not src.is_file():
                raise RuntimeError(f"缺少 {name}")
            shutil.copy2(src, VENDOR / name)
            print(f"已提取 {src} -> {VENDOR / name}")


def prepare() -> None:
    if (VENDOR / "ffmpeg.exe").is_file() and (VENDOR / "ffprobe.exe").is_file():
        print("FFmpeg 已就绪，跳过下载")
        return
    if copy_from_path():
        return
    download_ffmpeg()


def build(clean: bool = False) -> None:
    prepare()
    if clean:
        for p in (ROOT / "build", ROOT / "dist"):
            if p.exists():
                shutil.rmtree(p)
                print(f"已清理 {p}")

    run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            str(ROOT / "flac2mp3.spec"),
        ],
        cwd=ROOT,
    )

    if not DIST_DIR.is_dir():
        raise RuntimeError(f"构建失败，未找到 {DIST_DIR}")

    readme = DIST_DIR / "使用说明.txt"
    readme.write_text(
        """FLAC2MP3 便携版 (Windows x64)

使用方法:
  双击 FLAC2MP3.exe 启动，无需安装 Python 或 FFmpeg。

系统要求:
  Windows 10 / 11 (64 位)

说明:
  可将整个 FLAC2MP3 文件夹复制到 U 盘或任意路径使用。
  不要单独移动 FLAC2MP3.exe，须保持文件夹内文件完整。

""",
        encoding="utf-8",
    )

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
        for file in sorted(DIST_DIR.rglob("*")):
            if file.is_file():
                zf.write(file, file.relative_to(DIST_DIR.parent))
    print(f"\n构建完成:")
    print(f"  目录: {DIST_DIR}")
    print(f"  压缩包: {ZIP_PATH}")


def main() -> None:
    parser = argparse.ArgumentParser(description="构建 FLAC2MP3 便携版")
    parser.add_argument(
        "--prepare",
        action="store_true",
        help="仅下载/准备 FFmpeg",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="构建前清理 build/dist",
    )
    args = parser.parse_args()
    if args.prepare:
        prepare()
        return
    build(clean=args.clean)


if __name__ == "__main__":
    main()
