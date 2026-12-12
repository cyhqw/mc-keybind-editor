from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QSize, Qt, QTimer, Property
from PySide6.QtGui import QColor, QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.keycodes import format_key_label
from ..core.models import InstanceInfo, KeyBindingEntry, KeySpec, LoadedInstance, UNBOUND_KEY
from ..core.profiles import ProfileStore
from ..core.safe_io import MinecraftRunningError, SafeWriteError, save_instance_options
from ..core.scanner import scan_minecraft_root
from ..core.service import load_instance
from ..core.settings_store import AppSettings, path_key
from .about_page import AboutPage
from .key_capture import KeyCaptureButton
from .keyboard_view import KeyboardMouseView
from .profiles_dialog import ProfilesPage
from .sync_dialog import SyncPage
from .theme import TOKENS, app_icon, apply_windows_titlebar_theme, asset_icon, install_combo_popup_polish


def _root_display_label(root: Path) -> str:
    """Compact sidebar label for a saved .minecraft root (full path stays in the tooltip)."""
    name = root.name or str(root)
    if name.lower() == ".minecraft" and root.parent.name:
        return root.parent.name
    return name


class CollapsibleSidebar(QFrame):
    """Hover-expanding icon rail: collapses to a slim icon column, reveals labels on hover."""

    COLLAPSED_WIDTH = 60
    EXPANDED_WIDTH = 216

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self._expanded = False
        self._sidebar_width = self.COLLAPSED_WIDTH
        self._tracked_combos: List[QComboBox] = []
        self._on_expand_changed = None

        self.setFixedWidth(self.COLLAPSED_WIDTH)
        self.setMouseTracking(True)

        self._anim = QPropertyAnimation(self, b"sidebarWidth", self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._collapse_timer = QTimer(self)
        self._collapse_timer.setSingleShot(True)
        self._collapse_timer.setInterval(140)
        self._collapse_timer.timeout.connect(self._try_collapse)

    def _get_sidebar_width(self) -> int:
        return self._sidebar_width

    def _set_sidebar_width(self, width: int) -> None:
        self._sidebar_width = width
        self.setFixedWidth(width)

    sidebarWidth = Property(int, _get_sidebar_width, _set_sidebar_width)

    def is_expanded(self) -> bool:
        return self._expanded

    def track_combo(self, combo: QComboBox) -> None:
        self._tracked_combos.append(combo)
        combo.view().installEventFilter(self)

    def set_expand_callback(self, callback) -> None:
        self._on_expand_changed = callback

    def _any_popup_open(self) -> bool:
        return any(c.view().isVisible() for c in self._tracked_combos)

    def set_expanded(self, expanded: bool, animate: bool = True) -> None:
        if self._expanded == expanded:
            return
        self._expanded = expanded
        target = self.EXPANDED_WIDTH if expanded else self.COLLAPSED_WIDTH
        if self._on_expand_changed:
            self._on_expand_changed(expanded)
        self._anim.stop()
        if animate:
            self._anim.setStartValue(self._sidebar_width)
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self._set_sidebar_width(target)

    def enterEvent(self, event) -> None:
        self._collapse_timer.stop()
        self.set_expanded(True)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        if not self._any_popup_open():
            self._collapse_timer.start()
        super().leaveEvent(event)

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.Type.Hide:
            if not self.underMouse() and not self._any_popup_open():
                self._collapse_timer.start()
        return super().eventFilter(watched, event)

    def _try_collapse(self) -> None:
        if not self.underMouse() and not self._any_popup_open():
            self.set_expanded(False)


class MainWindow(QMainWindow):
    """Main desktop window with hover-expand icon rail and unified shortcuts/keyboard workspace."""

    PAGE_SHORTCUTS = 0
    PAGE_PROFILES = 1
    PAGE_SYNC = 2
    PAGE_ABOUT = 3
    _ADD_ROOT_SENTINEL = "__add_root__"

    def __init__(self, initial_root: Optional[Path] = None) -> None:
        super().__init__()
        install_combo_popup_polish(QApplication.instance())
        self.setWindowTitle("Minecraft 快捷键编辑器")
        self.setWindowIcon(app_icon())
        self.resize(960, 620)
        self.setMinimumSize(760, 500)

        self._minecraft_root: Optional[Path] = None
        self._instances: List[InstanceInfo] = []
        self._loaded: Optional[LoadedInstance] = None
        self._filtered_entries: List[KeyBindingEntry] = []
        self._selected_entry: Optional[KeyBindingEntry] = None
        self._key_filter_code: str = ""
        self._profile_store = ProfileStore()
        self._settings = AppSettings()
        self._current_page: int = self.PAGE_SHORTCUTS
        self._nav_specs: Dict[int, Tuple[str, str]] = {}

        self._build_ui()
        self._setup_shortcuts()
        self._switch_page(self.PAGE_SHORTCUTS)
        self._refresh_saved_roots()

        startup_root: Optional[Path] = None
        if initial_root and Path(initial_root).is_dir():
            startup_root = Path(initial_root)
        else:
            startup_root = self._settings.startup_root()
        if startup_root is not None:
            self.load_minecraft_root(startup_root)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        apply_windows_titlebar_theme(self)

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+F"), self, activated=self._focus_search)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self._on_save)

    def _focus_search(self) -> None:
        self._switch_page(self.PAGE_SHORTCUTS)
        self.search_input.setFocus()
        self.search_input.selectAll()

    # --- UI Construction ---
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        shell = QHBoxLayout(central)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        # 1. Left Hover-Expand Icon Rail
        self.sidebar = self._build_sidebar()
        shell.addWidget(self.sidebar)

        # 2. Right Single-Focus Page Stack
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_shortcuts_page())

        self.profiles_page = ProfilesPage(self._profile_store, self)
        self.profiles_page.profile_applied.connect(self._on_profile_applied)
        self.stack.addWidget(self.profiles_page)

        self.sync_page = SyncPage(self)
        self.stack.addWidget(self.sync_page)

        self.about_page = AboutPage(self._settings, self._profile_store, self)
        self.stack.addWidget(self.about_page)

        shell.addWidget(self.stack, stretch=1)

    def _build_sidebar(self) -> CollapsibleSidebar:
        sidebar = CollapsibleSidebar(self)

        lay = QVBoxLayout(sidebar)
        lay.setContentsMargins(10, 14, 10, 14)
        lay.setSpacing(6)

        # Collapsed Instance Indicator Button (shown only when collapsed)
        self.btn_rail_instance = QPushButton()
        self.btn_rail_instance.setObjectName("RailInstanceBtn")
        self.btn_rail_instance.setFixedSize(40, 40)
        self.btn_rail_instance.setIcon(asset_icon("icon_cube.svg", "#4b5563", 18))
        self.btn_rail_instance.setIconSize(QSize(18, 18))
        self.btn_rail_instance.setToolTip("当前实例：未选择 .minecraft 目录")
        self.btn_rail_instance.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_rail_instance.clicked.connect(self._on_rail_instance_clicked)
        lay.addWidget(self.btn_rail_instance)

        # Expanded Directory & Instance Switcher Block (shown only when expanded)
        self._instance_panel = QWidget()
        self._instance_panel.setObjectName("SidebarPanel")
        ip_lay = QVBoxLayout(self._instance_panel)
        ip_lay.setContentsMargins(0, 0, 0, 0)
        ip_lay.setSpacing(6)

        root_lbl = QLabel("MC 目录")
        root_lbl.setObjectName("SidebarCaption")
        root_lbl.setContentsMargins(2, 0, 0, 0)
        ip_lay.addWidget(root_lbl)

        self.root_combo = QComboBox()
        self.root_combo.setObjectName("SidebarCombo")
        self.root_combo.setFixedHeight(36)
        self.root_combo.setPlaceholderText("选择 .minecraft 目录")
        self.root_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.root_combo.activated.connect(self._on_root_combo_activated)
        self.root_combo.view().setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.root_combo.view().customContextMenuRequested.connect(self._on_root_combo_context_menu)
        ip_lay.addWidget(self.root_combo)
        sidebar.track_combo(self.root_combo)

        ip_lay.addSpacing(4)

        inst_hdr = QHBoxLayout()
        inst_hdr.setContentsMargins(2, 0, 0, 0)
        inst_lbl = QLabel("当前实例")
        inst_lbl.setObjectName("SidebarCaption")
        inst_hdr.addWidget(inst_lbl)
        inst_hdr.addStretch()

        self.btn_refresh = QPushButton()
        self.btn_refresh.setObjectName("IconToolButton")
        self.btn_refresh.setIcon(asset_icon("icon_refresh.svg", "#4b5563", 14))
        self.btn_refresh.setIconSize(QSize(14, 14))
        self.btn_refresh.setToolTip("重新扫描 .minecraft 目录与当前实例")
        self.btn_refresh.setEnabled(False)
        self.btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh.clicked.connect(self._on_refresh)
        inst_hdr.addWidget(self.btn_refresh)
        ip_lay.addLayout(inst_hdr)

        self.instance_combo = QComboBox()
        self.instance_combo.setObjectName("SidebarCombo")
        self.instance_combo.setFixedHeight(36)
        self.instance_combo.setPlaceholderText("请先选择目录")
        self.instance_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.instance_combo.currentIndexChanged.connect(self._on_instance_selected)
        ip_lay.addWidget(self.instance_combo)
        sidebar.track_combo(self.instance_combo)

        self._instance_panel.setVisible(False)
        lay.addWidget(self._instance_panel)

        div_top = QFrame()
        div_top.setObjectName("HDivider")
        lay.addSpacing(6)
        lay.addWidget(div_top)
        lay.addSpacing(6)

        # Navigation Items
        self._nav_buttons: Dict[int, QPushButton] = {}
        nav_specs = [
            (self.PAGE_SHORTCUTS, "快捷键", "icon_keyboard.svg"),
            (self.PAGE_PROFILES, "键位方案", "icon_layers.svg"),
            (self.PAGE_SYNC, "整合包同步", "icon_sync.svg"),
        ]
        for page_idx, label, icon_name in nav_specs:
            btn = self._make_nav_button(page_idx, label, icon_name)
            lay.addWidget(btn)

        lay.addStretch()

        div_bottom = QFrame()
        div_bottom.setObjectName("HDivider")
        lay.addWidget(div_bottom)
        lay.addSpacing(4)
        lay.addWidget(self._make_nav_button(self.PAGE_ABOUT, "关于", "icon_info.svg"))

        sidebar.set_expand_callback(self._on_sidebar_expand_changed)
        return sidebar

    def _make_nav_button(self, page_idx: int, label: str, icon_name: str) -> QPushButton:
        btn = QPushButton("")
        btn.setObjectName("NavButton")
        btn.setFixedHeight(40)
        btn.setIcon(asset_icon(icon_name, "#4b5563", 18))
        btn.setIconSize(QSize(18, 18))
        btn.setToolTip(label)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(lambda _checked=False, idx=page_idx: self._switch_page(idx))
        self._nav_buttons[page_idx] = btn
        self._nav_specs[page_idx] = (label, icon_name)
        return btn

    def _on_sidebar_expand_changed(self, expanded: bool) -> None:
        self.btn_rail_instance.setVisible(not expanded)
        self._instance_panel.setVisible(expanded)
        for page_idx, btn in self._nav_buttons.items():
            label, _icon_name = self._nav_specs[page_idx]
            btn.setText(f"  {label}" if expanded else "")
            btn.setToolTip("" if expanded else label)

    def _on_rail_instance_clicked(self) -> None:
        self.sidebar.set_expanded(True, animate=False)
        if self._instances:
            self.instance_combo.showPopup()

    def _switch_page(self, page_idx: int) -> None:
        self._current_page = page_idx
        self.stack.setCurrentIndex(page_idx)
        for idx, btn in self._nav_buttons.items():
            is_active = idx == page_idx
            btn.setProperty("active", is_active)
            _label, icon_name = self._nav_specs[idx]
            btn.setIcon(asset_icon(icon_name, "#15803d" if is_active else "#4b5563", 18))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        if page_idx == self.PAGE_PROFILES:
            self.profiles_page.set_instance(self._loaded)
        elif page_idx == self.PAGE_SYNC:
            self.sync_page.set_context(self._loaded, self._instances)

    # --- Page 0: Unified Shortcuts + Keyboard & Mouse Workspace ---
    def _build_shortcuts_page(self) -> QWidget:
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Vertical Splitter housing Keyboard Map (top) & Filterable Action Table (bottom)
        self.shortcuts_splitter = QSplitter(Qt.Orientation.Vertical)
        self.shortcuts_splitter.setChildrenCollapsible(False)

        # Top Pane: Interactive Keyboard & Mouse Map + Legend
        self.kb_panel = QWidget()
        kb_panel_lay = QVBoxLayout(self.kb_panel)
        kb_panel_lay.setContentsMargins(16, 10, 16, 8)
        kb_panel_lay.setSpacing(6)

        kb_top_row = QHBoxLayout()
        kb_top_row.setContentsMargins(2, 0, 2, 0)
        kb_top_row.setSpacing(10)

        self.kb_hint_label = QLabel("点击键帽筛选下方列表，选中列表行同步高亮对应键位")
        self.kb_hint_label.setObjectName("MutedLabel")
        kb_top_row.addWidget(self.kb_hint_label)
        kb_top_row.addStretch()

        legend = QLabel(
            '<span style="color:#9ca3af;">●</span> 未绑 &nbsp;&nbsp;'
            '<span style="color:#16a34a;">●</span> 已绑 &nbsp;&nbsp;'
            '<span style="color:#dc2626;">●</span> 冲突'
        )
        legend.setTextFormat(Qt.TextFormat.RichText)
        legend.setObjectName("MutedLabel")
        kb_top_row.addWidget(legend)
        kb_panel_lay.addLayout(kb_top_row)

        self.keyboard_view = KeyboardMouseView()
        self.keyboard_view.key_filter_toggled.connect(self._on_keyboard_key_clicked)
        kb_panel_lay.addWidget(self.keyboard_view)

        self.shortcuts_splitter.addWidget(self.kb_panel)

        self.shortcuts_splitter.addWidget(self._build_list_panel())

        self.shortcuts_splitter.setStretchFactor(0, 0)
        self.shortcuts_splitter.setStretchFactor(1, 1)
        self.shortcuts_splitter.setSizes([248, 320])

        root.addWidget(self.shortcuts_splitter, stretch=1)
        return page

    def _build_list_panel(self) -> QWidget:
        panel = QWidget()
        root = QVBoxLayout(panel)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Slim Filter Bar
        filter_wrap = QWidget()
        filter_lay = QHBoxLayout(filter_wrap)
        filter_lay.setContentsMargins(16, 8, 16, 8)
        filter_lay.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索动作名称、模组或按键... (Ctrl+F)")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setMinimumHeight(30)
        self.search_input.textChanged.connect(self._apply_filters)
        filter_lay.addWidget(self.search_input, stretch=4)

        self.mod_combo = QComboBox()
        self.mod_combo.setMinimumWidth(140)
        self.mod_combo.setMinimumHeight(30)
        self.mod_combo.currentIndexChanged.connect(self._apply_filters)
        filter_lay.addWidget(self.mod_combo, stretch=2)

        self.status_combo = QComboBox()
        self.status_combo.setMinimumWidth(104)
        self.status_combo.setMinimumHeight(30)
        self.status_combo.addItem("全部状态", "all")
        self.status_combo.addItem("已绑定", "bound")
        self.status_combo.addItem("未绑定", "unbound")
        self.status_combo.addItem("存在冲突", "conflict")
        self.status_combo.addItem("已修改", "dirty")
        self.status_combo.currentIndexChanged.connect(self._apply_filters)
        filter_lay.addWidget(self.status_combo)

        self.key_filter_chip = QPushButton("")
        self.key_filter_chip.setObjectName("KeyFilterChip")
        self.key_filter_chip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.key_filter_chip.setToolTip("点击清除按键筛选")
        self.key_filter_chip.setVisible(False)
        self.key_filter_chip.clicked.connect(self._clear_key_filter)
        filter_lay.addWidget(self.key_filter_chip)

        root.addWidget(filter_wrap)

        # Contextual Banners (only rendered when needed)
        banners_wrap = QWidget()
        banners_lay = QVBoxLayout(banners_wrap)
        banners_lay.setContentsMargins(16, 0, 16, 0)
        banners_lay.setSpacing(6)

        self.warning_banner = QLabel()
        self.warning_banner.setObjectName("WarningBanner")
        self.warning_banner.setVisible(False)
        self.warning_banner.setWordWrap(True)
        banners_lay.addWidget(self.warning_banner)

        root.addWidget(banners_wrap)

        div = QFrame()
        div.setObjectName("HDivider")
        root.addWidget(div)

        # Full-Width, Full-Height Action Table (all 6 columns always visible)
        self.action_table = QTableWidget(0, 6)
        self.action_table.setHorizontalHeaderLabels(
            ["状态", "动作名称", "所属模组", "当前键位", "译名来源", "动作标识"]
        )
        self.action_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.action_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.action_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.action_table.setShowGrid(False)
        self.action_table.setWordWrap(False)
        self.action_table.verticalHeader().setVisible(False)
        self.action_table.verticalHeader().setDefaultSectionSize(32)

        header_view = self.action_table.horizontalHeader()
        header_view.setHighlightSections(False)
        header_view.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header_view.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header_view.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        header_view.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        header_view.setSectionResizeMode(4, QHeaderView.ResizeMode.Interactive)
        header_view.setSectionResizeMode(5, QHeaderView.ResizeMode.Interactive)
        self.action_table.setColumnWidth(0, 60)
        self.action_table.setColumnWidth(2, 145)
        self.action_table.setColumnWidth(3, 120)
        self.action_table.setColumnWidth(4, 95)
        self.action_table.setColumnWidth(5, 180)
        self.action_table.itemSelectionChanged.connect(self._on_table_selection_changed)
        self.action_table.cellDoubleClicked.connect(self._on_table_double_clicked)
        root.addWidget(self.action_table, stretch=1)

        # Slim Contextual Bottom Action Dock
        dock = QFrame()
        dock.setObjectName("ActionDock")
        dock.setFixedHeight(48)
        dock_lay = QHBoxLayout(dock)
        dock_lay.setContentsMargins(16, 0, 16, 0)
        dock_lay.setSpacing(8)

        self.dock_name = QLabel("双击任意行或选中后点击右侧按钮修改键位")
        self.dock_name.setObjectName("DockMeta")
        dock_lay.addWidget(self.dock_name)

        self.dock_meta = QLabel("")
        self.dock_meta.setObjectName("DockMeta")
        self.dock_meta.setVisible(False)
        dock_lay.addWidget(self.dock_meta)

        self.dock_conflict_btn = QPushButton("")
        self.dock_conflict_btn.setObjectName("StatPill")
        self.dock_conflict_btn.setProperty("kind", "conflict")
        self.dock_conflict_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.dock_conflict_btn.setVisible(False)
        self.dock_conflict_btn.clicked.connect(self._on_jump_next_conflict)
        dock_lay.addWidget(self.dock_conflict_btn)

        dock_lay.addStretch()

        self.modifier_combo = QComboBox()
        self.modifier_combo.setMinimumWidth(104)
        self.modifier_combo.addItem("无修饰键", "")
        self.modifier_combo.addItem("Ctrl +", "CONTROL")
        self.modifier_combo.addItem("Shift +", "SHIFT")
        self.modifier_combo.addItem("Alt +", "ALT")
        self.modifier_combo.currentIndexChanged.connect(self._on_modifier_changed)
        self.modifier_combo.setVisible(False)
        dock_lay.addWidget(self.modifier_combo)

        self.capture_btn = KeyCaptureButton("修改键位")
        self.capture_btn.setEnabled(False)
        self.capture_btn.key_captured.connect(self._on_key_captured)
        dock_lay.addWidget(self.capture_btn)

        self.btn_unbind = QPushButton("解绑")
        self.btn_unbind.setEnabled(False)
        self.btn_unbind.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_unbind.clicked.connect(self._on_unbind)
        dock_lay.addWidget(self.btn_unbind)

        self.btn_revert = QPushButton("还原")
        self.btn_revert.setEnabled(False)
        self.btn_revert.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_revert.clicked.connect(self._on_revert_single)
        dock_lay.addWidget(self.btn_revert)

        dock_lay.addSpacing(8)
        self.btn_save = QPushButton("保存配置")
        self.btn_save.setObjectName("PrimaryButton")
        self.btn_save.setEnabled(False)
        self.btn_save.setToolTip("安全写入 options.txt（Ctrl+S）")
        self.btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save.clicked.connect(self._on_save)
        dock_lay.addWidget(self.btn_save)

        root.addWidget(dock)
        return panel

    def _quick_select_status(self, status_key: str) -> None:
        idx = self.status_combo.findData(status_key)
        if idx >= 0:
            self.status_combo.setCurrentIndex(idx)

    # --- Directory & Instance Loading ---
    def _on_pick_root(self) -> None:
        start_dir = str(self._minecraft_root) if self._minecraft_root else str(Path.home())
        picked = QFileDialog.getExistingDirectory(self, "选择 .minecraft 根目录", start_dir)
        if not picked:
            return
        self.load_minecraft_root(Path(picked))

    def _confirm_discard_dirty(self, action_label: str) -> bool:
        if not (self._loaded and self._loaded.dirty_bindings()):
            return True
        ans = QMessageBox.question(
            self,
            "未保存的修改",
            f"当前实例有尚未保存的键位修改，{action_label}将丢失这些修改。是否继续？",
        )
        return ans == QMessageBox.StandardButton.Yes

    def _on_root_combo_activated(self, idx: int) -> None:
        data = self.root_combo.itemData(idx, Qt.ItemDataRole.UserRole)
        if data == self._ADD_ROOT_SENTINEL:
            self._sync_root_combo_selection()
            self._on_pick_root()
            return
        if data:
            self._activate_saved_root(Path(data))

    def _activate_saved_root(self, root: Path) -> None:
        if not root.is_dir():
            QMessageBox.warning(self, "目录不存在", f"已保存的目录无法访问：\n{root}")
            self._refresh_saved_roots()
            return
        if self._minecraft_root is not None and path_key(root) == path_key(self._minecraft_root):
            return
        if not self._confirm_discard_dirty("切换 .minecraft 目录"):
            self._sync_root_combo_selection()
            return
        self.load_minecraft_root(root)

    def _on_root_combo_context_menu(self, pos) -> None:
        view = self.root_combo.view()
        model_idx = view.indexAt(pos)
        if not model_idx.isValid():
            return
        data = self.root_combo.itemData(model_idx.row(), Qt.ItemDataRole.UserRole)
        if not data or data == self._ADD_ROOT_SENTINEL:
            return
        root = Path(data)
        menu = QMenu(self)
        act_forget = menu.addAction("移除目录记录")
        chosen = menu.exec(view.viewport().mapToGlobal(pos))
        if chosen == act_forget:
            self.root_combo.hidePopup()
            self._settings.forget_root(root)
            self._refresh_saved_roots()

    def _sync_root_combo_selection(self) -> None:
        self.root_combo.blockSignals(True)
        target_idx = -1
        if self._minecraft_root is not None:
            cur_key = path_key(self._minecraft_root)
            for i in range(self.root_combo.count()):
                data = self.root_combo.itemData(i, Qt.ItemDataRole.UserRole)
                if data and data != self._ADD_ROOT_SENTINEL and path_key(Path(data)) == cur_key:
                    target_idx = i
                    break
        self.root_combo.setCurrentIndex(target_idx)
        self.root_combo.blockSignals(False)

    def _refresh_saved_roots(self) -> None:
        """Populate the MC directory dropdown with saved roots and an inline '+ 添加目录' item."""
        self.root_combo.blockSignals(True)
        self.root_combo.clear()
        current_idx = -1
        for root in self._settings.minecraft_roots:
            if not root.is_dir():
                continue
            self.root_combo.addItem(_root_display_label(root), str(root))
            idx = self.root_combo.count() - 1
            self.root_combo.setItemData(idx, str(root), Qt.ItemDataRole.ToolTipRole)
            if self._minecraft_root is not None and path_key(root) == path_key(self._minecraft_root):
                current_idx = idx

        if self.root_combo.count() > 0:
            self.root_combo.insertSeparator(self.root_combo.count())
        self.root_combo.addItem("＋ 添加目录", self._ADD_ROOT_SENTINEL)
        add_idx = self.root_combo.count() - 1
        self.root_combo.setItemData(add_idx, QColor(TOKENS["accent_text"]), Qt.ItemDataRole.ForegroundRole)
        self.root_combo.setItemData(add_idx, "选择并记住另一个 .minecraft 目录", Qt.ItemDataRole.ToolTipRole)

        self.root_combo.setCurrentIndex(current_idx)
        self.root_combo.blockSignals(False)
        self.root_combo.setToolTip(
            str(self._minecraft_root) if self._minecraft_root else "选择或切换 .minecraft 目录"
        )

    def load_minecraft_root(self, root_path: Path) -> None:
        self._minecraft_root = root_path
        self._settings.remember_root(root_path)
        self._refresh_saved_roots()
        self._instances = scan_minecraft_root(root_path)

        self.instance_combo.blockSignals(True)
        self.instance_combo.clear()
        for inst in self._instances:
            self.instance_combo.addItem(inst.name, inst)
        if self._instances:
            self.instance_combo.setCurrentIndex(0)
        else:
            self.instance_combo.setPlaceholderText("未发现可用实例")
        self.instance_combo.blockSignals(False)

        has_inst = len(self._instances) > 0
        self.btn_refresh.setEnabled(True)
        self.btn_save.setEnabled(has_inst)

        if has_inst:
            self._load_selected_instance(0)
        else:
            self._loaded = None
            self.action_table.setRowCount(0)
            self.instance_combo.setToolTip("未发现包含 options.txt 的实例")
            self.btn_rail_instance.setToolTip("未发现包含 options.txt 的实例")
            self.keyboard_view.update_bindings([])
            self._update_action_dock()

    def _on_refresh(self) -> None:
        if self._minecraft_root:
            current_name = self._loaded.info.name if self._loaded else None
            self.load_minecraft_root(self._minecraft_root)
            if current_name:
                for i, inst in enumerate(self._instances):
                    if inst.name == current_name:
                        self.instance_combo.setCurrentIndex(i)
                        break

    def _on_instance_selected(self, idx: int) -> None:
        if idx < 0 or idx >= len(self._instances):
            return
        if not self._confirm_discard_dirty("切换实例"):
            if self._loaded is not None:
                for i, inst in enumerate(self._instances):
                    if inst.name == self._loaded.info.name:
                        self.instance_combo.blockSignals(True)
                        self.instance_combo.setCurrentIndex(i)
                        self.instance_combo.blockSignals(False)
                        break
            return
        self._load_selected_instance(idx)

    def _load_selected_instance(self, idx: int) -> None:
        inst = self._instances[idx]
        self._loaded = load_instance(inst)
        self._selected_entry = None
        self._key_filter_code = ""
        self.key_filter_chip.setVisible(False)
        self.keyboard_view.clear_key_filter()

        meta_str = f"{inst.mc_version} · {inst.loader_label} · {len(self._loaded.bindings)} 项"
        self.instance_combo.setToolTip(f"{inst.name}\n{meta_str}")
        self.btn_rail_instance.setToolTip(f"当前实例：{inst.name}\n{meta_str}\n点击切换实例")

        if self._loaded.warnings:
            self.warning_banner.setText("提示：" + "；".join(self._loaded.warnings))
            self.warning_banner.setVisible(True)
        else:
            self.warning_banner.setVisible(False)

        self.mod_combo.blockSignals(True)
        self.mod_combo.clear()
        self.mod_combo.addItem("全部模组", "")
        mod_counts: Dict[str, int] = {}
        mod_names: Dict[str, str] = {}
        for b in self._loaded.bindings:
            mod_counts[b.mod_id] = mod_counts.get(b.mod_id, 0) + 1
            mod_names[b.mod_id] = b.mod_name
        for mid in sorted(mod_counts.keys(), key=lambda m: (m != "minecraft", m == "unknown", mod_names[m].lower())):
            self.mod_combo.addItem(f"{mod_names[mid]} ({mod_counts[mid]})", mid)
        self.mod_combo.blockSignals(False)

        self._refresh_all_views()

    # --- Refreshing Views ---
    def _refresh_all_views(self) -> None:
        if self._loaded is None:
            return
        self.keyboard_view.update_bindings(self._loaded.bindings)
        self._update_budget_and_save()
        self._apply_filters()
        self._update_action_dock()
        if self._current_page == self.PAGE_PROFILES:
            self.profiles_page.set_instance(self._loaded)
        elif self._current_page == self.PAGE_SYNC:
            self.sync_page.set_context(self._loaded, self._instances)

    def _update_budget_and_save(self) -> None:
        if self._loaded is None:
            self.btn_save.setEnabled(False)
            self.btn_save.setText("保存配置")
            return

        dirty_count = len(self._loaded.dirty_bindings())
        save_label = f"保存配置 ({dirty_count})" if dirty_count else "保存配置"
        self.btn_save.setEnabled(True)
        self.btn_save.setText(save_label)

    def _clear_key_filter(self) -> None:
        self._key_filter_code = ""
        self.key_filter_chip.setVisible(False)
        if self.keyboard_view.active_key_code():
            self.keyboard_view.blockSignals(True)
            self.keyboard_view.clear_key_filter()
            self.keyboard_view.blockSignals(False)
        self._apply_filters()

    def _apply_filters(self) -> None:
        if self._loaded is None:
            return
        query = self.search_input.text().strip().lower()
        mod_filter = self.mod_combo.currentData() or ""
        status_filter = self.status_combo.currentData() or "all"
        conflicts = self._loaded.conflicts()

        filtered: List[KeyBindingEntry] = []
        for entry in self._loaded.bindings:
            if mod_filter and entry.mod_id != mod_filter:
                continue
            if self._key_filter_code and entry.key.canonical_code != self._key_filter_code:
                continue
            if status_filter == "bound" and not entry.is_bound:
                continue
            if status_filter == "unbound" and entry.is_bound:
                continue
            if status_filter == "conflict" and entry.key.combo_id not in conflicts:
                continue
            if status_filter == "dirty" and not entry.is_dirty:
                continue
            if query:
                haystack = " ".join(
                    [
                        entry.display_name.lower(),
                        entry.action_id.lower(),
                        entry.mod_name.lower(),
                        entry.mod_id.lower(),
                        format_key_label(entry.key).lower(),
                    ]
                )
                if query not in haystack:
                    continue
            filtered.append(entry)

        self._filtered_entries = filtered
        selected_id = self._selected_entry.action_id if self._selected_entry else None
        self.action_table.blockSignals(True)
        self.action_table.setRowCount(len(filtered))

        bold_font = QFont(self.font())
        bold_font.setWeight(QFont.Weight.DemiBold)
        mono_font = QFont("Cascadia Mono", 9)
        mono_font.setStyleHint(QFont.StyleHint.Monospace)
        mono_bold = QFont(mono_font)
        mono_bold.setWeight(QFont.Weight.DemiBold)

        row_to_reselect = -1
        for r, entry in enumerate(filtered):
            is_conflict = entry.is_bound and entry.key.combo_id in conflicts
            # Zero noise: normal bound items stay blank in status column
            if is_conflict:
                status_text = "冲突"
                status_color = QColor(TOKENS["conflict"])
            elif entry.is_dirty:
                status_text = "已改"
                status_color = QColor(TOKENS["dirty"])
            elif not entry.is_bound:
                status_text = "未绑"
                status_color = QColor(TOKENS["text_disabled"])
            else:
                status_text = ""
                status_color = QColor(TOKENS["text_muted"])

            st_item = QTableWidgetItem(status_text)
            st_item.setForeground(status_color)
            st_item.setFont(bold_font)
            self.action_table.setItem(r, 0, st_item)

            name_item = QTableWidgetItem(entry.display_name)
            name_item.setFont(bold_font)
            name_item.setForeground(QColor(TOKENS["text"]))
            name_item.setToolTip(
                f"{entry.display_name}\n动作标识：{entry.action_id}\n译名来源：{entry.resolved_name.source_label}"
            )
            self.action_table.setItem(r, 1, name_item)

            mod_item = QTableWidgetItem(entry.mod_name)
            mod_item.setForeground(QColor(TOKENS["text_secondary"]))
            mod_item.setToolTip(f"mod_id: {entry.mod_id}")
            self.action_table.setItem(r, 2, mod_item)

            key_item = QTableWidgetItem(format_key_label(entry.key))
            key_item.setFont(mono_bold)
            if is_conflict:
                key_item.setForeground(QColor(TOKENS["conflict"]))
            elif not entry.is_bound:
                key_item.setForeground(QColor(TOKENS["text_disabled"]))
            elif entry.is_dirty:
                key_item.setForeground(QColor(TOKENS["dirty"]))
            else:
                key_item.setForeground(QColor(TOKENS["text"]))
            self.action_table.setItem(r, 3, key_item)

            src_item = QTableWidgetItem(entry.resolved_name.source_label)
            src_item.setForeground(QColor(TOKENS["text_muted"]))
            self.action_table.setItem(r, 4, src_item)

            id_item = QTableWidgetItem(entry.action_id)
            id_item.setFont(mono_font)
            id_item.setForeground(QColor(TOKENS["text_muted"]))
            self.action_table.setItem(r, 5, id_item)

            if selected_id and entry.action_id == selected_id:
                row_to_reselect = r

        if row_to_reselect >= 0:
            self.action_table.selectRow(row_to_reselect)
        self.action_table.blockSignals(False)

    # --- Shortcuts Page Selection & Inline Dock ---
    def _on_table_selection_changed(self) -> None:
        rows = self.action_table.selectionModel().selectedRows()
        if not rows:
            self._selected_entry = None
        else:
            idx = rows[0].row()
            self._selected_entry = self._filtered_entries[idx] if 0 <= idx < len(self._filtered_entries) else None
        self._update_action_dock()

    def _on_table_double_clicked(self, row: int, _col: int) -> None:
        if 0 <= row < len(self._filtered_entries):
            self._selected_entry = self._filtered_entries[row]
            self._update_action_dock()
            self.capture_btn.start_listening()

    def _update_action_dock(self) -> None:
        entry = self._selected_entry

        if entry is None or self._loaded is None:
            self.dock_name.setObjectName("DockMeta")
            self.dock_name.setText("双击任意行或选中后点击右侧按钮修改键位")
            self.dock_name.style().unpolish(self.dock_name)
            self.dock_name.style().polish(self.dock_name)
            self.dock_meta.setVisible(False)
            self.dock_conflict_btn.setVisible(False)
            self.modifier_combo.setVisible(False)
            self.capture_btn.setEnabled(False)
            self.btn_unbind.setEnabled(False)
            self.btn_revert.setEnabled(False)
            self.keyboard_view.set_selected_action_key("")
            return

        self.dock_name.setObjectName("DockActionName")
        self.dock_name.setText(entry.display_name)
        self.dock_name.style().unpolish(self.dock_name)
        self.dock_name.style().polish(self.dock_name)

        meta_text = f"{entry.mod_name} · {format_key_label(entry.key)} · {entry.action_id}"
        self.dock_meta.setText(meta_text)
        self.dock_meta.setVisible(True)

        conflicts = self._loaded.conflicts().get(entry.key.combo_id, []) if entry.is_bound else []
        other_conflicts = [c for c in conflicts if c.action_id != entry.action_id]
        if other_conflicts:
            self.dock_conflict_btn.setText(f"同键冲突 {len(other_conflicts)} 项 · 跳转")
            self.dock_conflict_btn.setVisible(True)
        else:
            self.dock_conflict_btn.setVisible(False)

        self.modifier_combo.blockSignals(True)
        mod_val = entry.key.modifier or ""
        idx = self.modifier_combo.findData(mod_val)
        self.modifier_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.modifier_combo.blockSignals(False)
        self.capture_btn.set_capture_modifier(mod_val or None)
        self.modifier_combo.setVisible(True)

        self.capture_btn.setEnabled(True)
        self.btn_unbind.setEnabled(entry.is_bound)
        self.btn_revert.setEnabled(entry.is_dirty)
        self.keyboard_view.set_selected_action_key(entry.key.canonical_code if entry.is_bound else "")

    def _on_jump_next_conflict(self) -> None:
        if self._selected_entry is None or self._loaded is None:
            return
        conflicts = self._loaded.conflicts().get(self._selected_entry.key.combo_id, [])
        others = [c for c in conflicts if c.action_id != self._selected_entry.action_id]
        if not others:
            return
        target_id = others[0].action_id
        for row, entry in enumerate(self._filtered_entries):
            if entry.action_id == target_id:
                self.action_table.selectRow(row)
                self.action_table.scrollToItem(self.action_table.item(row, 0))
                return
        # If hidden by current filter, reset filter to conflict and jump
        self._quick_select_status("conflict")
        for row, entry in enumerate(self._filtered_entries):
            if entry.action_id == target_id:
                self.action_table.selectRow(row)
                self.action_table.scrollToItem(self.action_table.item(row, 0))
                return

    def _on_modifier_changed(self) -> None:
        mod_val = self.modifier_combo.currentData() or None
        self.capture_btn.set_capture_modifier(mod_val)
        if self._selected_entry is not None and self._selected_entry.is_bound:
            self._selected_entry.key = KeySpec(
                canonical_code=self._selected_entry.key.canonical_code,
                modifier=mod_val,
            )
            self._refresh_all_views()

    def _on_key_captured(self, spec: KeySpec) -> None:
        if self._selected_entry is None:
            return
        self._selected_entry.key = spec
        self._refresh_all_views()

    def _on_unbind(self) -> None:
        if self._selected_entry is None:
            return
        self._selected_entry.key = UNBOUND_KEY
        self._refresh_all_views()

    def _on_revert_single(self) -> None:
        if self._selected_entry is None:
            return
        if self._selected_entry.is_new and self._loaded is not None:
            self._loaded.bindings = [b for b in self._loaded.bindings if b is not self._selected_entry]
            self._selected_entry = None
        else:
            self._selected_entry.key = self._selected_entry.original_key
        self._refresh_all_views()

    # --- Keyboard & Mouse Interaction ---
    def _on_keyboard_key_clicked(self, canonical_code: str) -> None:
        self._key_filter_code = canonical_code
        if canonical_code:
            key_label = format_key_label(KeySpec(canonical_code=canonical_code))
            self.key_filter_chip.setText(f"按键：{key_label}  ×")
            self.key_filter_chip.setVisible(True)
        else:
            self.key_filter_chip.setVisible(False)
        self._apply_filters()

    # --- Profiles & Safe Save ---
    def _on_profile_applied(self, _count: int) -> None:
        if self._loaded is not None:
            prev_mod = self.mod_combo.currentData() or ""
            self.mod_combo.blockSignals(True)
            self.mod_combo.clear()
            self.mod_combo.addItem("全部模组", "")
            mod_counts: Dict[str, int] = {}
            mod_names: Dict[str, str] = {}
            for b in self._loaded.bindings:
                mod_counts[b.mod_id] = mod_counts.get(b.mod_id, 0) + 1
                mod_names[b.mod_id] = b.mod_name
            for mid in sorted(
                mod_counts.keys(),
                key=lambda m: (m != "minecraft", m == "unknown", mod_names[m].lower()),
            ):
                self.mod_combo.addItem(f"{mod_names[mid]} ({mod_counts[mid]})", mid)
            idx = self.mod_combo.findData(prev_mod)
            self.mod_combo.setCurrentIndex(idx if idx >= 0 else 0)
            self.mod_combo.blockSignals(False)
        self._refresh_all_views()

    def _on_save(self) -> None:
        if self._loaded is None:
            return
        conflicts = self._loaded.conflicts()
        if conflicts:
            lines = []
            for entries in list(conflicts.values())[:10]:
                names = "、".join(e.display_name for e in entries)
                lines.append(f"• {format_key_label(entries[0].key)}: {names}")
            ans = QMessageBox.warning(
                self,
                "保存前键位冲突提醒",
                f"当前配置存在 {len(conflicts)} 组键位冲突：\n\n"
                + "\n".join(lines)
                + "\n\n是否仍要继续保存？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                return

        try:
            result = save_instance_options(self._loaded)
        except MinecraftRunningError as exc:
            QMessageBox.critical(self, "禁止写入（Minecraft 正在运行）", str(exc))
            return
        except SafeWriteError as exc:
            QMessageBox.critical(self, "保存失败（已恢复原文件）", str(exc))
            return

        self._refresh_all_views()
        QMessageBox.information(
            self,
            "保存成功",
            f"已安全保存 {result.updated_count} 项键位修改并完成回读校验。\n原配置备份位置：\n{result.backup_path}",
        )
