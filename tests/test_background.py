"""阶段 2 后台能力测试（无窗口环境运行）。"""
import ctypes
from ctypes import wintypes
import os
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QIODevice, QMimeData, QUrl
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from app import clipboard_watcher as watcher_mod
from app import hotkey as hotkey_mod
from app.cleanup import CLEANUP_INTERVAL_MS, start_cleanup_scheduler
from app.clipboard_watcher import ClipboardWatcher
from app.constants import RECORD_MODE_OPTIONS
from app.hotkey import HotkeyManager, WM_HOTKEY
from app.icons import make_app_icon
from app.main_window import MainWindow
from app.settings_dialog import SettingsDialog
from app.single_instance import SingleInstanceGuard
from app.storage import SECONDS_PER_DAY, Settings, Storage
from app.tray import TrayIcon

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
        QApplication.processEvents()
        # 无桌面环境下信号可能不触发，直接调用处理函数兜底；去重保证不重复记录
        self.watcher._on_clipboard_changed()
        QApplication.processEvents()

    def _copy_image(self) -> None:
        image = QImage(20, 20, QImage.Format.Format_RGB32)
        image.fill(QColor("red"))
        self.app.clipboard().setImage(image)
        QApplication.processEvents()
        self.watcher._on_clipboard_changed()
        QApplication.processEvents()

    def _make_png(self) -> bytes:
        image = QImage(20, 20, QImage.Format.Format_RGB32)
        image.fill(QColor("blue"))
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        return bytes(buffer.data())

    def _make_jpg(self) -> bytes:
        image = QImage(24, 18, QImage.Format.Format_RGB32)
        image.fill(QColor("green"))
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "JPG")
        return bytes(buffer.data())

    def _copy_urls(self, paths) -> None:
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path)) for path in paths])
        self.app.clipboard().setMimeData(mime)
        QApplication.processEvents()
        self.watcher._on_clipboard_changed()
        QApplication.processEvents()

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
        self.assertEqual(len(window.card_ids()), 1)
        window.refresh()
        self.assertEqual(len(window.card_ids()), 1)
        window.request_quit()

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
        self.assertEqual(window.card_ids(), [new_id])
        window.request_quit()

    def test_self_copy_text_is_suppressed_and_external_copy_still_records(self):
        first_id = self.storage.add_text("旧文字", now=100.0)
        self.storage.add_text("新文字", now=200.0)
        window = MainWindow(self.storage, watcher=self.watcher)
        added_events: list[bool] = []
        self.watcher.record_added.connect(lambda: added_events.append(True))

        window.copy_item(first_id)
        # 模拟 Windows 异步到达的剪贴板变更通知
        self.watcher._on_clipboard_changed()
        self.assertEqual(added_events, [])
        self.assertEqual(self.storage.get_item(first_id)["updated_at"], 100.0)

        # 紧接着复制外部新文字仍应立即记录
        self._copy_text("外部新文字")
        self.assertEqual(self.storage.count_items(), 3)
        window.request_quit()

    def test_self_copy_non_png_image_does_not_create_duplicate(self):
        jpg_id = self.storage.add_image(self._make_jpg(), now=100.0, extension="jpg")
        window = MainWindow(self.storage, watcher=self.watcher)

        window.copy_item(jpg_id)
        self.watcher._on_clipboard_changed()

        self.assertEqual(self.storage.count_items(), 1)
        self.assertEqual(self.storage.get_item(jpg_id)["updated_at"], 100.0)
        window.request_quit()

    def test_self_copy_gif_sets_file_url_and_is_suppressed(self):
        gif_id = self.storage.add_image(GIF_1PX, now=100.0, extension="gif")
        window = MainWindow(self.storage, watcher=self.watcher)

        window.copy_item(gif_id)
        mime = self.app.clipboard().mimeData()
        self.assertTrue(mime.hasFormat("image/gif"))
        self.assertTrue(mime.hasUrls())
        expected_path = (self.storage.images_dir / self.storage.get_item(gif_id)["image_path"]).resolve()
        self.assertEqual(Path(mime.urls()[0].toLocalFile()).resolve(), expected_path)

        self.watcher._on_clipboard_changed()
        self.assertEqual(self.storage.count_items(), 1)
        self.assertEqual(self.storage.get_item(gif_id)["updated_at"], 100.0)
        window.request_quit()

    def test_file_copy_skips_oversized_image(self):
        png_path = Path(self._tmp.name) / "huge.png"
        png_path.write_bytes(self._make_png())
        with patch.object(watcher_mod, "MAX_IMAGE_FILE_BYTES", 8):
            self._copy_urls([png_path])
        self.assertEqual(self.storage.count_items(), 0)

    def test_single_instance_guard_blocks_second_and_notifies_first(self):
        server_name = f"ClipboardHistory.Test.{uuid.uuid4().hex}"
        guard1 = SingleInstanceGuard(server_name=server_name)
        guard2 = SingleInstanceGuard(server_name=server_name)
        activated: list[bool] = []
        guard1.activate_requested.connect(lambda: activated.append(True))
        try:
            self.assertTrue(guard1.acquire())
            self.assertFalse(guard2.acquire())
            QApplication.processEvents()
            self.assertEqual(activated, [True])
        finally:
            guard2.close()
            guard1.close()

    def test_hotkey_register_dispatch_and_unregister(self):
        fake_user32 = MagicMock()
        fake_user32.RegisterHotKey.return_value = 1
        fake_user32.UnregisterHotKey.return_value = 1

        manager = HotkeyManager(hotkey_id=0x1234)
        hits: list[bool] = []
        manager.toggled.connect(lambda: hits.append(True))
        with patch.object(hotkey_mod, "_load_user32", return_value=fake_user32):
            self.assertTrue(manager.start())
            self.assertTrue(manager.start())  # 重复调用应幂等
            fake_user32.RegisterHotKey.assert_called_once()

            matching = wintypes.MSG()
            matching.message = WM_HOTKEY
            matching.wParam = 0x1234
            handled, _ = manager._event_filter.nativeEventFilter(
                b"windows_generic_MSG", ctypes.addressof(matching)
            )
            self.assertTrue(handled)
            self.assertEqual(hits, [True])

            other = wintypes.MSG()
            other.message = WM_HOTKEY
            other.wParam = 0x9999
            handled_other, _ = manager._event_filter.nativeEventFilter(
                b"windows_generic_MSG", ctypes.addressof(other)
            )
            self.assertFalse(handled_other)
            self.assertEqual(hits, [True])

            manager.stop()
            manager.stop()  # 重复 stop 应幂等
            fake_user32.UnregisterHotKey.assert_called_once_with(None, 0x1234)

    def test_hotkey_start_failure_and_stop_are_safe(self):
        fake_user32 = MagicMock()
        fake_user32.RegisterHotKey.return_value = 0
        manager = HotkeyManager()
        with patch.object(hotkey_mod, "_load_user32", return_value=fake_user32):
            self.assertFalse(manager.start())
        manager.stop()

        with patch.object(hotkey_mod, "_load_user32", side_effect=OSError("dll error")):
            self.assertFalse(manager.start())
        manager.stop()

    def test_record_mode_labels_are_consistent_across_ui_surfaces(self):
        expected = [(mode, label) for mode, label, _ in RECORD_MODE_OPTIONS]
        window = MainWindow(self.storage)
        tray = TrayIcon(make_app_icon(), window, self.storage)
        with patch("app.settings_dialog.autostart.is_enabled", return_value=False):
            dialog = SettingsDialog(self.storage)

        win_items = [
            (window._record_combo.itemData(i), window._record_combo.itemText(i))
            for i in range(window._record_combo.count())
        ]
        dialog_items = [
            (dialog._record_combo.itemData(i), dialog._record_combo.itemText(i))
            for i in range(dialog._record_combo.count())
        ]
        tray_items = [(a.data(), a.text()) for a in tray._mode_actions]

        self.assertEqual(win_items, expected)
        self.assertEqual(dialog_items, expected)
        self.assertEqual(tray_items, expected)
        dialog.close()
        window.request_quit()


if __name__ == "__main__":
    unittest.main()
