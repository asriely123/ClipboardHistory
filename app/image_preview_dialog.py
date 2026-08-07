"""图片预览窗口：大图显示、复制、关闭。"""
from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

MAX_PREVIEW_WIDTH = 900
MAX_PREVIEW_HEIGHT_RATIO = 0.8


class ImagePreviewDialog(QDialog):
    """以较大尺寸显示图片，并提供复制与关闭。"""

    def __init__(self, pixmap: QPixmap, on_copy: Callable[[], None], parent=None):
        super().__init__(parent)
        self._on_copy = on_copy
        self.setWindowTitle("图片预览")
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(12)

        self._image_label = QLabel()
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setPixmap(self._scaled_pixmap(pixmap))
        layout.addWidget(self._image_label)

        buttons = QHBoxLayout()
        self._copy_btn = QPushButton("复制")
        self._copy_btn.setObjectName("primary")
        self._copy_btn.clicked.connect(self._on_copy_clicked)
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        buttons.addStretch(1)
        buttons.addWidget(self._copy_btn)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

        self._copy_timer = QTimer(self)
        self._copy_timer.setSingleShot(True)
        self._copy_timer.timeout.connect(self._reset_copy_btn)

    def _scaled_pixmap(self, pixmap: QPixmap) -> QPixmap:
        screen = self.screen() or QApplication.primaryScreen()
        available = screen.availableGeometry()
        max_w = min(MAX_PREVIEW_WIDTH, available.width() - 80)
        max_h = int(available.height() * MAX_PREVIEW_HEIGHT_RATIO) - 80
        return pixmap.scaled(
            max_w,
            max_h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    def _on_copy_clicked(self) -> None:
        self._on_copy()
        self._copy_btn.setText("已复制 ✓")
        self._copy_timer.start(1500)

    def _reset_copy_btn(self) -> None:
        self._copy_btn.setText("复制")
