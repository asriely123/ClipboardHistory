"""程序入口：初始化存储、剪贴板监听、托盘、快捷键与主窗口。"""
import ctypes
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from app.cleanup import start_cleanup_scheduler
from app.clipboard_watcher import ClipboardWatcher
from app.hotkey import HotkeyManager
from app.icons import make_app_icon
from app.main_window import MainWindow
from app.single_instance import SingleInstanceGuard
from app.storage import Storage, configure_logging
from app.theme import APP_QSS, StrawberryStyle
from app.tray import TrayIcon


def main() -> int:
    # 让 Windows 任务栏正确关联应用图标（分组与图标显示）
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ClipboardHistory.App")
    except (AttributeError, OSError):
        pass

    configure_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("历史剪贴板")
    app.setQuitOnLastWindowClosed(False)

    instance_guard = SingleInstanceGuard(parent=app)
    if not instance_guard.acquire():
        return 0

    app.setStyle(StrawberryStyle(app.style()))
    app.setStyleSheet(APP_QSS)
    icon = make_app_icon()
    app.setWindowIcon(icon)

    storage = Storage()
    watcher = ClipboardWatcher(storage, parent=app)
    window = MainWindow(storage, watcher=watcher)
    window.setWindowIcon(icon)
    instance_guard.activate_requested.connect(window.show_and_raise)

    # 保留天数自动清理：启动立即执行一次，之后每小时执行一次
    start_cleanup_scheduler(storage, window, parent=app)

    tray = TrayIcon(icon, window, storage, parent=app)
    tray.show()

    window.record_mode_changed.connect(tray.set_record_mode)
    tray.record_mode_changed.connect(window.set_record_mode)
    watcher.record_added.connect(window.refresh)

    hotkey = HotkeyManager(parent=app)
    hotkey.toggled.connect(window.toggle_visible)
    hotkey.start()

    def _cleanup_on_quit() -> None:
        hotkey.stop()
        tray.hide()
        instance_guard.close()

    app.aboutToQuit.connect(_cleanup_on_quit)
    tray.quit_requested.connect(window.request_quit)
    tray.quit_requested.connect(app.quit)

    if QSystemTrayIcon.isSystemTrayAvailable():
        tray.show_startup_message()
    else:
        window.show_and_raise()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
