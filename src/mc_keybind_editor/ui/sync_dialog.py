from __future__ import annotations

from typing import List, Optional, Set

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.keycodes import format_key_label
from ..core.models import InstanceInfo, LoadedInstance, SyncPreview
from ..core.safe_io import MinecraftRunningError, SafeWriteError, save_instance_options
from ..core.service import load_instance
from ..core.sync import apply_sync_preview, preview_instance_sync
from .theme import TOKENS


class SyncPage(QWidget):
    """Embeddable page for modpack-to-modpack keybind synchronization with diff preview."""

    sync_completed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._source: Optional[LoadedInstance] = None
        self._target_candidates: List[InstanceInfo] = []
        self._target_loaded: Optional[LoadedInstance] = None
        self._preview: Optional[SyncPreview] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Body Content
        body = QWidget()
        body_lay = QVBoxLayout(body)
        body_lay.setContentsMargins(16, 12, 16, 14)
        body_lay.setSpacing(10)

        # Target & Mod Selector Row
        top = QHBoxLayout()
        top.setSpacing(8)

        tgt_lbl = QLabel("目标实例")
        tgt_lbl.setObjectName("SectionTitle")
        top.addWidget(tgt_lbl)

        self.target_combo = QComboBox()
        self.target_combo.setMinimumWidth(210)
        self.target_combo.currentIndexChanged.connect(self._on_target_changed)
        top.addWidget(self.target_combo)

        mod_lbl = QLabel("筛选模组")
        mod_lbl.setObjectName("SectionTitle")
        mod_lbl.setContentsMargins(8, 0, 0, 0)
        top.addWidget(mod_lbl)

        self.mod_filter_combo = QComboBox()
        self.mod_filter_combo.setMinimumWidth(150)
        self.mod_filter_combo.currentIndexChanged.connect(self._refresh_preview)
        top.addWidget(self.mod_filter_combo)

        self.allow_missing_chk = QCheckBox("允许缺失")
        self.allow_missing_chk.setToolTip("勾选后，可将目标实例中缺失的配置项一并同步写入")
        self.allow_missing_chk.setCursor(Qt.CursorShape.PointingHandCursor)
        self.allow_missing_chk.toggled.connect(self._on_allow_missing_toggled)
        top.addWidget(self.allow_missing_chk)

        top.addStretch()
        body_lay.addLayout(top)

        self.summary_label = QLabel("请选择目标实例查看同步差异。仅按稳定动作标识匹配，绝不跨模组猜测。")
        self.summary_label.setObjectName("InfoBanner")
        self.summary_label.setWordWrap(True)
        body_lay.addWidget(self.summary_label)

        self.tabs = QTabWidget()

        self.updates_table = self._make_table(
            ["应用", "动作名称", "所属模组", "目标原键位", "同步后键位", "动作标识"]
        )
        hdr1 = self.updates_table.horizontalHeader()
        hdr1.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.updates_table.setColumnWidth(0, 56)
        self.tabs.addTab(self.updates_table, "将更新 (0)")

        self.missing_table = self._make_table(["应用", "动作名称", "所属模组", "来源键位", "动作标识"])
        hdr2 = self.missing_table.horizontalHeader()
        hdr2.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.missing_table.setColumnWidth(0, 56)
        self.missing_table.setColumnHidden(0, True)
        self.tabs.addTab(self.missing_table, "目标缺失 (0)")

        self.unchanged_table = self._make_table(["动作名称", "所属模组", "键位", "动作标识"])
        self.tabs.addTab(self.unchanged_table, "已一致 (0)")

        body_lay.addWidget(self.tabs, stretch=1)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        safety_hint = QLabel("写入前自动检测运行中的 Minecraft 进程，并为目标 options.txt 创建备份。")
        safety_hint.setObjectName("MutedLabel")
        footer.addWidget(safety_hint)
        footer.addStretch()

        self.sync_btn = QPushButton("应用并安全写入目标")
        self.sync_btn.setObjectName("PrimaryButton")
        self.sync_btn.setEnabled(False)
        self.sync_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sync_btn.clicked.connect(self._on_apply_sync)
        footer.addWidget(self.sync_btn)
        body_lay.addLayout(footer)

        root.addWidget(body, stretch=1)

    @staticmethod
    def _make_table(headers: List[str]) -> QTableWidget:
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setShowGrid(False)
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(38)
        hdr = table.horizontalHeader()
        hdr.setHighlightSections(False)
        hdr.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        hdr.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        return table

    def set_context(
        self,
        source_instance: Optional[LoadedInstance],
        all_instances: List[InstanceInfo],
    ) -> None:
        self._source = source_instance
        self._target_loaded = None
        self._preview = None

        self.target_combo.blockSignals(True)
        self.target_combo.clear()
        self.mod_filter_combo.blockSignals(True)
        self.mod_filter_combo.clear()

        if source_instance is None:
            self._target_candidates = []
            self._set_summary("尚未加载源实例。请先在左侧选择包含多个实例的 .minecraft 目录。")
            self.sync_btn.setEnabled(False)
            self.target_combo.blockSignals(False)
            self.mod_filter_combo.blockSignals(False)
            self._clear_tables()
            return

        self._target_candidates = [
            inst for inst in all_instances if inst.options_path != source_instance.info.options_path
        ]
        for inst in self._target_candidates:
            self.target_combo.addItem(f"{inst.name}  [{inst.mc_version} · {inst.loader_label}]", inst)

        self.mod_filter_combo.addItem("全部模组", "")
        seen_mods = {}
        for b in source_instance.bindings:
            seen_mods.setdefault(b.mod_id, b.mod_name)
        for mid, mname in sorted(seen_mods.items(), key=lambda kv: (kv[0] != "minecraft", kv[1].lower())):
            self.mod_filter_combo.addItem(f"{mname} ({mid})", mid)

        self.target_combo.blockSignals(False)
        self.mod_filter_combo.blockSignals(False)

        if self._target_candidates:
            self._on_target_changed(0)
        else:
            self._set_summary("当前 .minecraft 目录下没有其他可供同步的目标实例。")
            self.sync_btn.setEnabled(False)
            self._clear_tables()

    def _set_summary(self, text: str) -> None:
        self.summary_label.setText(text)
        self.summary_label.setVisible(bool(text))

    def _clear_tables(self) -> None:
        self.updates_table.setRowCount(0)
        self.missing_table.setRowCount(0)
        self.unchanged_table.setRowCount(0)
        self.tabs.setTabText(0, "将更新 (0)")
        self.tabs.setTabText(1, "目标缺失 (0)")
        self.tabs.setTabText(2, "已一致 (0)")

    def _on_target_changed(self, idx: int) -> None:
        if idx < 0 or idx >= len(self._target_candidates):
            self._target_loaded = None
            self._preview = None
            self.sync_btn.setEnabled(False)
            return
        target_info = self._target_candidates[idx]
        self._target_loaded = load_instance(target_info)
        self._refresh_preview()

    def _refresh_preview(self) -> None:
        if self._source is None or self._target_loaded is None:
            return
        mod_id = self.mod_filter_combo.currentData()
        mod_filter: Optional[Set[str]] = {mod_id} if mod_id else None
        preview = preview_instance_sync(self._source, self._target_loaded, mod_filter=mod_filter)
        self._preview = preview

        self._set_summary("")
        self.tabs.setTabText(0, f"将更新 ({len(preview.updates)})")
        self.tabs.setTabText(1, f"目标缺失 ({len(preview.missing_in_target)})")
        self.tabs.setTabText(2, f"已一致 ({len(preview.unchanged)})")

        bold_font = QFont(self.font())
        bold_font.setWeight(QFont.Weight.DemiBold)
        mono_font = QFont("Cascadia Mono", 9)
        mono_font.setStyleHint(QFont.StyleHint.Monospace)
        mono_bold = QFont(mono_font)
        mono_bold.setWeight(QFont.Weight.Bold)

        self.updates_table.setRowCount(len(preview.updates))
        for r, item in enumerate(preview.updates):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            chk.setCheckState(Qt.CheckState.Checked)
            chk.setData(Qt.ItemDataRole.UserRole, item.action_id)
            self.updates_table.setItem(r, 0, chk)

            name_item = QTableWidgetItem(item.display_name)
            name_item.setFont(bold_font)
            self.updates_table.setItem(r, 1, name_item)

            mod_item = QTableWidgetItem(item.mod_name)
            mod_item.setForeground(QColor(TOKENS["text_secondary"]))
            self.updates_table.setItem(r, 2, mod_item)

            old_item = QTableWidgetItem(format_key_label(item.target_key) if item.target_key else "-")
            old_item.setFont(mono_font)
            old_item.setForeground(QColor(TOKENS["text_muted"]))
            self.updates_table.setItem(r, 3, old_item)

            new_item = QTableWidgetItem(format_key_label(item.source_key))
            new_item.setFont(mono_bold)
            new_item.setForeground(QColor(TOKENS["accent_text"]))
            self.updates_table.setItem(r, 4, new_item)

            id_item = QTableWidgetItem(item.action_id)
            id_item.setFont(mono_font)
            id_item.setForeground(QColor(TOKENS["text_muted"]))
            self.updates_table.setItem(r, 5, id_item)

        self.missing_table.setRowCount(len(preview.missing_in_target))
        for r, item in enumerate(preview.missing_in_target):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            chk.setCheckState(Qt.CheckState.Checked)
            chk.setData(Qt.ItemDataRole.UserRole, item.action_id)
            self.missing_table.setItem(r, 0, chk)

            self.missing_table.setItem(r, 1, QTableWidgetItem(item.display_name))
            mod_item = QTableWidgetItem(item.mod_name)
            mod_item.setForeground(QColor(TOKENS["text_secondary"]))
            self.missing_table.setItem(r, 2, mod_item)

            key_item = QTableWidgetItem(format_key_label(item.source_key))
            key_item.setFont(mono_font)
            self.missing_table.setItem(r, 3, key_item)

            id_item = QTableWidgetItem(item.action_id)
            id_item.setFont(mono_font)
            id_item.setForeground(QColor(TOKENS["text_muted"]))
            self.missing_table.setItem(r, 4, id_item)

        self.unchanged_table.setRowCount(len(preview.unchanged))
        for r, item in enumerate(preview.unchanged):
            self.unchanged_table.setItem(r, 0, QTableWidgetItem(item.display_name))
            mod_item = QTableWidgetItem(item.mod_name)
            mod_item.setForeground(QColor(TOKENS["text_secondary"]))
            self.unchanged_table.setItem(r, 1, mod_item)

            key_item = QTableWidgetItem(format_key_label(item.source_key))
            key_item.setFont(mono_font)
            key_item.setForeground(QColor(TOKENS["text_secondary"]))
            self.unchanged_table.setItem(r, 2, key_item)

            id_item = QTableWidgetItem(item.action_id)
            id_item.setFont(mono_font)
            id_item.setForeground(QColor(TOKENS["text_muted"]))
            self.unchanged_table.setItem(r, 3, id_item)

        self._update_missing_sync_state()

    def _on_allow_missing_toggled(self, _checked: bool) -> None:
        self._update_missing_sync_state()

    def _update_missing_sync_state(self) -> None:
        allow_missing = self.allow_missing_chk.isChecked()
        self.missing_table.setColumnHidden(0, not allow_missing)
        if self._preview is None:
            self.sync_btn.setEnabled(False)
            return
        applicable = len(self._preview.updates) + (
            len(self._preview.missing_in_target) if allow_missing else 0
        )
        self.sync_btn.setEnabled(applicable > 0)

    def _on_apply_sync(self) -> None:
        if self._preview is None or self._target_loaded is None:
            return
        allow_missing = self.allow_missing_chk.isChecked()
        selected_ids: Set[str] = set()
        for r in range(self.updates_table.rowCount()):
            item = self.updates_table.item(r, 0)
            if item and item.checkState() == Qt.CheckState.Checked:
                selected_ids.add(str(item.data(Qt.ItemDataRole.UserRole)))
        if allow_missing:
            for r in range(self.missing_table.rowCount()):
                item = self.missing_table.item(r, 0)
                if item and item.checkState() == Qt.CheckState.Checked:
                    selected_ids.add(str(item.data(Qt.ItemDataRole.UserRole)))

        if not selected_ids:
            QMessageBox.information(self, "未勾选变更", "请至少勾选一项要同步的键位。")
            return

        apply_sync_preview(
            self._preview,
            self._target_loaded,
            selected_action_ids=selected_ids,
            include_missing=allow_missing,
        )

        conflicts = self._target_loaded.conflicts()
        if conflicts:
            lines = []
            for entries in list(conflicts.values())[:10]:
                names = "、".join(e.display_name for e in entries)
                lines.append(f"• {format_key_label(entries[0].key)}: {names}")
            ans = QMessageBox.warning(
                self,
                "目标实例存在键位冲突",
                f"同步后目标实例存在 {len(conflicts)} 组键位冲突：\n\n"
                + "\n".join(lines)
                + "\n\n是否仍要写入目标实例的 options.txt？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                self._on_target_changed(self.target_combo.currentIndex())
                return

        try:
            result = save_instance_options(self._target_loaded)
        except MinecraftRunningError as exc:
            QMessageBox.critical(self, "无法写入（游戏运行中）", str(exc))
            return
        except SafeWriteError as exc:
            QMessageBox.critical(self, "写入失败（已回滚）", str(exc))
            return

        QMessageBox.information(
            self,
            "同步成功",
            f"已将 {result.updated_count} 项键位安全写入「{self._target_loaded.info.name}」。\n"
            f"原配置已备份至：\n{result.backup_path}",
        )
        self._on_target_changed(self.target_combo.currentIndex())
        self.sync_completed.emit()


class SyncDialog(QDialog):
    """Backward-compatible dialog wrapper around SyncPage."""

    def __init__(
        self,
        source_instance: LoadedInstance,
        all_instances: List[InstanceInfo],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"整合包同步 - {source_instance.info.name}")
        self.resize(1020, 660)
        self.setMinimumSize(820, 520)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.page = SyncPage(self)
        self.page.set_context(source_instance, all_instances)
        self.page.sync_completed.connect(self.accept)
        lay.addWidget(self.page)
