"""阶段 3 界面测试（无窗口环境运行）。"""
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox

from app.card_widget import THUMBNAIL_SIZE
from app.icons import ICON_SIZES, make_action_icon, make_app_icon, save_app_ico
from app.image_preview_dialog import ImagePreviewDialog
from app.main_window import MainWindow
from app.settings_dialog import PRESETS, SettingsDialog
from app.storage import SECONDS_PER_DAY, Settings, Storage
from app.theme import APP_QSS, COLORS, ThemedCheckBox

GIF_1PX = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"


class UITestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.storage = Storage(self._tmp.name)
        self.text_id = self.storage.add_text("苹果香蕉", now=100.0)
        self.text2_id = self.storage.add_text("会议记录", now=200.0)
        self.image_id = self.storage.add_image(self._make_png(), now=300.0)
        self.storage.set_note(self.image_id, "截图备注")
        self.window = MainWindow(self.storage)

    def tearDown(self):
        self.window._allow_quit = True
        self.window.close()
        QApplication.processEvents()
        self._tmp.cleanup()

    def _make_png(self) -> bytes:
        image = QImage(32, 32, QImage.Format.Format_RGB32)
        image.fill(QColor("#F4A0C0"))
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        return bytes(buffer.data())

    def test_cards_render_all(self):
        self.assertEqual(len(self.window._cards), 3)

    def test_pink_theme_tokens_are_applied(self):
        self.assertEqual(COLORS["background"], "#FFF5F9")
        self.assertEqual(COLORS["accent"], "#C8467A")
        self.assertIn("QFrame#card", APP_QSS)
        self.assertNotIn("#4A90D9", APP_QSS)

    def test_application_and_action_icons_render(self):
        app_icon = make_app_icon()
        for size in ICON_SIZES:
            self.assertFalse(app_icon.pixmap(size, size).isNull())
        for name in (
            "search",
            "multi",
            "settings",
            "copy",
            "pin",
            "bookmark",
            "note",
            "trash",
            "more",
            "check",
        ):
            self.assertFalse(make_action_icon(name).pixmap(20, 20).isNull())

    def test_generated_ico_contains_all_sizes(self):
        ico_path = os.path.join(self._tmp.name, "app.ico")
        self.assertTrue(save_app_ico(ico_path))
        for candidate in (Path(ico_path), Path(__file__).resolve().parents[1] / "assets" / "app.ico"):
            raw = candidate.read_bytes()
            header = raw[:6]
            self.assertEqual(int.from_bytes(header[0:2], "little"), 0)
            self.assertEqual(int.from_bytes(header[2:4], "little"), 1)
            self.assertEqual(int.from_bytes(header[4:6], "little"), len(ICON_SIZES))
            dimensions = []
            for index in range(len(ICON_SIZES)):
                width = raw[6 + index * 16]
                dimensions.append(256 if width == 0 else width)
            self.assertEqual(tuple(dimensions), ICON_SIZES)
            loaded = QIcon(str(candidate))
            for size in ICON_SIZES:
                self.assertFalse(loaded.pixmap(size, size).isNull())

    def test_search_filters(self):
        self.window._search_edit.setText("苹果")
        self.assertEqual(len(self.window._cards), 1)
        self.assertEqual(self.window._cards[0].item_id, self.text_id)

        self.window._search_edit.setText("截图")
        self.assertEqual(len(self.window._cards), 1)
        self.assertEqual(self.window._cards[0].item_id, self.image_id)

        self.window._search_edit.clear()
        self.assertEqual(len(self.window._cards), 3)

    def test_type_filter(self):
        combo = self.window._type_combo
        combo.setCurrentIndex(1)  # 文字
        self.assertEqual(len(self.window._cards), 2)
        combo.setCurrentIndex(2)  # 图片
        self.assertEqual(len(self.window._cards), 1)
        combo.setCurrentIndex(0)  # 全部
        self.assertEqual(len(self.window._cards), 3)

    def test_copy_text_to_clipboard(self):
        self.window._copy_item(self.text_id)
        self.assertEqual(self.app.clipboard().text(), "苹果香蕉")

    def test_copy_image_to_clipboard(self):
        self.window._copy_item(self.image_id)
        self.assertFalse(self.app.clipboard().image().isNull())

    def test_card_click_does_not_copy(self):
        self.app.clipboard().setText("剪贴板原内容")
        text_card = next(c for c in self.window._cards if c.item_id == self.text_id)
        QTest.mouseClick(text_card, Qt.MouseButton.LeftButton)
        self.assertEqual(self.app.clipboard().text(), "剪贴板原内容")

    def test_pin_moves_card_to_top(self):
        self.window._toggle_pin(self.text_id)
        self.assertTrue(self.storage.get_item(self.text_id)["pinned"])
        self.assertEqual(self.window._cards[0].item_id, self.text_id)

    def test_card_more_menu_exposes_management_actions(self):
        card = next(c for c in self.window._cards if c.item_id == self.text_id)
        actions = [action for action in card._more_btn.menu().actions() if not action.isSeparator()]
        self.assertEqual([action.text() for action in actions], ["置顶", "永久保存", "删除"])
        actions[0].trigger()
        self.assertTrue(self.storage.get_item(self.text_id)["pinned"])

    def test_permanent_button_toggles(self):
        self.window._toggle_permanent(self.text_id)
        self.assertEqual(self.storage.get_item(self.text_id)["permanent"], 1)
        card = next(c for c in self.window._cards if c.item_id == self.text_id)
        self.assertEqual(card._permanent_btn.text(), "取消永久保存")

        self.window._toggle_permanent(self.text_id)
        self.assertEqual(self.storage.get_item(self.text_id)["permanent"], 0)

    def test_permanence_filter(self):
        self.window._toggle_permanent(self.text_id)
        combo = self.window._permanent_combo
        combo.setCurrentIndex(combo.findData("permanent"))
        self.assertEqual(len(self.window._cards), 1)
        self.assertEqual(self.window._cards[0].item_id, self.text_id)

        combo.setCurrentIndex(combo.findData("temp"))
        self.assertEqual(len(self.window._cards), 2)

        combo.setCurrentIndex(combo.findData("all"))
        self.assertEqual(len(self.window._cards), 3)

    def test_delete_after_confirm(self):
        with patch.object(MainWindow, "_confirm_delete", return_value=True):
            self.window._request_delete(self.text_id)
        self.assertIsNone(self.storage.get_item(self.text_id))
        self.assertEqual(len(self.window._cards), 2)

    def test_delete_cancel_keeps_item(self):
        with patch.object(MainWindow, "_confirm_delete", return_value=False):
            self.window._request_delete(self.text_id)
        self.assertIsNotNone(self.storage.get_item(self.text_id))
        self.assertEqual(len(self.window._cards), 3)

    def test_edit_note(self):
        with patch.object(QInputDialog, "getText", return_value=("新备注", True)):
            self.window._edit_note(self.image_id)
        self.assertEqual(self.storage.get_item(self.image_id)["note"], "新备注")

    def test_image_thumbnail_size_and_click_preview(self):
        image_card = next(c for c in self.window._cards if c.item_id == self.image_id)
        self.assertEqual(image_card._thumbnail.width(), THUMBNAIL_SIZE)

        self.app.clipboard().setText("剪贴板原内容")
        previews = []
        with patch.object(MainWindow, "_show_image_preview", side_effect=lambda item_id: previews.append(item_id)):
            QTest.mouseClick(image_card._thumbnail, Qt.MouseButton.LeftButton)
        self.assertEqual(previews, [self.image_id])
        self.assertEqual(self.app.clipboard().text(), "剪贴板原内容")

    def test_preview_dialog_copy(self):
        item = self.storage.get_item(self.image_id)
        image_path = self.storage.images_dir / item["image_path"]
        copied = []

        def on_copy():
            self.app.clipboard().setPixmap(QPixmap(str(image_path)))
            copied.append(True)

        self.app.clipboard().clear()
        dialog = ImagePreviewDialog(image_path, on_copy)
        dialog._on_copy_clicked()
        self.assertEqual(copied, [True])
        self.assertFalse(self.app.clipboard().image().isNull())
        self.assertEqual(dialog._copy_btn.text(), "已复制")
        self.assertFalse(dialog._copy_btn.icon().isNull())
        dialog._reset_copy_btn()
        self.assertEqual(dialog._copy_btn.text(), "复制")
        dialog.close()

    def test_gif_card_thumbnail_static_and_copy(self):
        gif_id = self.storage.add_image(GIF_1PX, extension="gif")
        self.window.refresh()
        card = next(c for c in self.window._cards if c.item_id == gif_id)
        self.assertFalse(card._thumbnail.pixmap().isNull())

        self.app.clipboard().clear()
        self.window._copy_item(gif_id)
        self.assertTrue(self.app.clipboard().mimeData().hasFormat("image/gif"))

    def test_gif_preview_uses_movie(self):
        gif_id = self.storage.add_image(GIF_1PX, extension="gif")
        item = self.storage.get_item(gif_id)
        dialog = ImagePreviewDialog(self.storage.images_dir / item["image_path"], lambda: None)
        self.assertIsNotNone(dialog._movie)
        self.assertTrue(dialog._movie.isValid())
        dialog.close()

    def test_long_text_expand_collapse(self):
        long_id = self.storage.add_text("长" * 120, now=400.0)
        self.window.refresh()
        card = next(c for c in self.window._cards if c.item_id == long_id)
        self.assertIsNotNone(card._expand_btn)
        self.assertEqual(card._expand_btn.text(), "展开")
        self.assertEqual(card._preview.maximumHeight(), 64)

        card._toggle_expand()
        self.assertTrue(card._expanded)
        self.assertEqual(card._expand_btn.text(), "收起")
        self.assertGreater(card._preview.maximumHeight(), 1000)

        card._toggle_expand()
        self.assertFalse(card._expanded)
        self.assertEqual(card._expand_btn.text(), "展开")
        self.assertEqual(card._preview.maximumHeight(), 64)

    def test_short_text_has_no_expand_button(self):
        card = next(c for c in self.window._cards if c.item_id == self.text_id)
        self.assertIsNone(card._expand_btn)

    def test_multi_select_and_batch_delete(self):
        self.window._set_multi_mode(True)
        self.window._on_card_clicked(self.text_id, False)
        self.window._on_card_clicked(self.image_id, False)
        self.assertEqual(self.window._selection, {self.text_id, self.image_id})
        self.assertEqual(self.window._selection_label.text(), "已选 2 项")

        with patch.object(MainWindow, "_confirm_delete_batch", return_value=True):
            self.window._delete_selected()
        self.assertIsNone(self.storage.get_item(self.text_id))
        self.assertIsNone(self.storage.get_item(self.image_id))
        self.assertIsNotNone(self.storage.get_item(self.text2_id))
        self.assertEqual(self.window._selection, set())

    def test_shift_select_range(self):
        self.window._set_multi_mode(True)
        # 列表顺序（时间倒序）：图片(300) -> 会议记录(200) -> 苹果香蕉(100)
        self.window._on_card_clicked(self.text_id, False)  # 锚点：苹果香蕉
        self.window._on_card_clicked(self.image_id, True)  # Shift 点击图片
        self.assertEqual(self.window._selection, {self.text_id, self.text2_id, self.image_id})

    def test_multi_mode_checkbox_visibility(self):
        self.window._set_multi_mode(True)
        card = next(c for c in self.window._cards if c.item_id == self.text_id)
        self.assertIsInstance(card._checkbox, ThemedCheckBox)
        self.assertFalse(card._checkbox.isHidden())
        self.window._set_multi_mode(False)
        self.assertTrue(card._checkbox.isHidden())

    def test_settings_custom_days_spin_empty_when_preset(self):
        with patch("app.settings_dialog.autostart.is_enabled", return_value=False):
            dialog = SettingsDialog(self.storage)
        self.assertIsInstance(dialog._auto_start_check, ThemedCheckBox)
        self.assertFalse(dialog._days_spin.isEnabled())
        self.assertEqual(dialog._days_spin.value(), 0)
        self.assertEqual(dialog._days_spin.text().strip(), "")

        dialog._preset_combo.setCurrentIndex(len(PRESETS))  # 自定义…
        self.assertTrue(dialog._days_spin.isEnabled())
        self.assertGreater(dialog._days_spin.value(), 0)

        dialog._preset_combo.setCurrentIndex(PRESETS.index(3))  # 回到预设
        self.assertFalse(dialog._days_spin.isEnabled())
        self.assertEqual(dialog._days_spin.value(), 0)

    def test_settings_custom_days_cannot_be_zero(self):
        with (
            patch("app.settings_dialog.autostart.is_enabled", return_value=False),
            patch("app.settings_dialog.autostart.set_enabled", return_value=True),
        ):
            dialog = SettingsDialog(self.storage)
            dialog._preset_combo.setCurrentIndex(len(PRESETS))  # 自定义…
            self.assertEqual(dialog._days_spin.minimum(), 1)
            dialog._days_spin.setValue(0)
            self.assertEqual(dialog._days_spin.value(), 1)
            dialog._on_save()
        self.assertEqual(self.storage.settings.retention_days, 1)

    def test_settings_autostart_reflects_registry_and_rolls_back_on_failure(self):
        with (
            patch("app.settings_dialog.autostart.is_enabled", return_value=True),
            patch("app.settings_dialog.autostart.set_enabled", return_value=False),
            patch.object(QMessageBox, "warning"),
        ):
            dialog = SettingsDialog(self.storage)
            self.assertTrue(dialog._auto_start_check.isChecked())
            dialog._auto_start_check.setChecked(False)
            dialog._on_save()
        self.assertTrue(self.storage.settings.auto_start)
        self.assertTrue(dialog._auto_start_check.isChecked())

    def test_settings_dialog_save(self):
        with (
            patch("app.settings_dialog.autostart.is_enabled", return_value=False),
            patch("app.settings_dialog.autostart.set_enabled", return_value=True) as mock,
        ):
            dialog = SettingsDialog(self.storage)
            dialog._preset_combo.setCurrentIndex(PRESETS.index(3))
            dialog._auto_start_check.setChecked(True)
            dialog._record_combo.setCurrentIndex(dialog._record_combo.findData("paused"))
            dialog._on_save()
        mock.assert_called_once_with(True)
        self.assertEqual(self.storage.settings.retention_days, 3)
        self.assertTrue(self.storage.settings.auto_start)
        self.assertEqual(self.storage.settings.record_mode, "paused")

    def test_record_mode_combo_saves_setting(self):
        combo = self.window._record_combo
        combo.setCurrentIndex(combo.findData("image"))
        self.assertEqual(self.storage.settings.record_mode, "image")
        combo.setCurrentIndex(combo.findData("paused"))
        self.assertEqual(self.storage.settings.record_mode, "paused")

    def test_record_mode_restores_saved_setting(self):
        self.storage.save_settings(Settings(record_mode="text"))
        window = MainWindow(self.storage)
        self.assertEqual(window._record_combo.currentData(), "text")
        window._allow_quit = True
        window.close()

        self.storage.save_settings(Settings(record_mode="paused"))
        window2 = MainWindow(self.storage)
        self.assertEqual(window2._record_combo.currentData(), "paused")
        window2._allow_quit = True
        window2.close()

    def test_settings_dialog_custom_days(self):
        with (
            patch("app.settings_dialog.autostart.is_enabled", return_value=False),
            patch("app.settings_dialog.autostart.set_enabled", return_value=True),
        ):
            dialog = SettingsDialog(self.storage)
            dialog._preset_combo.setCurrentIndex(len(PRESETS))  # 自定义…
            dialog._days_spin.setValue(9)
            dialog._on_save()
        self.assertEqual(self.storage.settings.retention_days, 9)

    def test_settings_save_triggers_immediate_cleanup(self):
        old = time.time() - 2 * SECONDS_PER_DAY
        expired_id = self.storage.add_text("过期内容", now=old)
        self.storage.save_settings(Settings(retention_days=1))

        self.window._on_settings_saved()

        self.assertIsNone(self.storage.get_item(expired_id))

    def test_small_image_and_gif_preview_not_upscaled(self):
        png_item = self.storage.get_item(self.image_id)
        png_dialog = ImagePreviewDialog(self.storage.images_dir / png_item["image_path"], lambda: None)
        self.assertEqual(png_dialog._image_label.pixmap().width(), 32)
        self.assertEqual(png_dialog._image_label.pixmap().height(), 32)
        png_dialog.close()

        gif_id = self.storage.add_image(GIF_1PX, extension="gif")
        gif_item = self.storage.get_item(gif_id)
        gif_dialog = ImagePreviewDialog(self.storage.images_dir / gif_item["image_path"], lambda: None)
        self.assertEqual(gif_dialog._image_label.width(), 1)
        self.assertEqual(gif_dialog._image_label.height(), 1)
        gif_dialog.close()

    def test_multi_select_prunes_hidden_items_on_filter_refresh(self):
        self.window._set_multi_mode(True)
        self.window._on_card_clicked(self.text_id, False)
        self.window._on_card_clicked(self.image_id, False)
        self.assertEqual(self.window._selection, {self.text_id, self.image_id})

        # 切换到仅图片，原勾选的文字记录不可见，必须从选中集自动移除
        self.window._type_combo.setCurrentIndex(2)
        self.assertEqual(self.window._selection, {self.image_id})
        self.assertEqual(self.window._selection_label.text(), "已选 1 项")

        with patch.object(MainWindow, "_confirm_delete_batch", return_value=True):
            self.window._delete_selected()
        self.assertIsNone(self.storage.get_item(self.image_id))
        self.assertIsNotNone(self.storage.get_item(self.text_id))

    def test_multi_mode_thumbnail_click_selects_instead_of_preview(self):
        self.window._set_multi_mode(True)
        image_card = next(c for c in self.window._cards if c.item_id == self.image_id)
        previews: list[int] = []
        with patch.object(MainWindow, "_show_image_preview", side_effect=lambda item_id: previews.append(item_id)):
            QTest.mouseClick(image_card._thumbnail, Qt.MouseButton.LeftButton)
        self.assertEqual(previews, [])
        self.assertIn(self.image_id, self.window._selection)

    def test_copy_and_preview_handle_missing_image_path_safely(self):
        self.storage._execute("UPDATE items SET image_path = NULL WHERE id = ?", (self.image_id,))
        self.window.refresh()
        self.window._copy_item(self.image_id)
        self.window._show_image_preview(self.image_id)
        self.assertEqual(self.window._toast.text(), "图片文件不存在")


if __name__ == "__main__":
    unittest.main()
