"""全局快捷键：Ctrl+Alt+V 呼出 / 隐藏主窗口。"""
import logging

from PySide6.QtCore import QObject, Signal

logger = logging.getLogger(__name__)

HOTKEY = "ctrl+alt+v"


class HotkeyManager(QObject):
    """注册全局快捷键，触发 toggle 信号。"""

    toggled = Signal()

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._hook = None

    def start(self) -> bool:
        if self._hook is not None:
            return True
        try:
            import keyboard

            self._hook = keyboard.add_hotkey(HOTKEY, self._on_hotkey)
            return True
        except Exception as exc:
            logger.warning("注册全局快捷键 %s 失败：%s", HOTKEY, exc)
            self._hook = None
            return False

    def stop(self) -> None:
        if self._hook is None:
            return
        hook = self._hook
        self._hook = None
        try:
            import keyboard

            keyboard.remove_hotkey(hook)
        except Exception as exc:
            logger.warning("移除全局快捷键 %s 失败：%s", HOTKEY, exc)

    def _on_hotkey(self) -> None:
        self.toggled.emit()
