"""历史记录卡片：类型图标、内容预览、时间与操作按钮。"""
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent, QPixmap
from PySide6.QtWidgets import QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from app.utils import format_time

THUMBNAIL_SIZE = 160
THUMBNAIL_PADDING = 8
LONG_TEXT_CHARS = 100
LONG_TEXT_NEWLINES = 2


class ClickableLabel(QLabel):
    """可点击的标签，点击图片区域时发出信号。"""

    clicked = Signal()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()  # 阻止事件冒泡到卡片，避免同时触发复制
            return
        super().mousePressEvent(event)


class CardWidget(QFrame):
    """单条历史记录卡片，单击卡片即复制内容。"""

    copy_requested = Signal(int)
    pin_requested = Signal(int)
    permanent_requested = Signal(int)
    delete_requested = Signal(int)
    note_requested = Signal(int)
    image_preview_requested = Signal(int)
    card_clicked = Signal(int, bool)
    selection_changed = Signal(int, bool)

    def __init__(self, item: dict, images_dir: Path, parent=None):
        super().__init__(parent)
        self.item_id = int(item["id"])
        self._expanded = False
        self._expand_btn = None
        self._thumbnail = None
        self._preview = None
        self._checkbox = None
        self._selected = False
        self._permanent_btn = None
        self.setObjectName("card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(12)

        # 多选勾选框（默认隐藏）
        self._checkbox = QCheckBox()
        self._checkbox.setCursor(Qt.CursorShape.PointingHandCursor)
        self._checkbox.toggled.connect(
            lambda checked: self.selection_changed.emit(self.item_id, bool(checked))
        )
        self._checkbox.hide()
        layout.addWidget(self._checkbox, 0, Qt.AlignmentFlag.AlignTop)

        # 类型图标或图片缩略图
        if item["type"] == "image":
            self._thumbnail = ClickableLabel()
            self._thumbnail.setFixedSize(THUMBNAIL_SIZE, THUMBNAIL_SIZE)
            self._thumbnail.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._thumbnail.setCursor(Qt.CursorShape.PointingHandCursor)
            self._thumbnail.setToolTip("点击查看大图")
            pixmap = QPixmap(str(images_dir / item["image_path"]))
            if pixmap.isNull():
                self._thumbnail.setText("图")
            else:
                self._thumbnail.setPixmap(
                    pixmap.scaled(
                        THUMBNAIL_SIZE - THUMBNAIL_PADDING,
                        THUMBNAIL_SIZE - THUMBNAIL_PADDING,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
            self._thumbnail.clicked.connect(lambda: self.image_preview_requested.emit(self.item_id))
            layout.addWidget(self._thumbnail)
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
            self._preview = QLabel(item["content"] or "")
            self._preview.setWordWrap(True)
            self._preview.setMaximumHeight(64)
            content_box.addWidget(self._preview)
            if self._is_long_text(item["content"] or ""):
                self._expand_btn = QPushButton("展开")
                self._expand_btn.setObjectName("expand")
                self._expand_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                self._expand_btn.setFixedHeight(26)
                self._expand_btn.clicked.connect(self._toggle_expand)
                content_box.addWidget(self._expand_btn, 0, Qt.AlignmentFlag.AlignLeft)
        else:
            title_row = QHBoxLayout()
            title_row.setSpacing(6)
            image_title = QLabel("图片")
            image_title.setStyleSheet("font-weight:bold;")
            title_row.addWidget(image_title)
            if str(item.get("image_path") or "").lower().endswith(".gif"):
                gif_badge = QLabel("GIF")
                gif_badge.setStyleSheet(
                    "background:#4A90D9; color:white; border-radius:4px; padding:1px 6px; font-size:11px;"
                )
                title_row.addWidget(gif_badge)
            title_row.addStretch(1)
            content_box.addLayout(title_row)
        if item["note"]:
            note_label = QLabel(f"备注：{item['note']}")
            note_label.setWordWrap(True)
            note_label.setStyleSheet("color:#4A90D9; font-size:12px;")
            content_box.addWidget(note_label)
        if item["pinned"]:
            pin_label = QLabel("★ 已置顶")
            pin_label.setStyleSheet("color:#F59E0B; font-size:12px; font-weight:bold;")
            content_box.addWidget(pin_label)
        if item.get("permanent"):
            permanent_label = QLabel("永久保存")
            permanent_label.setStyleSheet("color:#16A34A; font-size:12px; font-weight:bold;")
            content_box.addWidget(permanent_label)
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

        self._permanent_btn = QPushButton("取消永久保存" if item.get("permanent") else "永久保存")
        self._permanent_btn.setObjectName("permanent_active" if item.get("permanent") else "secondary")
        self._permanent_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._permanent_btn.clicked.connect(lambda: self.permanent_requested.emit(self.item_id))
        buttons.addWidget(self._permanent_btn)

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

    @staticmethod
    def _is_long_text(content: str) -> bool:
        return len(content) > LONG_TEXT_CHARS or content.count("\n") > LONG_TEXT_NEWLINES

    def _toggle_expand(self) -> None:
        if self._preview is None or self._expand_btn is None:
            return
        self._expanded = not self._expanded
        if self._expanded:
            self._preview.setMaximumHeight(16777215)
            self._expand_btn.setText("收起")
        else:
            self._preview.setMaximumHeight(64)
            self._expand_btn.setText("展开")

    def set_selection_mode(self, enabled: bool) -> None:
        """多选模式下显示勾选框。"""
        if self._checkbox is not None:
            self._checkbox.setVisible(bool(enabled))

    def set_selected(self, checked: bool) -> None:
        """设置勾选状态，并同步卡片高亮样式。"""
        self._selected = bool(checked)
        if self._checkbox is not None:
            self._checkbox.blockSignals(True)
            self._checkbox.setChecked(self._selected)
            self._checkbox.blockSignals(False)
        self.setProperty("selected", self._selected)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            shift_held = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            self.card_clicked.emit(self.item_id, shift_held)
            event.accept()
            return
        super().mousePressEvent(event)
