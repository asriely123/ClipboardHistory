"""程序入口：初始化存储、剪贴板监听、托盘、快捷键与主窗口。"""
import sys

from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from app.clipboard_watcher import ClipboardWatcher
from app.hotkey import HotkeyManager
from app.icons import make_app_icon
from app.main_window import MainWindow
from app.storage import Storage, configure_logging
from app.tray import TrayIcon


def main() -> int:
    configure_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("历史剪贴板")
    app.setQuitOnLastWindowClosed(False)
    icon = make_app_icon()
    app.setWindowIcon(icon)

    storage = Storage()
    watcher = ClipboardWatcher(storage)
    window = MainWindow(storage)
    window.setWindowIcon(icon)

    tray = TrayIcon(icon, window, storage)
    tray.show()

    window.pause_changed.connect(tray.set_pause_checked)
    tray.pause_changed.connect(window.set_pause_checked)
    watcher.record_added.connect(window.refresh)

    hotkey = HotkeyManager()
    hotkey.toggled.connect(window.toggle_visible)
    hotkey.start()

    tray.quit_requested.connect(window.request_quit)
    tray.quit_requested.connect(app.quit)

    if QSystemTrayIcon.isSystemTrayAvailable():
        tray.show_startup_message()
    else:
        window.show_and_raise()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
