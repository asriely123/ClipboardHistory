"""主窗口（阶段 2 简易版）：显示记录列表、暂停开关、托盘交互。"""
import time

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

from app.storage import Storage


def format_time(ts: float) -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))


class MainWindow(QMainWindow):
    """简易主窗口，阶段 3 会替换为卡片式界面。"""

    pause_changed = Signal(bool)

    def __init__(self, storage: Storage):
        super().__init__()
        self._storage = storage
        self._allow_quit = False
        self.setWindowTitle("历史剪贴板")
        self.resize(760, 580)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)

        header = QHBoxLayout()
        title = QLabel("历史剪贴板")
        title.setStyleSheet("font-size:16px; font-weight:bold; color:#1F2937;")
        self._pause_check = QCheckBox("暂停记录")
        self._pause_check.setChecked(self._storage.settings.paused)
        self._pause_check.toggled.connect(self._on_pause_toggled)
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self._pause_check)
        layout.addLayout(header)

        self._list = QListWidget()
        layout.addWidget(self._list)
        self.setCentralWidget(root)
        self.statusBar().showMessage("后台运行中：双击托盘图标或按 Ctrl+Alt+V 打开")

    def refresh(self) -> None:
        items = self._storage.get_items()
        self._list.clear()
        for item in items:
            ts_text = format_time(item["updated_at"])
            if item["type"] == "image":
                note = item["note"] or "无"
                text = f"[图片] {ts_text}  备注：{note}"
            else:
                content = item["content"] or ""
                preview = content if len(content) <= 80 else content[:80] + "…"
                text = f"[文字] {ts_text}  {preview}"
            list_item = QListWidgetItem(text)
            if item["pinned"]:
                list_item.setText(f"★ {list_item.text()}")
            self._list.addItem(list_item)
        self.statusBar().showMessage(f"共 {len(items)} 条记录")

    def _on_pause_toggled(self, checked: bool) -> None:
        settings = self._storage.settings
        settings.paused = bool(checked)
        self._storage.save_settings(settings)
        self.pause_changed.emit(settings.paused)

    def set_pause_checked(self, checked: bool) -> None:
        self._pause_check.blockSignals(True)
        self._pause_check.setChecked(bool(checked))
        self._pause_check.blockSignals(False)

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
