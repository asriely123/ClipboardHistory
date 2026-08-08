"""保留天数自动清理的运行接线：启动立即清理 + 每小时定时清理，并同步刷新界面。"""
from PySide6.QtCore import QTimer

CLEANUP_INTERVAL_MS = 60 * 60 * 1000  # 每小时执行一次


def run_cleanup(storage, window=None) -> int:
    """执行一次保留清理；有删除且传入了主窗口时同步刷新列表。返回删除条数。"""
    removed = storage.cleanup_expired()
    if removed > 0 and window is not None:
        window.refresh()
    return removed


def start_cleanup_scheduler(storage, window=None, parent=None) -> QTimer:
    """启动时立即清理一次，并注册每小时一次的定时清理。"""
    run_cleanup(storage, window)
    timer = QTimer(parent)
    timer.setInterval(CLEANUP_INTERVAL_MS)
    timer.timeout.connect(lambda: run_cleanup(storage, window))
    timer.start()
    return timer
