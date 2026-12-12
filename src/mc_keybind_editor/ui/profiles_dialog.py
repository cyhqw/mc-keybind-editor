from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.keycodes import format_key_label
from ..core.models import KeyProfile, LoadedInstance, SyncPreview
from ..core.profiles import (
    ProfileStore,
    apply_profile_preview,
    create_global_profile,
    create_mod_profile,
    preview_apply_profile,
)
from .theme import TOKENS


class ProfilesPage(QWidget):
    """Embeddable page for saving, previewing, applying, and deleting global & per-mod profiles."""

    profile_applied = Signal(int)

    def __init__(self, store: ProfileStore, parent=None) -> None:
        super().__init__(parent)
        self.store = store
        self._instance: Optional[LoadedInstance] = None
        self._profiles: List[KeyProfile] = []
        self._current_profile: Optional[KeyProfile] = None
        self._current_preview: Optional[SyncPreview] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Body Content
        content = QWidget()
        content_lay = QVBoxLayout(content)
        content_lay.setContentsMargins(16, 12, 16, 14)
        content_lay.setSpacing(10)

        # Compact single-mod extraction bar
        extract_bar = QHBoxLayout()
        extract_bar.setSpacing(10)

        mod_lbl = QLabel("提取单模组方案")
        mod_lbl.setObjectName("SectionTitle")
        extract_bar.addWidget(mod_lbl)

        self.mod_combo = QComboBox()
        self.mod_combo.setMinimumWidth(240)
        extract_bar.addWidget(self.mod_combo)

        self.btn_save_mod = QPushButton("保存模组方案")
        self.btn_save_mod.setEnabled(False)
        self.btn_save_mod.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save_mod.clicked.connect(self._on_save_mod)
        extract_bar.addWidget(self.btn_save_mod)

        extract_bar.addStretch()

        self.btn_save_global = QPushButton("保存当前为全局方案")
        self.btn_save_global.setObjectName("PrimaryButton")
        self.btn_save_global.setEnabled(False)
        self.btn_save_global.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save_global.clicked.connect(self._on_save_global)
        extract_bar.addWidget(self.btn_save_global)

        content_lay.addLayout(extract_bar)

        # Main split: Left profile list | Right diff preview
        body = QHBoxLayout()
        body.setSpacing(18)

        left_col = QVBoxLayout()
        left_col.setSpacing(8)

        left_hdr = QHBoxLayout()
        left_title = QLabel("已保存方案")
        left_title.setObjectName("SectionTitle")
        left_hdr.addWidget(left_title)
        left_hdr.addStretch()
        self.btn_delete = QPushButton("删除")
        self.btn_delete.setObjectName("DangerButton")
        self.btn_delete.setFixedHeight(28)
        self.btn_delete.setEnabled(False)
        self.btn_delete.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_delete.clicked.connect(self._on_delete_profile)
        left_hdr.addWidget(self.btn_delete)
        left_col.addLayout(left_hdr)

        self.profile_list = QListWidget()
        self.profile_list.setMinimumWidth(200)
        self.profile_list.setMaximumWidth(280)
        self.profile_list.currentRowChanged.connect(self._on_profile_selected)
        left_col.addWidget(self.profile_list)
        body.addLayout(left_col, stretch=2)

        right_col = QVBoxLayout()
        right_col.setSpacing(10)

        self.preview_summary = QLabel("从左侧选择一个方案以预览变更（仅按稳定动作标识精确匹配，不做猜测）。")
        self.preview_summary.setObjectName("InfoBanner")
        self.preview_summary.setWordWrap(True)
        right_col.addWidget(self.preview_summary)

        self.preview_table = QTableWidget(0, 5)
        self.preview_table.setObjectName("BorderedTable")
        self.preview_table.setHorizontalHeaderLabels(["状态", "动作名称", "所属模组", "键位变更", "动作标识"])
        self.preview_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.preview_table.setShowGrid(False)
        self.preview_table.verticalHeader().setVisible(False)
        self.preview_table.verticalHeader().setDefaultSectionSize(38)
        hdr = self.preview_table.horizontalHeader()
        hdr.setHighlightSections(False)
        hdr.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.preview_table.setColumnWidth(0, 82)
        self.preview_table.setColumnWidth(2, 130)
        self.preview_table.setColumnWidth(3, 180)
        right_col.addWidget(self.preview_table, stretch=1)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.allow_missing_chk = QCheckBox("允许缺失")
        self.allow_missing_chk.setToolTip("勾选后，应用方案时会将当前实例中缺失的配置项一并新增写入")
        self.allow_missing_chk.setCursor(Qt.CursorShape.PointingHandCursor)
        self.allow_missing_chk.toggled.connect(self._render_current_preview)
        btn_row.addWidget(self.allow_missing_chk)
        btn_row.addStretch()
        self.apply_btn = QPushButton("应用此方案到当前编辑区")
        self.apply_btn.setObjectName("PrimaryButton")
        self.apply_btn.setEnabled(False)
        self.apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.apply_btn.clicked.connect(self._on_apply_profile)
        btn_row.addWidget(self.apply_btn)
        right_col.addLayout(btn_row)

        body.addLayout(right_col, stretch=5)
        content_lay.addLayout(body, stretch=1)
        root.addWidget(content, stretch=1)

    def set_instance(self, instance: Optional[LoadedInstance]) -> None:
        self._instance = instance
        has_inst = instance is not None
        self.btn_save_global.setEnabled(has_inst)
        self.btn_save_mod.setEnabled(has_inst)
        self.mod_combo.setEnabled(has_inst)

        if instance is not None:
            self._populate_mod_combo()
        else:
            self.mod_combo.clear()

        self._reload_profiles()

    def _populate_mod_combo(self) -> None:
        self.mod_combo.clear()
        if self._instance is None:
            return
        seen = {}
        for b in self._instance.bindings:
            seen.setdefault(b.mod_id, b.mod_name)
        for mid, mname in sorted(seen.items(), key=lambda kv: (kv[0] != "minecraft", kv[1].lower())):
            self.mod_combo.addItem(f"{mname} ({mid})", mid)

    def _reload_profiles(self) -> None:
        self._profiles = self.store.list_profiles()
        self.profile_list.clear()
        for p in self._profiles:
            tag = "全局" if p.scope == "global" else f"{p.mod_name or p.mod_id}"
            item = QListWidgetItem(f"{p.name}  ·  {tag} ({len(p.bindings)})")
            item.setToolTip(f"来源实例: {p.source_instance}\n更新时间: {p.updated_at}")
            self.profile_list.addItem(item)
        self._current_profile = None
        self._current_preview = None
        self.preview_table.setRowCount(0)
        self.apply_btn.setEnabled(False)
        self.btn_delete.setEnabled(False)
        if self._instance is None:
            self._set_preview_summary("请先在左侧选择包含实例的 .minecraft 目录。")
        elif not self._profiles:
            self._set_preview_summary("")
        else:
            self._set_preview_summary("从左侧选择一个方案以预览变更（仅按稳定动作标识精确匹配，不做猜测）。")

    def _set_preview_summary(self, text: str) -> None:
        self.preview_summary.setText(text)
        self.preview_summary.setVisible(bool(text))

    def _on_save_global(self) -> None:
        if self._instance is None:
            return
        name, ok = QInputDialog.getText(self, "保存全局方案", "请输入全局方案名称：")
        if not ok or not name.strip():
            return
        profile = create_global_profile(name.strip(), self._instance)
        self.store.save_profile(profile)
        self._reload_profiles()
        QMessageBox.information(self, "已保存", f"全局方案「{profile.name}」已保存（共 {len(profile.bindings)} 个动作）。")

    def _on_save_mod(self) -> None:
        if self._instance is None:
            return
        mod_id = self.mod_combo.currentData()
        if not mod_id:
            return
        name, ok = QInputDialog.getText(self, "保存单模组方案", f"请输入模组 {mod_id} 的方案名称：")
        if not ok or not name.strip():
            return
        profile = create_mod_profile(name.strip(), mod_id, self._instance)
        self.store.save_profile(profile)
        self._reload_profiles()
        QMessageBox.information(
            self,
            "已保存",
            f"模组方案「{profile.name}」({mod_id}) 已保存（共 {len(profile.bindings)} 个动作）。",
        )

    def _on_profile_selected(self, row: int) -> None:
        if row < 0 or row >= len(self._profiles) or self._instance is None:
            self._current_profile = None
            self._current_preview = None
            self.preview_table.setRowCount(0)
            self.apply_btn.setEnabled(False)
            self.btn_delete.setEnabled(row >= 0 and row < len(self._profiles))
            return
        self.btn_delete.setEnabled(True)
        profile = self._profiles[row]
        self._current_profile = profile
        self._current_preview = preview_apply_profile(profile, self._instance)
        self._render_current_preview()

    def _render_current_preview(self) -> None:
        profile = self._current_profile
        preview = self._current_preview
        if profile is None or preview is None:
            return

        allow_missing = self.allow_missing_chk.isChecked()
        if allow_missing:
            self._set_preview_summary(
                f"方案「{profile.name}」预览：将更新 {len(preview.updates)} 项，"
                f"将新增缺失 {len(preview.missing_in_target)} 项，"
                f"保持不变 {len(preview.unchanged)} 项。"
            )
        else:
            self._set_preview_summary(
                f"方案「{profile.name}」预览：将更新 {len(preview.updates)} 项，"
                f"保持不变 {len(preview.unchanged)} 项，"
                f"当前实例缺失 {len(preview.missing_in_target)} 项（缺失项不会写入）。"
            )

        bold_font = QFont(self.font())
        bold_font.setWeight(QFont.Weight.DemiBold)
        mono_font = QFont("Cascadia Mono", 9)
        mono_font.setStyleHint(QFont.StyleHint.Monospace)

        rows = preview.updates + preview.missing_in_target + preview.unchanged
        self.preview_table.setRowCount(len(rows))
        for r, item in enumerate(rows):
            if item.status == "update":
                status_text = "将更新"
                status_color = QColor(TOKENS["dirty"])
                key_text = (
                    f"{format_key_label(item.target_key)} → {format_key_label(item.source_key)}"
                    if item.target_key
                    else format_key_label(item.source_key)
                )
            elif item.status == "missing_in_target":
                if allow_missing:
                    status_text = "将新增"
                    status_color = QColor(TOKENS["accent_text"])
                    key_text = f"新增为 {format_key_label(item.source_key)}"
                else:
                    status_text = "缺失"
                    status_color = QColor(TOKENS["text_disabled"])
                    key_text = f"方案为 {format_key_label(item.source_key)}"
            else:
                status_text = ""
                status_color = QColor(TOKENS["text_muted"])
                key_text = format_key_label(item.source_key)

            st_item = QTableWidgetItem(status_text)
            st_item.setForeground(status_color)
            st_item.setFont(bold_font)
            self.preview_table.setItem(r, 0, st_item)

            name_item = QTableWidgetItem(item.display_name)
            name_item.setFont(bold_font)
            self.preview_table.setItem(r, 1, name_item)

            mod_item = QTableWidgetItem(item.mod_name)
            mod_item.setForeground(QColor(TOKENS["text_secondary"]))
            self.preview_table.setItem(r, 2, mod_item)

            key_item = QTableWidgetItem(key_text)
            key_item.setFont(mono_font)
            is_actionable = item.status == "update" or (item.status == "missing_in_target" and allow_missing)
            key_item.setForeground(status_color if is_actionable else QColor(TOKENS["text"]))
            self.preview_table.setItem(r, 3, key_item)

            id_item = QTableWidgetItem(item.action_id)
            id_item.setFont(mono_font)
            id_item.setForeground(QColor(TOKENS["text_muted"]))
            self.preview_table.setItem(r, 4, id_item)

        applicable = len(preview.updates) + (len(preview.missing_in_target) if allow_missing else 0)
        self.apply_btn.setEnabled(applicable > 0)

    def _on_apply_profile(self) -> None:
        if self._current_preview is None or self._instance is None:
            return
        count = apply_profile_preview(
            self._current_preview,
            self._instance,
            include_missing=self.allow_missing_chk.isChecked(),
        )
        self.profile_applied.emit(count)
        QMessageBox.information(
            self,
            "方案已应用",
            f"已将 {count} 个键位变更应用到当前编辑区。\n请在快捷键页面检查冲突后点击「保存配置」写入磁盘。",
        )
        self._on_profile_selected(self.profile_list.currentRow())

    def _on_delete_profile(self) -> None:
        row = self.profile_list.currentRow()
        if row < 0 or row >= len(self._profiles):
            return
        profile = self._profiles[row]
        ans = QMessageBox.question(self, "确认删除", f"确定要删除方案「{profile.name}」吗？")
        if ans == QMessageBox.StandardButton.Yes:
            self.store.delete_profile(profile)
            self._reload_profiles()


class ProfilesDialog(QDialog):
    """Backward-compatible dialog wrapper around ProfilesPage."""

    def __init__(self, instance: LoadedInstance, store: ProfileStore, parent=None) -> None:
        super().__init__(parent)
        self.applied_count = 0
        self.setWindowTitle(f"键位方案 - {instance.info.name}")
        self.resize(980, 640)
        self.setMinimumSize(820, 520)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.page = ProfilesPage(store, self)
        self.page.set_instance(instance)
        self.page.profile_applied.connect(self._on_applied)
        lay.addWidget(self.page)

    def _on_applied(self, count: int) -> None:
        self.applied_count += count
        self.accept()
