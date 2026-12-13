"""淡粉可爱风格的应用图标与统一线性功能图标。"""

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)

from app.theme import COLORS

ACTION_PINK = COLORS["accent"]
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)
ACTION_ICON_SIZES = (16, 20, 24)

_ACTION_ICON_CACHE: dict[tuple[str, str], QIcon] = {}
_APP_ICON_CACHE: QIcon | None = None


def clear_icon_cache() -> None:
    """清空图标内存缓存（主要用于测试验证）。"""
    global _APP_ICON_CACHE
    _ACTION_ICON_CACHE.clear()
    _APP_ICON_CACHE = None


def _sparkle_path(cx: float, cy: float, radius: float) -> QPainterPath:
    path = QPainterPath(QPointF(cx, cy - radius))
    path.lineTo(cx + radius * 0.28, cy - radius * 0.28)
    path.lineTo(cx + radius, cy)
    path.lineTo(cx + radius * 0.28, cy + radius * 0.28)
    path.lineTo(cx, cy + radius)
    path.lineTo(cx - radius * 0.28, cy + radius * 0.28)
    path.lineTo(cx - radius, cy)
    path.lineTo(cx - radius * 0.28, cy - radius * 0.28)
    path.closeSubpath()
    return path


def _draw_pixmap(size: int) -> QPixmap:
    """绘制粉色底牌、白色剪贴板、历史叠卡与星光。"""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 100.0, size / 100.0)

    gradient = QLinearGradient(14, 8, 88, 94)
    gradient.setColorAt(0, QColor(COLORS["icon_grad_start"]))
    gradient.setColorAt(1, QColor(COLORS["icon_grad_end"]))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawRoundedRect(QRectF(5, 5, 90, 90), 21, 21)

    # 后方半透明卡片表达「历史记录」。
    back_card = QColor(COLORS["on_accent"])
    back_card.setAlpha(172)
    painter.setBrush(back_card)
    painter.drawRoundedRect(QRectF(32, 20, 47, 54), 7, 7)
    back_line = QColor(COLORS["icon_grad_end"])
    back_line.setAlpha(115)
    painter.setPen(QPen(back_line, 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(43, 37), QPointF(68, 37))
    painter.drawLine(QPointF(43, 47), QPointF(66, 47))

    # 前方剪贴板是主体，保持小尺寸下仍可辨认。
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(COLORS["on_accent"]))
    painter.drawRoundedRect(QRectF(21, 31, 52, 53), 8, 8)
    painter.setBrush(QColor(COLORS["icon_clip"]))
    painter.drawRoundedRect(QRectF(35, 25, 25, 13), 6, 6)
    painter.setBrush(QColor(COLORS["on_accent"]))
    painter.drawRoundedRect(QRectF(39, 28, 17, 7), 3.5, 3.5)

    painter.setPen(QPen(QColor(COLORS["icon_grad_end"]), 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(32, 51), QPointF(62, 51))
    painter.drawLine(QPointF(32, 62), QPointF(58, 62))
    painter.drawLine(QPointF(32, 73), QPointF(52, 73))

    if size >= 24:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(COLORS["on_accent"]))
        painter.drawPath(_sparkle_path(18, 21, 7))
        painter.drawPath(_sparkle_path(82, 79, 5.5))

    painter.end()
    return pixmap


