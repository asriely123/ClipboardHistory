"""主窗口：淡蓝色卡片界面、搜索筛选、置顶删除、图片备注、设置入口。"""
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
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
from app.image_preview_dialog import ImagePreviewDialog
from app.settings_dialog import SettingsDialog
from app.storage import Storage
from app.utils import format_time


class MainWindow(QMainWindow):
    """历史剪贴板主窗口。"""

    pause_changed = Signal(bool)

    def __init__(self, storage: Storage):
        super().__init__()
        self._storage = storage
        self._allow_quit = False
        self._cards: list[QWidget] = []
        self.setWindowTitle("历史剪贴板")
        self.resize(820, 640)
        self._build_ui()
        self._build_toast()
        self.refresh()

    def _build_ui(self) -> None:
        root = QWidget()
        self._root = root
        layout = QVBoxLayout(root)
        layout.setContentsMargins(16, 14, 16, 10)
        layout.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(10)
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("搜索文字或图片备注…")
        self._search_edit.setClearButtonEnabled(True)
        self._search_edit.setFixedHeight(36)
        self._search_edit.textChanged.connect(self.refresh)
        top.addWidget(self._search_edit, 1)

        self._type_combo = QComboBox()
        self._type_combo.addItem("全部", "all")
        self._type_combo.addItem("文字", "text")
        self._type_combo.addItem("图片", "image")
        self._type_combo.setFixedHeight(36)
        self._type_combo.currentIndexChanged.connect(self.refresh)
        top.addWidget(self._type_combo)

        self._pause_btn = QPushButton("暂停记录")
        self._pause_btn.setObjectName("pause_btn")
        self._pause_btn.setCheckable(True)
        self._pause_btn.setFixedHeight(36)
        self._pause_btn.toggled.connect(self._on_pause_toggled)
        top.addWidget(self._pause_btn)

        settings_btn = QPushButton("设置")
        settings_btn.setFixedHeight(36)
        settings_btn.clicked.connect(self._open_settings)
        top.addWidget(settings_btn)
        layout.addLayout(top)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll_container = QWidget()
        self._scroll_container.setObjectName("scroll_container")
        self._cards_layout = QVBoxLayout(self._scroll_container)
        self._cards_layout.setContentsMargins(2, 2, 8, 2)
        self._cards_layout.setSpacing(10)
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
        items = self._storage.get_items(search=search, item_type=item_type)

        scrollbar = self._scroll.verticalScrollBar()
        old_value = scrollbar.value() if self._cards else 0

        while self._cards_layout.count() > 1:
            item = self._cards_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._cards = []

        if not items:
            empty = QLabel("没有找到匹配的记录" if search else "暂无记录，复制内容后会自动显示在这里")
            empty.setObjectName("empty")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setMinimumHeight(140)
            self._cards_layout.insertWidget(0, empty)
            self._cards.append(empty)
        else:
            for item in items:
                card = CardWidget(item, self._storage.images_dir)
                card.copy_requested.connect(self._copy_item)
                card.pin_requested.connect(self._toggle_pin)
                card.delete_requested.connect(self._request_delete)
                card.note_requested.connect(self._edit_note)
                card.image_preview_requested.connect(self._show_image_preview)
                self._cards_layout.insertWidget(self._cards_layout.count() - 1, card)
                self._cards.append(card)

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
        y = self._root.height() - self._toast.height() - 24
        self._toast.move(max(x, 8), max(y, 8))
        self._toast.show()
        self._toast.raise_()
        self._toast_timer.start(1600)

    def _copy_item(self, item_id: int) -> None:
        item = self._storage.get_item(item_id)
        if not item:
            return
        clipboard = QApplication.clipboard()
        if item["type"] == "text":
            clipboard.setText(item["content"] or "")
            self.show_toast("已复制")
        else:
            pixmap = QPixmap(str(self._storage.images_dir / item["image_path"]))
            if pixmap.isNull():
                self.show_toast("图片文件不存在")
                return
            clipboard.setPixmap(pixmap)
            self.show_toast("已复制")

    def _toggle_pin(self, item_id: int) -> None:
        item = self._storage.get_item(item_id)
        if not item:
            return
        self._storage.set_pinned(item_id, not item["pinned"])
        self.refresh()

    def _request_delete(self, item_id: int) -> None:
        if not self._confirm_delete():
            return
        self._storage.delete_item(item_id)
        self.show_toast("已删除")
        self.refresh()

    def _confirm_delete(self) -> bool:
        box = QMessageBox(self)
        box.setWindowTitle("删除确认")
        box.setText("确定删除这条记录吗？删除后无法恢复。")
        box.setIcon(QMessageBox.Icon.Warning)
        yes_btn = box.addButton("删除", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        return box.clickedButton() is yes_btn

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
        pixmap = QPixmap(str(self._storage.images_dir / item["image_path"]))
        if pixmap.isNull():
            self.show_toast("图片文件不存在")
            return
        dialog = ImagePreviewDialog(pixmap, lambda: self._copy_item(item_id), self)
        dialog.exec()

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self._storage, self)
        dialog.settings_saved.connect(self._on_settings_saved)
        dialog.exec()

    def _on_settings_saved(self) -> None:
        self._update_pause_ui()
        self.pause_changed.emit(self._storage.settings.paused)
        self.refresh()

    def _on_pause_toggled(self, checked: bool) -> None:
        settings = self._storage.settings
        settings.paused = bool(checked)
        self._storage.save_settings(settings)
        self._update_pause_ui()
        self.pause_changed.emit(settings.paused)

    def _update_pause_ui(self) -> None:
        paused = self._storage.settings.paused
        self._pause_btn.blockSignals(True)
        self._pause_btn.setChecked(paused)
        self._pause_btn.blockSignals(False)
        self._pause_btn.setText("已暂停" if paused else "暂停记录")
        self._pause_btn.setProperty("paused", paused)
        self._pause_btn.style().unpolish(self._pause_btn)
        self._pause_btn.style().polish(self._pause_btn)

    def set_pause_checked(self, checked: bool) -> None:
        settings = self._storage.settings
        if settings.paused != bool(checked):
            settings.paused = bool(checked)
            self._storage.save_settings(settings)
        self._update_pause_ui()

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
