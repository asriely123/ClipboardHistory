"""剪贴板监听与写回：自动记录文字、图片与图片文件（含 GIF），并支持自写回抑制。"""
from contextlib import contextmanager, nullcontext
import logging
from pathlib import Path
import time
from typing import Any

from PySide6.QtCore import QBuffer, QIODevice, QMimeData, QObject, QUrl, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication

from app.constants import IMAGE_FILE_SUFFIXES, MAX_IMAGE_FILE_BYTES
from app.storage import Storage

logger = logging.getLogger(__name__)


def copy_item_to_clipboard(
    item: dict[str, Any],
    images_dir: Path,
    watcher: "ClipboardWatcher | None" = None,
) -> tuple[bool, str]:
    """将单条历史记录写回系统剪贴板，自动抑制回环监听，返回 (是否成功, 提示文案)。"""
    clipboard = QApplication.clipboard()
    if item["type"] == "text":
        text = item.get("content") or ""
        ctx = watcher.suppress_self_copy(text=text) if watcher is not None else nullcontext()
        with ctx:
            clipboard.setText(text)
        return True, "已复制"

    raw_path = item.get("image_path")
    if not raw_path:
        return False, "图片文件不存在"
    image_path = images_dir / raw_path
    if not image_path.is_file():
        return False, "图片文件不存在"

    if image_path.suffix.lower() == ".gif":
        try:
            gif_bytes = image_path.read_bytes()
        except OSError:
            return False, "图片文件不存在"
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(image_path.resolve()))])
        mime.setData("image/gif", gif_bytes)
        ctx = watcher.suppress_self_copy(image_path=image_path) if watcher is not None else nullcontext()
        with ctx:
            clipboard.setMimeData(mime)
        return True, "已复制"

    pixmap = QPixmap(str(image_path))
    if pixmap.isNull():
        return False, "图片文件不存在"
    ctx = (
        watcher.suppress_self_copy(image_size=(pixmap.width(), pixmap.height()))
        if watcher is not None
        else nullcontext()
    )
    with ctx:
        clipboard.setPixmap(pixmap)
    return True, "已复制"


class ClipboardWatcher(QObject):
    """监听系统剪贴板变化，写入存储层。"""

    record_added = Signal()

    def __init__(self, storage: Storage, parent: QObject | None = None):
        super().__init__(parent)
        self._storage = storage
        self._clipboard = QApplication.clipboard()
        self._in_internal_write = False
        self._suppressed_until = 0.0
        self._suppressed_text: str | None = None
        self._suppressed_path: Path | None = None
        self._suppressed_image_size: tuple[int, int] | None = None
        self._clipboard.dataChanged.connect(self._on_clipboard_changed)

    @contextmanager
    def suppress_self_copy(
        self,
        *,
        text: str | None = None,
        image_path: Path | None = None,
        image_size: tuple[int, int] | None = None,
        duration_s: float = 1.0,
    ):
        """抑制程序自身写回剪贴板触发的回环监听（覆盖同步与 Windows 异步通知）。"""
        self._in_internal_write = True
        self._suppressed_until = time.monotonic() + max(0.0, duration_s)
        self._suppressed_text = text
        self._suppressed_path = image_path.resolve() if image_path is not None else None
        self._suppressed_image_size = image_size
        try:
            yield
        finally:
            self._in_internal_write = False

    def _clear_suppression(self) -> None:
        self._suppressed_until = 0.0
        self._suppressed_text = None
        self._suppressed_path = None
        self._suppressed_image_size = None

    def _is_suppressed(self, mime) -> bool:
        if self._in_internal_write:
            return True
        if self._suppressed_until <= 0.0:
            return False
        if time.monotonic() > self._suppressed_until:
            self._clear_suppression()
            return False
        if self._suppressed_path is not None and mime.hasUrls():
            local_paths: list[Path] = []
            for url in mime.urls():
                if url.isLocalFile():
                    try:
                        local_paths.append(Path(url.toLocalFile()).resolve())
                    except OSError:
                        pass
            if local_paths == [self._suppressed_path]:
                return True
        if self._suppressed_image_size is not None and mime.hasImage():
            image = self._clipboard.image()
            if not image.isNull() and (image.width(), image.height()) == self._suppressed_image_size:
                return True
        if (
            self._suppressed_text is not None
            and mime.hasText()
            and not mime.hasImage()
            and self._clipboard.text() == self._suppressed_text
        ):
            return True
        return False

    def _on_clipboard_changed(self) -> None:
        mode = self._storage.settings.record_mode
        if mode == "paused":
            return
        mime = self._clipboard.mimeData()
        if mime is None or self._is_suppressed(mime):
            return
        if mode in ("all", "image") and mime.hasImage():
            if self._capture_image():
                self.record_added.emit()
            return
        if mime.hasUrls():
            urls = mime.urls()
            if any(url.isLocalFile() for url in urls):
                if mode in ("all", "image") and self._capture_urls(urls):
                    self.record_added.emit()
                return
        if mode in ("all", "text") and mime.hasText():
            if self._capture_text():
                self.record_added.emit()

    def _capture_text(self) -> bool:
        text = self._clipboard.text()
        return self._storage.add_text(text) is not None

    def _capture_image(self) -> bool:
        image = self._clipboard.image()
        if image.isNull():
            return False
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        png_bytes = bytes(buffer.data())
        return self._storage.add_image(png_bytes) is not None

    def _capture_urls(self, urls) -> bool:
        """复制文件时只记录图片格式文件，其他文件不记录（不保存路径）。"""
        added = False
        for url in urls:
            if not url.isLocalFile():
                continue
            path = Path(url.toLocalFile())
            if not path.is_file() or path.suffix.lower() not in IMAGE_FILE_SUFFIXES:
                continue
            try:
                file_size = path.stat().st_size
                if file_size > MAX_IMAGE_FILE_BYTES:
                    logger.warning("忽略超大图片文件：%s（%d 字节）", path.name, file_size)
                    continue
                data = path.read_bytes()
            except OSError:
                continue
            ext = path.suffix.lower().lstrip(".") or "png"
            if self._storage.add_image(data, extension=ext) is not None:
                added = True
        return added
