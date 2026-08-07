"""系统托盘：后台常驻与菜单。"""
from PySide6.QtCore import Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from app.storage import Storage


class TrayIcon(QSystemTrayIcon):
    """托盘图标：打开主界面、暂停记录、退出。"""

    pause_changed = Signal(bool)
    quit_requested = Signal()

    def __init__(self, icon, window, storage: Storage, parent=None):
        super().__init__(icon, parent)
        self._window = window
        self._storage = storage
        self.setToolTip("历史剪贴板")

        menu = QMenu()
        self._action_open = menu.addAction("打开主界面")
        self._action_pause = QAction("暂停记录", menu)
        self._action_pause.setCheckable(True)
        self._action_pause.setChecked(storage.settings.paused)
        menu.addAction(self._action_pause)
        menu.addSeparator()
        self._action_quit = menu.addAction("退出")
        self.setContextMenu(menu)

        self.activated.connect(self._on_activated)
        self._action_open.triggered.connect(self._show_window)
        self._action_pause.toggled.connect(self._on_pause_toggled)
        self._action_quit.triggered.connect(self.quit_requested.emit)

    def _show_window(self) -> None:
        self._window.show_and_raise()

    def _on_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._show_window()

    def _on_pause_toggled(self, checked: bool) -> None:
        self.pause_changed.emit(bool(checked))

    def set_pause_checked(self, checked: bool) -> None:
        self._action_pause.setChecked(bool(checked))

    def show_startup_message(self) -> None:
        self.showMessage(
            "历史剪贴板",
            "已在后台运行：双击托盘图标或按 Ctrl+Alt+V 打开",
            QSystemTrayIcon.MessageIcon.Information,
            4000,
        )
