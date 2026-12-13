"""数据层：数据目录、SQLite 存储、设置、图片与保留清理。

本模块只依赖 Python 标准库，不依赖界面，便于独立测试。
"""
from __future__ import annotations

import hashlib
import json
import logging
import logging.handlers
import os
import sqlite3
import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from app.constants import (
    DEFAULT_RETENTION_DAYS,
    IMAGE_EXTENSIONS,
    MAX_IMAGE_FILE_BYTES,
    MAX_RETENTION_DAYS,
    MIN_RETENTION_DAYS,
    RECORD_MODES,
    SECONDS_PER_DAY,
    VALID_TYPES,
)

logger = logging.getLogger(__name__)

APP_DIR_NAME = "ClipboardHistory"
DB_FILENAME = "clipboard.db"
IMAGES_DIRNAME = "images"
SETTINGS_FILENAME = "settings.json"
LOG_FILENAME = "runtime.log"

DELETE_BATCH_SIZE = 500
LOG_MAX_BYTES = 2 * 1024 * 1024  # 2 MB
LOG_BACKUP_COUNT = 3


def default_data_dir() -> Path:
    """返回默认数据目录 %APPDATA%\\ClipboardHistory。"""
    base = os.environ.get("APPDATA")
    if base:
        return Path(base) / APP_DIR_NAME
    return Path.home() / APP_DIR_NAME


def _text_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _bytes_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _escape_like(keyword: str) -> str:
    """转义 SQLite LIKE 通配符，避免 % / _ 被误当作通配符。"""
    return keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@dataclass
class Settings:
    """软件设置。"""

    retention_days: int = DEFAULT_RETENTION_DAYS
    auto_start: bool = False
    record_mode: str = "all"  # all=正常 / text=仅文字 / image=仅图片 / paused=完全暂停

    def __post_init__(self) -> None:
        try:
            days = int(self.retention_days)
        except (TypeError, ValueError):
            days = DEFAULT_RETENTION_DAYS
        if not (MIN_RETENTION_DAYS <= days <= MAX_RETENTION_DAYS):
            days = DEFAULT_RETENTION_DAYS
        self.retention_days = days
        self.auto_start = bool(self.auto_start)
        mode = str(self.record_mode or "").strip().lower()
        self.record_mode = mode if mode in RECORD_MODES else "all"

    def to_dict(self) -> dict[str, Any]:
        return {
            "retention_days": self.retention_days,
            "auto_start": self.auto_start,
            "record_mode": self.record_mode,
        }

    @classmethod
    def from_dict(cls, data: Optional[dict[str, Any]]) -> "Settings":
        data = data or {}
        try:
            days = int(data.get("retention_days", DEFAULT_RETENTION_DAYS))
        except (TypeError, ValueError):
            days = DEFAULT_RETENTION_DAYS
        if not (MIN_RETENTION_DAYS <= days <= MAX_RETENTION_DAYS):
            days = DEFAULT_RETENTION_DAYS
        mode = str(data.get("record_mode", "")).strip().lower()
        if mode not in RECORD_MODES:
            # 兼容旧版本：旧设置只有 paused 布尔值
            mode = "paused" if bool(data.get("paused", False)) else "all"
        return cls(
            retention_days=days,
            auto_start=bool(data.get("auto_start", False)),
            record_mode=mode,
        )


