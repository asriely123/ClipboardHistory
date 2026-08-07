"""应用图标：程序生成的简洁淡蓝色图标（多尺寸）。"""
import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QRect, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

ACCENT = QColor("#4A90D9")
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)


def _draw_pixmap(size: int) -> QPixmap:
    """绘制指定尺寸的淡蓝色剪贴板图标。"""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # 淡蓝色圆角方块
    margin = max(1, size // 20)
    radius = max(3, size // 6)
    painter.setBrush(ACCENT)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(
        QRect(margin, margin, size - 2 * margin, size - 2 * margin),
        radius,
        radius,
    )

    # 白色剪贴板形状
    clip_x = size // 4
    clip_y = size // 4
    clip_w = size // 2
    clip_h = size // 2 - size // 10
    clip_radius = max(2, size // 16)
    painter.setBrush(QColor("white"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(
        QRect(clip_x, clip_y, clip_w, clip_h),
        clip_radius,
        clip_radius,
    )

    # 顶部夹子
    painter.setBrush(ACCENT)
    painter.drawRoundedRect(
        QRect(size // 3, clip_y - size // 14, size // 3, size // 8),
        max(1, size // 32),
        max(1, size // 32),
    )

    # 中间横线
    pen_width = max(1, size // 14)
    painter.setPen(QPen(ACCENT, pen_width))
    line_y = clip_y + clip_h // 2
    painter.drawLine(clip_x + clip_w // 4, line_y, clip_x + 3 * clip_w // 4, line_y)
    painter.end()
    return pixmap


def make_app_icon() -> QIcon:
    """返回包含多个尺寸的 QIcon，保证任务栏、窗口、托盘都清晰。"""
    icon = QIcon()
    for size in ICON_SIZES:
        icon.addPixmap(_draw_pixmap(size))
    return icon


def save_app_ico(path: str | Path) -> bool:
    """写出包含多个尺寸的标准 ICO 文件（16~256px）。"""
    pngs: list[bytes] = []
    for size in ICON_SIZES:
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not _draw_pixmap(size).save(buffer, "PNG"):
            return False
        pngs.append(bytes(buffer.data()))

    header = struct.pack("<HHH", 0, 1, len(ICON_SIZES))
    entries = b""
    offset = 6 + 16 * len(ICON_SIZES)
    for size, data in zip(ICON_SIZES, pngs):
        width = 0 if size == 256 else size
        entries += struct.pack("<BBBBHHII", width, width, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    Path(path).write_bytes(header + entries + b"".join(pngs))
    return True
