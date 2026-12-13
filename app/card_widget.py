"""历史记录卡片：内容预览、动态行高折叠、状态徽章与紧凑操作区。"""
from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import QPointF, QSize, Qt, Signal
from PySide6.QtGui import QAction, QColor, QMouseEvent, QPainter, QPixmap, QTextLayout, QTextOption
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QVBoxLayout

from app.constants import format_time
from app.icons import apply_button_icon, make_action_icon
from app.theme import COLORS, ThemedCheckBox

THUMBNAIL_SIZE = 160
THUMBNAIL_PADDING = 8
THUMBNAIL_CACHE_MAX = 200
LONG_TEXT_CHARS = 100
LONG_TEXT_NEWLINES = 2
COLLAPSED_PREVIEW_LINES = 3
COLLAPSED_PREVIEW_CHARS = 120

_THUMBNAIL_CACHE: OrderedDict[tuple[str, int, int, int], QPixmap] = OrderedDict()


def clear_thumbnail_cache() -> None:
    """清空缩略图内存缓存。"""
    _THUMBNAIL_CACHE.clear()


def load_thumbnail_pixmap(image_path: Path, max_size: int) -> QPixmap:
    """读取并按目标边长缩放图片缩略图（按文件指纹做 LRU 内存缓存）。"""
    try:
        stat = image_path.stat()
    except OSError:
        return QPixmap()
    key = (str(image_path), stat.st_mtime_ns, stat.st_size, max_size)
    cached = _THUMBNAIL_CACHE.get(key)
    if cached is not None:
        _THUMBNAIL_CACHE.move_to_end(key)
        return cached
    pixmap = QPixmap(str(image_path))
    if pixmap.isNull():
        return pixmap
    scaled = pixmap.scaled(
        max_size,
        max_size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    _THUMBNAIL_CACHE[key] = scaled
    while len(_THUMBNAIL_CACHE) > THUMBNAIL_CACHE_MAX:
        _THUMBNAIL_CACHE.popitem(last=False)
    return scaled


def build_collapsed_preview(content: str) -> str:
    """按行数与字数生成折叠态预览文本，避免高 DPI 下文字被强行腰斩。"""
    lines = content.splitlines()
    truncated = False
    if len(lines) > COLLAPSED_PREVIEW_LINES:
        text = "\n".join(lines[:COLLAPSED_PREVIEW_LINES])
        truncated = True
    else:
        text = content
    if len(text) > COLLAPSED_PREVIEW_CHARS:
        text = text[:COLLAPSED_PREVIEW_CHARS].rstrip()
        truncated = True
    return f"{text}…" if truncated and not text.endswith("…") else text


class ElidedPreviewLabel(QLabel):
    """支持按视觉行数精确省略的文本预览控件，彻底避免高 DPI 与窄宽度下的行腰斩。"""

    def __init__(self, text: str = "", max_lines: int = COLLAPSED_PREVIEW_LINES, parent=None):
        super().__init__(text, parent)
        self._full_text = text
        self._max_lines = max_lines
        self._elide_enabled = True
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.setWordWrap(True)
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def set_collapsed(self, collapsed: bool) -> None:
        self._elide_enabled = bool(collapsed)
        self.updateGeometry()
        self.update()

    def _layout_visual_lines(self, width: int) -> tuple[list[str], bool]:
        """将文本按给定宽度拆成视觉行；折叠时截断到 max_lines 并标明是否省略。"""
        avail_w = max(40, width)
        opt = QTextOption()
        opt.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        paragraphs = self._full_text.split("\n")
        visual_lines: list[str] = []
        limit = self._max_lines if self._elide_enabled else None

        for p_idx, para in enumerate(paragraphs):
            if not para:
                visual_lines.append("")
                if limit is not None and len(visual_lines) >= limit:
                    has_more = p_idx < len(paragraphs) - 1
                    return visual_lines[:limit], has_more
                continue
            tl = QTextLayout(para, self.font())
            tl.setTextOption(opt)
            tl.beginLayout()
            while True:
                line = tl.createLine()
                if not line.isValid():
                    break
                line.setLineWidth(avail_w)
                start = line.textStart()
                length = line.textLength()
                visual_lines.append(para[start : start + length])
                if limit is not None and len(visual_lines) >= limit:
                    rest = para[start + length :]
                    has_more = bool(rest) or (p_idx < len(paragraphs) - 1)
                    if has_more:
                        last_src = para[start:]
                        elided = self.fontMetrics().elidedText(
                            last_src, Qt.TextElideMode.ElideRight, avail_w
                        )
                        if not elided.endswith("…"):
                            elided = self.fontMetrics().elidedText(
                                f"{visual_lines[-1]}…", Qt.TextElideMode.ElideRight, avail_w
                            )
                        visual_lines[-1] = elided
                    tl.endLayout()
                    return visual_lines[:limit], has_more
            tl.endLayout()
        return visual_lines or [""], False

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        lines, _ = self._layout_visual_lines(width)
        line_h = max(18, self.fontMetrics().lineSpacing())
        return len(lines) * line_h + 2

    def sizeHint(self) -> QSize:  # noqa: N802
        w = self.width() if self.width() > 40 else 480
        return QSize(w, self.heightForWidth(w))

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        line_h = max(18, self.fontMetrics().lineSpacing())
        return QSize(80, line_h + 2)

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        lines, _ = self._layout_visual_lines(self.width())
        fm = self.fontMetrics()
        line_h = max(18, fm.lineSpacing())
        ascent = fm.ascent()
        painter = QPainter(self)
        painter.setFont(self.font())
        painter.setPen(QColor(COLORS["text"]))
        for idx, line_text in enumerate(lines):
            y = idx * line_h + ascent
            painter.drawText(QPointF(0.0, float(y)), line_text)
        painter.end()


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
        self._full_text = item.get("content") or ""
        self._collapsed_text = build_collapsed_preview(self._full_text)
        self._expanded = False
        self._collapsed_height = 66
        self._expand_btn: QPushButton | None = None
        self._thumbnail: ClickableLabel | None = None
        self._preview: QLabel | None = None
        self._checkbox: ThemedCheckBox | None = None
        self._selection_mode = False
        self._selected = False
        self._focused = False
        self._permanent_action: QAction | None = None
        self._pin_btn: QPushButton | None = None
        self._more_btn: QPushButton | None = None
        self.setObjectName("card")
        self.setCursor(Qt.CursorShape.ArrowCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 11, 14, 11)
        layout.setSpacing(12)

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
            target_size = THUMBNAIL_SIZE - THUMBNAIL_PADDING
            scaled = (
                load_thumbnail_pixmap(images_dir / raw_image_path, target_size)
                if raw_image_path
                else QPixmap()
            )
            if scaled.isNull():
                self._thumbnail.setPixmap(make_action_icon("image").pixmap(42, 42))
            else:
                self._thumbnail.setPixmap(scaled)
            self._thumbnail.clicked.connect(self._on_thumbnail_clicked)
            layout.addWidget(self._thumbnail)
        else:
            badge = QLabel()
            badge.setObjectName("type_badge")
            badge.setFixedSize(40, 40)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setPixmap(make_action_icon("text").pixmap(20, 20))
            layout.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)

        # 内容与时间
        content_box = QVBoxLayout()
        content_box.setSpacing(5)
        if item["type"] == "text":
            is_long = self._is_long_text(self._full_text)
            self._preview = ElidedPreviewLabel(self._full_text, max_lines=COLLAPSED_PREVIEW_LINES)
            self._preview.set_collapsed(is_long)
            line_h = max(18, self._preview.fontMetrics().lineSpacing())
            self._collapsed_height = line_h * COLLAPSED_PREVIEW_LINES + 2
            content_box.addWidget(self._preview)
            if is_long:
                self._expand_btn = QPushButton("展开")
                self._expand_btn.setObjectName("expand")
                self._expand_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                self._expand_btn.setFixedHeight(24)
                apply_button_icon(self._expand_btn, "chevron_down", COLORS["accent"])
                self._expand_btn.clicked.connect(self.toggle_expand)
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

        meta_row = QHBoxLayout()
        meta_row.setSpacing(6)
        if item["pinned"]:
            pin_label = QLabel("已置顶")
            pin_label.setObjectName("pin_badge")
            meta_row.addWidget(pin_label)
        if item.get("permanent"):
            permanent_label = QLabel("永久保存")
            permanent_label.setObjectName("permanent_badge")
            meta_row.addWidget(permanent_label)
        time_label = QLabel(format_time(item["updated_at"]))
        time_label.setObjectName("meta")
        meta_row.addWidget(time_label)
        meta_row.addStretch(1)
        content_box.addLayout(meta_row)
        content_box.addStretch(1)
        layout.addLayout(content_box, 1)

        # 紧凑水平操作区：主操作「复制」+ 高频「置顶」快捷图标 +「更多」菜单
        actions_col = QVBoxLayout()
        actions_col.setSpacing(0)
        actions_row = QHBoxLayout()
        actions_row.setSpacing(6)

        copy_btn = QPushButton("复制")
        copy_btn.setObjectName("primary")
        copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        copy_btn.setMinimumWidth(82)
        copy_btn.setFixedHeight(34)
        apply_button_icon(copy_btn, "copy", COLORS["on_accent"])
        copy_btn.clicked.connect(lambda: self.copy_requested.emit(self.item_id))
        actions_row.addWidget(copy_btn)

        is_pinned = bool(item["pinned"])
        self._pin_btn = QPushButton()
        self._pin_btn.setObjectName("icon_btn")
        self._pin_btn.setProperty("pinned", is_pinned)
        self._pin_btn.setFixedSize(34, 34)
        self._pin_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pin_btn.setToolTip("取消置顶" if is_pinned else "置顶")
        apply_button_icon(
            self._pin_btn,
            "pin",
            COLORS["pin"] if is_pinned else COLORS["accent"],
        )
        self._pin_btn.clicked.connect(lambda: self.pin_requested.emit(self.item_id))
        actions_row.addWidget(self._pin_btn)

        more_menu = QMenu(self)
        more_menu.setCursor(Qt.CursorShape.PointingHandCursor)
        pin_action = more_menu.addAction("取消置顶" if is_pinned else "置顶")
        pin_action.setIcon(make_action_icon("pin", COLORS["pin"] if is_pinned else COLORS["accent"]))
        pin_action.triggered.connect(lambda _checked=False: self.pin_requested.emit(self.item_id))

        self._permanent_action = more_menu.addAction(
            "取消永久保存" if item.get("permanent") else "永久保存"
        )
        self._permanent_action.setIcon(
            make_action_icon(
                "bookmark",
                COLORS["success"] if item.get("permanent") else COLORS["accent"],
            )
        )
        self._permanent_action.triggered.connect(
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
        self._more_btn.setMinimumWidth(76)
        self._more_btn.setFixedHeight(34)
        apply_button_icon(self._more_btn, "more", COLORS["accent"])
        self._more_btn.setMenu(more_menu)
        actions_row.addWidget(self._more_btn)

        actions_col.addLayout(actions_row)
        actions_col.addStretch(1)
        layout.addLayout(actions_col)

    @staticmethod
    def _is_long_text(content: str) -> bool:
        return len(content) > LONG_TEXT_CHARS or content.count("\n") > LONG_TEXT_NEWLINES

    @property
    def is_expanded(self) -> bool:
        return self._expanded

    @property
    def has_expand_button(self) -> bool:
        return self._expand_btn is not None

    @property
    def collapsed_height(self) -> int:
        return self._collapsed_height

    def more_actions(self) -> list[QAction]:
        """返回「更多」菜单中的非分隔符管理动作列表。"""
        if self._more_btn is None or self._more_btn.menu() is None:
            return []
        return [a for a in self._more_btn.menu().actions() if not a.isSeparator()]

    def permanent_action_text(self) -> str:
        return self._permanent_action.text() if self._permanent_action is not None else ""

    def toggle_expand(self) -> None:
        if self._preview is None or self._expand_btn is None:
            return
        self._expanded = not self._expanded
        self._preview.set_collapsed(not self._expanded)
        if self._expanded:
            self._expand_btn.setText("收起")
            apply_button_icon(self._expand_btn, "chevron_up", COLORS["accent"])
        else:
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

    def set_focused(self, focused: bool) -> None:
        """设置键盘导航焦点态。"""
        focused_bool = bool(focused)
        if self._focused == focused_bool:
            return
        self._focused = focused_bool
        self.setProperty("focused", self._focused)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            shift_held = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            self.card_clicked.emit(self.item_id, shift_held)
            event.accept()
            return
        super().mousePressEvent(event)
