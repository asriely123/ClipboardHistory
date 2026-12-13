"""主窗口：淡粉卡片界面、搜索筛选、记录模式与批量操作。"""
from contextlib import nullcontext
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QMimeData, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QInputDialog,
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
from app.icons import apply_button_icon, make_action_icon
from app.image_preview_dialog import ImagePreviewDialog
from app.settings_dialog import SettingsDialog
from app.storage import Storage
from app.theme import COLORS, apply_card_shadow

if TYPE_CHECKING:
    from app.clipboard_watcher import ClipboardWatcher


class MainWindow(QMainWindow):
    """历史剪贴板主窗口。"""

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
        self.setWindowTitle("历史剪贴板")
        self.resize(980, 700)
        self.setMinimumSize(820, 560)
        self._build_ui()
        self._build_toast()
        self.refresh()

    def _build_ui(self) -> None:
        root = QWidget()
        self._root = root
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 18, 20, 12)
        layout.setSpacing(14)

        toolbar = QFrame()
        toolbar.setObjectName("toolbar")
        apply_card_shadow(toolbar, strength=24)
        top = QHBoxLayout(toolbar)
        top.setContentsMargins(12, 11, 12, 11)
        top.setSpacing(10)
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("搜索文字或图片备注…")
        self._search_edit.setClearButtonEnabled(True)
        self._search_edit.setFixedHeight(42)
        self._search_edit.addAction(
            make_action_icon("search", COLORS["accent"]),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self._search_edit.textChanged.connect(self.refresh)
        top.addWidget(self._search_edit, 1)

        self._type_combo = QComboBox()
        self._type_combo.addItem("全部", "all")
        self._type_combo.addItem("文字", "text")
        self._type_combo.addItem("图片", "image")
        self._type_combo.setFixedHeight(42)
        self._type_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self._type_combo.view().setCursor(Qt.CursorShape.PointingHandCursor)
        self._type_combo.currentIndexChanged.connect(self.refresh)
        top.addWidget(self._type_combo)

        self._permanent_combo = QComboBox()
        self._permanent_combo.addItem("全部", "all")
        self._permanent_combo.addItem("仅临时", "temp")
        self._permanent_combo.addItem("仅永久", "permanent")
        self._permanent_combo.setFixedHeight(42)
        self._permanent_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self._permanent_combo.view().setCursor(Qt.CursorShape.PointingHandCursor)
        self._permanent_combo.currentIndexChanged.connect(self.refresh)
        top.addWidget(self._permanent_combo)

        self._record_combo = QComboBox()
        self._record_combo.addItem("正常记录", "all")
        self._record_combo.addItem("仅记录文字", "text")
        self._record_combo.addItem("仅记录图片", "image")
        self._record_combo.addItem("暂停记录", "paused")
        self._record_combo.setFixedHeight(42)
        self._record_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self._record_combo.view().setCursor(Qt.CursorShape.PointingHandCursor)
        self._record_combo.currentIndexChanged.connect(self._on_record_mode_changed)
        top.addWidget(self._record_combo)
        self._update_record_ui()  # 启动时恢复上次保存的记录模式

        self._multi_btn = QPushButton("多选")
        self._multi_btn.setCheckable(True)
        self._multi_btn.setFixedHeight(42)
        self._multi_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_button_icon(self._multi_btn, "multi", COLORS["accent"])
        self._multi_btn.toggled.connect(self._on_multi_toggled)
        top.addWidget(self._multi_btn)

        self._settings_btn = QPushButton("设置")
        self._settings_btn.setFixedHeight(42)
        self._settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_button_icon(self._settings_btn, "settings", COLORS["accent"])
        self._settings_btn.clicked.connect(self._open_settings)
        top.addWidget(self._settings_btn)
        layout.addWidget(toolbar)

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
        self._delete_selected_btn.clicked.connect(self._delete_selected)
        self._exit_multi_btn = QPushButton("退出多选")
        self._exit_multi_btn.setObjectName("secondary")
        self._exit_multi_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_button_icon(self._exit_multi_btn, "multi", COLORS["accent"])
        self._exit_multi_btn.clicked.connect(lambda: self._set_multi_mode(False))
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
        self._cards_layout.setContentsMargins(8, 6, 12, 12)
        self._cards_layout.setSpacing(12)
        self._cards_layout.addStretch(1)
        self._scroll.setWidget(self._scroll_container)
        layout.addWidget(self._scroll, 1)

        self.setCentralWidget(root)
        self.statusBar().showMessage("")

    def _build_toast(self) -> None:
        self._toast = QLabel("")
        self._toast.setObjectName("toast")
        self._toast.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._toast.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._toast.setParent(self._root)
        self._toast.hide()
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self._toast.hide)

    def refresh(self) -> None:
        search = self._search_edit.text().strip()
        item_type = self._type_combo.currentData() or "all"
        permanent_filter = self._permanent_combo.currentData() or "all"
        items = self._storage.get_items(
            search=search,
            item_type=item_type,
            permanent_filter=permanent_filter,
        )

        scrollbar = self._scroll.verticalScrollBar()
        old_value = scrollbar.value() if self._cards else 0

        while self._cards_layout.count() > 1:
            item = self._cards_layout.takeAt(0)
            widget = item.widget()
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
                card = CardWidget(item, self._storage.images_dir)
                card.copy_requested.connect(self._copy_item)
                card.pin_requested.connect(self._toggle_pin)
                card.permanent_requested.connect(self._toggle_permanent)
                card.delete_requested.connect(self._request_delete)
                card.note_requested.connect(self._edit_note)
                card.image_preview_requested.connect(self._show_image_preview)
                card.card_clicked.connect(self._on_card_clicked)
                card.selection_changed.connect(self._on_selection_changed)
                card.set_selection_mode(self._multi_mode)
                card.set_selected(card.item_id in self._selection)
                self._cards_layout.insertWidget(self._cards_layout.count() - 1, card)
                self._cards.append(card)

        visible_ids = {card.item_id for card in self._cards if isinstance(card, CardWidget)}
        self._selection.intersection_update(visible_ids)
        self._anchor_idx = None
        if self._multi_mode:
            self._apply_selection_ui()

        self.statusBar().showMessage(f"共 {len(items)} 条记录 · 保留 {self._storage.settings.retention_days} 天")
        QTimer.singleShot(0, lambda: self._restore_scroll(scrollbar, old_value))

    def _restore_scroll(self, scrollbar, old_value: int) -> None:
        if not isValid(scrollbar):
            return
        scrollbar.setValue(min(old_value, scrollbar.maximum()))

    def show_toast(self, text: str) -> None:
        self._toast.setText(text)
        self._toast.adjustSize()
        x = (self._root.width() - self._toast.width()) // 2
        y = self._root.height() - self._toast.height() - 34
        self._toast.move(max(x, 8), max(y, 8))
        self._toast.show()
        self._toast.raise_()
        self._toast_timer.start(1600)

    def _suppress_clipboard(
        self,
        *,
        text: str | None = None,
        image_path: Path | None = None,
        image_size: tuple[int, int] | None = None,
    ):
        if self._watcher is None:
            return nullcontext()
        return self._watcher.suppress_self_copy(
            text=text,
            image_path=image_path,
            image_size=image_size,
        )

    def _copy_item(self, item_id: int) -> None:
        item = self._storage.get_item(item_id)
        if not item:
            return
        clipboard = QApplication.clipboard()
        if item["type"] == "text":
            text = item["content"] or ""
            with self._suppress_clipboard(text=text):
                clipboard.setText(text)
            self.show_toast("已复制")
        else:
            raw_path = item.get("image_path")
            if not raw_path:
                self.show_toast("图片文件不存在")
                return
            image_path = self._storage.images_dir / raw_path
            if not image_path.is_file():
                self.show_toast("图片文件不存在")
                return
            if image_path.suffix.lower() == ".gif":
                mime = QMimeData()
                mime.setUrls([QUrl.fromLocalFile(str(image_path.resolve()))])
                mime.setData("image/gif", image_path.read_bytes())
                with self._suppress_clipboard(image_path=image_path):
                    clipboard.setMimeData(mime)
            else:
                pixmap = QPixmap(str(image_path))
                if pixmap.isNull():
                    self.show_toast("图片文件不存在")
                    return
                with self._suppress_clipboard(image_size=(pixmap.width(), pixmap.height())):
                    clipboard.setPixmap(pixmap)
            self.show_toast("已复制")

    def _toggle_pin(self, item_id: int) -> None:
        item = self._storage.get_item(item_id)
        if not item:
            return
        self._storage.set_pinned(item_id, not item["pinned"])
        self.refresh()

    def _toggle_permanent(self, item_id: int) -> None:
        item = self._storage.get_item(item_id)
        if not item:
            return
        self._storage.set_permanent(item_id, not item["permanent"])
        self.show_toast("已永久保存" if not item["permanent"] else "已取消永久保存")
        self.refresh()

    def _request_delete(self, item_id: int) -> None:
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
        self._set_multi_mode(bool(checked))

    def _set_multi_mode(self, enabled: bool) -> None:
        self._multi_mode = bool(enabled)
        self._multi_btn.blockSignals(True)
        self._multi_btn.setChecked(self._multi_mode)
        self._multi_btn.blockSignals(False)
        # 退出入口已固定在多选操作栏；工具栏文字保持不变，避免控件变宽挤出“设置”。
        self._multi_btn.setText("多选")
        self._selection_bar.setVisible(self._multi_mode)
        self._selection.clear()
        self._anchor_idx = None
        self._apply_selection_ui()

    def _on_card_clicked(self, item_id: int, shift_held: bool) -> None:
        if not self._multi_mode:
            return
        order = [card.item_id for card in self._cards if isinstance(card, CardWidget)]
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
            order = [card.item_id for card in self._cards if isinstance(card, CardWidget)]
            if item_id in order:
                self._anchor_idx = order.index(item_id)
        else:
            self._selection.discard(item_id)
        self._apply_selection_ui()

    def _apply_selection_ui(self) -> None:
        for card in self._cards:
            if isinstance(card, CardWidget):
                card.set_selection_mode(self._multi_mode)
                card.set_selected(card.item_id in self._selection)
        count = len(self._selection)
        self._selection_label.setText(f"已选 {count} 项")
        self._delete_selected_btn.setEnabled(count > 0)
        self._delete_selected_btn.setCursor(
            Qt.CursorShape.PointingHandCursor if count > 0 else Qt.CursorShape.ForbiddenCursor
        )

    def _delete_selected(self) -> None:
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

    def _edit_note(self, item_id: int) -> None:
        item = self._storage.get_item(item_id)
        if not item:
            return
        note, ok = QInputDialog.getText(
            self,
            "编辑备注",
            "为这张图片添加备注（可搜索）：",
            text=item["note"] or "",
        )
        if ok:
            self._storage.set_note(item_id, note.strip())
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
        dialog = ImagePreviewDialog(image_path, lambda: self._copy_item(item_id), self)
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
        self.record_mode_changed.emit(settings.record_mode)

    def _update_record_ui(self) -> None:
        mode = self._storage.settings.record_mode
        self._record_combo.blockSignals(True)
        index = self._record_combo.findData(mode)
        if index >= 0:
            self._record_combo.setCurrentIndex(index)
        self._record_combo.blockSignals(False)

    def set_record_mode(self, mode: str) -> None:
        settings = self._storage.settings
        if settings.record_mode != mode:
            settings.record_mode = mode
            self._storage.save_settings(settings)
        self._update_record_ui()

    def show_and_raise(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()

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
