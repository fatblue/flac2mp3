"""FLAC to MP3 converter — Windows music-player style GUI."""

from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtCore import Qt, QThread, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QAction, QDragEnterEvent, QDropEvent, QFont
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QSplitter,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from converter import convert_flac_to_mp3, find_ffmpeg

AUDIO_EXTENSIONS = {".flac", ".mp3", ".wav", ".m4a", ".ogg", ".aac"}
FLAC_EXTENSIONS = {".flac"}


STYLESHEET = """
QMainWindow, QWidget {
    background-color: #1a1a2e;
    color: #eaeaea;
    font-family: "Segoe UI", "Microsoft YaHei UI", sans-serif;
}
QListWidget {
    background-color: #16213e;
    border: 1px solid #0f3460;
    border-radius: 8px;
    padding: 4px;
    outline: none;
}
QListWidget::item {
    padding: 8px 10px;
    border-radius: 6px;
    margin: 2px 0;
}
QListWidget::item:selected {
    background-color: #e94560;
    color: #ffffff;
}
QListWidget::item:hover:!selected {
    background-color: #0f3460;
}
QPushButton {
    background-color: #0f3460;
    color: #eaeaea;
    border: none;
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #1a5276;
}
QPushButton:pressed {
    background-color: #e94560;
}
QPushButton#primaryBtn {
    background-color: #e94560;
}
QPushButton#primaryBtn:hover {
    background-color: #ff6b6b;
}
QPushButton:disabled {
    background-color: #2a2a3e;
    color: #666;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #0f3460;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    width: 14px;
    height: 14px;
    margin: -4px 0;
    background: #e94560;
    border-radius: 7px;
}
QSlider::sub-page:horizontal {
    background: #e94560;
    border-radius: 3px;
}
QProgressBar {
    background-color: #16213e;
    border: 1px solid #0f3460;
    border-radius: 6px;
    text-align: center;
    color: #eaeaea;
    height: 22px;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #e94560, stop:1 #ff6b6b);
    border-radius: 5px;
}
QLabel#titleLabel {
    font-size: 22px;
    font-weight: 700;
    color: #ffffff;
}
QLabel#trackLabel {
    font-size: 16px;
    color: #ffffff;
}
QLabel#metaLabel {
    font-size: 12px;
    color: #8899aa;
}
QFrame#panel {
    background-color: #16213e;
    border: 1px solid #0f3460;
    border-radius: 12px;
}
QStatusBar {
    background-color: #0f0f1a;
    color: #8899aa;
}
"""


