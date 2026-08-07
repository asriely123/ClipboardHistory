"""阶段 2 后台能力测试（无窗口环境运行）。"""
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app.clipboard_watcher import ClipboardWatcher
from app.main_window import MainWindow
from app.storage import Settings, Storage


class BackgroundTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.storage = Storage(self._tmp.name)
        self.watcher = ClipboardWatcher(self.storage)

    def tearDown(self):
        try:
            self.watcher._clipboard.dataChanged.disconnect(self.watcher._on_clipboard_changed)
        except (RuntimeError, TypeError):
            pass
        QApplication.processEvents()
        self._tmp.cleanup()

    def _copy_text(self, text: str) -> None:
        self.app.clipboard().setText(text)
        QTest.qWait(200)
        # 无桌面环境下信号可能不触发，直接调用处理函数兜底；去重保证不重复记录
        self.watcher._on_clipboard_changed()
        QTest.qWait(100)

    def _copy_image(self) -> None:
        image = QImage(20, 20, QImage.Format.Format_RGB32)
        image.fill(QColor("red"))
        self.app.clipboard().setImage(image)
        QTest.qWait(200)
        self.watcher._on_clipboard_changed()
        QTest.qWait(100)

    def test_text_copy_recorded(self):
        self._copy_text("后台测试文字")
        self.assertEqual(self.storage.count_items(), 1)
        item = self.storage.get_items()[0]
        self.assertEqual(item["type"], "text")
        self.assertEqual(item["content"], "后台测试文字")

    def test_image_copy_recorded(self):
        self._copy_image()
        self.assertEqual(self.storage.count_items(), 1)
        item = self.storage.get_items()[0]
        self.assertEqual(item["type"], "image")
        image_file = self.storage.images_dir / item["image_path"]
        self.assertTrue(image_file.exists())

    def test_paused_skips_recording(self):
        self.storage.save_settings(Settings(paused=True))
        self._copy_text("暂停时不记录")
        self.assertEqual(self.storage.count_items(), 0)

        self.storage.save_settings(Settings(paused=False))
        self._copy_text("恢复后记录")
        self.assertEqual(self.storage.count_items(), 1)

    def test_duplicate_via_watcher(self):
        self._copy_text("同一内容")
        self._copy_text("同一内容")
        self.assertEqual(self.storage.count_items(), 1)

    def test_main_window_smoke(self):
        self.storage.add_text("窗口显示测试")
        window = MainWindow(self.storage)
        self.assertEqual(len(window._cards), 1)
        window.refresh()
        self.assertEqual(len(window._cards), 1)
        window._allow_quit = True
        window.close()


if __name__ == "__main__":
    unittest.main()
