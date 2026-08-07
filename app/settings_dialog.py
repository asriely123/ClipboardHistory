"""设置窗口：保留天数、开机自启、暂停记录。"""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from app import autostart
from app.storage import Settings, Storage

PRESETS = (1, 3, 5, 7, 30)


class SettingsDialog(QDialog):
    """设置窗口。"""

    settings_saved = Signal()

    def __init__(self, storage: Storage, parent=None):
        super().__init__(parent)
        self._storage = storage
        self.setWindowTitle("设置")
        self.setModal(True)
        self.resize(420, 320)
        self._build_ui()
        self._load_current()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(12)

        self._preset_combo = QComboBox()
        for days in PRESETS:
            self._preset_combo.addItem(f"{days} 天", days)
        self._preset_combo.addItem("自定义…", "custom")
        form.addRow("保留天数：", self._preset_combo)

        self._days_spin = QSpinBox()
        self._days_spin.setRange(0, 3650)
        self._days_spin.setSpecialValueText(" ")  # 非自定义时显示为空（Qt 要求非空才生效）
        self._days_spin.setSuffix(" 天")
        self._days_spin.setEnabled(False)
        form.addRow("自定义天数：", self._days_spin)

        self._auto_start_check = QCheckBox("开机自动启动")
        form.addRow("", self._auto_start_check)

        self._record_combo = QComboBox()
        self._record_combo.addItem("正常记录（文字+图片）", "all")
        self._record_combo.addItem("仅记录文字", "text")
        self._record_combo.addItem("仅记录图片", "image")
        self._record_combo.addItem("完全暂停记录", "paused")
        form.addRow("记录模式：", self._record_combo)
        layout.addLayout(form)

        hint = QLabel(f"数据保存在：{self._storage.data_dir}")
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#6B7280; font-size:12px;")
        layout.addWidget(hint)

        buttons = QHBoxLayout()
        save_btn = QPushButton("保存")
        save_btn.setObjectName("primary")
        cancel_btn = QPushButton("取消")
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
            self._days_spin.setValue(0)
            self._days_spin.setEnabled(False)
        else:
            self._preset_combo.setCurrentIndex(len(PRESETS))
            self._days_spin.setValue(days)
            self._days_spin.setEnabled(True)
        self._auto_start_check.setChecked(self._storage.settings.auto_start)
        index = self._record_combo.findData(self._storage.settings.record_mode)
        if index >= 0:
            self._record_combo.setCurrentIndex(index)

    def _on_preset_changed(self) -> None:
        if self._preset_combo.currentData() == "custom":
            if self._days_spin.value() == 0:
                current = self._storage.settings.retention_days
                self._days_spin.setValue(max(current, 1))
            self._days_spin.setEnabled(True)
        else:
            self._days_spin.setValue(0)
            self._days_spin.setEnabled(False)

    def _selected_days(self) -> int:
        data = self._preset_combo.currentData()
        if data == "custom":
            return self._days_spin.value()
        return int(data)

    def _on_save(self) -> None:
        settings = Settings(
            retention_days=self._selected_days(),
            auto_start=self._auto_start_check.isChecked(),
            record_mode=self._record_combo.currentData() or "all",
        )
        self._storage.save_settings(settings)
        if not autostart.set_enabled(settings.auto_start):
            QMessageBox.warning(self, "提示", "开机自启设置失败，请稍后重试。")
        self.settings_saved.emit()
        self.accept()
