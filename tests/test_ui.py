"""界面、主题、图标与交互性能单元测试（offscreen 环境运行）。"""
import os
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from app import card_widget as card_mod
from app import icons as icons_mod
from app.card_widget import THUMBNAIL_SIZE, build_collapsed_preview, clear_thumbnail_cache
from app.icons import ICON_SIZES, clear_icon_cache, make_action_icon, make_app_icon, save_app_ico
from app.image_preview_dialog import ImagePreviewDialog
from app.main_window import MainWindow
from app.settings_dialog import PRESETS, SettingsDialog
from app.storage import SECONDS_PER_DAY, Settings, Storage
from app.theme import APP_QSS, COLORS, NoteEditDialog, StrawberryStyle, ThemedCheckBox

GIF_1PX = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"


class UITestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        clear_thumbnail_cache()
        self.storage = Storage(self._tmp.name)
        self.text_id = self.storage.add_text("苹果香蕉", now=100.0)
        self.text2_id = self.storage.add_text("会议记录", now=200.0)
        self.image_id = self.storage.add_image(self._make_png(), now=300.0)
        self.storage.set_note(self.image_id, "截图备注")
        self.window = MainWindow(self.storage)

    def tearDown(self):
        self.window.request_quit()
        QApplication.processEvents()
        self._tmp.cleanup()

    def _make_png(self) -> bytes:
        image = QImage(32, 32, QImage.Format.Format_RGB32)
        image.fill(QColor("#F4A0C0"))
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        return bytes(buffer.data())

    def _card_by_id(self, item_id: int):
        return next(c for c in self.window.card_widgets() if c.item_id == item_id)

    def test_cards_render_all(self):
        self.assertEqual(len(self.window.card_ids()), 3)

    def test_cards_do_not_attach_drop_shadow_effect(self):
        for card in self.window.card_widgets():
            self.assertIsNone(card.graphicsEffect())

    def test_pink_theme_tokens_and_no_dead_qss_selectors(self):
        self.assertEqual(COLORS["background"], "#FFF5F9")
        self.assertEqual(COLORS["accent"], "#C8467A")
        self.assertIn("QFrame#card", APP_QSS)
        self.assertNotIn("#4A90D9", APP_QSS)
        self.assertNotIn("#pin_active", APP_QSS)
        self.assertNotIn("#permanent_active", APP_QSS)
        self.assertNotIn("QCheckBox::indicator", APP_QSS)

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

    def test_action_icon_cache_avoids_redundant_drawing(self):
        clear_icon_cache()
        with patch.object(icons_mod, "_draw_action_pixmap", wraps=icons_mod._draw_action_pixmap) as spy:
            for _ in range(10):
                make_action_icon("copy", "#FFFFFF")
            # 10 次调用只绘制 1 轮 ACTION_ICON_SIZES（3 个尺寸）
            self.assertEqual(spy.call_count, len(icons_mod.ACTION_ICON_SIZES))

    def test_thumbnail_cache_reuses_scaled_pixmap(self):
        clear_thumbnail_cache()
        item = self.storage.get_item(self.image_id)
        image_path = self.storage.images_dir / item["image_path"]
        with patch.object(card_mod, "QPixmap", wraps=card_mod.QPixmap) as spy:
            first = card_mod.load_thumbnail_pixmap(image_path, 152)
            second = card_mod.load_thumbnail_pixmap(image_path, 152)
            self.assertFalse(first.isNull())
            self.assertEqual(first.size(), second.size())
            self.assertEqual(spy.call_count, 1)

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
        self.window.set_search_text("苹果")
        self.assertEqual(self.window.card_ids(), [self.text_id])

        self.window.set_search_text("截图")
        self.assertEqual(self.window.card_ids(), [self.image_id])

        self.window.set_search_text("")
        self.assertEqual(len(self.window.card_ids()), 3)

    def test_search_input_is_debounced(self):
        with patch.object(self.window, "refresh", wraps=self.window.refresh) as spy:
            self.window.set_search_text("苹", immediate=False)
            self.window.set_search_text("苹果", immediate=False)
            self.window.set_search_text("苹果香", immediate=False)
            self.assertEqual(spy.call_count, 0)
            QTest.qWait(MainWindow.SEARCH_DEBOUNCE_MS + 80)
            self.assertEqual(spy.call_count, 1)
        self.assertEqual(self.window.card_ids(), [self.text_id])

    def test_type_filter(self):
        self.window.set_type_filter("text")
        self.assertEqual(len(self.window.card_ids()), 2)
        self.window.set_type_filter("image")
        self.assertEqual(len(self.window.card_ids()), 1)
        self.window.set_type_filter("all")
        self.assertEqual(len(self.window.card_ids()), 3)

    def test_pagination_and_load_more_items(self):
        for i in range(227):
            self.storage.add_text(f"分页条目-{i}", now=400.0 + i)
        self.window.refresh(reset_limit=True)

        self.assertEqual(len(self.window.card_ids()), MainWindow.PAGE_SIZE)
        self.assertTrue(self.window.has_more_items())
        self.assertIn("已显示 100 / 共 230 条记录", self.window.statusBar().currentMessage())

        added_1 = self.window.load_more_items()
        self.assertEqual(added_1, MainWindow.PAGE_SIZE)
        self.assertEqual(len(self.window.card_ids()), 200)
        self.assertTrue(self.window.has_more_items())

        added_2 = self.window.load_more_items()
        self.assertEqual(added_2, 30)
        self.assertEqual(len(self.window.card_ids()), 230)
        self.assertFalse(self.window.has_more_items())
        self.assertIn("共 230 条记录", self.window.statusBar().currentMessage())

    def test_toast_banner_repositions_on_resize(self):
        self.window.show()
        self.window.resize(900, 640)
        QApplication.processEvents()
        self.window.show_toast("已复制")
        x_before = self.window._toast.x()
        self.window.resize(1200, 720)
        QApplication.processEvents()
        x_after = self.window._toast.x()
        self.assertGreater(x_after, x_before)

    def test_copy_text_to_clipboard(self):
        self.assertTrue(self.window.copy_item(self.text_id))
        self.assertEqual(self.app.clipboard().text(), "苹果香蕉")

    def test_copy_image_to_clipboard(self):
        self.assertTrue(self.window.copy_item(self.image_id))
        self.assertFalse(self.app.clipboard().image().isNull())

    def test_card_click_does_not_copy(self):
        self.app.clipboard().setText("剪贴板原内容")
        text_card = self._card_by_id(self.text_id)
        QTest.mouseClick(text_card, Qt.MouseButton.LeftButton)
        self.assertEqual(self.app.clipboard().text(), "剪贴板原内容")

    def test_pin_moves_card_to_top(self):
        self.window.toggle_pin(self.text_id)
        self.assertTrue(self.storage.get_item(self.text_id)["pinned"])
        self.assertEqual(self.window.card_ids()[0], self.text_id)

    def test_card_more_menu_exposes_management_actions(self):
        card = self._card_by_id(self.text_id)
        actions = card.more_actions()
        self.assertEqual([action.text() for action in actions], ["置顶", "永久保存", "删除"])
        actions[0].trigger()
        self.assertTrue(self.storage.get_item(self.text_id)["pinned"])

    def test_permanent_button_toggles(self):
        self.window.toggle_permanent(self.text_id)
        self.assertEqual(self.storage.get_item(self.text_id)["permanent"], 1)
        card = self._card_by_id(self.text_id)
        self.assertEqual(card.permanent_action_text(), "取消永久保存")

        self.window.toggle_permanent(self.text_id)
        self.assertEqual(self.storage.get_item(self.text_id)["permanent"], 0)

    def test_permanence_filter(self):
        self.window.toggle_permanent(self.text_id)
        self.window.set_permanent_filter("permanent")
        self.assertEqual(self.window.card_ids(), [self.text_id])

        self.window.set_permanent_filter("temp")
        self.assertEqual(len(self.window.card_ids()), 2)

        self.window.set_permanent_filter("all")
        self.assertEqual(len(self.window.card_ids()), 3)

    def test_delete_after_confirm(self):
        with patch.object(MainWindow, "_confirm_delete", return_value=True):
            self.window.request_delete(self.text_id)
        self.assertIsNone(self.storage.get_item(self.text_id))
        self.assertEqual(len(self.window.card_ids()), 2)

    def test_delete_cancel_keeps_item(self):
        with patch.object(MainWindow, "_confirm_delete", return_value=False):
            self.window.request_delete(self.text_id)
        self.assertIsNotNone(self.storage.get_item(self.text_id))
        self.assertEqual(len(self.window.card_ids()), 3)

    def test_edit_note(self):
        with patch.object(MainWindow, "_prompt_note", return_value=("新备注", True)):
            self.window.edit_note(self.image_id)
        self.assertEqual(self.storage.get_item(self.image_id)["note"], "新备注")

    def test_note_edit_dialog_returns_trimmed_text(self):
        dialog = NoteEditDialog("  原备注  ")
        dialog._input.setText("  会议截图备注  ")
        self.assertEqual(dialog.note_text(), "会议截图备注")
        dialog.close()

    def test_image_thumbnail_size_and_click_preview(self):
        image_card = self._card_by_id(self.image_id)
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
        card = self._card_by_id(gif_id)
        self.assertFalse(card._thumbnail.pixmap().isNull())

        self.app.clipboard().clear()
        self.assertTrue(self.window.copy_item(gif_id))
        self.assertTrue(self.app.clipboard().mimeData().hasFormat("image/gif"))

    def test_gif_preview_uses_movie(self):
        gif_id = self.storage.add_image(GIF_1PX, extension="gif")
        item = self.storage.get_item(gif_id)
        dialog = ImagePreviewDialog(self.storage.images_dir / item["image_path"], lambda: None)
        self.assertIsNotNone(dialog._movie)
        self.assertTrue(dialog._movie.isValid())
        dialog.close()

    def test_long_text_expand_collapse(self):
        long_text = "长" * 140
        long_id = self.storage.add_text(long_text, now=400.0)
        self.window.refresh()
        card = self._card_by_id(long_id)
        self.assertTrue(card.has_expand_button)
        self.assertEqual(card._expand_btn.text(), "展开")
        collapsed_lines, has_more = card._preview._layout_visual_lines(260)
        self.assertEqual(len(collapsed_lines), 3)
        self.assertTrue(has_more)
        self.assertTrue(collapsed_lines[-1].endswith("…"))
        collapsed_h = card._preview.heightForWidth(260)

        card.toggle_expand()
        self.assertTrue(card.is_expanded)
        self.assertEqual(card._expand_btn.text(), "收起")
        expanded_lines, exp_more = card._preview._layout_visual_lines(260)
        self.assertFalse(exp_more)
        self.assertGreater(len(expanded_lines), 3)
        self.assertGreater(card._preview.heightForWidth(260), collapsed_h)

        card.toggle_expand()
        self.assertFalse(card.is_expanded)
        self.assertEqual(card._expand_btn.text(), "展开")
        self.assertEqual(card._preview.heightForWidth(260), collapsed_h)

    def test_collapsed_preview_respects_line_limit(self):
        preview = build_collapsed_preview("第一行\n第二行\n第三行\n第四行")
        self.assertEqual(preview, "第一行\n第二行\n第三行…")

    def test_short_text_has_no_expand_button(self):
        card = self._card_by_id(self.text_id)
        self.assertFalse(card.has_expand_button)

    def test_multi_select_and_batch_delete(self):
        self.window.set_multi_mode(True)
        self.window._on_card_clicked(self.text_id, False)
        self.window._on_card_clicked(self.image_id, False)
        self.assertEqual(self.window.selected_ids(), {self.text_id, self.image_id})
        self.assertEqual(self.window._selection_label.text(), "已选 2 项")

        with patch.object(MainWindow, "_confirm_delete_batch", return_value=True):
            self.window.delete_selected()
        self.assertIsNone(self.storage.get_item(self.text_id))
        self.assertIsNone(self.storage.get_item(self.image_id))
        self.assertIsNotNone(self.storage.get_item(self.text2_id))
        self.assertEqual(self.window.selected_ids(), set())

    def test_shift_select_range(self):
        self.window.set_multi_mode(True)
        # 列表顺序（时间倒序）：图片(300) -> 会议记录(200) -> 苹果香蕉(100)
        self.window._on_card_clicked(self.text_id, False)  # 锚点：苹果香蕉
        self.window._on_card_clicked(self.image_id, True)  # Shift 点击图片
        self.assertEqual(self.window.selected_ids(), {self.text_id, self.text2_id, self.image_id})

    def test_multi_mode_checkbox_visibility(self):
        self.window.set_multi_mode(True)
        card = self._card_by_id(self.text_id)
        self.assertIsInstance(card._checkbox, ThemedCheckBox)
        self.assertFalse(card._checkbox.isHidden())
        self.window.set_multi_mode(False)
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
        window.request_quit()

        self.storage.save_settings(Settings(record_mode="paused"))
        window2 = MainWindow(self.storage)
        self.assertEqual(window2._record_combo.currentData(), "paused")
        window2.request_quit()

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
        self.window.set_multi_mode(True)
        self.window._on_card_clicked(self.text_id, False)
        self.window._on_card_clicked(self.image_id, False)
        self.assertEqual(self.window.selected_ids(), {self.text_id, self.image_id})

        # 切换到仅图片，原勾选的文字记录不可见，必须从选中集自动移除
        self.window.set_type_filter("image")
        self.assertEqual(self.window.selected_ids(), {self.image_id})
        self.assertEqual(self.window._selection_label.text(), "已选 1 项")

        with patch.object(MainWindow, "_confirm_delete_batch", return_value=True):
            self.window.delete_selected()
        self.assertIsNone(self.storage.get_item(self.image_id))
        self.assertIsNotNone(self.storage.get_item(self.text_id))

    def test_multi_mode_thumbnail_click_selects_instead_of_preview(self):
        self.window.set_multi_mode(True)
        image_card = self._card_by_id(self.image_id)
        previews: list[int] = []
        with patch.object(MainWindow, "_show_image_preview", side_effect=lambda item_id: previews.append(item_id)):
            QTest.mouseClick(image_card._thumbnail, Qt.MouseButton.LeftButton)
        self.assertEqual(previews, [])
        self.assertIn(self.image_id, self.window.selected_ids())

    def test_copy_and_preview_handle_missing_image_path_safely(self):
        self.storage._execute("UPDATE items SET image_path = NULL WHERE id = ?", (self.image_id,))
        self.window.refresh()
        self.assertFalse(self.window.copy_item(self.image_id))
        self.window._show_image_preview(self.image_id)
        self.assertEqual(self.window._toast.text(), "图片文件不存在")

    def test_filter_combos_have_distinct_clear_labels(self):
        type_labels = [
            self.window._type_combo.itemText(i) for i in range(self.window._type_combo.count())
        ]
        perm_labels = [
            self.window._permanent_combo.itemText(i)
            for i in range(self.window._permanent_combo.count())
        ]
        self.assertEqual(type_labels, ["全部类型", "仅文字", "仅图片"])
        self.assertEqual(perm_labels, ["全部保存", "仅临时", "仅永久"])

    def test_mode_banner_visibility_and_restore_button(self):
        self.assertFalse(self.window.mode_banner_visible())
        emitted: list[str] = []
        self.window.record_mode_changed.connect(emitted.append)

        self.window.set_record_mode("paused")
        self.assertTrue(self.window.mode_banner_visible())
        self.assertIn("暂停记录", self.window._mode_banner_label.text())

        self.window.set_record_mode("text")
        self.assertTrue(self.window.mode_banner_visible())
        self.assertIn("仅记录文字", self.window._mode_banner_label.text())

        self.window._restore_mode_btn.click()
        self.assertFalse(self.window.mode_banner_visible())
        self.assertEqual(self.storage.settings.record_mode, "all")
        self.assertEqual(emitted[-1], "all")

    def test_keyboard_navigation_and_enter_copy(self):
        # 倒序：image_id (300) -> text2_id (200) -> text_id (100)
        self.assertIsNone(self.window.focused_item_id())
        self.assertEqual(self.window.move_focus(1), self.image_id)
        self.assertEqual(self.window.move_focus(1), self.text2_id)
        self.assertEqual(self.window.move_focus(1), self.text_id)
        self.assertEqual(self.window.move_focus(1), self.text_id)  # 底部不越界
        self.assertEqual(self.window.move_focus(-1), self.text2_id)

        self.assertTrue(self.window.copy_focused_item())
        self.assertEqual(self.app.clipboard().text(), "会议记录")

    def test_escape_three_level_fallback(self):
        self.window.show()
        self.window.set_search_text("苹果")
        self.window.set_multi_mode(True)

        # 第 1 次 Esc：退出多选
        self.window.handle_escape()
        self.assertFalse(self.window._multi_mode)
        self.assertEqual(self.window._search_edit.text(), "苹果")
        self.assertTrue(self.window.isVisible())

        # 第 2 次 Esc：清空搜索
        self.window.handle_escape()
        self.assertEqual(self.window._search_edit.text(), "")
        self.assertEqual(len(self.window.card_ids()), 3)
        self.assertTrue(self.window.isVisible())

        # 第 3 次 Esc：隐藏主窗口
        self.window.handle_escape()
        self.assertFalse(self.window.isVisible())

    def test_multi_mode_select_all_and_delete_shortcut(self):
        self.window.set_multi_mode(True)
        count = self.window.select_all_visible()
        self.assertEqual(count, 3)
        self.assertEqual(self.window.selected_ids(), {self.text_id, self.text2_id, self.image_id})

        with patch.object(MainWindow, "_confirm_delete_batch", return_value=True):
            self.window._on_delete_shortcut()
        self.assertEqual(self.storage.count_items(), 0)

    def test_show_and_raise_selects_search_text(self):
        self.window.set_search_text("会议")
        self.window.show_and_raise()
        self.assertEqual(self.window._search_edit.selectedText(), "会议")

    def test_quick_pin_button_toggles_pin(self):
        card = self._card_by_id(self.text_id)
        self.assertIsNotNone(card._pin_btn)
        card._pin_btn.click()
        self.assertTrue(self.storage.get_item(self.text_id)["pinned"])
        self.assertEqual(self.window.card_ids()[0], self.text_id)

    def test_no_hardcoded_hex_colors_outside_theme_palette(self):
        app_dir = Path(__file__).resolve().parents[1] / "app"
        hex_re = re.compile(r"#[0-9A-Fa-f]{6}\b")
        offenders: list[tuple[str, str]] = []
        for py_file in sorted(app_dir.glob("*.py")):
            text = py_file.read_text(encoding="utf-8")
            if py_file.name == "theme.py":
                # theme.py 仅允许 COLORS 字典块内出现十六进制色值
                text = text.split("COLORS = {", 1)[1].split("}", 1)[1]
            for match in hex_re.findall(text):
                offenders.append((py_file.name, match))
        self.assertEqual(offenders, [])

    def test_strawberry_style_renders_controls_cleanly(self):
        style = StrawberryStyle()
        self.window._type_combo.setStyle(style)
        self.assertFalse(self.window._type_combo.grab().isNull())


if __name__ == "__main__":
    unittest.main()
