from __future__ import annotations

import platform
import sys
from pathlib import Path
from typing import Optional

import PySide6
from PySide6.QtCore import QTimer, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from ..core.profiles import ProfileStore
from ..core.settings_store import AppSettings, default_data_dir
from .theme import app_brand_pixmap

APP_DISPLAY_NAME = "Minecraft 快捷键编辑器"
APP_SLUG = "mc-keybind-editor"
REPO_URL = "https://github.com/cyhqw/mc-keybind-editor"
ISSUES_URL = f"{REPO_URL}/issues"
LICENSE_TEXT = "MIT License · Copyright © 2026 cyhqw"


def _runtime_summary() -> str:
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    qt_ver = getattr(PySide6, "__version__", "unknown")
    os_name = f"{platform.system()} {platform.release()}".strip()
    return f"Python {py_ver} · PySide6 {qt_ver} · {os_name}"


class AboutPage(QWidget):
    """About page displaying application metadata, capabilities, environment, and quick links."""

    def __init__(
        self,
        settings: Optional[AppSettings] = None,
        profile_store: Optional[ProfileStore] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._settings = settings
        self._profile_store = profile_store
        self._data_dir = self._resolve_data_dir()
        self._copy_reset_timer = QTimer(self)
        self._copy_reset_timer.setSingleShot(True)
        self._copy_reset_timer.setInterval(1800)
        self._copy_reset_timer.timeout.connect(self._reset_copy_button)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        viewport_container = QWidget()
        outer = QHBoxLayout(viewport_container)
        outer.setContentsMargins(24, 20, 24, 24)
        outer.setSpacing(0)

        column = QWidget()
        column.setMaximumWidth(680)
        column.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        col_lay = QVBoxLayout(column)
        col_lay.setContentsMargins(0, 0, 0, 0)
        col_lay.setSpacing(14)

        col_lay.addWidget(self._build_hero_card())
        col_lay.addWidget(self._build_features_card())
        col_lay.addWidget(self._build_info_card())
        col_lay.addStretch()

        outer.addStretch(1)
        outer.addWidget(column, stretch=10)
        outer.addStretch(1)

        scroll.setWidget(viewport_container)
        root.addWidget(scroll)

    def _resolve_data_dir(self) -> Path:
        if self._settings is not None:
            return self._settings.path.parent
        if self._profile_store is not None:
            return self._profile_store.root_dir.parent
        return default_data_dir()

    def _build_hero_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("SettingGroup")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        top_row = QHBoxLayout()
        top_row.setSpacing(14)

        icon_box = QLabel()
        icon_box.setObjectName("BrandBadge")
        icon_box.setFixedSize(48, 48)
        icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_box.setPixmap(app_brand_pixmap(46))
        top_row.addWidget(icon_box, alignment=Qt.AlignmentFlag.AlignTop)

        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 2, 0, 0)
        title_col.setSpacing(4)

        name_row = QHBoxLayout()
        name_row.setContentsMargins(0, 0, 0, 0)
        name_row.setSpacing(8)

        self.title_label = QLabel(APP_DISPLAY_NAME)
        self.title_label.setObjectName("AboutTitle")
        name_row.addWidget(self.title_label)

        self.version_badge = QLabel(f"v{__version__}")
        self.version_badge.setObjectName("VersionBadge")
        name_row.addWidget(self.version_badge)
        name_row.addStretch()
        title_col.addLayout(name_row)

        slug_label = QLabel(APP_SLUG)
        slug_label.setObjectName("MonoValue")
        title_col.addWidget(slug_label)

        top_row.addLayout(title_col, stretch=1)
        lay.addLayout(top_row)

        desc = QLabel(
            "面向 Minecraft Java 版的跨平台桌面快捷键管理工具。"
            "直接读取 .minecraft 中的 options.txt 与多源语言文件，"
            "无需启动游戏即可排查键位冲突、管理键位方案并在整合包之间同步。"
        )
        desc.setObjectName("AboutDesc")
        desc.setWordWrap(True)
        lay.addWidget(desc)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.btn_repo = QPushButton("GitHub 仓库")
        self.btn_repo.setObjectName("PrimaryButton")
        self.btn_repo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_repo.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(REPO_URL)))
        btn_row.addWidget(self.btn_repo)

        self.btn_issues = QPushButton("反馈问题")
        self.btn_issues.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_issues.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(ISSUES_URL)))
        btn_row.addWidget(self.btn_issues)

        self.btn_copy_env = QPushButton("复制环境信息")
        self.btn_copy_env.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_copy_env.clicked.connect(self._on_copy_env)
        btn_row.addWidget(self.btn_copy_env)

        btn_row.addStretch()
        lay.addLayout(btn_row)
        return card

    def _build_features_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("SettingGroup")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 14, 20, 14)
        lay.setSpacing(0)

        hdr = QLabel("功能与兼容性")
        hdr.setObjectName("SectionTitle")
        hdr.setContentsMargins(0, 0, 0, 8)
        lay.addWidget(hdr)

        rows = [
            ("支持版本", "Minecraft Java Edition 1.7.10 ~ 26.3（兼容旧版 LWJGL2 键码与现代 GLFW 键名）"),
            ("模组加载器", "Fabric · NeoForge · Forge（1.21 以下）"),
            ("译名与归属", "原版资源索引、客户端/模组 JAR（含 JiJ）、已启用资源包、KubeJS / OpenLoader / Paxi"),
        ]
        for idx, (key, value) in enumerate(rows):
            if idx > 0:
                lay.addWidget(self._make_divider())
            lay.addWidget(self._make_kv_row(key, value))
        return card

    def _build_info_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("SettingGroup")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 14, 20, 14)
        lay.setSpacing(0)

        hdr = QLabel("应用信息")
        hdr.setObjectName("SectionTitle")
        hdr.setContentsMargins(0, 0, 0, 8)
        lay.addWidget(hdr)

        self.runtime_text = _runtime_summary()
        rows = [
            ("版本号", f"v{__version__}"),
            ("开源协议", LICENSE_TEXT),
            ("运行环境", self.runtime_text),
        ]
        for idx, (key, value) in enumerate(rows):
            if idx > 0:
                lay.addWidget(self._make_divider())
            lay.addWidget(self._make_kv_row(key, value))

        lay.addWidget(self._make_divider())

        # Data directory row with quick-open button
        dir_row = QWidget()
        dir_lay = QHBoxLayout(dir_row)
        dir_lay.setContentsMargins(0, 10, 0, 4)
        dir_lay.setSpacing(12)

        key_lbl = QLabel("数据目录")
        key_lbl.setObjectName("AboutRowKey")
        key_lbl.setFixedWidth(92)
        dir_lay.addWidget(key_lbl, alignment=Qt.AlignmentFlag.AlignVCenter)

        self.data_dir_label = QLabel(str(self._data_dir))
        self.data_dir_label.setObjectName("MonoValue")
        self.data_dir_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.data_dir_label.setWordWrap(True)
        dir_lay.addWidget(self.data_dir_label, stretch=1)

        self.btn_open_data_dir = QPushButton("打开目录")
        self.btn_open_data_dir.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open_data_dir.clicked.connect(self._on_open_data_dir)
        dir_lay.addWidget(self.btn_open_data_dir, alignment=Qt.AlignmentFlag.AlignVCenter)

        lay.addWidget(dir_row)
        return card

    def _make_kv_row(self, key: str, value: str) -> QWidget:
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 10, 0, 10)
        lay.setSpacing(12)

        key_lbl = QLabel(key)
        key_lbl.setObjectName("AboutRowKey")
        key_lbl.setFixedWidth(92)
        lay.addWidget(key_lbl, alignment=Qt.AlignmentFlag.AlignTop)

        val_lbl = QLabel(value)
        val_lbl.setObjectName("AboutRowValue")
        val_lbl.setWordWrap(True)
        val_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(val_lbl, stretch=1)
        return row

    def _make_divider(self) -> QFrame:
        div = QFrame()
        div.setObjectName("HDivider")
        return div

    def environment_info_text(self) -> str:
        return (
            f"{APP_DISPLAY_NAME} ({APP_SLUG}) v{__version__}\n"
            f"Runtime: {self.runtime_text}\n"
            f"Repository: {REPO_URL}"
        )

    def _on_copy_env(self) -> None:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self.environment_info_text())
        self.btn_copy_env.setText("已复制环境信息")
        self._copy_reset_timer.start()

    def _reset_copy_button(self) -> None:
        self.btn_copy_env.setText("复制环境信息")

    def _on_open_data_dir(self) -> None:
        self._data_dir.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._data_dir)))