def _rounded_pen(color: QColor) -> QPen:
    return QPen(color, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def _draw_action_pixmap(name: str, size: int, color: str) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 24.0, size / 24.0)
    icon_color = QColor(color)
    painter.setPen(_rounded_pen(icon_color))
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if name == "search":
        painter.drawEllipse(QRectF(4, 4, 11, 11))
        painter.drawLine(QPointF(13.2, 13.2), QPointF(20, 20))
    elif name == "multi":
        painter.drawRoundedRect(QRectF(3.5, 4.5, 5, 5), 1.2, 1.2)
        painter.drawRoundedRect(QRectF(3.5, 14.5, 5, 5), 1.2, 1.2)
        painter.drawLine(QPointF(11.5, 7), QPointF(20.5, 7))
        painter.drawLine(QPointF(11.5, 17), QPointF(20.5, 17))
        painter.drawLine(QPointF(4.8, 7), QPointF(6, 8.2))
        painter.drawLine(QPointF(6, 8.2), QPointF(7.8, 5.8))
    elif name == "settings":
        painter.drawLine(QPointF(4, 6), QPointF(20, 6))
        painter.drawLine(QPointF(4, 12), QPointF(20, 12))
        painter.drawLine(QPointF(4, 18), QPointF(20, 18))
        painter.setBrush(icon_color)
        painter.drawEllipse(QRectF(7, 4, 4, 4))
        painter.drawEllipse(QRectF(14, 10, 4, 4))
        painter.drawEllipse(QRectF(9, 16, 4, 4))
    elif name == "copy":
        painter.drawRoundedRect(QRectF(8, 7, 11, 13), 2, 2)
        painter.drawRoundedRect(QRectF(5, 4, 11, 13), 2, 2)
    elif name == "pin":
        path = QPainterPath(QPointF(8, 4))
        path.lineTo(16, 4)
        path.lineTo(14.5, 9)
        path.lineTo(18, 12.5)
        path.lineTo(6, 12.5)
        path.lineTo(9.5, 9)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(12, 12.5), QPointF(12, 21))
    elif name == "bookmark":
        path = QPainterPath(QPointF(7, 4))
        path.lineTo(17, 4)
        path.lineTo(17, 20)
        path.lineTo(12, 16.5)
        path.lineTo(7, 20)
        path.closeSubpath()
        painter.drawPath(path)
    elif name == "note":
        painter.drawRoundedRect(QRectF(4, 4, 16, 16), 3, 3)
        painter.drawLine(QPointF(8, 9), QPointF(16, 9))
        painter.drawLine(QPointF(8, 13), QPointF(14, 13))
        painter.drawLine(QPointF(8, 17), QPointF(12, 17))
    elif name == "trash":
        painter.drawLine(QPointF(5, 7), QPointF(19, 7))
        painter.drawLine(QPointF(9, 4), QPointF(15, 4))
        painter.drawRoundedRect(QRectF(7, 7, 10, 13), 2, 2)
        painter.drawLine(QPointF(10, 10), QPointF(10.5, 17))
        painter.drawLine(QPointF(14, 10), QPointF(13.5, 17))
    elif name in {"chevron_down", "chevron_up"}:
        if name == "chevron_down":
            points = (QPointF(6, 9), QPointF(12, 15), QPointF(18, 9))
        else:
            points = (QPointF(6, 15), QPointF(12, 9), QPointF(18, 15))
        painter.drawPolyline(QPolygonF(points))
    elif name == "text":
        painter.drawLine(QPointF(5, 6), QPointF(19, 6))
        painter.drawLine(QPointF(12, 6), QPointF(12, 19))
        painter.drawLine(QPointF(8, 19), QPointF(16, 19))
    elif name == "image":
        painter.drawRoundedRect(QRectF(3.5, 4.5, 17, 15), 2.5, 2.5)
        painter.drawEllipse(QRectF(14.5, 7, 2.5, 2.5))
        path = QPainterPath(QPointF(5.5, 17))
        path.lineTo(10, 12)
        path.lineTo(13, 15)
        path.lineTo(15.5, 12.5)
        path.lineTo(18.5, 17)
        painter.drawPath(path)
    elif name == "history":
        painter.drawRoundedRect(QRectF(5, 4, 14, 16), 3, 3)
        painter.drawLine(QPointF(9, 8), QPointF(15, 8))
        painter.drawLine(QPointF(9, 12), QPointF(15, 12))
        painter.drawLine(QPointF(9, 16), QPointF(13, 16))
    elif name == "pause":
        painter.drawRoundedRect(QRectF(6.5, 5, 4, 14), 1, 1)
        painter.drawRoundedRect(QRectF(13.5, 5, 4, 14), 1, 1)
    elif name == "check":
        painter.drawLine(QPointF(5, 12.5), QPointF(10, 17))
        painter.drawLine(QPointF(10, 17), QPointF(19, 7))
    elif name == "close":
        painter.drawLine(QPointF(6, 6), QPointF(18, 18))
        painter.drawLine(QPointF(18, 6), QPointF(6, 18))
    elif name == "more":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(icon_color)
        painter.drawEllipse(QRectF(4, 10, 4, 4))
        painter.drawEllipse(QRectF(10, 10, 4, 4))
        painter.drawEllipse(QRectF(16, 10, 4, 4))
    elif name == "power":
        painter.drawArc(QRectF(4.5, 5, 15, 15), 35 * 16, 290 * 16)
        painter.drawLine(QPointF(12, 3.5), QPointF(12, 11))
    else:
        raise ValueError(f"未知图标名称：{name}")

    painter.end()
    return pixmap


def make_action_icon(name: str, color: str = ACTION_PINK) -> QIcon:
    """返回适用于按钮和菜单的多尺寸线性图标（按名称与颜色缓存）。"""
    key = (name, color)
    cached = _ACTION_ICON_CACHE.get(key)
    if cached is None:
        cached = QIcon()
        for size in ACTION_ICON_SIZES:
            cached.addPixmap(_draw_action_pixmap(name, size, color))
        _ACTION_ICON_CACHE[key] = cached
    return QIcon(cached)


def apply_button_icon(button, name: str, color: str = ACTION_PINK, size: int = 16) -> None:
    """给文字按钮应用一致图标和尺寸。"""
    button.setIcon(make_action_icon(name, color))
    button.setIconSize(QSize(size, size))


def make_app_icon() -> QIcon:
    """返回包含多个尺寸的 QIcon，保证任务栏、窗口、托盘都清晰（带缓存）。"""
    global _APP_ICON_CACHE
    if _APP_ICON_CACHE is None:
        icon = QIcon()
        for size in ICON_SIZES:
            icon.addPixmap(_draw_pixmap(size))
        _APP_ICON_CACHE = icon
    return QIcon(_APP_ICON_CACHE)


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
