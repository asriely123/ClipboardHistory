"""剪贴板监听：自动记录文字、图片与图片文件（含 GIF）。"""
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QObject, Signal
from PySide6.QtWidgets import QApplication

from app.storage import Storage

IMAGE_FILE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".ico", ".tif", ".tiff"}


class ClipboardWatcher(QObject):
    """监听系统剪贴板变化，写入存储层。"""

    record_added = Signal()

    def __init__(self, storage: Storage, parent: QObject | None = None):
        super().__init__(parent)
        self._storage = storage
        self._clipboard = QApplication.clipboard()
        self._clipboard.dataChanged.connect(self._on_clipboard_changed)

    def _on_clipboard_changed(self) -> None:
        mode = self._storage.settings.record_mode
        if mode == "paused":
            return
        mime = self._clipboard.mimeData()
        if mime is None:
            return
        if mode in ("all", "image") and mime.hasImage():
            if self._capture_image():
                self.record_added.emit()
            return
        if mode in ("all", "image") and mime.hasUrls():
            urls = mime.urls()
            if any(url.isLocalFile() for url in urls):
                if self._capture_urls(urls):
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
            if not path.is_file() or path.suffix.lower() not in IMAGE_FILE_EXTENSIONS:
                continue
            try:
                data = path.read_bytes()
            except OSError:
                continue
            ext = path.suffix.lower().lstrip(".") or "png"
            if self._storage.add_image(data, extension=ext) is not None:
                added = True
        return added
