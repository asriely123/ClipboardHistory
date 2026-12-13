"""历史记录卡片：内容预览、状态徽章与带图标操作。"""
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QVBoxLayout

from app.icons import apply_button_icon, make_action_icon
from app.theme import COLORS, ThemedCheckBox, apply_card_shadow
from app.utils import format_time

THUMBNAIL_SIZE = 160
THUMBNAIL_PADDING = 8
LONG_TEXT_CHARS = 100
LONG_TEXT_NEWLINES = 2


class ClickableLabel(QLabel):
    """可点击的标签，点击图片区域时发出信号（携带 Shift 键状态）。"""

    clicked = Signal(bool)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            shift_held = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            self.clicked.emit(shift_held)
            event.accept()  # 阻止事件冒泡到卡片，由卡片统一分流预览或多选
            return
        super().mousePressEvent(event)


class CardWidget(QFrame):
    """单条历史记录卡片；普通单击不复制，多选模式下用于选中。"""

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
        self._selection_mode = False
        self._selected = False
        self._permanent_btn = None
        self._more_btn = None
        self.setObjectName("card")
        self.setCursor(Qt.CursorShape.ArrowCursor)
        apply_card_shadow(self)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(14)

        # 多选勾选框（默认隐藏）
        self._checkbox = ThemedCheckBox()
        self._checkbox.toggled.connect(
            lambda checked: self.selection_changed.emit(self.item_id, bool(checked))
        )
        self._checkbox.hide()
        layout.addWidget(self._checkbox, 0, Qt.AlignmentFlag.AlignTop)

        # 类型图标或图片缩略图
        if item["type"] == "image":
            self._thumbnail = ClickableLabel()
            self._thumbnail.setObjectName("thumbnail")
            self._thumbnail.setFixedSize(THUMBNAIL_SIZE, THUMBNAIL_SIZE)
            self._thumbnail.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._thumbnail.setCursor(Qt.CursorShape.PointingHandCursor)
            self._thumbnail.setToolTip("点击查看大图")
            raw_image_path = item.get("image_path")
            pixmap = QPixmap(str(images_dir / raw_image_path)) if raw_image_path else QPixmap()
            if pixmap.isNull():
                self._thumbnail.setPixmap(make_action_icon("image").pixmap(42, 42))
            else:
                self._thumbnail.setPixmap(
                    pixmap.scaled(
                        THUMBNAIL_SIZE - THUMBNAIL_PADDING,
                        THUMBNAIL_SIZE - THUMBNAIL_PADDING,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
            self._thumbnail.clicked.connect(self._on_thumbnail_clicked)
            layout.addWidget(self._thumbnail)
        else:
            badge = QLabel()
            badge.setObjectName("type_badge")
            badge.setFixedSize(44, 44)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setPixmap(make_action_icon("text").pixmap(22, 22))
            layout.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)

        # 内容与时间
        content_box = QVBoxLayout()
        content_box.setSpacing(7)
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
                apply_button_icon(self._expand_btn, "chevron_down", COLORS["accent"])
                self._expand_btn.clicked.connect(self._toggle_expand)
                content_box.addWidget(self._expand_btn, 0, Qt.AlignmentFlag.AlignLeft)
        else:
            title_row = QHBoxLayout()
            title_row.setSpacing(6)
            image_title = QLabel("图片")
            image_title.setObjectName("card_title")
            title_row.addWidget(image_title)
            if str(item.get("image_path") or "").lower().endswith(".gif"):
                gif_badge = QLabel("GIF")
                gif_badge.setObjectName("gif_badge")
                title_row.addWidget(gif_badge)
            title_row.addStretch(1)
            content_box.addLayout(title_row)
        if item["note"]:
            note_label = QLabel(f"备注 · {item['note']}")
            note_label.setWordWrap(True)
            note_label.setObjectName("note")
            content_box.addWidget(note_label)
        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        if item["pinned"]:
            pin_label = QLabel("已置顶")
            pin_label.setObjectName("pin_badge")
            status_row.addWidget(pin_label)
        if item.get("permanent"):
            permanent_label = QLabel("永久保存")
            permanent_label.setObjectName("permanent_badge")
            status_row.addWidget(permanent_label)
        status_row.addStretch(1)
        if item["pinned"] or item.get("permanent"):
            content_box.addLayout(status_row)
        time_label = QLabel(format_time(item["updated_at"]))
        time_label.setObjectName("meta")
        content_box.addWidget(time_label)
        content_box.addStretch(1)
        layout.addLayout(content_box, 1)

        # 操作区：复制保持可见，低频管理动作收进稳定的“更多”入口。
        buttons = QVBoxLayout()
        buttons.setSpacing(8)
        copy_btn = QPushButton("复制")
        copy_btn.setObjectName("primary")
        copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        copy_btn.setMinimumWidth(112)
        apply_button_icon(copy_btn, "copy", "#FFFFFF")
        copy_btn.clicked.connect(lambda: self.copy_requested.emit(self.item_id))
        buttons.addWidget(copy_btn)

        more_menu = QMenu(self)
        more_menu.setCursor(Qt.CursorShape.PointingHandCursor)
        pin_action = more_menu.addAction("取消置顶" if item["pinned"] else "置顶")
        pin_action.setIcon(make_action_icon("pin", COLORS["pin"] if item["pinned"] else COLORS["accent"]))
        pin_action.triggered.connect(lambda _checked=False: self.pin_requested.emit(self.item_id))

        self._permanent_btn = more_menu.addAction(
            "取消永久保存" if item.get("permanent") else "永久保存"
        )
        self._permanent_btn.setIcon(
            make_action_icon(
                "bookmark",
                COLORS["success"] if item.get("permanent") else COLORS["accent"],
            )
        )
        self._permanent_btn.triggered.connect(
            lambda _checked=False: self.permanent_requested.emit(self.item_id)
        )

        if item["type"] == "image":
            note_action = more_menu.addAction("编辑备注")
            note_action.setIcon(make_action_icon("note", COLORS["accent"]))
            note_action.triggered.connect(
                lambda _checked=False: self.note_requested.emit(self.item_id)
            )

        more_menu.addSeparator()
        delete_action = more_menu.addAction("删除")
        delete_action.setIcon(make_action_icon("trash", COLORS["danger"]))
        delete_action.triggered.connect(
            lambda _checked=False: self.delete_requested.emit(self.item_id)
        )

        self._more_btn = QPushButton("更多")
        self._more_btn.setObjectName("secondary")
        self._more_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._more_btn.setMinimumWidth(112)
        apply_button_icon(self._more_btn, "more", COLORS["accent"])
        self._more_btn.setMenu(more_menu)
        buttons.addWidget(self._more_btn)
        buttons.addStretch(1)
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
            apply_button_icon(self._expand_btn, "chevron_up", COLORS["accent"])
        else:
            self._preview.setMaximumHeight(64)
            self._expand_btn.setText("展开")
            apply_button_icon(self._expand_btn, "chevron_down", COLORS["accent"])

    def _on_thumbnail_clicked(self, shift_held: bool) -> None:
        if self._selection_mode:
            self.card_clicked.emit(self.item_id, shift_held)
        else:
            self.image_preview_requested.emit(self.item_id)

    def set_selection_mode(self, enabled: bool) -> None:
        """多选模式下显示勾选框。"""
        self._selection_mode = bool(enabled)
        if self._checkbox is not None:
            self._checkbox.setVisible(self._selection_mode)
        if self._thumbnail is not None:
            self._thumbnail.setToolTip("点击勾选此记录" if self._selection_mode else "点击查看大图")
        self.setCursor(
            Qt.CursorShape.PointingHandCursor if self._selection_mode else Qt.CursorShape.ArrowCursor
        )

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
