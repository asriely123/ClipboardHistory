"""全局快捷键：Ctrl+Alt+V 呼出 / 隐藏主窗口。"""
from PySide6.QtCore import QObject, Signal

HOTKEY = "ctrl+alt+v"


class HotkeyManager(QObject):
    """注册全局快捷键，触发 toggle 信号。"""

    toggled = Signal()

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._hook = None

    def start(self) -> None:
        if self._hook is not None:
            return
        import keyboard

        self._hook = keyboard.add_hotkey(HOTKEY, self._on_hotkey)

    def stop(self) -> None:
        if self._hook is not None:
            import keyboard

            keyboard.remove_hotkey(self._hook)
            self._hook = None

    def _on_hotkey(self) -> None:
        self.toggled.emit()
