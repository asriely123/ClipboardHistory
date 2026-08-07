"""全局主题：淡蓝色简洁风格（与 docs/设计规范.md 保持一致）。"""

COLORS = {
    "accent": "#4A90D9",
    "accent_hover": "#3A7BC0",
    "background": "#EAF3FB",
    "card": "#FFFFFF",
    "text": "#1F2937",
    "text_secondary": "#6B7280",
    "border": "#D8E6F2",
    "danger": "#E5484D",
    "pin": "#F59E0B",
}

APP_QSS = f"""
QWidget {{
    font-family: "Microsoft YaHei UI";
    font-size: 14px;
    color: {COLORS['text']};
}}
QMainWindow {{ background: {COLORS['background']}; }}
QDialog {{ background: {COLORS['background']}; }}
QLineEdit {{
    background: {COLORS['card']};
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
    padding: 6px 10px;
    selection-background-color: {COLORS['accent']};
}}
QLineEdit:focus {{ border-color: {COLORS['accent']}; }}
QComboBox {{
    background: {COLORS['card']};
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
    padding: 5px 10px;
}}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background: {COLORS['card']};
    border: 1px solid {COLORS['border']};
    selection-background-color: {COLORS['accent']};
    selection-color: white;
}}
QPushButton {{
    background: transparent;
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
    padding: 6px 12px;
    color: {COLORS['text']};
}}
QPushButton:hover {{ background: #DFEEFB; }}
QPushButton#primary {{ background: {COLORS['accent']}; color: white; border: none; }}
QPushButton#primary:hover {{ background: {COLORS['accent_hover']}; }}
QPushButton#secondary {{ color: {COLORS['accent']}; border: 1px solid {COLORS['border']}; }}
QPushButton#secondary:hover {{ background: {COLORS['background']}; }}
QPushButton#danger {{ color: {COLORS['danger']}; border: 1px solid #F3C1C3; }}
QPushButton#danger:hover {{ background: #FDECEC; }}
QPushButton#pin_active {{ background: {COLORS['pin']}; color: white; border: none; }}
QPushButton#pin_active:hover {{ background: #D97706; }}
QPushButton#permanent_active {{ background: #16A34A; color: white; border: none; }}
QPushButton#permanent_active:hover {{ background: #15803D; }}
QPushButton#expand {{
    background: transparent;
    color: {COLORS['accent']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 3px 10px;
    font-size: 12px;
}}
QPushButton#expand:hover {{ background: {COLORS['background']}; }}
QPushButton#pause_btn[paused="true"] {{ background: {COLORS['pin']}; color: white; border: none; }}
QPushButton#pause_btn[paused="true"]:hover {{ background: #D97706; }}
QPushButton:disabled {{ color: #9CA3AF; }}
QCheckBox {{ spacing: 6px; }}
QStatusBar {{
    background: transparent;
    color: {COLORS['text_secondary']};
    font-size: 12px;
}}
QScrollArea {{ border: none; background: transparent; }}
QWidget#scroll_container {{ background: transparent; }}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: #BBD7EF;
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{ background: #9DC6EA; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QSpinBox {{
    background: {COLORS['card']};
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
    padding: 5px 8px;
}}
QSpinBox:disabled {{
    background: #F3F4F6;
    color: #9CA3AF;
    border-color: #E5E7EB;
}}
QFrame#card {{
    background: {COLORS['card']};
    border: 1px solid {COLORS['border']};
    border-radius: 10px;
}}
QFrame#card:hover {{ border-color: {COLORS['accent']}; }}
QFrame#card[selected="true"] {{
    border: 2px solid {COLORS['accent']};
    background: #F0F7FE;
}}
QLabel#type_badge {{
    background: #E3F0FB;
    color: {COLORS['accent']};
    border-radius: 20px;
    font-size: 16px;
    font-weight: bold;
}}
QLabel#empty {{ color: {COLORS['text_secondary']}; }}
QLabel#toast {{
    background: rgba(31, 41, 55, 0.9);
    color: white;
    border-radius: 8px;
    padding: 8px 16px;
}}
"""
