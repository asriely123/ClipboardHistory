"""系统托盘：后台常驻与菜单。"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from app.icons import make_action_icon
from app.storage import Storage
from app.theme import COLORS

RECORD_MODE_ITEMS = (
    ("正常记录", "all"),
    ("仅记录文字", "text"),
    ("仅记录图片", "image"),
    ("暂停记录", "paused"),
)


class TrayIcon(QSystemTrayIcon):
    """托盘图标：打开主界面、记录模式、退出。"""

    record_mode_changed = Signal(str)
    quit_requested = Signal()

    def __init__(self, icon, window, storage: Storage, parent=None):
        super().__init__(icon, parent)
        self._window = window
        self._storage = storage
        self.setToolTip("历史剪贴板")

        menu = QMenu()
        menu.setCursor(Qt.CursorShape.PointingHandCursor)
        self._action_open = menu.addAction("打开主界面")
        self._action_open.setIcon(make_action_icon("history", COLORS["accent"]))

        mode_menu = menu.addMenu("记录模式")
        mode_menu.setCursor(Qt.CursorShape.PointingHandCursor)
        mode_menu.setIcon(make_action_icon("settings", COLORS["accent"]))
        self._mode_actions: list[QAction] = []
        group = QActionGroup(mode_menu)
        group.setExclusive(True)
        for label, mode in RECORD_MODE_ITEMS:
            action = QAction(label, mode_menu)
            action.setCheckable(True)
            action.setData(mode)
            icon_name = {
                "all": "history",
                "text": "text",
                "image": "image",
                "paused": "pause",
            }[mode]
            action.setIcon(make_action_icon(icon_name, COLORS["accent"]))
            action.setChecked(storage.settings.record_mode == mode)
            group.addAction(action)
            mode_menu.addAction(action)
            self._mode_actions.append(action)
            action.triggered.connect(self._on_mode_triggered)

        menu.addSeparator()
        self._action_quit = menu.addAction("退出")
        self._action_quit.setIcon(make_action_icon("power", COLORS["danger"]))
        self.setContextMenu(menu)

        self.activated.connect(self._on_activated)
        self._action_open.triggered.connect(self._show_window)
        self._action_quit.triggered.connect(self.quit_requested.emit)

    def _show_window(self) -> None:
        self._window.show_and_raise()

    def _on_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._show_window()

    def _on_mode_triggered(self) -> None:
        action = self.sender()
        if action is not None:
            self.record_mode_changed.emit(str(action.data()))

    def set_record_mode(self, mode: str) -> None:
        for action in self._mode_actions:
            if action.data() == mode:
                action.setChecked(True)

    def show_startup_message(self) -> None:
        self.showMessage(
            "历史剪贴板",
            "已在后台运行：双击托盘图标或按 Ctrl+Alt+V 打开",
            QSystemTrayIcon.MessageIcon.Information,
            4000,
        )
