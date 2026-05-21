"""FFmpeg-based FLAC to MP3 conversion with progress reporting."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

QUALITY_PRESETS = {
    "v0": ["-codec:a", "libmp3lame", "-q:a", "0"],
    "320": ["-codec:a", "libmp3lame", "-b:a", "320k"],
    "256": ["-codec:a", "libmp3lame", "-b:a", "256k"],
}


@dataclass
class ConvertResult:
    input_path: Path
    output_path: Path
    success: bool
    message: str = ""


def _app_dirs() -> list[Path]:
    dirs: list[Path] = []
    if getattr(sys, "frozen", False):
        dirs.append(Path(sys.executable).resolve().parent)
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            dirs.append(Path(meipass))
    dirs.append(Path(__file__).resolve().parent)
    return dirs


def _find_binary(name: str) -> str | None:
    for base in _app_dirs():
        for sub in ("", "ffmpeg", "bin"):
            candidate = base / sub / name if sub else base / name
            if candidate.is_file():
                return str(candidate)
    return shutil.which(name)


def find_ffmpeg() -> str | None:
    return _find_binary("ffmpeg.exe") or _find_binary("ffmpeg")


def find_ffprobe() -> str | None:
    return _find_binary("ffprobe.exe") or _find_binary("ffprobe")


def _no_console_kwargs() -> dict:
    """Prevent ffmpeg/ffprobe from flashing a console window on Windows."""
    if sys.platform != "win32":
        return {}
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = subprocess.SW_HIDE
    return {
        "startupinfo": startupinfo,
        "creationflags": subprocess.CREATE_NO_WINDOW,
    }


def get_duration_seconds(path: Path, ffprobe: str) -> float:
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    result = subprocess.run(
        cmd, capture_output=True, text=True, check=False, **_no_console_kwargs()
    )
    try:
        return float(result.stdout.strip())
    except ValueError:
        return 0.0


def convert_flac_to_mp3(
    input_path: Path,
    output_path: Path,
    quality: str = "v0",
    ffmpeg: str | None = None,
    on_progress: Callable[[float, str], None] | None = None,
) -> ConvertResult:
    ffmpeg_bin = ffmpeg or find_ffmpeg()
    if not ffmpeg_bin:
        return ConvertResult(
            input_path, output_path, False, "未找到 ffmpeg，请安装并加入 PATH"
        )

    ffprobe_bin = find_ffprobe()
    duration = 0.0
    if ffprobe_bin:
        duration = get_duration_seconds(input_path, ffprobe_bin)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    preset = QUALITY_PRESETS.get(quality, QUALITY_PRESETS["v0"])

    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(input_path),
        *preset,
        "-map_metadata",
        "0",
        "-id3v2_version",
        "3",
        "-progress",
        "pipe:1",
        "-nostats",
        str(output_path),
    ]

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            **_no_console_kwargs(),
        )
    except OSError as exc:
        return ConvertResult(input_path, output_path, False, str(exc))

    out_time_re = re.compile(r"out_time_ms=(\d+)")
    last_pct = 0.0

    if proc.stdout:
        for line in proc.stdout:
            line = line.strip()
            if on_progress and duration > 0:
                match = out_time_re.search(line)
                if match:
                    ms = int(match.group(1))
                    pct = min(100.0, (ms / 1_000_000) / duration * 100)
                    if pct - last_pct >= 0.5 or pct >= 99.9:
                        last_pct = pct
                        on_progress(pct, input_path.name)
            if line == "progress=end":
                break

    proc.wait()
    if proc.returncode != 0:
        err = proc.stderr.read() if proc.stderr else ""
        return ConvertResult(
            input_path,
            output_path,
            False,
            err.strip() or f"ffmpeg 退出码 {proc.returncode}",
        )

    if not output_path.is_file():
        return ConvertResult(input_path, output_path, False, "输出文件未生成")

    if on_progress:
        on_progress(100.0, input_path.name)

    return ConvertResult(input_path, output_path, True, "转换完成")
