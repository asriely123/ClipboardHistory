"""全局主题：草莓奶油色的淡粉可爱风格、自绘控件、矢量箭头样式与自适配 Toast。"""

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProxyStyle,
    QPushButton,
    QSpinBox,
    QStyle,
    QVBoxLayout,
    QWidget,
)


COLORS = {
    "accent": "#C8467A",
    "accent_hover": "#B83B6D",
    "accent_pressed": "#A93260",
    "accent_soft": "#F4A0C0",
    "on_accent": "#FFFFFF",
    "background": "#FFF5F9",
    "surface_soft": "#FFEAF2",
    "surface_hover": "#FFE0EC",
    "card": "#FFFFFF",
    "selected_bg": "#FFF0F5",
    "focus_bg": "#FFF8FB",
    "text": "#6B4557",
    "text_secondary": "#7D5B6B",
    "border": "#F4C6D8",
    "border_hover": "#E9A7C0",
    "danger": "#C84066",
    "danger_hover": "#B33358",
    "danger_soft": "#FFF0F4",
    "danger_border": "#EDB5C7",
    "danger_border_hover": "#E28CA8",
    "success": "#4F8F6E",
    "success_soft": "#EAF7F0",
    "pin": "#A96917",
    "pin_soft": "#FFF3D9",
    "pin_border": "#F1D49A",
    "disabled": "#A98B98",
    "disabled_bg": "#F7EDF1",
    "disabled_border": "#ECDCE3",
    "disabled_border_strong": "#DCC9D1",
    "toast_bg": "rgba(107, 69, 87, 238)",
    "icon_grad_start": "#F8AAC7",
    "icon_grad_end": "#D85C90",
    "icon_clip": "#FFD9E6",
}


def _draw_chevron(painter: QPainter, rect: QRectF, *, up: bool, color: QColor) -> None:
    cx = rect.center().x()
    cy = rect.center().y()
    half_w = min(4.2, rect.width() * 0.28)
    half_h = min(2.4, rect.height() * 0.24)
    if up:
        pts = (
            QPointF(cx - half_w, cy + half_h),
            QPointF(cx, cy - half_h),
            QPointF(cx + half_w, cy + half_h),
        )
    else:
        pts = (
            QPointF(cx - half_w, cy - half_h),
            QPointF(cx, cy + half_h),
            QPointF(cx + half_w, cy - half_h),
        )
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(
        QPen(
            color,
            1.8,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
            Qt.PenJoinStyle.RoundJoin,
        )
    )
    painter.drawPolyline(QPolygonF(pts))
    painter.restore()


class StrawberryStyle(QProxyStyle):
    """统一绘制菜单按钮等的圆角粉系矢量箭头。"""

    _ARROW_PRIMITIVES = {
        QStyle.PrimitiveElement.PE_IndicatorArrowDown,
        QStyle.PrimitiveElement.PE_IndicatorArrowUp,
        QStyle.PrimitiveElement.PE_IndicatorSpinDown,
        QStyle.PrimitiveElement.PE_IndicatorSpinUp,
    }

    def drawPrimitive(self, element, option, painter, widget=None) -> None:  # noqa: N802
        if element in self._ARROW_PRIMITIVES and option is not None:
            enabled = bool(option.state & QStyle.StateFlag.State_Enabled)
            hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
            if not enabled:
                color = QColor(COLORS["disabled"])
            elif hovered:
                color = QColor(COLORS["accent_hover"])
            else:
                color = QColor(COLORS["accent"])
            is_up = element in (
                QStyle.PrimitiveElement.PE_IndicatorArrowUp,
                QStyle.PrimitiveElement.PE_IndicatorSpinUp,
            )
            _draw_chevron(painter, QRectF(option.rect), up=is_up, color=color)
            return
        super().drawPrimitive(element, option, painter, widget)


class ThemedComboBox(QComboBox):
    """自带抗锯齿粉色下拉箭头的组合框（不受 QSS drop-down 遮蔽影响）。"""

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        color = QColor(COLORS["accent"] if self.isEnabled() else COLORS["disabled"])
        arrow_rect = QRectF(self.width() - 26, 0, 22, self.height())
        _draw_chevron(painter, arrow_rect, up=False, color=color)
        painter.end()


class ThemedSpinBox(QSpinBox):
    """自带抗锯齿粉色上下微调箭头的数字输入框。"""

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        color = QColor(COLORS["accent"] if self.isEnabled() else COLORS["disabled"])
        half_h = self.height() / 2.0
        up_rect = QRectF(self.width() - 23, 2, 20, max(8.0, half_h - 2))
        down_rect = QRectF(self.width() - 23, half_h, 20, max(8.0, half_h - 2))
        _draw_chevron(painter, up_rect, up=True, color=color)
        _draw_chevron(painter, down_rect, up=False, color=color)
        painter.end()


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
            fill = QColor(COLORS["disabled_bg"])
            border = QColor(COLORS["disabled_border_strong"])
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
                    QColor(COLORS["on_accent"]),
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
    shadow_color = QColor(COLORS["accent"])
    shadow_color.setAlpha(strength)
    effect.setColor(shadow_color)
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


