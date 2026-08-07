"""应用图标：程序生成的简洁淡蓝色图标。"""
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

ACCENT = QColor("#4A90D9")


def make_app_icon(size: int = 64) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # 淡蓝色圆角方块
    painter.setBrush(ACCENT)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(QRect(2, 2, size - 4, size - 4), 14, 14)

    # 白色剪贴板形状
    painter.setBrush(QColor("white"))
    painter.drawRoundedRect(QRect(size // 4, size // 4 + 3, size // 2, size // 2 - 8), 4, 4)
    painter.setPen(QPen(ACCENT, 3))
    painter.drawLine(size // 2 - 8, size // 2, size // 2 + 8, size // 2)
    painter.end()
    return QIcon(pixmap)
