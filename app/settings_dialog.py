"""设置窗口：记录模式、保留天数与开机自启。"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from app import autostart
from app.icons import apply_button_icon
from app.storage import MAX_RETENTION_DAYS, MIN_RETENTION_DAYS, Settings, Storage
from app.theme import ThemedCheckBox, apply_card_shadow

PRESETS = (1, 3, 5, 7, 30)


class SettingsDialog(QDialog):
    """设置窗口。"""

    settings_saved = Signal()

    def __init__(self, storage: Storage, parent=None):
        super().__init__(parent)
        self._storage = storage
        self.setWindowTitle("设置")
        self.setModal(True)
        self.resize(470, 410)
        self._build_ui()
        self._load_current()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(14)

        record_title = QLabel("记录与保留")
        record_title.setObjectName("section_title")
        layout.addWidget(record_title)

        record_group = QFrame()
        record_group.setObjectName("settings_group")
        apply_card_shadow(record_group, strength=22)
        form = QFormLayout(record_group)
        form.setContentsMargins(16, 16, 16, 16)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(14)

        self._preset_combo = QComboBox()
        for days in PRESETS:
            self._preset_combo.addItem(f"{days} 天", days)
        self._preset_combo.addItem("自定义…", "custom")
        self._preset_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self._preset_combo.view().setCursor(Qt.CursorShape.PointingHandCursor)
        form.addRow("保留天数：", self._preset_combo)

        self._days_spin = QSpinBox()
        self._days_spin.setRange(0, MAX_RETENTION_DAYS)
        self._days_spin.setSpecialValueText(" ")  # 非自定义时显示为空（Qt 要求非空才生效）
        self._days_spin.setSuffix(" 天")
        self._days_spin.setEnabled(False)
        form.addRow("自定义天数：", self._days_spin)

        self._auto_start_check = ThemedCheckBox("开机自动启动")

        self._record_combo = QComboBox()
        self._record_combo.addItem("正常记录（文字+图片）", "all")
        self._record_combo.addItem("仅记录文字", "text")
        self._record_combo.addItem("仅记录图片", "image")
        self._record_combo.addItem("完全暂停记录", "paused")
        self._record_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self._record_combo.view().setCursor(Qt.CursorShape.PointingHandCursor)
        form.addRow("记录模式：", self._record_combo)
        layout.addWidget(record_group)

        system_title = QLabel("系统")
        system_title.setObjectName("section_title")
        layout.addWidget(system_title)

        system_group = QFrame()
        system_group.setObjectName("settings_group")
        system_layout = QVBoxLayout(system_group)
        system_layout.setContentsMargins(16, 14, 16, 14)
        system_layout.setSpacing(10)
        self._auto_start_check.setCursor(Qt.CursorShape.PointingHandCursor)
        system_layout.addWidget(self._auto_start_check)
        hint = QLabel(f"本地数据位置：{self._storage.data_dir}")
        hint.setWordWrap(True)
        hint.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        hint.setObjectName("hint")
        system_layout.addWidget(hint)
        apply_card_shadow(system_group, strength=22)
        layout.addWidget(system_group)
        layout.addStretch(1)

        buttons = QHBoxLayout()
        save_btn = QPushButton("保存设置")
        save_btn.setObjectName("primary")
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_button_icon(save_btn, "check", "#FFFFFF")
        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("secondary")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        buttons.addStretch(1)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)
        layout.addLayout(buttons)

        self._preset_combo.currentIndexChanged.connect(self._on_preset_changed)
        save_btn.clicked.connect(self._on_save)
        cancel_btn.clicked.connect(self.reject)

    def _load_current(self) -> None:
        days = self._storage.settings.retention_days
        if days in PRESETS:
            self._preset_combo.setCurrentIndex(PRESETS.index(days))
            self._days_spin.setRange(0, MAX_RETENTION_DAYS)
            self._days_spin.setValue(0)
            self._days_spin.setEnabled(False)
        else:
            self._preset_combo.setCurrentIndex(len(PRESETS))
            self._days_spin.setRange(MIN_RETENTION_DAYS, MAX_RETENTION_DAYS)
            self._days_spin.setValue(max(days, MIN_RETENTION_DAYS))
            self._days_spin.setEnabled(True)
        self._auto_start_check.setChecked(autostart.is_enabled())
        index = self._record_combo.findData(self._storage.settings.record_mode)
        if index >= 0:
            self._record_combo.setCurrentIndex(index)

    def _on_preset_changed(self) -> None:
        if self._preset_combo.currentData() == "custom":
            current = self._days_spin.value()
            if current < MIN_RETENTION_DAYS:
                current = max(self._storage.settings.retention_days, MIN_RETENTION_DAYS)
            self._days_spin.setRange(MIN_RETENTION_DAYS, MAX_RETENTION_DAYS)
            self._days_spin.setValue(current)
            self._days_spin.setEnabled(True)
        else:
            self._days_spin.setRange(0, MAX_RETENTION_DAYS)
            self._days_spin.setValue(0)
            self._days_spin.setEnabled(False)

    def _selected_days(self) -> int:
        data = self._preset_combo.currentData()
        if data == "custom":
            return max(MIN_RETENTION_DAYS, self._days_spin.value())
        return int(data)

    def _on_save(self) -> None:
        desired_auto_start = self._auto_start_check.isChecked()
        actual_auto_start = desired_auto_start
        if not autostart.set_enabled(desired_auto_start):
            actual_auto_start = autostart.is_enabled()
            self._auto_start_check.setChecked(actual_auto_start)
            QMessageBox.warning(self, "提示", "开机自启设置失败，请稍后重试。")
        settings = Settings(
            retention_days=self._selected_days(),
            auto_start=actual_auto_start,
            record_mode=self._record_combo.currentData() or "all",
        )
        self._storage.save_settings(settings)
        self.settings_saved.emit()
        self.accept()
