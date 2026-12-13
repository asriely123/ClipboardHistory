"""全局主题：草莓奶油色的淡粉可爱风格。"""

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QCheckBox, QGraphicsDropShadowEffect, QLabel, QWidget


COLORS = {
    "accent": "#C8467A",
    "accent_hover": "#B83B6D",
    "accent_pressed": "#A93260",
    "accent_soft": "#F4A0C0",
    "background": "#FFF5F9",
    "surface_soft": "#FFEAF2",
    "surface_hover": "#FFE0EC",
    "card": "#FFFFFF",
    "text": "#6B4557",
    "text_secondary": "#7D5B6B",
    "border": "#F4C6D8",
    "border_hover": "#E9A7C0",
    "danger": "#C84066",
    "danger_hover": "#B33358",
    "danger_soft": "#FFF0F4",
    "success": "#4F8F6E",
    "success_soft": "#EAF7F0",
    "pin": "#A96917",
    "pin_soft": "#FFF3D9",
    "disabled": "#A98B98",
}


class ThemedCheckBox(QCheckBox):
    """不依赖 Windows 默认蓝色的统一粉色复选框。"""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self) -> QSize:
        text_width = self.fontMetrics().horizontalAdvance(self.text()) if self.text() else 0
        return QSize(26 + text_width if text_width else 22, max(22, self.fontMetrics().height() + 4))

    def hitButton(self, position) -> bool:
        return self.rect().contains(position)

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange:
            self.setCursor(
                Qt.CursorShape.PointingHandCursor
                if self.isEnabled()
                else Qt.CursorShape.ForbiddenCursor
            )

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self.update()

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(1.5, (self.height() - 18) / 2, 18, 18)

        if not self.isEnabled():
            fill = QColor("#F7EDF1")
            border = QColor("#DCC9D1")
        elif self.isChecked():
            fill = QColor(COLORS["accent"])
            border = QColor(COLORS["accent"])
        elif self.underMouse():
            fill = QColor(COLORS["surface_soft"])
            border = QColor(COLORS["accent_soft"])
        else:
            fill = QColor(COLORS["card"])
            border = QColor(COLORS["border_hover"] if self.hasFocus() else COLORS["border"])

        painter.setBrush(fill)
        painter.setPen(QPen(border, 2 if self.hasFocus() else 1.2))
        painter.drawRoundedRect(box, 5, 5)

        if self.isChecked():
            painter.setPen(
                QPen(
                    QColor("#FFFFFF"),
                    2.2,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                    Qt.PenJoinStyle.RoundJoin,
                )
            )
            painter.drawLine(
                QPointF(box.left() + 4.5, box.center().y()),
                QPointF(box.left() + 8, box.bottom() - 4.5),
            )
            painter.drawLine(
                QPointF(box.left() + 8, box.bottom() - 4.5),
                QPointF(box.right() - 3.5, box.top() + 4.5),
            )

        if self.text():
            painter.setPen(QColor(COLORS["text"] if self.isEnabled() else COLORS["disabled"]))
            painter.drawText(
                QRectF(27, 0, max(0, self.width() - 27), self.height()),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                self.text(),
            )


def apply_card_shadow(widget: QWidget, *, strength: int = 34) -> None:
    """为少量重点容器（如工具栏、设置分组）添加统一的轻粉阴影。"""
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(18)
    effect.setOffset(0, 4)
    effect.setColor(QColor(200, 70, 122, strength))
    widget.setGraphicsEffect(effect)


class ToastBanner(QLabel):
    """底部居中悬浮胶囊提示，自动跟随父容器尺寸变化重定位。"""

    def __init__(self, parent: QWidget):
        super().__init__("", parent)
        self.setObjectName("toast")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hide()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        parent.installEventFilter(self)

    def show_message(self, text: str, duration_ms: int = 1600) -> None:
        self.setText(text)
        self.adjustSize()
        self.reposition()
        self.show()
        self.raise_()
        self._timer.start(duration_ms)

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        x = (parent.width() - self.width()) // 2
        y = parent.height() - self.height() - 34
        self.move(max(x, 8), max(y, 8))

    def eventFilter(self, watched, event) -> bool:
        if watched is self.parentWidget() and event.type() == QEvent.Type.Resize and self.isVisible():
            self.reposition()
        return super().eventFilter(watched, event)