class Storage:
    """历史剪贴板的数据访问层。"""

    def __init__(self, data_dir: Optional[str | Path] = None):
        self.data_dir = Path(data_dir).expanduser() if data_dir else default_data_dir()
        self.images_dir = self.data_dir / IMAGES_DIRNAME
        self.db_path = self.data_dir / DB_FILENAME
        self.settings_path = self.data_dir / SETTINGS_FILENAME
        self._init_dirs()
        self._init_db()
        self.settings = self.load_settings()

    # ---------- 初始化 ----------

    def _init_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.images_dir.mkdir(parents=True, exist_ok=True)

    def _init_db(self) -> None:
        conn = self._connect()
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    type TEXT NOT NULL CHECK (type IN ('text', 'image')),
                    content TEXT,
                    content_hash TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    image_path TEXT,
                    pinned INTEGER NOT NULL DEFAULT 0,
                    permanent INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_items_updated ON items(updated_at DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_items_type ON items(type)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_items_pinned ON items(pinned)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_items_content_hash ON items(content_hash)")
            conn.commit()
        finally:
            conn.close()
        self._migrate_schema()

    def _migrate_schema(self) -> None:
        """旧数据库缺少 permanent 列时自动补充（默认 0 = 临时）。"""
        rows = self._fetch("PRAGMA table_info(items)")
        columns = {row["name"] for row in rows}
        if "permanent" not in columns:
            self._execute("ALTER TABLE items ADD COLUMN permanent INTEGER NOT NULL DEFAULT 0")

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _fetch(self, sql: str, params: Sequence[Any] = ()) -> list[sqlite3.Row]:
        conn = self._connect()
        try:
            return conn.execute(sql, params).fetchall()
        finally:
            conn.close()

    def _execute(self, sql: str, params: Sequence[Any] = ()) -> sqlite3.Cursor:
        conn = self._connect()
        try:
            cur = conn.execute(sql, params)
            conn.commit()
            return cur
        finally:
            conn.close()

    # ---------- 记录 ----------

    def add_text(self, content: str, now: Optional[float] = None) -> Optional[int]:
        """新增文字记录；内容为空返回 None；重复内容只更新时间。"""
        if not isinstance(content, str) or not content.strip():
            return None
        ts = time.time() if now is None else float(now)
        digest = _text_hash(content)
        existing_id = self._find_id_by_hash(digest)
        if existing_id is not None:
            self._touch(existing_id, ts)
            return existing_id
        cur = self._execute(
            "INSERT INTO items (type, content, content_hash, note, image_path, pinned, created_at, updated_at)"
            " VALUES ('text', ?, ?, '', NULL, 0, ?, ?)",
            (content, digest, ts, ts),
        )
        return int(cur.lastrowid)

    def add_image(
        self,
        image_bytes: bytes,
        now: Optional[float] = None,
        extension: str = "png",
    ) -> Optional[int]:
        """新增图片记录；GIF 等格式保存原始字节，默认保存为 PNG；重复内容只更新时间。"""
        if not image_bytes:
            return None
        if len(image_bytes) > MAX_IMAGE_FILE_BYTES:
            logger.warning("忽略超大图片：%d 字节（上限 %d 字节）", len(image_bytes), MAX_IMAGE_FILE_BYTES)
            return None
        ext = str(extension).lower().lstrip(".") or "png"
        if ext not in IMAGE_EXTENSIONS:
            ext = "png"
        ts = time.time() if now is None else float(now)
        digest = _bytes_hash(image_bytes)
        existing_id = self._find_id_by_hash(digest)
        if existing_id is not None:
            self._touch(existing_id, ts)
            return existing_id
        filename = f"{uuid.uuid4().hex}.{ext}"
        image_file = self.images_dir / filename
        image_file.write_bytes(image_bytes)
        try:
            cur = self._execute(
                "INSERT INTO items (type, content, content_hash, note, image_path, pinned, created_at, updated_at)"
                " VALUES ('image', NULL, ?, '', ?, 0, ?, ?)",
                (digest, filename, ts, ts),
            )
            return int(cur.lastrowid)
        except Exception:
            image_file.unlink(missing_ok=True)
            raise

    def _find_id_by_hash(self, digest: str) -> Optional[int]:
        rows = self._fetch("SELECT id FROM items WHERE content_hash = ? LIMIT 1", (digest,))
        return int(rows[0]["id"]) if rows else None

    def _touch(self, item_id: int, ts: float) -> None:
        self._execute("UPDATE items SET updated_at = ? WHERE id = ?", (ts, item_id))

    # ---------- 查询 ----------

    @staticmethod
    def _build_filter_clause(
        search: str = "",
        item_type: str = "all",
        permanent_filter: str = "all",
    ) -> tuple[str, list[Any]]:
        where: list[str] = []
        params: list[Any] = []
        keyword = (search or "").strip()
        if keyword:
            like = f"%{_escape_like(keyword)}%"
            where.append(r"(content LIKE ? ESCAPE '\' OR note LIKE ? ESCAPE '\')")
            params.extend([like, like])
        if item_type in VALID_TYPES:
            where.append("type = ?")
            params.append(item_type)
        if permanent_filter == "permanent":
            where.append("permanent = 1")
        elif permanent_filter == "temp":
            where.append("permanent = 0")
        where_sql = (" WHERE " + " AND ".join(where)) if where else ""
        return where_sql, params

    def get_items(
        self,
        search: str = "",
        item_type: str = "all",
        permanent_filter: str = "all",
        limit: int = 500,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """按置顶优先、时间倒序返回记录，支持关键词搜索、类型、永久保存筛选与分页。"""
        where_sql, params = self._build_filter_clause(search, item_type, permanent_filter)
        sql = f"SELECT * FROM items{where_sql} ORDER BY pinned DESC, updated_at DESC"
        if limit and limit > 0:
            sql += " LIMIT ?"
            params.append(int(limit))
            if offset and offset > 0:
                sql += " OFFSET ?"
                params.append(int(offset))
        elif offset and offset > 0:
            sql += " LIMIT -1 OFFSET ?"
            params.append(int(offset))
        rows = self._fetch(sql, params)
        return [dict(row) for row in rows]

    def count_filtered_items(
        self,
        search: str = "",
        item_type: str = "all",
        permanent_filter: str = "all",
    ) -> int:
        """返回符合当前搜索与筛选条件的总记录数。"""
        where_sql, params = self._build_filter_clause(search, item_type, permanent_filter)
        rows = self._fetch(f"SELECT COUNT(*) AS n FROM items{where_sql}", params)
        return int(rows[0]["n"])

    def get_item(self, item_id: int) -> Optional[dict[str, Any]]:
        rows = self._fetch("SELECT * FROM items WHERE id = ?", (item_id,))
        return dict(rows[0]) if rows else None

    def count_items(self) -> int:
        rows = self._fetch("SELECT COUNT(*) AS n FROM items")
        return int(rows[0]["n"])

    # ---------- 更新 ----------

    def set_pinned(self, item_id: int, pinned: bool) -> bool:
        cur = self._execute(
            "UPDATE items SET pinned = ? WHERE id = ?",
            (1 if pinned else 0, item_id),
        )
        return cur.rowcount > 0

    def set_permanent(self, item_id: int, permanent: bool) -> bool:
        cur = self._execute(
            "UPDATE items SET permanent = ? WHERE id = ?",
            (1 if permanent else 0, item_id),
        )
        return cur.rowcount > 0

    def set_note(self, item_id: int, note: str) -> bool:
        note = note or ""
        cur = self._execute("UPDATE items SET note = ? WHERE id = ?", (note, item_id))
        return cur.rowcount > 0

    # ---------- 删除与清理 ----------

    def delete_item(self, item_id: int) -> bool:
        """删除记录；图片记录连同图片文件一起删除。"""
        rows = self._fetch("SELECT image_path FROM items WHERE id = ?", (item_id,))
        if not rows:
            return False
        self._execute("DELETE FROM items WHERE id = ?", (item_id,))
        image_path = rows[0]["image_path"]
        if image_path:
            self._remove_image_file(image_path)
        return True

    def delete_items(self, item_ids: Sequence[int]) -> int:
        """批量删除记录并清理图片文件，返回删除数量（单事务 + 分批）。"""
        ids = list(dict.fromkeys(int(i) for i in item_ids))
        if not ids:
            return 0
        image_paths: list[str] = []
        deleted = 0
        conn = self._connect()
        try:
            for start in range(0, len(ids), DELETE_BATCH_SIZE):
                chunk = ids[start : start + DELETE_BATCH_SIZE]
                placeholders = ", ".join("?" for _ in chunk)
                rows = conn.execute(
                    f"SELECT image_path FROM items WHERE id IN ({placeholders})",
                    chunk,
                ).fetchall()
                if not rows:
                    continue
                cur = conn.execute(
                    f"DELETE FROM items WHERE id IN ({placeholders})",
                    chunk,
                )
                deleted += cur.rowcount
                for row in rows:
                    if row["image_path"]:
                        image_paths.append(row["image_path"])
            conn.commit()
        finally:
            conn.close()
        for path in image_paths:
            self._remove_image_file(path)
        return deleted

    def cleanup_expired(self, now: Optional[float] = None) -> int:
        """删除超过保留天数且未永久保存的记录并清理图片文件，返回删除数量。"""
        days = self.settings.retention_days
        if not isinstance(days, int) or days < MIN_RETENTION_DAYS:
            logger.warning("保留天数异常（%r），跳过本次自动清理", days)
            return 0
        ts = time.time() if now is None else float(now)
        cutoff = ts - float(days) * SECONDS_PER_DAY
        image_paths: list[str] = []
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT id, image_path FROM items WHERE updated_at < ? AND permanent = 0",
                (cutoff,),
            ).fetchall()
            if not rows:
                return 0
            cur = conn.execute(
                "DELETE FROM items WHERE updated_at < ? AND permanent = 0",
                (cutoff,),
            )
            conn.commit()
            removed = cur.rowcount
            for row in rows:
                if row["image_path"]:
                    image_paths.append(row["image_path"])
        finally:
            conn.close()
        logger.info("保留清理：删除 %d 条过期记录", removed)
        for path in image_paths:
            self._remove_image_file(path)
        return removed

    def _remove_image_file(self, image_path: str) -> None:
        name = Path(image_path).name  # 只取文件名，防止路径穿越
        try:
            (self.images_dir / name).unlink(missing_ok=True)
        except OSError:
            logger.warning("删除图片文件失败: %s", name)

    # ---------- 设置 ----------

    def load_settings(self) -> Settings:
        try:
            raw = self.settings_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return Settings()
        except OSError:
            logger.warning("读取设置失败，使用默认设置")
            return Settings()
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("设置文件格式错误，使用默认设置")
            return Settings()
        if not isinstance(data, dict):
            return Settings()
        return Settings.from_dict(data)

    def save_settings(self, settings: Settings) -> None:
        self.settings = settings
        self.settings_path.write_text(
            json.dumps(settings.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def configure_logging(data_dir: Optional[str | Path] = None) -> logging.Logger:
    """配置运行日志，输出到数据目录下的 runtime.log（带大小轮转）。"""
    base = Path(data_dir).expanduser() if data_dir else default_data_dir()
    base.mkdir(parents=True, exist_ok=True)
    log_path = (base / LOG_FILENAME).resolve()
    root = logging.getLogger()
    for handler in root.handlers:
        if isinstance(handler, logging.FileHandler):
            existing = getattr(handler, "baseFilename", "")
            try:
                if existing and Path(existing).resolve() == log_path:
                    return logging.getLogger(__name__)
            except OSError:
                continue
    handler = logging.handlers.RotatingFileHandler(
        str(log_path),
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    return logging.getLogger(__name__)
