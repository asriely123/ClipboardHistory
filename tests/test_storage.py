import json
import logging
import logging.handlers
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import storage as storage_mod
from app.storage import DEFAULT_RETENTION_DAYS, SECONDS_PER_DAY, Settings, Storage, configure_logging


class StorageTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self._tmp.name)
        self.storage = Storage(self.data_dir)

    def tearDown(self):
        self._tmp.cleanup()

    # ---------- 初始化 ----------

    def test_init_creates_directories_and_db(self):
        self.assertTrue(self.storage.data_dir.exists())
        self.assertTrue(self.storage.images_dir.is_dir())
        self.assertTrue(self.storage.db_path.exists())
        self.assertEqual(self.storage.count_items(), 0)

    # ---------- 文字记录 ----------

    def test_add_text_and_get_items(self):
        item_id = self.storage.add_text("你好，世界")
        self.assertIsNotNone(item_id)
        items = self.storage.get_items()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["type"], "text")
        self.assertEqual(items[0]["content"], "你好，世界")
        self.assertEqual(items[0]["pinned"], 0)
        self.assertEqual(items[0]["note"], "")

    def test_add_text_ignores_empty(self):
        self.assertIsNone(self.storage.add_text(""))
        self.assertIsNone(self.storage.add_text("   "))
        self.assertIsNone(self.storage.add_text(None))
        self.assertEqual(self.storage.count_items(), 0)

    def test_duplicate_text_updates_time_not_count(self):
        first_id = self.storage.add_text("重复内容", now=100.0)
        second_id = self.storage.add_text("重复内容", now=200.0)
        self.assertEqual(first_id, second_id)
        self.assertEqual(self.storage.count_items(), 1)
        items = self.storage.get_items()
        self.assertEqual(items[0]["updated_at"], 200.0)

    # ---------- 图片记录 ----------

    def test_add_image_saves_file(self):
        fake_png = b"\x89PNG\r\n\x1a\nfake-image-data"
        item_id = self.storage.add_image(fake_png, now=100.0)
        self.assertIsNotNone(item_id)
        items = self.storage.get_items()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["type"], "image")
        self.assertIsNone(items[0]["content"])
        image_file = self.storage.images_dir / items[0]["image_path"]
        self.assertTrue(image_file.exists())
        self.assertEqual(image_file.read_bytes(), fake_png)

    def test_add_image_ignores_empty(self):
        self.assertIsNone(self.storage.add_image(b""))
        self.assertEqual(self.storage.count_items(), 0)

    def test_duplicate_image_deduplicates(self):
        fake_png = b"same-image-bytes"
        first_id = self.storage.add_image(fake_png, now=100.0)
        second_id = self.storage.add_image(fake_png, now=200.0)
        self.assertEqual(first_id, second_id)
        self.assertEqual(self.storage.count_items(), 1)
        self.assertEqual(len(list(self.storage.images_dir.iterdir())), 1)
        items = self.storage.get_items()
        self.assertEqual(items[0]["updated_at"], 200.0)

    # ---------- 搜索与筛选 ----------

    def test_search_matches_content_and_note(self):
        self.storage.add_text("苹果和香蕉")
        image_id = self.storage.add_image(b"image-bytes")
        self.storage.set_note(image_id, "会议截图")

        text_results = self.storage.get_items(search="香蕉")
        self.assertEqual([r["type"] for r in text_results], ["text"])

        image_results = self.storage.get_items(search="会议")
        self.assertEqual([r["type"] for r in image_results], ["image"])

        empty_results = self.storage.get_items(search="不存在的词")
        self.assertEqual(empty_results, [])

    def test_type_filter(self):
        self.storage.add_text("文字一")
        self.storage.add_image(b"image-1")
        self.assertEqual(len(self.storage.get_items(item_type="text")), 1)
        self.assertEqual(len(self.storage.get_items(item_type="image")), 1)
        self.assertEqual(len(self.storage.get_items(item_type="all")), 2)

    # ---------- 排序与置顶 ----------

    def test_ordering_pinned_first_then_time_desc(self):
        a_id = self.storage.add_text("A", now=100.0)
        self.storage.add_text("B", now=200.0)
        self.assertTrue(self.storage.set_pinned(a_id, True))

        items = self.storage.get_items()
        self.assertEqual([r["content"] for r in items], ["A", "B"])

        self.storage.add_text("C", now=300.0)
        items = self.storage.get_items()
        self.assertEqual([r["content"] for r in items], ["A", "C", "B"])

        self.assertTrue(self.storage.set_pinned(a_id, False))
        items = self.storage.get_items()
        self.assertEqual([r["content"] for r in items], ["C", "B", "A"])

    # ---------- 永久保存 ----------

    def test_set_permanent(self):
        item_id = self.storage.add_text("永久内容")
        self.assertEqual(self.storage.get_item(item_id)["permanent"], 0)
        self.assertTrue(self.storage.set_permanent(item_id, True))
        self.assertEqual(self.storage.get_item(item_id)["permanent"], 1)
        self.assertTrue(self.storage.set_permanent(item_id, False))
        self.assertEqual(self.storage.get_item(item_id)["permanent"], 0)

    def test_permanent_filter(self):
        temp_id = self.storage.add_text("临时内容")
        permanent_id = self.storage.add_text("永久内容")
        self.storage.set_permanent(permanent_id, True)
        self.assertEqual(
            [r["id"] for r in self.storage.get_items(permanent_filter="permanent")],
            [permanent_id],
        )
        self.assertEqual(
            [r["id"] for r in self.storage.get_items(permanent_filter="temp")],
            [temp_id],
        )
        self.assertEqual(len(self.storage.get_items(permanent_filter="all")), 2)

    def test_cleanup_keeps_permanent(self):
        self.storage.save_settings(Settings(retention_days=1))
        now = 1_000_000.0
        old = now - 2 * SECONDS_PER_DAY
        permanent_id = self.storage.add_text("永久保留", now=old)
        self.storage.set_permanent(permanent_id, True)
        self.storage.add_text("临时删除", now=old)

        removed = self.storage.cleanup_expired(now=now)
        self.assertEqual(removed, 1)
        self.assertIsNotNone(self.storage.get_item(permanent_id))
        self.assertEqual(self.storage.count_items(), 1)

    def test_migration_adds_permanent_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "clipboard.db"
            conn = sqlite3.connect(db_path)
            conn.execute(
                """
                CREATE TABLE items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    type TEXT NOT NULL,
                    content TEXT,
                    content_hash TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    image_path TEXT,
                    pinned INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )
            conn.commit()
            conn.close()

            storage = Storage(tmp)
            item_id = storage.add_text("迁移测试")
            self.assertEqual(storage.get_item(item_id)["permanent"], 0)
            self.assertTrue(storage.set_permanent(item_id, True))
            self.assertEqual(storage.get_item(item_id)["permanent"], 1)

    # ---------- 备注 ----------

    def test_set_note(self):
        item_id = self.storage.add_text("内容")
        self.assertTrue(self.storage.set_note(item_id, "备注内容"))
        item = self.storage.get_item(item_id)
        self.assertEqual(item["note"], "备注内容")

    # ---------- 删除 ----------

    def test_delete_text_item(self):
        item_id = self.storage.add_text("要删除")
        self.assertTrue(self.storage.delete_item(item_id))
        self.assertEqual(self.storage.count_items(), 0)
        self.assertFalse(self.storage.delete_item(item_id))

    def test_delete_image_removes_file(self):
        item_id = self.storage.add_image(b"delete-me-image")
        items = self.storage.get_items()
        image_file = self.storage.images_dir / items[0]["image_path"]
        self.assertTrue(image_file.exists())
        self.assertTrue(self.storage.delete_item(item_id))
        self.assertFalse(image_file.exists())
        self.assertEqual(self.storage.count_items(), 0)

    def test_delete_items_batch(self):
        id1 = self.storage.add_text("批量一")
        id2 = self.storage.add_image(b"batch-image")
        id3 = self.storage.add_text("保留")
        self.assertEqual(self.storage.delete_items([id1, id2]), 2)
        self.assertIsNone(self.storage.get_item(id1))
        self.assertIsNone(self.storage.get_item(id2))
        self.assertIsNotNone(self.storage.get_item(id3))
        self.assertEqual(len(list(self.storage.images_dir.iterdir())), 0)
        self.assertEqual(self.storage.delete_items([]), 0)

    # ---------- 保留清理 ----------

    def test_cleanup_expired_removes_records_and_files(self):
        self.storage.save_settings(Settings(retention_days=1))
        now = 1_000_000.0
        old = now - 2 * SECONDS_PER_DAY
        self.storage.add_text("过期文字", now=old)
        self.storage.add_image(b"expired-image", now=old)
        self.storage.add_text("未过期文字", now=now)
        expired_images = list(self.storage.images_dir.iterdir())
        self.assertEqual(len(expired_images), 1)

        removed = self.storage.cleanup_expired(now=now)
        self.assertEqual(removed, 2)
        self.assertEqual(self.storage.count_items(), 1)
        self.assertEqual([r["content"] for r in self.storage.get_items()], ["未过期文字"])
        self.assertEqual(list(self.storage.images_dir.iterdir()), [])

    def test_cleanup_no_expired_returns_zero(self):
        self.storage.save_settings(Settings(retention_days=30))
        self.storage.add_text("新内容", now=1_000_000.0)
        self.assertEqual(self.storage.cleanup_expired(now=1_000_100.0), 0)
        self.assertEqual(self.storage.count_items(), 1)

    # ---------- 设置 ----------

    def test_settings_roundtrip(self):
        custom = Settings(retention_days=7, auto_start=True, record_mode="paused")
        self.storage.save_settings(custom)
        reloaded = Storage(self.data_dir).settings
        self.assertEqual(reloaded.retention_days, 7)
        self.assertTrue(reloaded.auto_start)
        self.assertEqual(reloaded.record_mode, "paused")

    def test_settings_legacy_paused_migrates(self):
        (self.data_dir / "settings.json").write_text(
            json.dumps({"retention_days": 5, "auto_start": False, "paused": True}),
            encoding="utf-8",
        )
        settings = Storage(self.data_dir).settings
        self.assertEqual(settings.record_mode, "paused")

    def test_settings_invalid_values_fall_back(self):
        (self.data_dir / "settings.json").write_text(
            json.dumps({"retention_days": "abc", "auto_start": False, "paused": False}),
            encoding="utf-8",
        )
        settings = Storage(self.data_dir).settings
        self.assertEqual(settings.retention_days, DEFAULT_RETENTION_DAYS)
        self.assertEqual(settings.record_mode, "all")

    def test_settings_bad_json_falls_back(self):
        (self.data_dir / "settings.json").write_text("{bad json", encoding="utf-8")
        settings = Storage(self.data_dir).settings
        self.assertEqual(settings.retention_days, DEFAULT_RETENTION_DAYS)
        self.assertFalse(settings.auto_start)
        self.assertEqual(settings.record_mode, "all")

    def test_add_image_with_extension(self):
        item_id = self.storage.add_image(b"gif-data", extension="gif")
        item = self.storage.get_item(item_id)
        self.assertTrue(item["image_path"].endswith(".gif"))
        self.assertTrue((self.storage.images_dir / item["image_path"]).exists())

    def test_add_image_invalid_extension_falls_back_to_png(self):
        item_id = self.storage.add_image(b"weird-data", extension="exe")
        item = self.storage.get_item(item_id)
        self.assertTrue(item["image_path"].endswith(".png"))

    def test_settings_rejects_zero_or_out_of_range_retention_days(self):
        self.assertEqual(Settings(retention_days=0).retention_days, DEFAULT_RETENTION_DAYS)
        self.assertEqual(Settings(retention_days=-5).retention_days, DEFAULT_RETENTION_DAYS)
        self.assertEqual(Settings(retention_days=99999).retention_days, DEFAULT_RETENTION_DAYS)

    def test_cleanup_skips_when_retention_days_tampered_to_zero(self):
        now = 1_000_000.0
        self.storage.add_text("保留我", now=now - 10)
        self.storage.settings.retention_days = 0
        self.assertEqual(self.storage.cleanup_expired(now=now), 0)
        self.assertEqual(self.storage.count_items(), 1)

    def test_content_hash_index_exists(self):
        rows = self.storage._fetch(
            "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'items'"
        )
        names = {row["name"] for row in rows}
        self.assertIn("idx_items_content_hash", names)

    def test_search_escapes_like_wildcards(self):
        self.storage.add_text("进度 100% 完成")
        self.storage.add_text("普通进度完成")
        self.storage.add_text("user_name 字段")
        self.storage.add_text("username 字段")

        percent_hits = self.storage.get_items(search="%")
        self.assertEqual([r["content"] for r in percent_hits], ["进度 100% 完成"])

        underscore_hits = self.storage.get_items(search="_")
        self.assertEqual([r["content"] for r in underscore_hits], ["user_name 字段"])

    def test_delete_items_large_batch_and_duplicates(self):
        ids = [self.storage.add_text(f"批量项-{i}") for i in range(620)]
        self.assertEqual(self.storage.count_items(), 620)
        deleted = self.storage.delete_items(ids + ids[:10])
        self.assertEqual(deleted, 620)
        self.assertEqual(self.storage.count_items(), 0)

    def test_add_image_skips_oversized_bytes(self):
        with patch.object(storage_mod, "MAX_IMAGE_FILE_BYTES", 16):
            self.assertIsNone(self.storage.add_image(b"x" * 32))
        self.assertEqual(self.storage.count_items(), 0)
        self.assertEqual(list(self.storage.images_dir.iterdir()), [])

    def test_configure_logging_uses_rotating_handler_and_deduplicates(self):
        root = logging.getLogger()
        before = list(root.handlers)
        try:
            configure_logging(self.data_dir)
            configure_logging(self.data_dir)
            added = [h for h in root.handlers if h not in before]
            self.assertEqual(len(added), 1)
            self.assertIsInstance(added[0], logging.handlers.RotatingFileHandler)
        finally:
            for handler in list(root.handlers):
                if handler not in before:
                    root.removeHandler(handler)
                    handler.close()

    def test_get_items_pagination_and_count_filtered(self):
        for i in range(15):
            self.storage.add_text(f"条目-{i:02d}", now=100.0 + i)
        self.storage.add_image(b"img-1", now=200.0)

        self.assertEqual(self.storage.count_filtered_items(), 16)
        self.assertEqual(self.storage.count_filtered_items(item_type="text"), 15)
        self.assertEqual(self.storage.count_filtered_items(search="条目-1"), 5)

        page1 = self.storage.get_items(item_type="text", limit=5, offset=0)
        page2 = self.storage.get_items(item_type="text", limit=5, offset=5)
        tail = self.storage.get_items(item_type="text", limit=0, offset=12)
        self.assertEqual([r["content"] for r in page1], [f"条目-{i:02d}" for i in range(14, 9, -1)])
        self.assertEqual([r["content"] for r in page2], [f"条目-{i:02d}" for i in range(9, 4, -1)])
        self.assertEqual([r["content"] for r in tail], ["条目-02", "条目-01", "条目-00"])


if __name__ == "__main__":
    unittest.main()