class ConvertWorker(QThread):
    progress = pyqtSignal(float, str)
    file_done = pyqtSignal(str, bool, str)
    all_done = pyqtSignal(int, int)

    def __init__(
        self,
        files: list[Path],
        output_dir: Path,
        quality: str,
        parent=None,
    ):
        super().__init__(parent)
        self.files = files
        self.output_dir = output_dir
        self.quality = quality

    def run(self) -> None:
        ok_count = 0
        total = len(self.files)
        for i, src in enumerate(self.files):
            if self.isInterruptionRequested():
                break
            dest = self.output_dir / (src.stem + ".mp3")

            def on_progress(pct: float, name: str) -> None:
                overall = ((i + pct / 100.0) / total) * 100 if total else pct
                self.progress.emit(overall, f"[{i + 1}/{total}] {name}")

            result = convert_flac_to_mp3(
                src,
                dest,
                quality=self.quality,
                on_progress=on_progress,
            )
            self.file_done.emit(str(src), result.success, result.message)
            if result.success:
                ok_count += 1
        self.all_done.emit(ok_count, total)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("FLAC → MP3 转换器")
        self.setMinimumSize(960, 640)
        self.resize(1060, 720)

        self.music_dir: Path | None = None
        self.tracks: list[Path] = []
        self.output_dir: Path | None = None
        self.quality = "v0"
        self._seeking = False
        self._worker: ConvertWorker | None = None

        self._player = QMediaPlayer()
        self._audio = QAudioOutput()
        self._player.setAudioOutput(self._audio)
        self._audio.setVolume(0.8)

        self._build_ui()
        self._build_menu()
        self._connect_signals()
        self.setAcceptDrops(True)

        if not find_ffmpeg():
            self.statusBar().showMessage(
                "警告: 未找到 FFmpeg，转换功能不可用。"
            )
        else:
            self.statusBar().showMessage("就绪 — 选择音乐目录或打开 FLAC 文件")

    def _build_menu(self) -> None:
        menu = self.menuBar()
        file_menu = menu.addMenu("文件(&F)")

        open_dir = QAction("打开音乐目录(&D)...", self)
        open_dir.triggered.connect(self._pick_music_dir)
        file_menu.addAction(open_dir)

        open_file = QAction("打开音乐文件(&O)...", self)
        open_file.triggered.connect(self._pick_music_file)
        file_menu.addAction(open_file)

        file_menu.addSeparator()

        out_dir = QAction("设置 MP3 输出目录(&S)...", self)
        out_dir.triggered.connect(self._pick_output_dir)
        file_menu.addAction(out_dir)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter)

        # --- Left: library ---
        left = QFrame()
        left.setObjectName("panel")
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(12, 12, 12, 12)

        lib_title = QLabel("音乐库")
        lib_title.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        left_layout.addWidget(lib_title)

        btn_row = QHBoxLayout()
        self.btn_open_dir = QPushButton("选择目录")
        self.btn_open_file = QPushButton("打开文件")
        btn_row.addWidget(self.btn_open_dir)
        btn_row.addWidget(self.btn_open_file)
        left_layout.addLayout(btn_row)

        self.track_list = QListWidget()
        self.track_list.setAlternatingRowColors(False)
        left_layout.addWidget(self.track_list, stretch=1)

        self.lbl_dir = QLabel("未选择目录")
        self.lbl_dir.setObjectName("metaLabel")
        self.lbl_dir.setWordWrap(True)
        left_layout.addWidget(self.lbl_dir)

        splitter.addWidget(left)

        # --- Right: player + convert ---
        right = QVBoxLayout()
        right.setSpacing(12)

        player_panel = QFrame()
        player_panel.setObjectName("panel")
        player_layout = QVBoxLayout(player_panel)
        player_layout.setContentsMargins(20, 20, 20, 20)
        player_layout.setSpacing(14)

        title = QLabel("FLAC → MP3")
        title.setObjectName("titleLabel")
        player_layout.addWidget(title)

        self.lbl_track = QLabel("未选择曲目")
        self.lbl_track.setObjectName("trackLabel")
        self.lbl_track.setWordWrap(True)
        player_layout.addWidget(self.lbl_track)

        self.lbl_meta = QLabel("选择左侧曲目开始播放")
        self.lbl_meta.setObjectName("metaLabel")
        player_layout.addWidget(self.lbl_meta)

        # Playback controls
        ctrl = QHBoxLayout()
        ctrl.setSpacing(12)

        self.btn_play = QPushButton("▶ 播放")
        self.btn_play.setMinimumWidth(80)
        self.btn_pause = QPushButton("⏸ 暂停")
        self.btn_stop = QPushButton("⏹ 停止")
        ctrl.addWidget(self.btn_play)
        ctrl.addWidget(self.btn_pause)
        ctrl.addWidget(self.btn_stop)
        ctrl.addStretch()
        player_layout.addLayout(ctrl)

        # Seek bar
        seek_row = QHBoxLayout()
        self.lbl_pos = QLabel("00:00")
        self.lbl_pos.setFixedWidth(44)
        self.seek_slider = QSlider(Qt.Orientation.Horizontal)
        self.seek_slider.setRange(0, 1000)
        self.seek_slider.setEnabled(False)
        self.lbl_dur = QLabel("00:00")
        self.lbl_dur.setFixedWidth(44)
        seek_row.addWidget(self.lbl_pos)
        seek_row.addWidget(self.seek_slider, stretch=1)
        seek_row.addWidget(self.lbl_dur)
        player_layout.addLayout(seek_row)

        # Volume
        vol_row = QHBoxLayout()
        vol_row.addWidget(QLabel("音量"))
        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(80)
        self.vol_slider.setMaximumWidth(200)
        vol_row.addWidget(self.vol_slider)
        vol_row.addStretch()
        player_layout.addLayout(vol_row)

        right_wrap = QWidget()
        right_wrap.setLayout(right)
        right.addWidget(player_panel, stretch=2)

        # Convert panel
        convert_panel = QFrame()
        convert_panel.setObjectName("panel")
        conv_layout = QVBoxLayout(convert_panel)
        conv_layout.setContentsMargins(20, 16, 20, 16)
        conv_layout.setSpacing(10)

        conv_title = QLabel("转换设置")
        conv_title.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        conv_layout.addWidget(conv_title)

        out_row = QHBoxLayout()
        out_row.addWidget(QLabel("输出目录:"))
        self.lbl_output = QLabel("（与源文件相同）")
        self.lbl_output.setObjectName("metaLabel")
        self.lbl_output.setWordWrap(True)
        out_row.addWidget(self.lbl_output, stretch=1)
        self.btn_out_dir = QPushButton("浏览...")
        out_row.addWidget(self.btn_out_dir)
        conv_layout.addLayout(out_row)

        qual_row = QHBoxLayout()
        qual_row.addWidget(QLabel("音质:"))
        self.btn_qual_v0 = QPushButton("V0 高品质")
        self.btn_qual_320 = QPushButton("320 kbps")
        self.btn_qual_256 = QPushButton("256 kbps")
        self.btn_qual_v0.setCheckable(True)
        self.btn_qual_320.setCheckable(True)
        self.btn_qual_256.setCheckable(True)
        self.btn_qual_v0.setChecked(True)
        qual_row.addWidget(self.btn_qual_v0)
        qual_row.addWidget(self.btn_qual_320)
        qual_row.addWidget(self.btn_qual_256)
        qual_row.addStretch()
        conv_layout.addLayout(qual_row)

        conv_btn_row = QHBoxLayout()
        self.btn_convert_one = QPushButton("转换当前")
        self.btn_convert_one.setObjectName("primaryBtn")
        self.btn_convert_all = QPushButton("转换全部 FLAC")
        self.btn_convert_all.setObjectName("primaryBtn")
        conv_btn_row.addWidget(self.btn_convert_one)
        conv_btn_row.addWidget(self.btn_convert_all)
        conv_btn_row.addStretch()
        conv_layout.addLayout(conv_btn_row)

        self.convert_progress = QProgressBar()
        self.convert_progress.setValue(0)
        self.convert_progress.setFormat("%p% — %v")
        self.convert_progress.setVisible(False)
        conv_layout.addWidget(self.convert_progress)

        self.lbl_convert_status = QLabel("")
        self.lbl_convert_status.setObjectName("metaLabel")
        self.lbl_convert_status.setWordWrap(True)
        conv_layout.addWidget(self.lbl_convert_status)

        right.addWidget(convert_panel, stretch=1)

        right_container = QWidget()
        right_container.setLayout(right)
        splitter.addWidget(right_container)
        splitter.setSizes([320, 640])

        self.setStatusBar(QStatusBar())

    def _connect_signals(self) -> None:
        self.btn_open_dir.clicked.connect(self._pick_music_dir)
        self.btn_open_file.clicked.connect(self._pick_music_file)
        self.btn_out_dir.clicked.connect(self._pick_output_dir)
        self.btn_play.clicked.connect(self._play)
        self.btn_pause.clicked.connect(self._pause)
        self.btn_stop.clicked.connect(self._stop)
        self.track_list.currentRowChanged.connect(self._on_track_selected)
        self.track_list.itemDoubleClicked.connect(lambda _: self._play())

        self.btn_qual_v0.clicked.connect(lambda: self._set_quality("v0"))
        self.btn_qual_320.clicked.connect(lambda: self._set_quality("320"))
        self.btn_qual_256.clicked.connect(lambda: self._set_quality("256"))

        self.btn_convert_one.clicked.connect(self._convert_current)
        self.btn_convert_all.clicked.connect(self._convert_all)

        self.vol_slider.valueChanged.connect(
            lambda v: self._audio.setVolume(v / 100.0)
        )

        self.seek_slider.sliderPressed.connect(lambda: setattr(self, "_seeking", True))
        self.seek_slider.sliderReleased.connect(self._seek_released)
        self.seek_slider.sliderMoved.connect(self._seek_moved)

        self._player.positionChanged.connect(self._on_position)
        self._player.durationChanged.connect(self._on_duration)
        self._player.playbackStateChanged.connect(self._on_state)

        self._tick = QTimer(self)
        self._tick.setInterval(200)
        self._tick.timeout.connect(self._update_time_labels)

    def _set_quality(self, q: str) -> None:
        self.quality = q
        for btn, key in [
            (self.btn_qual_v0, "v0"),
            (self.btn_qual_320, "320"),
            (self.btn_qual_256, "256"),
        ]:
            btn.setChecked(key == q)

    def _format_ms(self, ms: int) -> str:
        s = max(0, ms // 1000)
        return f"{s // 60:02d}:{s % 60:02d}"

    def _on_position(self, pos: int) -> None:
        if not self._seeking and self._player.duration() > 0:
            ratio = pos / self._player.duration()
            self.seek_slider.setValue(int(ratio * 1000))

    def _on_duration(self, dur: int) -> None:
        self.seek_slider.setEnabled(dur > 0)
        self.lbl_dur.setText(self._format_ms(dur))

    def _on_state(self, state) -> None:
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self._tick.start()
            self.btn_play.setText("▶ 播放中")
        else:
            self._tick.stop()
            self.btn_play.setText("▶ 播放")

    def _update_time_labels(self) -> None:
        self.lbl_pos.setText(self._format_ms(self._player.position()))

    def _seek_moved(self, value: int) -> None:
        if self._player.duration() > 0:
            self.lbl_pos.setText(
                self._format_ms(int(value / 1000 * self._player.duration()))
            )

    def _seek_released(self) -> None:
        self._seeking = False
        if self._player.duration() > 0:
            pos = int(self.seek_slider.value() / 1000 * self._player.duration())
            self._player.setPosition(pos)

    def _current_track(self) -> Path | None:
        row = self.track_list.currentRow()
        if 0 <= row < len(self.tracks):
            return self.tracks[row]
        return None

    def _on_track_selected(self, row: int) -> None:
        if row < 0 or row >= len(self.tracks):
            return
        path = self.tracks[row]
        self.lbl_track.setText(path.stem)
        ext = path.suffix.lower()
        kind = "FLAC 无损" if ext in FLAC_EXTENSIONS else "音频"
        self.lbl_meta.setText(f"{kind}  ·  {path.parent.name}  ·  {path.name}")

    def _play(self) -> None:
        path = self._current_track()
        if not path or not path.is_file():
            return
        url = QUrl.fromLocalFile(str(path.resolve()))
        if self._player.source() != url:
            self._player.setSource(url)
        self._player.play()

    def _pause(self) -> None:
        self._player.pause()

    def _stop(self) -> None:
        self._player.stop()
        self.seek_slider.setValue(0)
        self.lbl_pos.setText("00:00")

    def _load_tracks(self, paths: list[Path], music_dir: Path | None = None) -> None:
        self.tracks = sorted(
            {p.resolve() for p in paths if p.suffix.lower() in AUDIO_EXTENSIONS},
            key=lambda p: p.name.lower(),
        )
        self.music_dir = music_dir
        self.track_list.clear()
        for p in self.tracks:
            icon = "🎵" if p.suffix.lower() in FLAC_EXTENSIONS else "🔊"
            item = QListWidgetItem(f"{icon}  {p.name}")
            item.setData(Qt.ItemDataRole.UserRole, str(p))
            self.track_list.addItem(item)

        if self.music_dir:
            self.lbl_dir.setText(str(self.music_dir))
        elif self.tracks:
            self.lbl_dir.setText(str(self.tracks[0].parent))
        else:
            self.lbl_dir.setText("未选择目录")

        flac_count = sum(1 for p in self.tracks if p.suffix.lower() in FLAC_EXTENSIONS)
        self.statusBar().showMessage(
            f"已加载 {len(self.tracks)} 个音频文件（{flac_count} 个 FLAC）"
        )
        if self.tracks:
            self.track_list.setCurrentRow(0)

    def _scan_directory(self, directory: Path) -> list[Path]:
        files: list[Path] = []
        for ext in AUDIO_EXTENSIONS:
            files.extend(directory.rglob(f"*{ext}"))
            files.extend(directory.rglob(f"*{ext.upper()}"))
        return files

    def _pick_music_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(
            self, "选择音乐目录", str(self.music_dir or Path.home())
        )
        if path:
            self._load_tracks(self._scan_directory(Path(path)), Path(path))

    def _pick_music_file(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "打开音乐文件",
            str(self.music_dir or Path.home()),
            "音频文件 (*.flac *.mp3 *.wav *.m4a *.ogg *.aac);;所有文件 (*.*)",
        )
        if paths:
            self._load_tracks([Path(p) for p in paths])

    def _pick_output_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(
            self, "选择 MP3 输出目录", str(self.output_dir or self.music_dir or Path.home())
        )
        if path:
            self.output_dir = Path(path)
            self.lbl_output.setText(str(self.output_dir))

    def _resolve_output_dir(self) -> Path:
        if self.output_dir:
            return self.output_dir
        track = self._current_track()
        if track:
            return track.parent
        if self.music_dir:
            return self.music_dir
        return Path.home() / "Music" / "mp3_output"

    def _convert_files(self, files: list[Path]) -> None:
        if not find_ffmpeg():
            QMessageBox.critical(
                self,
                "缺少 FFmpeg",
                "未找到 FFmpeg。请重新解压完整便携包，或联系发布者。",
            )
            return

        flac_files = [f for f in files if f.suffix.lower() in FLAC_EXTENSIONS]
        if not flac_files:
            QMessageBox.information(self, "提示", "没有可转换的 FLAC 文件。")
            return

        out_dir = self._resolve_output_dir()
        self.output_dir = out_dir
        self.lbl_output.setText(str(out_dir))

        self._set_converting(True)
        self.convert_progress.setVisible(True)
        self.convert_progress.setValue(0)
        self.lbl_convert_status.setText(f"准备转换 {len(flac_files)} 个文件...")

        self._worker = ConvertWorker(flac_files, out_dir, self.quality, self)
        self._worker.progress.connect(self._on_convert_progress)
        self._worker.file_done.connect(self._on_file_done)
        self._worker.all_done.connect(self._on_all_done)
        self._worker.start()

    def _set_converting(self, active: bool) -> None:
        for w in (
            self.btn_convert_one,
            self.btn_convert_all,
            self.btn_open_dir,
            self.btn_open_file,
            self.btn_out_dir,
        ):
            w.setEnabled(not active)
        self.convert_progress.setVisible(active or self.convert_progress.value() > 0)

    def _on_convert_progress(self, pct: float, label: str) -> None:
        self.convert_progress.setValue(int(pct))
        self.convert_progress.setFormat(f"{int(pct)}%")
        self.lbl_convert_status.setText(f"正在转换: {label}")
        self.statusBar().showMessage(label)

    def _on_file_done(self, path: str, ok: bool, msg: str) -> None:
        name = Path(path).name
        if ok:
            self.statusBar().showMessage(f"✓ {name} → MP3")
        else:
            self.statusBar().showMessage(f"✗ {name}: {msg}")

    def _on_all_done(self, ok: int, total: int) -> None:
        self._set_converting(False)
        self.convert_progress.setValue(100)
        self.lbl_convert_status.setText(f"转换完成: 成功 {ok}/{total}")
        self.statusBar().showMessage(f"全部完成 — 成功 {ok}/{total}，输出: {self._resolve_output_dir()}")
        QMessageBox.information(
            self,
            "转换完成",
            f"成功转换 {ok} / {total} 个文件。\n\n输出目录:\n{self._resolve_output_dir()}",
        )

    def _convert_current(self) -> None:
        track = self._current_track()
        if not track:
            QMessageBox.information(self, "提示", "请先选择一首曲目。")
            return
        if track.suffix.lower() not in FLAC_EXTENSIONS:
            QMessageBox.information(self, "提示", "当前文件不是 FLAC 格式。")
            return
        self._convert_files([track])

    def _convert_all(self) -> None:
        flacs = [p for p in self.tracks if p.suffix.lower() in FLAC_EXTENSIONS]
        if not flacs:
            QMessageBox.information(self, "提示", "列表中没有 FLAC 文件。")
            return
        self._convert_files(flacs)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        paths: list[Path] = []
        for url in event.mimeData().urls():
            p = Path(url.toLocalFile())
            if p.is_dir():
                paths.extend(self._scan_directory(p))
            elif p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS:
                paths.append(p)
        if paths:
            self._load_tracks(paths)
        event.acceptProposedAction()


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
