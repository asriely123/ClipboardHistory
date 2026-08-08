"""阶段 2 后台能力测试（无窗口环境运行）。"""
import os
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QIODevice, QMimeData, QUrl
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app.cleanup import CLEANUP_INTERVAL_MS, start_cleanup_scheduler
from app.clipboard_watcher import ClipboardWatcher
from app.main_window import MainWindow
from app.storage import SECONDS_PER_DAY, Settings, Storage

GIF_1PX = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"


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

    def _make_png(self) -> bytes:
        image = QImage(20, 20, QImage.Format.Format_RGB32)
        image.fill(QColor("blue"))
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        return bytes(buffer.data())

    def _copy_urls(self, paths) -> None:
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path)) for path in paths])
        self.app.clipboard().setMimeData(mime)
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
        self.storage.save_settings(Settings(record_mode="paused"))
        self._copy_text("暂停时不记录")
        self.assertEqual(self.storage.count_items(), 0)

        self.storage.save_settings(Settings(record_mode="all"))
        self._copy_text("恢复后记录")
        self.assertEqual(self.storage.count_items(), 1)

    def test_text_only_mode(self):
        self.storage.save_settings(Settings(record_mode="text"))
        self._copy_text("仅文字模式")
        self.assertEqual(self.storage.count_items(), 1)
        self.assertEqual(self.storage.get_items()[0]["type"], "text")

        self._copy_image()
        self.assertEqual(self.storage.count_items(), 1)

    def test_image_only_mode(self):
        self.storage.save_settings(Settings(record_mode="image"))
        self._copy_image()
        self.assertEqual(self.storage.count_items(), 1)
        self.assertEqual(self.storage.get_items()[0]["type"], "image")

        self._copy_text("仅图片模式不记录文字")
        self.assertEqual(self.storage.count_items(), 1)

    def test_file_copy_records_image_ignores_other_files(self):
        png_path = Path(self._tmp.name) / "test.png"
        png_path.write_bytes(self._make_png())
        txt_path = Path(self._tmp.name) / "note.txt"
        txt_path.write_text("hello", encoding="utf-8")
        self._copy_urls([png_path, txt_path])

        items = self.storage.get_items()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["type"], "image")
        self.assertIsNone(items[0]["content"])
        self.assertFalse(any("note.txt" in (r["content"] or "") for r in self.storage.get_items(search="")))

    def test_gif_file_recorded_as_image(self):
        gif_path = Path(self._tmp.name) / "anim.gif"
        gif_path.write_bytes(GIF_1PX)
        self._copy_urls([gif_path])
        items = self.storage.get_items()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["type"], "image")
        self.assertTrue(items[0]["image_path"].endswith(".gif"))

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

    def test_cleanup_scheduler_removes_expired_at_startup(self):
        self.storage.save_settings(Settings(retention_days=1))
        old = time.time() - 2 * SECONDS_PER_DAY
        expired_id = self.storage.add_text("过期内容", now=old)
        self.storage.add_text("新内容")

        timer = start_cleanup_scheduler(self.storage)
        timer.stop()

        self.assertIsNone(self.storage.get_item(expired_id))
        items = self.storage.get_items()
        self.assertEqual([r["content"] for r in items], ["新内容"])

    def test_cleanup_scheduler_interval_is_hourly(self):
        timer = start_cleanup_scheduler(self.storage)
        self.assertEqual(timer.interval(), CLEANUP_INTERVAL_MS)
        timer.stop()

    def test_cleanup_scheduler_refreshes_window(self):
        self.storage.save_settings(Settings(retention_days=1))
        old = time.time() - 2 * SECONDS_PER_DAY
        expired_id = self.storage.add_text("过期内容", now=old)
        new_id = self.storage.add_text("新内容")
        window = MainWindow(self.storage)

        timer = start_cleanup_scheduler(self.storage, window=window)
        timer.stop()

        self.assertIsNone(self.storage.get_item(expired_id))
        self.assertEqual(len(window._cards), 1)
        self.assertEqual(window._cards[0].item_id, new_id)
        window._allow_quit = True
        window.close()


if __name__ == "__main__":
    unittest.main()
