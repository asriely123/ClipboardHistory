"""历史记录卡片：类型图标、内容预览、时间与操作按钮。"""
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from app.utils import format_time


class CardWidget(QFrame):
    """单条历史记录卡片，单击卡片即复制内容。"""

    copy_requested = Signal(int)
    pin_requested = Signal(int)
    delete_requested = Signal(int)
    note_requested = Signal(int)

    def __init__(self, item: dict, images_dir: Path, parent=None):
        super().__init__(parent)
        self.item_id = int(item["id"])
        self.setObjectName("card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(12)

        # 类型图标或图片缩略图
        if item["type"] == "image":
            thumbnail = QLabel()
            thumbnail.setFixedSize(72, 72)
            thumbnail.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pixmap = QPixmap(str(images_dir / item["image_path"]))
            if pixmap.isNull():
                thumbnail.setText("图")
            else:
                thumbnail.setPixmap(
                    pixmap.scaled(
                        64,
                        64,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
            layout.addWidget(thumbnail)
        else:
            badge = QLabel("文")
            badge.setObjectName("type_badge")
            badge.setFixedSize(40, 40)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)

        # 内容与时间
        content_box = QVBoxLayout()
        content_box.setSpacing(4)
        if item["type"] == "text":
            preview = QLabel(item["content"] or "")
            preview.setWordWrap(True)
            preview.setMaximumHeight(64)
            content_box.addWidget(preview)
        else:
            image_title = QLabel("图片")
            image_title.setStyleSheet("font-weight:bold;")
            content_box.addWidget(image_title)
        if item["note"]:
            note_label = QLabel(f"备注：{item['note']}")
            note_label.setWordWrap(True)
            note_label.setStyleSheet("color:#4A90D9; font-size:12px;")
            content_box.addWidget(note_label)
        if item["pinned"]:
            pin_label = QLabel("★ 已置顶")
            pin_label.setStyleSheet("color:#F59E0B; font-size:12px; font-weight:bold;")
            content_box.addWidget(pin_label)
        time_label = QLabel(format_time(item["updated_at"]))
        time_label.setStyleSheet("color:#6B7280; font-size:12px;")
        content_box.addWidget(time_label)
        content_box.addStretch(1)
        layout.addLayout(content_box, 1)

        # 操作按钮
        buttons = QVBoxLayout()
        buttons.setSpacing(6)
        copy_btn = QPushButton("复制")
        copy_btn.setObjectName("primary")
        copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        copy_btn.clicked.connect(lambda: self.copy_requested.emit(self.item_id))
        buttons.addWidget(copy_btn)

        pin_btn = QPushButton("取消置顶" if item["pinned"] else "置顶")
        pin_btn.setObjectName("pin_active" if item["pinned"] else "secondary")
        pin_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        pin_btn.clicked.connect(lambda: self.pin_requested.emit(self.item_id))
        buttons.addWidget(pin_btn)

        if item["type"] == "image":
            note_btn = QPushButton("备注")
            note_btn.setObjectName("secondary")
            note_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            note_btn.clicked.connect(lambda: self.note_requested.emit(self.item_id))
            buttons.addWidget(note_btn)

        delete_btn = QPushButton("删除")
        delete_btn.setObjectName("danger")
        delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        delete_btn.clicked.connect(lambda: self.delete_requested.emit(self.item_id))
        buttons.addWidget(delete_btn)
        layout.addLayout(buttons)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.copy_requested.emit(self.item_id)
        super().mousePressEvent(event)
