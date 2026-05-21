# FLAC → MP3 转换器

Windows 平台音乐播放器风格的 FLAC 转 MP3 工具。支持目录浏览、播放预览、高质量转换与进度显示。

## 功能

- 图形化选择音乐目录或打开单个/多个音频文件
- 拖拽文件夹或音频文件到窗口
- 内置播放器：播放 / 暂停 / 停止、进度拖动、音量调节
- FLAC 转 MP3，保留 ID3 元数据
- 音质预设：V0 高品质 VBR（推荐）、320 kbps、256 kbps
- 自定义 MP3 输出目录（默认与源文件同目录）
- 转换当前曲目或批量转换全部 FLAC
- 实时进度条与状态显示

## 环境要求

- Windows 10/11
- Python 3.10+
- [FFmpeg](https://ffmpeg.org/download.html)（需包含 `ffmpeg` 与 `ffprobe`，并加入系统 PATH）

安装 FFmpeg（任选其一）：

```powershell
# Scoop
scoop install ffmpeg

# winget
winget install Gyan.FFmpeg
```

## 安装与运行

```powershell
cd d:\Work\cursor\flac2mp3
pip install -r requirements.txt
python main.py
```

## 音质说明

| 预设 | 说明 |
|------|------|
| **V0 高品质**（默认） | LAME VBR 最高档，体积小于 320k CBR，听感接近无损 |
| 320 kbps | 固定码率，兼容性好 |
| 256 kbps | 体积更小，适合便携设备 |

转换使用 FFmpeg `libmp3lame` 编码器，速度取决于 CPU，通常为实时播放速度的数倍至数十倍。

## 使用步骤

1. 点击 **选择目录** 扫描文件夹中的音频，或 **打开文件** 选择 FLAC
2. 在左侧列表选中曲目，点击 **播放** 试听
3. 在 **转换设置** 中指定输出目录与音质
4. 点击 **转换当前** 或 **转换全部 FLAC**
5. 在进度条与状态栏查看转换进度，完成后到输出目录查看 MP3

## 便携版（无需安装依赖）

已打包为独立 Windows 程序，内置 Python 运行时与 FFmpeg，**无需**安装 Python、FFmpeg 或任何其他依赖。

### 使用便携版

1. 解压 `dist/FLAC2MP3-Portable-win64.zip` 到任意目录（U 盘亦可）
2. 进入 `FLAC2MP3` 文件夹，双击 **FLAC2MP3.exe**
3. 须保持文件夹内所有文件完整（含 `_internal` 子目录），不要只复制 exe

### 系统要求

- Windows 10 / 11（64 位）
- 约 550 MB 磁盘空间（解压后）

### 自行打包

```powershell
pip install -r requirements-build.txt
python build.py --clean
```

或双击 `build.bat`。产物：

| 输出 | 说明 |
|------|------|
| `dist/FLAC2MP3/` | 便携程序目录 |
| `dist/FLAC2MP3-Portable-win64.zip` | 可分发压缩包 |

首次构建会自动准备 `vendor/ffmpeg/`（优先从本机 PATH 复制，否则从网络下载 essentials 构建）。
