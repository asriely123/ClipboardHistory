"""剪贴板监听：自动记录复制的文字与图片。"""
from PySide6.QtCore import QBuffer, QIODevice, QObject, Signal
from PySide6.QtWidgets import QApplication

from app.storage import Storage


class ClipboardWatcher(QObject):
    """监听系统剪贴板变化，写入存储层。"""

    record_added = Signal()

    def __init__(self, storage: Storage, parent: QObject | None = None):
        super().__init__(parent)
        self._storage = storage
        self._clipboard = QApplication.clipboard()
        self._clipboard.dataChanged.connect(self._on_clipboard_changed)

    def _on_clipboard_changed(self) -> None:
        if self._storage.settings.paused:
            return
        mime = self._clipboard.mimeData()
        if mime is None:
            return
        added = False
        if mime.hasImage():
            added = self._capture_image()
        if not added and mime.hasText():
            added = self._capture_text()
        if added:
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
