"""图片预览窗口：静态图与 GIF 动图，提供复制与关闭。"""
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QMovie, QPixmap
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from app.icons import apply_button_icon
from app.theme import COLORS

MAX_PREVIEW_WIDTH = 900
MAX_PREVIEW_HEIGHT_RATIO = 0.8


class ImagePreviewDialog(QDialog):
    """以较大尺寸显示图片；GIF 文件打开后自动播放动图。"""

    def __init__(self, image_path: Path, on_copy: Callable[[], None], parent=None):
        super().__init__(parent)
        self._on_copy = on_copy
        self._movie: QMovie | None = None
        is_gif = image_path.suffix.lower() == ".gif"
        self.setWindowTitle("GIF 动图预览" if is_gif else "图片预览")
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(14)

        self._image_label = QLabel()
        self._image_label.setObjectName("preview_canvas")
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._image_label)

        if is_gif:
            self._movie = QMovie(str(image_path))
            source = QPixmap(str(image_path))
            size = source.size() if not source.isNull() else QSize(320, 240)
            self._image_label.setFixedSize(self._scaled_size(size))
            self._image_label.setScaledContents(True)
            self._image_label.setMovie(self._movie)
            self._movie.start()
        else:
            self._image_label.setPixmap(self._scaled_pixmap(QPixmap(str(image_path))))

        buttons = QHBoxLayout()
        self._copy_btn = QPushButton("复制")
        self._copy_btn.setObjectName("primary")
        self._copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_button_icon(self._copy_btn, "copy", COLORS["on_accent"])
        self._copy_btn.clicked.connect(self._on_copy_clicked)
        close_btn = QPushButton("关闭")
        close_btn.setObjectName("secondary")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_button_icon(close_btn, "close", COLORS["accent"])
        close_btn.clicked.connect(self.accept)
        buttons.addStretch(1)
        buttons.addWidget(close_btn)
        buttons.addWidget(self._copy_btn)
        layout.addLayout(buttons)

        self._copy_timer = QTimer(self)
        self._copy_timer.setSingleShot(True)
        self._copy_timer.timeout.connect(self._reset_copy_btn)

    def _max_size(self) -> QSize:
        screen = self.screen() or QApplication.primaryScreen()
        available = screen.availableGeometry()
        max_w = max(120, min(MAX_PREVIEW_WIDTH, available.width() - 80))
        max_h = max(120, int(available.height() * MAX_PREVIEW_HEIGHT_RATIO) - 80)
        return QSize(max_w, max_h)

    def _scaled_size(self, source: QSize) -> QSize:
        limit = self._max_size()
        if source.width() <= 0 or source.height() <= 0:
            return limit
        if source.width() <= limit.width() and source.height() <= limit.height():
            return source
        return source.scaled(limit, Qt.AspectRatioMode.KeepAspectRatio)

    def _scaled_pixmap(self, pixmap: QPixmap) -> QPixmap:
        if pixmap.isNull():
            return pixmap
        target = self._scaled_size(pixmap.size())
        if target == pixmap.size():
            return pixmap
        return pixmap.scaled(
            target,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    def _on_copy_clicked(self) -> None:
        self._on_copy()
        self._copy_btn.setText("已复制")
        apply_button_icon(self._copy_btn, "check", COLORS["on_accent"])
        self._copy_timer.start(1500)

    def _reset_copy_btn(self) -> None:
        self._copy_btn.setText("复制")
        apply_button_icon(self._copy_btn, "copy", COLORS["on_accent"])

    def closeEvent(self, event) -> None:
        if self._movie is not None:
            self._movie.stop()
            self._movie.setFileName("")
        super().closeEvent(event)