APP_QSS = f"""
QWidget {{
    font-family: "Microsoft YaHei UI";
    font-size: 14px;
    color: {COLORS['text']};
}}
QMainWindow, QDialog {{ background: {COLORS['background']}; }}
QToolTip {{
    background: {COLORS['text']};
    color: white;
    border: none;
    border-radius: 7px;
    padding: 5px 8px;
}}
QLineEdit {{
    background: {COLORS['surface_soft']};
    border: 1px solid {COLORS['border']};
    border-radius: 10px;
    padding: 8px 12px;
    selection-background-color: {COLORS['accent']};
    selection-color: white;
}}
QLineEdit:hover {{ border-color: {COLORS['border_hover']}; }}
QLineEdit:focus {{
    background: {COLORS['card']};
    border: 2px solid {COLORS['accent']};
    padding: 7px 11px;
}}
QComboBox {{
    background: {COLORS['surface_soft']};
    border: 1px solid {COLORS['border']};
    border-radius: 10px;
    padding: 7px 28px 7px 11px;
}}
QComboBox:hover {{ border-color: {COLORS['border_hover']}; }}
QComboBox:focus {{
    background: {COLORS['card']};
    border: 2px solid {COLORS['accent']};
    padding: 6px 27px 6px 10px;
}}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{
    background: {COLORS['card']};
    border: 1px solid {COLORS['border']};
    border-radius: 10px;
    padding: 5px;
    outline: none;
    selection-background-color: {COLORS['surface_hover']};
    selection-color: {COLORS['text']};
}}
QPushButton {{
    background: {COLORS['card']};
    border: 1px solid {COLORS['border']};
    border-radius: 11px;
    padding: 7px 12px;
    color: {COLORS['text']};
    font-weight: 600;
}}
QPushButton:hover {{
    background: {COLORS['surface_soft']};
    border-color: {COLORS['border_hover']};
}}
QPushButton:checked {{
    background: {COLORS['surface_soft']};
    color: {COLORS['accent']};
    border-color: {COLORS['accent_soft']};
}}
QPushButton:pressed {{
    background: {COLORS['surface_hover']};
    border-color: {COLORS['accent_soft']};
    padding-top: 8px;
    padding-bottom: 6px;
}}
QPushButton:focus {{ border: 2px solid {COLORS['accent']}; padding: 6px 11px; }}
QPushButton#primary {{
    background: {COLORS['accent']};
    color: white;
    border: 1px solid {COLORS['accent']};
}}
QPushButton#primary:hover {{
    background: {COLORS['accent_hover']};
    border-color: {COLORS['accent_hover']};
}}
QPushButton#primary:pressed {{
    background: {COLORS['accent_pressed']};
    border-color: {COLORS['accent_pressed']};
}}
QPushButton#secondary {{
    color: {COLORS['accent']};
    background: {COLORS['card']};
}}
QPushButton#secondary:hover {{
    background: {COLORS['surface_soft']};
    border-color: {COLORS['accent_soft']};
}}
QPushButton#danger {{
    color: {COLORS['danger']};
    background: {COLORS['card']};
    border-color: #EDB5C7;
}}
QPushButton#danger:hover {{
    color: {COLORS['danger_hover']};
    background: {COLORS['danger_soft']};
    border-color: #E28CA8;
}}
QPushButton#expand {{
    background: transparent;
    color: {COLORS['accent']};
    border: none;
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 12px;
}}
QPushButton#expand:hover {{ background: {COLORS['surface_soft']}; }}
QPushButton:disabled {{
    background: #F7EDF1;
    color: {COLORS['disabled']};
    border-color: #ECDCE3;
}}
QPushButton#primary:disabled,
QPushButton#secondary:disabled,
QPushButton#danger:disabled {{
    background: #F7EDF1;
    color: {COLORS['disabled']};
    border-color: #ECDCE3;
}}
QStatusBar {{
    background: {COLORS['background']};
    color: {COLORS['text_secondary']};
    border-top: 1px solid {COLORS['border']};
    font-size: 12px;
    padding-left: 8px;
}}
QScrollArea {{ border: none; background: transparent; }}
QWidget#scroll_container {{ background: transparent; }}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 4px 1px;
}}
QScrollBar::handle:vertical {{
    background: {COLORS['border']};
    border-radius: 5px;
    min-height: 34px;
}}
QScrollBar::handle:vertical:hover {{ background: {COLORS['accent_soft']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QSpinBox {{
    background: {COLORS['surface_soft']};
    border: 1px solid {COLORS['border']};
    border-radius: 10px;
    padding: 7px 9px;
}}
QSpinBox:hover {{ border-color: {COLORS['border_hover']}; }}
QSpinBox:focus {{ background: {COLORS['card']}; border: 2px solid {COLORS['accent']}; }}
QSpinBox:disabled {{
    background: #F7EDF1;
    color: {COLORS['disabled']};
    border-color: #ECDCE3;
}}
QFrame#toolbar, QFrame#settings_group {{
    background: {COLORS['card']};
    border: 1px solid {COLORS['border']};
    border-radius: 16px;
}}
QFrame#selection_bar {{
    background: {COLORS['surface_soft']};
    border: 1px solid {COLORS['border']};
    border-radius: 14px;
}}
QFrame#card {{
    background: {COLORS['card']};
    border: 1px solid {COLORS['border']};
    border-radius: 16px;
}}
QFrame#card:hover {{ border-color: {COLORS['border_hover']}; }}
QFrame#card[selected="true"] {{
    border: 2px solid {COLORS['accent']};
    background: #FFF0F5;
}}
QLabel#type_badge {{
    background: {COLORS['surface_soft']};
    border: 1px solid {COLORS['border']};
    border-radius: 22px;
}}
QLabel#thumbnail {{
    background: {COLORS['surface_soft']};
    border: 1px solid {COLORS['border']};
    border-radius: 12px;
    padding: 4px;
}}
QLabel#preview_canvas {{
    background: {COLORS['card']};
    border: 1px solid {COLORS['border']};
    border-radius: 16px;
    padding: 10px;
}}
QLabel#card_title {{ font-size: 15px; font-weight: 700; }}
QLabel#note {{ color: {COLORS['accent']}; font-size: 12px; }}
QLabel#meta {{ color: {COLORS['text_secondary']}; font-size: 12px; }}
QLabel#gif_badge {{
    background: {COLORS['surface_soft']};
    color: {COLORS['accent']};
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 700;
}}
QLabel#pin_badge {{
    background: {COLORS['pin_soft']};
    color: {COLORS['pin']};
    border-radius: 8px;
    padding: 2px 8px;
    font-size: 12px;
    font-weight: 700;
}}
QLabel#permanent_badge {{
    background: {COLORS['success_soft']};
    color: {COLORS['success']};
    border-radius: 8px;
    padding: 2px 8px;
    font-size: 12px;
    font-weight: 700;
}}
QLabel#section_title {{ color: {COLORS['accent']}; font-size: 15px; font-weight: 700; }}
QLabel#selection_count {{ color: {COLORS['accent']}; font-weight: 700; }}
QLabel#hint {{ color: {COLORS['text_secondary']}; font-size: 12px; }}
QLabel#empty {{ color: {COLORS['text_secondary']}; font-size: 14px; }}
QLabel#empty_icon {{
    background: {COLORS['surface_soft']};
    border: 1px solid {COLORS['border']};
    border-radius: 28px;
}}
QLabel#toast {{
    background: rgba(107, 69, 87, 238);
    color: white;
    border-radius: 16px;
    padding: 9px 18px;
}}
QMenu {{
    background: {COLORS['card']};
    border: 1px solid {COLORS['border']};
    border-radius: 10px;
    padding: 6px;
}}
QMenu::item {{ border-radius: 7px; padding: 7px 22px 7px 10px; }}
QMenu::item:selected {{ background: {COLORS['surface_soft']}; color: {COLORS['text']}; }}
QMenu::separator {{ height: 1px; background: {COLORS['border']}; margin: 5px 8px; }}
QMessageBox {{ background: {COLORS['background']}; }}
"""