class NoteEditDialog(QDialog):
    """统一草莓奶油风格的图片备注编辑弹窗（替代原生 QInputDialog）。"""

    def __init__(self, current_note: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("编辑备注")
        self.setModal(True)
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(14)

        panel = QFrame()
        panel.setObjectName("settings_group")
        apply_card_shadow(panel, strength=22)
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(16, 16, 16, 16)
        panel_layout.setSpacing(10)

        title = QLabel("图片备注")
        title.setObjectName("section_title")
        panel_layout.addWidget(title)

        hint = QLabel("添加关键词后可在顶部搜索框中快速检索这张图片，留空则清除备注。")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        panel_layout.addWidget(hint)

        self._input = QLineEdit(current_note)
        self._input.setPlaceholderText("输入备注内容…")
        self._input.setClearButtonEnabled(True)
        self._input.setFixedHeight(40)
        self._input.selectAll()
        self._input.returnPressed.connect(self.accept)
        panel_layout.addWidget(self._input)
        layout.addWidget(panel)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("secondary")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("保存备注")
        save_btn.setObjectName("primary")
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.setDefault(True)
        from app.icons import apply_button_icon

        apply_button_icon(save_btn, "check", COLORS["on_accent"])
        save_btn.clicked.connect(self.accept)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)
        layout.addLayout(buttons)

        self._input.setFocus()

    def note_text(self) -> str:
        return self._input.text().strip()


APP_QSS = f"""
QWidget {{
    font-family: "Microsoft YaHei UI";
    font-size: 14px;
    color: {COLORS['text']};
}}
QMainWindow, QDialog {{ background: {COLORS['background']}; }}
QToolTip {{
    background: {COLORS['text']};
    color: {COLORS['on_accent']};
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
    selection-color: {COLORS['on_accent']};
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
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    border: none;
    width: 26px;
    border-top-right-radius: 9px;
    border-bottom-right-radius: 9px;
}}
QComboBox::drop-down:hover {{ background: {COLORS['surface_hover']}; }}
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
    padding: 6px 12px;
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
    padding-top: 7px;
    padding-bottom: 5px;
}}
QPushButton:focus {{ border: 2px solid {COLORS['accent']}; padding: 5px 11px; }}
QPushButton#primary {{
    background: {COLORS['accent']};
    color: {COLORS['on_accent']};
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
QPushButton#icon_btn {{
    background: {COLORS['card']};
    border: 1px solid {COLORS['border']};
    border-radius: 10px;
    padding: 4px;
}}
QPushButton#icon_btn:hover {{
    background: {COLORS['surface_soft']};
    border-color: {COLORS['border_hover']};
}}
QPushButton#icon_btn[pinned="true"] {{
    background: {COLORS['pin_soft']};
    border-color: {COLORS['pin_border']};
}}
QPushButton#danger {{
    color: {COLORS['danger']};
    background: {COLORS['card']};
    border-color: {COLORS['danger_border']};
}}
QPushButton#danger:hover {{
    color: {COLORS['danger_hover']};
    background: {COLORS['danger_soft']};
    border-color: {COLORS['danger_border_hover']};
}}
QPushButton#expand {{
    background: transparent;
    color: {COLORS['accent']};
    border: none;
    border-radius: 8px;
    padding: 3px 8px;
    font-size: 12px;
}}
QPushButton#expand:hover {{ background: {COLORS['surface_soft']}; }}
QPushButton:disabled {{
    background: {COLORS['disabled_bg']};
    color: {COLORS['disabled']};
    border-color: {COLORS['disabled_border']};
}}
QPushButton#primary:disabled,
QPushButton#secondary:disabled,
QPushButton#danger:disabled {{
    background: {COLORS['disabled_bg']};
    color: {COLORS['disabled']};
    border-color: {COLORS['disabled_border']};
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
    padding: 7px 26px 7px 10px;
}}
QSpinBox:hover {{ border-color: {COLORS['border_hover']}; }}
QSpinBox:focus {{ background: {COLORS['card']}; border: 2px solid {COLORS['accent']}; padding: 6px 25px 6px 9px; }}
QSpinBox:disabled {{
    background: {COLORS['disabled_bg']};
    color: {COLORS['disabled']};
    border-color: {COLORS['disabled_border']};
}}
QSpinBox::up-button, QSpinBox::down-button {{
    subcontrol-origin: border;
    width: 22px;
    border: none;
    background: transparent;
}}
QSpinBox::up-button {{
    subcontrol-position: top right;
    border-top-right-radius: 9px;
}}
QSpinBox::down-button {{
    subcontrol-position: bottom right;
    border-bottom-right-radius: 9px;
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {COLORS['surface_hover']}; }}
QFrame#toolbar, QFrame#settings_group {{
    background: {COLORS['card']};
    border: 1px solid {COLORS['border']};
    border-radius: 16px;
}}
QFrame#mode_banner {{
    background: {COLORS['pin_soft']};
    border: 1px solid {COLORS['pin_border']};
    border-radius: 14px;
}}
QFrame#mode_banner[mode="paused"] {{
    background: {COLORS['danger_soft']};
    border: 1px solid {COLORS['danger_border']};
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
QFrame#card[focused="true"] {{
    border: 1.5px solid {COLORS['accent_soft']};
    background: {COLORS['focus_bg']};
}}
QFrame#card[selected="true"] {{
    border: 2px solid {COLORS['accent']};
    background: {COLORS['selected_bg']};
}}
QLabel#mode_banner_text {{ color: {COLORS['pin']}; font-weight: 600; font-size: 13px; }}
QLabel#mode_banner_text[mode="paused"] {{ color: {COLORS['danger']}; }}
QLabel#type_badge {{
    background: {COLORS['surface_soft']};
    border: 1px solid {COLORS['border']};
    border-radius: 20px;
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
    background: {COLORS['toast_bg']};
    color: {COLORS['on_accent']};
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
