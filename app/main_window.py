"""主窗口：淡粉卡片界面、键盘效率流、搜索防抖、分页加载、记录模式警示与批量操作。"""
from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from app.card_widget import CardWidget
from app.clipboard_watcher import copy_item_to_clipboard
from app.constants import RECORD_MODE_OPTIONS
from app.icons import apply_button_icon, make_action_icon
from app.image_preview_dialog import ImagePreviewDialog
from app.settings_dialog import SettingsDialog
from app.storage import Storage
from app.theme import COLORS, NoteEditDialog, ThemedComboBox, ToastBanner, apply_card_shadow

if TYPE_CHECKING:
    from app.clipboard_watcher import ClipboardWatcher

MODE_BANNER_MESSAGES = {
    "paused": "当前已暂停记录，新复制的内容不会被保存（已存记录仍可正常查看与复制）",
    "text": "当前为「仅记录文字」模式，新复制的图片不会被保存",
    "image": "当前为「仅记录图片」模式，新复制的文字不会被保存",
}


class MainWindow(QMainWindow):
    """历史剪贴板主窗口。"""

    PAGE_SIZE = 100
    SEARCH_DEBOUNCE_MS = 180

    record_mode_changed = Signal(str)

    def __init__(self, storage: Storage, watcher: "ClipboardWatcher | None" = None):
        super().__init__()
        self._storage = storage
        self._watcher = watcher
        self._allow_quit = False
        self._cards: list[QWidget] = []
        self._multi_mode = False
        self._selection: set[int] = set()
        self._anchor_idx: int | None = None
        self._focused_item_id: int | None = None
        self._display_limit = self.PAGE_SIZE
        self._total_count = 0
        self._load_more_btn: QPushButton | None = None

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(self.SEARCH_DEBOUNCE_MS)
        self._search_timer.timeout.connect(lambda: self.refresh(reset_limit=True))

        self.setWindowTitle("历史剪贴板")
        self.resize(980, 700)
        self.setMinimumSize(820, 560)
        self._build_ui()
        self._setup_shortcuts()
        self._toast = ToastBanner(self._root)
        self.refresh()

    def _build_ui(self) -> None:
        root = QWidget()
        self._root = root
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 18, 20, 12)
        layout.setSpacing(12)

        toolbar = QFrame()
        toolbar.setObjectName("toolbar")
        apply_card_shadow(toolbar, strength=24)
        top = QHBoxLayout(toolbar)
        top.setContentsMargins(12, 10, 12, 10)
        top.setSpacing(8)
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("搜索文字或图片备注…（Ctrl+F）")
        self._search_edit.setClearButtonEnabled(True)
        self._search_edit.setFixedHeight(40)
        self._search_edit.addAction(
            make_action_icon("search", COLORS["accent"]),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self._search_edit.textChanged.connect(self._on_search_text_changed)
        self._search_edit.installEventFilter(self)
        top.addWidget(self._search_edit, 1)

        self._type_combo = ThemedComboBox()
        self._type_combo.addItem("全部类型", "all")
        self._type_combo.addItem("仅文字", "text")
        self._type_combo.addItem("仅图片", "image")
        self._type_combo.setFixedHeight(40)
        self._type_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self._type_combo.view().setCursor(Qt.CursorShape.PointingHandCursor)
        self._type_combo.currentIndexChanged.connect(lambda: self.refresh(reset_limit=True))
        top.addWidget(self._type_combo)

        self._permanent_combo = ThemedComboBox()
        self._permanent_combo.addItem("全部保存", "all")
        self._permanent_combo.addItem("仅临时", "temp")
        self._permanent_combo.addItem("仅永久", "permanent")
        self._permanent_combo.setFixedHeight(40)
        self._permanent_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self._permanent_combo.view().setCursor(Qt.CursorShape.PointingHandCursor)
        self._permanent_combo.currentIndexChanged.connect(lambda: self.refresh(reset_limit=True))
        top.addWidget(self._permanent_combo)

        self._record_combo = ThemedComboBox()
        for mode, label, _ in RECORD_MODE_OPTIONS:
            self._record_combo.addItem(label, mode)
        self._record_combo.setFixedHeight(40)
        self._record_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self._record_combo.view().setCursor(Qt.CursorShape.PointingHandCursor)
        self._record_combo.currentIndexChanged.connect(self._on_record_mode_changed)
        top.addWidget(self._record_combo)

        self._multi_btn = QPushButton("多选")
        self._multi_btn.setCheckable(True)
        self._multi_btn.setFixedHeight(40)
        self._multi_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_button_icon(self._multi_btn, "multi", COLORS["accent"])
        self._multi_btn.toggled.connect(self._on_multi_toggled)
        top.addWidget(self._multi_btn)

        self._settings_btn = QPushButton("设置")
        self._settings_btn.setFixedHeight(40)
        self._settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_button_icon(self._settings_btn, "settings", COLORS["accent"])
        self._settings_btn.clicked.connect(self._open_settings)
        top.addWidget(self._settings_btn)
        layout.addWidget(toolbar)

        # 非正常记录模式警示横幅（暂停 / 仅文字 / 仅图片时显示）
        self._mode_banner = QFrame()
        self._mode_banner.setObjectName("mode_banner")
        banner_layout = QHBoxLayout(self._mode_banner)
        banner_layout.setContentsMargins(14, 8, 10, 8)
        banner_layout.setSpacing(10)
        self._mode_banner_icon = QLabel()
        self._mode_banner_icon.setFixedSize(18, 18)
        self._mode_banner_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._mode_banner_label = QLabel("")
        self._mode_banner_label.setObjectName("mode_banner_text")
        self._mode_banner_label.setWordWrap(True)
        self._restore_mode_btn = QPushButton("恢复正常记录")
        self._restore_mode_btn.setObjectName("secondary")
        self._restore_mode_btn.setFixedHeight(30)
        self._restore_mode_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_button_icon(self._restore_mode_btn, "history", COLORS["accent"], size=14)
        self._restore_mode_btn.clicked.connect(self.restore_normal_record_mode)
        banner_layout.addWidget(self._mode_banner_icon)
        banner_layout.addWidget(self._mode_banner_label, 1)
        banner_layout.addWidget(self._restore_mode_btn)
        self._mode_banner.hide()
        layout.addWidget(self._mode_banner)

        self._update_record_ui()  # 启动时恢复上次保存的记录模式与横幅状态

        self._selection_bar = QFrame()
        self._selection_bar.setObjectName("selection_bar")
        selection_layout = QHBoxLayout(self._selection_bar)
        selection_layout.setContentsMargins(12, 8, 10, 8)
        self._selection_label = QLabel("已选 0 项")
        self._selection_label.setObjectName("selection_count")
        self._delete_selected_btn = QPushButton("删除所选")
        self._delete_selected_btn.setObjectName("danger")
        self._delete_selected_btn.setEnabled(False)
        self._delete_selected_btn.setCursor(Qt.CursorShape.ForbiddenCursor)
        apply_button_icon(self._delete_selected_btn, "trash", COLORS["danger"])
        self._delete_selected_btn.clicked.connect(self.delete_selected)
        self._exit_multi_btn = QPushButton("退出多选")
        self._exit_multi_btn.setObjectName("secondary")
        self._exit_multi_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_button_icon(self._exit_multi_btn, "multi", COLORS["accent"])
        self._exit_multi_btn.clicked.connect(lambda: self.set_multi_mode(False))
        selection_layout.addWidget(self._selection_label)
        selection_layout.addStretch(1)
        selection_layout.addWidget(self._delete_selected_btn)
        selection_layout.addWidget(self._exit_multi_btn)
        self._selection_bar.hide()
        layout.addWidget(self._selection_bar)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll_container = QWidget()
        self._scroll_container.setObjectName("scroll_container")
        self._cards_layout = QVBoxLayout(self._scroll_container)
        self._cards_layout.setContentsMargins(6, 4, 10, 10)
        self._cards_layout.setSpacing(10)
        self._cards_layout.addStretch(1)
        self._scroll.setWidget(self._scroll_container)
        layout.addWidget(self._scroll, 1)

        self.setCentralWidget(root)
        self.statusBar().showMessage("")

    def _setup_shortcuts(self) -> None:
        self._shortcut_find = QShortcut(QKeySequence("Ctrl+F"), self)
        self._shortcut_find.setContext(Qt.ShortcutContext.WindowShortcut)
        self._shortcut_find.activated.connect(self.focus_search)

        self._shortcut_escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self._shortcut_escape.setContext(Qt.ShortcutContext.WindowShortcut)
        self._shortcut_escape.activated.connect(self.handle_escape)

        self._shortcut_select_all = QShortcut(QKeySequence("Ctrl+A"), self)
        self._shortcut_select_all.setContext(Qt.ShortcutContext.WindowShortcut)
        self._shortcut_select_all.activated.connect(self._on_ctrl_a_shortcut)

        self._shortcut_delete = QShortcut(QKeySequence(Qt.Key.Key_Delete), self)
        self._shortcut_delete.setContext(Qt.ShortcutContext.WindowShortcut)
        self._shortcut_delete.activated.connect(self._on_delete_shortcut)

    # ---------- 键盘效率流 ----------

    def focus_search(self, *, select_all: bool = True) -> None:
        """聚焦搜索框，便于呼出窗口或按 Ctrl+F 后直接输入。"""
        self._search_edit.setFocus(Qt.FocusReason.ShortcutFocusReason)
        if select_all and self._search_edit.text():
            self._search_edit.selectAll()

    def handle_escape(self) -> None:
        """Esc 三级回退：退出多选 → 清空搜索 → 隐藏主窗口。"""
        if self._multi_mode:
            self.set_multi_mode(False)
            return
        if self._search_edit.text():
            self.set_search_text("", immediate=True)
            self.focus_search(select_all=False)
            return
        self.hide()

    def focused_item_id(self) -> int | None:
        return self._focused_item_id

    def _apply_focus_ui(self) -> None:
        focused_card: CardWidget | None = None
        for card in self.card_widgets():
            is_focused = card.item_id == self._focused_item_id
            card.set_focused(is_focused)
            if is_focused:
                focused_card = card
        if focused_card is not None:
            self._scroll.ensureWidgetVisible(focused_card, 0, 24)

    def move_focus(self, delta: int) -> int | None:
        """按方向键上下移动键盘焦点卡片。"""
        order = self.card_ids()
        if not order:
            self._focused_item_id = None
            return None
        if self._focused_item_id not in order:
            next_idx = 0 if delta >= 0 else len(order) - 1
        else:
            cur = order.index(self._focused_item_id)
            next_idx = max(0, min(len(order) - 1, cur + delta))
        self._focused_item_id = order[next_idx]
        self._apply_focus_ui()
        return self._focused_item_id

    def copy_focused_item(self) -> bool:
        """复制当前键盘焦点卡片（无焦点时默认复制第 1 条可见记录）。"""
        order = self.card_ids()
        if not order:
            return False
        target = self._focused_item_id if self._focused_item_id in order else order[0]
        self._focused_item_id = target
        self._apply_focus_ui()
        return self.copy_item(target)

    def select_all_visible(self) -> int:
        """多选模式下全选当前所有可见卡片。"""
        if not self._multi_mode:
            return 0
        ids = self.card_ids()
        self._selection = set(ids)
        self._anchor_idx = len(ids) - 1 if ids else None
        self._apply_selection_ui()
        return len(self._selection)

    def _on_ctrl_a_shortcut(self) -> None:
        if self._search_edit.hasFocus():
            self._search_edit.selectAll()
            return
        if self._multi_mode:
            self.select_all_visible()

    def _on_delete_shortcut(self) -> None:
        if self._search_edit.hasFocus():
            return
        if self._multi_mode and self._selection:
            self.delete_selected()

    def eventFilter(self, watched, event) -> bool:
        if watched is self._search_edit and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key == Qt.Key.Key_Down:
                self.move_focus(1)
                return True
            if key == Qt.Key.Key_Up:
                self.move_focus(-1)
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                if self._search_timer.isActive():
                    self.refresh(reset_limit=True)
                if self.copy_focused_item():
                    return True
        return super().eventFilter(watched, event)

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if key == Qt.Key.Key_Down:
            self.move_focus(1)
            event.accept()
            return
        if key == Qt.Key.Key_Up:
            self.move_focus(-1)
            event.accept()
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            focus_widget = self.focusWidget()
            if not isinstance(focus_widget, QPushButton) and self.copy_focused_item():
                event.accept()
                return
        super().keyPressEvent(event)

    # ---------- 列表与分页 ----------

    def _current_filters(self) -> tuple[str, str, str]:
        return (
            self._search_edit.text().strip(),
            self._type_combo.currentData() or "all",
            self._permanent_combo.currentData() or "all",
        )

    def _on_search_text_changed(self) -> None:
        self._search_timer.start()

    def _create_card(self, item: dict) -> CardWidget:
        card = CardWidget(item, self._storage.images_dir)
        card.copy_requested.connect(self.copy_item)
        card.pin_requested.connect(self.toggle_pin)
        card.permanent_requested.connect(self.toggle_permanent)
        card.delete_requested.connect(self.request_delete)
        card.note_requested.connect(self.edit_note)
        card.image_preview_requested.connect(self._show_image_preview)
        card.card_clicked.connect(self._on_card_clicked)
        card.selection_changed.connect(self._on_selection_changed)
        card.set_selection_mode(self._multi_mode)
        card.set_selected(card.item_id in self._selection)
        card.set_focused(card.item_id == self._focused_item_id)
        return card

    def _remove_load_more_button(self) -> None:
        if self._load_more_btn is not None:
            self._cards_layout.removeWidget(self._load_more_btn)
            self._load_more_btn.deleteLater()
            self._load_more_btn = None

    def _sync_load_more_button(self) -> None:
        self._remove_load_more_button()
        loaded = len(self.card_widgets())
        if loaded < self._total_count:
            remaining = self._total_count - loaded
            btn = QPushButton(f"加载更多（还有 {remaining} 条）")
            btn.setObjectName("secondary")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(38)
            btn.clicked.connect(self.load_more_items)
            self._cards_layout.insertWidget(self._cards_layout.count() - 1, btn)
            self._load_more_btn = btn

    def _update_status_bar(self) -> None:
        loaded = len(self.card_widgets())
        days = self._storage.settings.retention_days
        if loaded < self._total_count:
            self.statusBar().showMessage(
                f"已显示 {loaded} / 共 {self._total_count} 条记录 · 保留 {days} 天"
            )
        else:
            self.statusBar().showMessage(f"共 {self._total_count} 条记录 · 保留 {days} 天")

    def refresh(self, *, reset_limit: bool = False) -> None:
        self._search_timer.stop()
        if reset_limit:
            self._display_limit = self.PAGE_SIZE

        search, item_type, permanent_filter = self._current_filters()
        self._total_count = self._storage.count_filtered_items(
            search=search,
            item_type=item_type,
            permanent_filter=permanent_filter,
        )
        items = self._storage.get_items(
            search=search,
            item_type=item_type,
            permanent_filter=permanent_filter,
            limit=self._display_limit,
            offset=0,
        )

        scrollbar = self._scroll.verticalScrollBar()
        old_value = scrollbar.value() if self._cards else 0

        self._load_more_btn = None
        while self._cards_layout.count() > 1:
            layout_item = self._cards_layout.takeAt(0)
            widget = layout_item.widget()
            if widget is not None:
                widget.deleteLater()
        self._cards = []

        if not items:
            is_filtered = bool(search) or item_type != "all" or permanent_filter != "all"
            empty = QFrame()
            empty.setObjectName("settings_group")
            empty.setMinimumHeight(180)
            empty_layout = QVBoxLayout(empty)
            empty_layout.setContentsMargins(24, 24, 24, 24)
            empty_layout.setSpacing(12)
            empty_layout.addStretch(1)
            empty_icon = QLabel()
            empty_icon.setObjectName("empty_icon")
            empty_icon.setFixedSize(56, 56)
            empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_icon.setPixmap(make_action_icon("history", COLORS["accent"]).pixmap(28, 28))
            empty_layout.addWidget(empty_icon, 0, Qt.AlignmentFlag.AlignCenter)
            empty_text = QLabel(
                "没有符合当前搜索或筛选条件的记录"
                if is_filtered
                else "暂无记录，复制文字或图片后会自动显示在这里"
            )
            empty_text.setObjectName("empty")
            empty_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_layout.addWidget(empty_text)
            empty_layout.addStretch(1)
            apply_card_shadow(empty, strength=22)
            self._cards_layout.insertWidget(0, empty)
            self._cards.append(empty)
        else:
            for item in items:
                card = self._create_card(item)
                self._cards_layout.insertWidget(self._cards_layout.count() - 1, card)
                self._cards.append(card)
            self._sync_load_more_button()

        visible_ids = {card.item_id for card in self.card_widgets()}
        self._selection.intersection_update(visible_ids)
        self._anchor_idx = None
        if self._focused_item_id not in visible_ids:
            self._focused_item_id = None
        if self._multi_mode:
            self._apply_selection_ui()

        self._update_status_bar()
        QTimer.singleShot(0, lambda: self._restore_scroll(scrollbar, old_value))

    def load_more_items(self) -> int:
        """增量加载下一页记录并追加到列表底部，返回本次新增条数。"""
        loaded = len(self.card_widgets())
        search, item_type, permanent_filter = self._current_filters()
        self._total_count = self._storage.count_filtered_items(
            search=search,
            item_type=item_type,
            permanent_filter=permanent_filter,
        )
        if loaded >= self._total_count:
            self._sync_load_more_button()
            self._update_status_bar()
            return 0

        self._remove_load_more_button()
        more = self._storage.get_items(
            search=search,
            item_type=item_type,
            permanent_filter=permanent_filter,
            limit=self.PAGE_SIZE,
            offset=loaded,
        )
        for item in more:
            card = self._create_card(item)
            self._cards_layout.insertWidget(self._cards_layout.count() - 1, card)
            self._cards.append(card)

        self._display_limit = max(self._display_limit, loaded + len(more))
        self._sync_load_more_button()
        self._update_status_bar()
        return len(more)

    def _restore_scroll(self, scrollbar, old_value: int) -> None:
        if not isValid(scrollbar):
            return
        scrollbar.setValue(min(old_value, scrollbar.maximum()))

    # ---------- 公开查询与筛选接口 ----------

    def card_widgets(self) -> list[CardWidget]:
        return [card for card in self._cards if isinstance(card, CardWidget)]

    def card_ids(self) -> list[int]:
        return [card.item_id for card in self.card_widgets()]

    def has_more_items(self) -> bool:
        return self._load_more_btn is not None

    def selected_ids(self) -> set[int]:
        return set(self._selection)

    def mode_banner_visible(self) -> bool:
        return not self._mode_banner.isHidden()

    def set_search_text(self, text: str, *, immediate: bool = True) -> None:
        self._search_edit.setText(text)
        if immediate:
            self.refresh(reset_limit=True)

    def set_type_filter(self, item_type: str) -> None:
        index = self._type_combo.findData(item_type)
        if index >= 0:
            self._type_combo.setCurrentIndex(index)

    def set_permanent_filter(self, permanent_filter: str) -> None:
        index = self._permanent_combo.findData(permanent_filter)
        if index >= 0:
            self._permanent_combo.setCurrentIndex(index)

    def show_toast(self, text: str) -> None:
        self._toast.show_message(text)

    # ---------- 卡片动作 ----------

    def copy_item(self, item_id: int) -> bool:
        item = self._storage.get_item(item_id)
        if not item:
            return False
        ok, message = copy_item_to_clipboard(item, self._storage.images_dir, self._watcher)
        self.show_toast(message)
        return ok

    def toggle_pin(self, item_id: int) -> None:
        item = self._storage.get_item(item_id)
        if not item:
            return
        self._storage.set_pinned(item_id, not item["pinned"])
        self.refresh()

    def toggle_permanent(self, item_id: int) -> None:
        item = self._storage.get_item(item_id)
        if not item:
            return
        self._storage.set_permanent(item_id, not item["permanent"])
        self.show_toast("已永久保存" if not item["permanent"] else "已取消永久保存")
        self.refresh()

    def request_delete(self, item_id: int) -> None:
        if not self._confirm_delete():
            return
        self._storage.delete_item(item_id)
        self._selection.discard(item_id)
        self.show_toast("已删除")
        self.refresh()

    def _confirm_delete(self) -> bool:
        return self._confirm_delete_dialog("确定删除这条记录吗？删除后无法恢复。")

    def _confirm_delete_dialog(self, text: str, title: str = "删除确认") -> bool:
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(text)
        box.setIcon(QMessageBox.Icon.Warning)
        yes_btn = box.addButton("删除", QMessageBox.ButtonRole.DestructiveRole)
        yes_btn.setObjectName("danger")
        yes_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_button_icon(yes_btn, "trash", COLORS["danger"])
        cancel_btn = box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        cancel_btn.setObjectName("secondary")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        box.exec()
        return box.clickedButton() is yes_btn

    # ---------- 多选与批量删除 ----------

    def _on_multi_toggled(self, checked: bool) -> None:
        self.set_multi_mode(bool(checked))

    def set_multi_mode(self, enabled: bool) -> None:
        self._multi_mode = bool(enabled)
        self._multi_btn.blockSignals(True)
        self._multi_btn.setChecked(self._multi_mode)
        self._multi_btn.blockSignals(False)
        # 退出入口已固定在多选操作栏；工具栏文字保持不变，避免控件变宽挤出「设置」。
        self._multi_btn.setText("多选")
        self._selection_bar.setVisible(self._multi_mode)
        self._selection.clear()
        self._anchor_idx = None
        self._apply_selection_ui()

    def _on_card_clicked(self, item_id: int, shift_held: bool) -> None:
        self._focused_item_id = item_id
        self._apply_focus_ui()
        if not self._multi_mode:
            return
        order = self.card_ids()
        if item_id not in order:
            return
        idx = order.index(item_id)
        if shift_held and self._anchor_idx is not None:
            lo, hi = sorted((self._anchor_idx, idx))
            self._selection.update(order[lo : hi + 1])
        else:
            if item_id in self._selection:
                self._selection.discard(item_id)
            else:
                self._selection.add(item_id)
            self._anchor_idx = idx
        self._apply_selection_ui()

    def _on_selection_changed(self, item_id: int, checked: bool) -> None:
        if not self._multi_mode:
            return
        if checked:
            self._selection.add(item_id)
            order = self.card_ids()
            if item_id in order:
                self._anchor_idx = order.index(item_id)
        else:
            self._selection.discard(item_id)
        self._apply_selection_ui()

    def _apply_selection_ui(self) -> None:
        for card in self.card_widgets():
            card.set_selection_mode(self._multi_mode)
            card.set_selected(card.item_id in self._selection)
        count = len(self._selection)
        self._selection_label.setText(f"已选 {count} 项")
        self._delete_selected_btn.setEnabled(count > 0)
        self._delete_selected_btn.setCursor(
            Qt.CursorShape.PointingHandCursor if count > 0 else Qt.CursorShape.ForbiddenCursor
        )

    def delete_selected(self) -> None:
        if not self._selection:
            return
        count = len(self._selection)
        if not self._confirm_delete_batch(count):
            return
        self._storage.delete_items(list(self._selection))
        self._selection.clear()
        self._anchor_idx = None
        self.show_toast(f"已删除 {count} 条记录")
        self.refresh()

    def _confirm_delete_batch(self, count: int) -> bool:
        return self._confirm_delete_dialog(
            f"确定删除选中的 {count} 条记录吗？删除后无法恢复。",
            "批量删除确认",
        )

    def _prompt_note(self, current_note: str) -> tuple[str, bool]:
        dialog = NoteEditDialog(current_note, self)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        return dialog.note_text(), accepted

    def edit_note(self, item_id: int) -> None:
        item = self._storage.get_item(item_id)
        if not item:
            return
        note, ok = self._prompt_note(item["note"] or "")
        if ok:
            self._storage.set_note(item_id, note)
            self.refresh()

    def _show_image_preview(self, item_id: int) -> None:
        item = self._storage.get_item(item_id)
        if not item:
            return
        raw_path = item.get("image_path")
        if not raw_path:
            self.show_toast("图片文件不存在")
            return
        image_path = self._storage.images_dir / raw_path
        if not image_path.is_file():
            self.show_toast("图片文件不存在")
            return
        dialog = ImagePreviewDialog(image_path, lambda: self.copy_item(item_id), self)
        dialog.exec()

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self._storage, self)
        dialog.settings_saved.connect(self._on_settings_saved)
        dialog.exec()

    def _on_settings_saved(self) -> None:
        self._update_record_ui()
        self.record_mode_changed.emit(self._storage.settings.record_mode)
        removed = self._storage.cleanup_expired()
        if removed:
            self.show_toast(f"已清理 {removed} 条过期记录")
        self.refresh()

    def _on_record_mode_changed(self) -> None:
        settings = self._storage.settings
        settings.record_mode = self._record_combo.currentData() or "all"
        self._storage.save_settings(settings)
        self._update_mode_banner()
        self.record_mode_changed.emit(settings.record_mode)

    def _update_mode_banner(self) -> None:
        mode = self._storage.settings.record_mode
        message = MODE_BANNER_MESSAGES.get(mode)
        if not message:
            self._mode_banner.hide()
            return
        is_paused = mode == "paused"
        icon_name = "pause" if is_paused else ("text" if mode == "text" else "image")
        icon_color = COLORS["danger"] if is_paused else COLORS["pin"]
        self._mode_banner_icon.setPixmap(make_action_icon(icon_name, icon_color).pixmap(16, 16))
        self._mode_banner_label.setText(message)
        self._mode_banner.setProperty("mode", mode)
        self._mode_banner_label.setProperty("mode", mode)
        for widget in (self._mode_banner, self._mode_banner_label):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        self._mode_banner.show()

    def _update_record_ui(self) -> None:
        mode = self._storage.settings.record_mode
        self._record_combo.blockSignals(True)
        index = self._record_combo.findData(mode)
        if index >= 0:
            self._record_combo.setCurrentIndex(index)
        self._record_combo.blockSignals(False)
        self._update_mode_banner()

    def set_record_mode(self, mode: str) -> None:
        settings = self._storage.settings
        if settings.record_mode != mode:
            settings.record_mode = mode
            self._storage.save_settings(settings)
        self._update_record_ui()

    def restore_normal_record_mode(self) -> None:
        """一键恢复「正常记录」模式并同步托盘。"""
        if self._storage.settings.record_mode != "all":
            self.set_record_mode("all")
            self.record_mode_changed.emit("all")
            self.show_toast("已恢复正常记录")

    def show_and_raise(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        self.focus_search(select_all=True)

    def toggle_visible(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.show_and_raise()

    def request_quit(self) -> None:
        self._allow_quit = True
        self.close()

    def closeEvent(self, event) -> None:
        if self._allow_quit:
            event.accept()
        else:
            event.ignore()
            self.hide()
