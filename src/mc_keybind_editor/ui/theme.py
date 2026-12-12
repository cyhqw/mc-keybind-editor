"""Fluent / Modrinth Light design tokens and stylesheet for the Minecraft Keybind Editor."""

from __future__ import annotations

import ctypes
import sys
from functools import lru_cache
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QByteArray, QEvent, QObject, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QWidget,
)

_ASSETS_DIR = Path(__file__).resolve().parent / "assets"
_CHEVRON_DARK = (_ASSETS_DIR / "chevron_dark.png").as_posix()


@lru_cache(maxsize=128)
def _render_svg_pixmap(filename: str, color: Optional[str], size: int) -> QPixmap:
    svg_path = _ASSETS_DIR / filename
    if not svg_path.is_file():
        return QPixmap()
    raw = svg_path.read_text(encoding="utf-8")
    if color:
        raw = raw.replace("#4b5563", color).replace("#16a34a", color)
    renderer = QSvgRenderer(QByteArray(raw.encode("utf-8")))
    dpr = 2
    px = QPixmap(size * dpr, size * dpr)
    px.fill(Qt.GlobalColor.transparent)
    painter = QPainter(px)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    renderer.render(painter, QRectF(0, 0, size * dpr, size * dpr))
    painter.end()
    px.setDevicePixelRatio(float(dpr))
    return px


def asset_icon(filename: str, color: Optional[str] = None, size: int = 18) -> QIcon:
    """Return a crisp HiDPI QIcon rendered via QSvgRenderer (works reliably in PyInstaller builds)."""
    px = _render_svg_pixmap(filename, color, size)
    if px.isNull():
        return QIcon(str(_ASSETS_DIR / filename))
    return QIcon(px)


def app_icon() -> QIcon:
    """Return the application window/taskbar icon."""
    icon = QIcon()
    ico_path = _ASSETS_DIR / "app_icon.ico"
    png_path = _ASSETS_DIR / "app_icon.png"
    if sys.platform == "win32" and ico_path.is_file():
        icon.addFile(str(ico_path))
    if png_path.is_file():
        icon.addFile(str(png_path))
    return icon


@lru_cache(maxsize=16)
def app_brand_pixmap(size: int = 46) -> QPixmap:
    """Return a crisp HiDPI QPixmap of the application icon for in-app brand display."""
    png_path = _ASSETS_DIR / "app_icon.png"
    if not png_path.is_file():
        return QPixmap()
    dpr = 2
    src = QPixmap(str(png_path))
    if src.isNull():
        return QPixmap()
    scaled = src.scaled(
        size * dpr,
        size * dpr,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    scaled.setDevicePixelRatio(float(dpr))
    return scaled


def apply_windows_titlebar_theme(widget: QWidget) -> None:
    """Apply matching light caption, text, and border colors to the native Windows 11 titlebar."""
    if sys.platform != "win32":
        return
    try:
        hwnd = int(widget.winId())
        if not hwnd:
            return
        dwmapi = ctypes.windll.dwmapi
        # DWMWA_USE_IMMERSIVE_DARK_MODE = 20 (0 = light)
        light_mode = ctypes.c_int(0)
        dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(light_mode), ctypes.sizeof(light_mode))
        # DWMWA_CAPTION_COLOR = 35 (COLORREF 0x00BBGGRR -> #ffffff)
        caption_color = ctypes.c_int(0x00FFFFFF)
        dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption_color), ctypes.sizeof(caption_color))
        # DWMWA_TEXT_COLOR = 36 (#111827 -> 0x00271811)
        text_color = ctypes.c_int(0x00271811)
        dwmapi.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text_color), ctypes.sizeof(text_color))
        # DWMWA_BORDER_COLOR = 34 (#e5e7eb -> 0x00EBE7E5)
        border_color = ctypes.c_int(0x00EBE7E5)
        dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border_color), ctypes.sizeof(border_color))
    except Exception:
        # Gracefully ignore on unsupported Windows versions or offscreen platforms
        pass


class _ComboPopupDelegate(QStyledItemDelegate):
    """Draws crisp rounded light-green highlights and thin separators in QComboBox popups."""

    _EDGE_PAD = 4

    def _is_separator(self, index) -> bool:
        return index.data(Qt.ItemDataRole.AccessibleDescriptionRole) == "separator"

    def _edge_insets(self, index) -> tuple[int, int]:
        model = index.model()
        last_row = (model.rowCount() - 1) if model is not None else -1
        top = self._EDGE_PAD if index.row() == 0 else 0
        bottom = self._EDGE_PAD if index.row() == last_row else 0
        return top, bottom

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:
        top, bottom = self._edge_insets(index)
        if self._is_separator(index):
            return QSize(0, 9 + top + bottom)
        base = super().sizeHint(option, index)
        return QSize(max(base.width() + 24, 48), 32 + top + bottom)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        top, bottom = self._edge_insets(index)
        item_rect = option.rect.adjusted(0, top, 0, -bottom)

        if self._is_separator(index):
            y = item_rect.center().y() + 0.5
            pen = QPen(QColor(TOKENS["border"]), 1.0)
            painter.setPen(pen)
            painter.drawLine(
                int(item_rect.left() + 10),
                int(y),
                int(item_rect.right() - 10),
                int(y),
            )
            painter.restore()
            return

        is_enabled = bool(option.state & QStyle.StateFlag.State_Enabled)
        is_highlighted = bool(
            option.state & (QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_MouseOver)
        )

        if is_highlighted and is_enabled:
            bg_rect = QRectF(item_rect.adjusted(4, 1, -4, -1))
            path = QPainterPath()
            path.addRoundedRect(bg_rect, 6.0, 6.0)
            painter.fillPath(path, QColor(TOKENS["accent_highlight"]))

        fg_role = index.data(Qt.ItemDataRole.ForegroundRole)
        if not is_enabled:
            text_color = QColor(TOKENS["text_disabled"])
        elif is_highlighted:
            text_color = QColor(TOKENS["accent_highlight_text"])
        elif isinstance(fg_role, QColor):
            text_color = fg_role
        elif fg_role is not None and hasattr(fg_role, "color"):
            text_color = fg_role.color()
        else:
            text_color = QColor(TOKENS["text"])

        painter.setPen(text_color)
        painter.setFont(option.font)
        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        text_rect = item_rect.adjusted(14, 0, -14, 0)
        elided = option.fontMetrics.elidedText(text, Qt.TextElideMode.ElideRight, max(0, text_rect.width()))
        painter.drawText(
            text_rect,
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            elided,
        )
        painter.restore()


class _ComboPopupContainerFilter(QObject):
    """Offsets the floating dropdown card 4px away from its QComboBox without shrinking the view."""

    def __init__(self, combo: QComboBox, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._combo = combo

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Show and isinstance(watched, QWidget):
            combo_top = self._combo.mapToGlobal(self._combo.rect().topLeft()).y()
            gap = 4 if watched.y() >= combo_top else -4
            watched.move(watched.x(), watched.y() + gap)
        return False


def polish_combo_box(combo: QComboBox) -> None:
    """Render QComboBox dropdowns as a single rounded card with no nested outer frame."""
    if combo.property("_mc_combo_polished"):
        return
    combo.setProperty("_mc_combo_polished", True)
    combo.setItemDelegate(_ComboPopupDelegate(combo))

    view = combo.view()
    if view is None:
        return
    view.setMouseTracking(True)
    view.setVerticalScrollMode(view.ScrollMode.ScrollPerPixel)
    if view.viewport() is not None:
        view.viewport().setAutoFillBackground(False)

    container = view.parentWidget()
    if container is None:
        return
    container.setObjectName("ComboPopupContainer")
    container.setWindowFlags(
        container.windowFlags()
        | Qt.WindowType.FramelessWindowHint
        | Qt.WindowType.NoDropShadowWindowHint
    )
    container.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    if isinstance(container, QFrame):
        container.setFrameShape(QFrame.Shape.NoFrame)
        container.setFrameShadow(QFrame.Shadow.Plain)
        container.setLineWidth(0)
    lay = container.layout()
    if lay is not None:
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

    pos_filter = _ComboPopupContainerFilter(combo, container)
    container.installEventFilter(pos_filter)
    container._mc_pos_filter = pos_filter  # type: ignore[attr-defined]


class _ComboPopupEventFilter(QObject):
    """Automatically applies single-layer popup polish to every QComboBox in the app."""

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if isinstance(watched, QComboBox) and event.type() in (
            QEvent.Type.Polish,
            QEvent.Type.Show,
        ):
            polish_combo_box(watched)
        return False


def install_combo_popup_polish(app: Optional[QApplication]) -> None:
    """Install the global QComboBox popup polisher once per QApplication."""
    if app is None or app.property("_mc_combo_filter_installed"):
        return
    flt = _ComboPopupEventFilter(app)
    app.installEventFilter(flt)
    app.setProperty("_mc_combo_filter_installed", True)
    app._mc_combo_filter = flt  # type: ignore[attr-defined]
    for widget in app.allWidgets():
        if isinstance(widget, QComboBox):
            polish_combo_box(widget)


# Centralized color tokens for programmatic Qt painting (table items, keycaps, badges)
TOKENS = {
    # Neutral light surfaces
    "canvas": "#ffffff",
    "sidebar": "#f4f5f7",
    "surface": "#ffffff",
    "surface_subtle": "#f9fafb",
    "surface_hover": "#f3f4f6",
    "surface_active": "#e5e7eb",
    "surface_selected": "#ecfdf5",
    # Hairline borders
    "border": "#e5e7eb",
    "border_strong": "#d1d5db",
    "border_subtle": "#f3f4f6",
    # Text hierarchy (all >= 4.5:1 on white)
    "text": "#111827",
    "text_secondary": "#4b5563",
    "text_muted": "#6b7280",
    "text_disabled": "#9ca3af",
    # Brand accent (Modrinth / Minecraft crisp emerald)
    "accent": "#16a34a",
    "accent_hover": "#15803d",
    "accent_pressed": "#166534",
    "accent_soft": "#ecfdf5",
    "accent_highlight": "#dcfce7",
    "accent_highlight_text": "#166534",
    "accent_text": "#15803d",
    "accent_border": "#86efac",
    # Semantic states
    "conflict": "#dc2626",
    "conflict_soft": "#fef2f2",
    "conflict_border": "#fecaca",
    "dirty": "#b45309",
    "dirty_soft": "#fffbeb",
    "dirty_border": "#fde68a",
    "unbound": "#6b7280",
    "unbound_soft": "#f3f4f6",
    "unbound_border": "#e5e7eb",
    "capture_bg": "#111827",
    "capture_border": "#16a34a",
}


APP_STYLESHEET = """
QMainWindow, QDialog {
    background-color: #ffffff;
    color: #111827;
    font-family: "Segoe UI", "Microsoft YaHei UI", "PingFang SC", "Noto Sans CJK SC", sans-serif;
    font-size: 13px;
}

QWidget {
    color: #111827;
    font-family: "Segoe UI", "Microsoft YaHei UI", "PingFang SC", "Noto Sans CJK SC", sans-serif;
}

/* --- Left Navigation Sidebar (Collapsible Icon Rail) --- */
QFrame#Sidebar {
    background-color: #f4f5f7;
    border-right: 1px solid #e5e7eb;
}

QWidget#SidebarPanel {
    background: transparent;
}

QLabel#SidebarCaption {
    color: #6b7280;
    font-size: 11px;
    font-weight: 600;
    background: transparent;
}

QPushButton#RailInstanceBtn {
    background-color: #ffffff;
    border: 1px solid #e5e7eb;
    border-radius: 10px;
    padding: 0px;
    min-width: 38px;
    max-width: 38px;
    min-height: 38px;
    max-height: 38px;
}

QPushButton#RailInstanceBtn:hover {
    background-color: #f9fafb;
    border-color: #d1d5db;
}

QComboBox#SidebarCombo {
    background-color: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 8px;
    padding: 6px 10px;
    color: #111827;
    font-size: 13px;
    min-height: 22px;
}

QComboBox#SidebarCombo:hover {
    border-color: #9ca3af;
}

QComboBox#SidebarCombo:focus, QComboBox#SidebarCombo:on {
    border-color: #16a34a;
}

QPushButton#NavButton {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 0px 10px;
    min-height: 38px;
    max-height: 38px;
    text-align: left;
    color: #4b5563;
    font-size: 13px;
    font-weight: 500;
}

QPushButton#NavButton:hover {
    background-color: #e9ecef;
    color: #111827;
}

QPushButton#NavButton[active="true"] {
    background-color: #ffffff;
    color: #15803d;
    font-weight: 600;
    border: 1px solid #e5e7eb;
}

QPushButton#NavButton:disabled {
    color: #9ca3af;
    background-color: transparent;
}

/* --- Splitter Handle --- */
QSplitter::handle {
    background-color: #e5e7eb;
}

QSplitter::handle:vertical {
    height: 1px;
    margin: 2px 0px;
}

QSplitter::handle:hover {
    background-color: #16a34a;
}

QPushButton#IconToolButton {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 4px;
    min-width: 26px;
    max-width: 26px;
    min-height: 26px;
    max-height: 26px;
}

QPushButton#IconToolButton:hover {
    background-color: #e5e7eb;
}

QPushButton#IconToolButton:disabled {
    opacity: 0.4;
}

/* --- Subtle Dividers --- */
QFrame#HDivider {
    background-color: #e5e7eb;
    max-height: 1px;
    min-height: 1px;
}

QFrame#VDivider {
    background-color: #e5e7eb;
    max-width: 1px;
    min-width: 1px;
}

/* --- Clean Content Cards (Settings / Keyboard Canvas) --- */
QScrollArea {
    background-color: #ffffff;
    border: none;
}

QScrollArea > QWidget > QWidget {
    background-color: #ffffff;
}

QFrame#ContentPanel {
    background-color: #f9fafb;
    border: 1px solid #e5e7eb;
    border-radius: 10px;
}

QFrame#SettingGroup {
    background-color: #ffffff;
    border: 1px solid #e5e7eb;
    border-radius: 10px;
}

/* --- About Page --- */
QLabel#BrandBadge {
    background-color: #ffffff;
    border: 1px solid #e5e7eb;
    border-radius: 11px;
    padding: 0px;
}

QLabel#AboutTitle {
    color: #111827;
    font-size: 18px;
    font-weight: 700;
    background: transparent;
}

QLabel#VersionBadge {
    background-color: #ecfdf5;
    border: 1px solid #86efac;
    border-radius: 10px;
    padding: 2px 9px;
    color: #15803d;
    font-family: "Cascadia Mono", "Consolas", "SFMono-Regular", monospace;
    font-size: 11px;
    font-weight: 600;
}

QLabel#AboutDesc {
    color: #4b5563;
    font-size: 13px;
    line-height: 1.5;
    background: transparent;
}

QLabel#AboutRowKey {
    color: #6b7280;
    font-size: 12px;
    font-weight: 600;
    background: transparent;
}

QLabel#AboutRowValue {
    color: #111827;
    font-size: 13px;
    background: transparent;
}

/* --- Bottom Contextual Action Bar (Replaces bulky right inspector) --- */
QFrame#ActionDock {
    background-color: #f9fafb;
    border-top: 1px solid #e5e7eb;
}

QLabel#DockActionName {
    color: #111827;
    font-size: 13px;
    font-weight: 600;
    background: transparent;
}

QLabel#DockMeta {
    color: #6b7280;
    font-size: 12px;
    background: transparent;
}

/* --- Labels & Pills --- */
QLabel#MutedLabel {
    color: #6b7280;
    font-size: 12px;
    background: transparent;
}

QLabel#SectionTitle {
    color: #374151;
    font-size: 12px;
    font-weight: 600;
    background: transparent;
}

QLabel#MonoValue {
    color: #374151;
    font-family: "Cascadia Mono", "Consolas", "SFMono-Regular", monospace;
    font-size: 12px;
    background: transparent;
}

QLabel#PathBox {
    background-color: #f9fafb;
    border: 1px solid #e5e7eb;
    border-radius: 7px;
    padding: 8px 12px;
    color: #374151;
    font-family: "Cascadia Mono", "Consolas", "SFMono-Regular", monospace;
    font-size: 12px;
}

/* --- Compact Status Filter Pills in Header --- */
QPushButton#StatPill {
    background-color: #f3f4f6;
    border: 1px solid transparent;
    border-radius: 12px;
    padding: 3px 10px;
    color: #4b5563;
    font-size: 12px;
    font-weight: 600;
    min-height: 18px;
}

QPushButton#StatPill:hover {
    background-color: #e5e7eb;
    color: #111827;
}

QPushButton#StatPill[kind="conflict"] {
    background-color: #fef2f2;
    border-color: #fecaca;
    color: #dc2626;
}

QPushButton#StatPill[kind="conflict"]:hover {
    background-color: #fee2e2;
}

QPushButton#StatPill[kind="dirty"] {
    background-color: #fffbeb;
    border-color: #fde68a;
    color: #b45309;
}

QPushButton#StatPill[kind="dirty"]:hover {
    background-color: #fef3c7;
}

QPushButton#KeyFilterChip {
    background-color: #ecfdf5;
    border: 1px solid #86efac;
    border-radius: 12px;
    padding: 3px 10px;
    color: #15803d;
    font-size: 12px;
    font-weight: 600;
    min-height: 18px;
}

QPushButton#KeyFilterChip:hover {
    background-color: #dcfce7;
}

/* --- Contextual Banners --- */
QLabel#ConflictBanner {
    background-color: #fef2f2;
    border: 1px solid #fecaca;
    border-radius: 8px;
    padding: 8px 12px;
    color: #991b1b;
    font-size: 12px;
    font-weight: 500;
}

QLabel#WarningBanner {
    background-color: #fffbeb;
    border: 1px solid #fde68a;
    border-radius: 8px;
    padding: 8px 12px;
    color: #92400e;
    font-size: 12px;
    font-weight: 500;
}

QLabel#InfoBanner {
    background-color: #f9fafb;
    border: 1px solid #e5e7eb;
    border-radius: 8px;
    padding: 8px 12px;
    color: #374151;
    font-size: 12px;
}

/* --- Inputs & Combos --- */
QLineEdit, QTextEdit {
    background-color: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 7px;
    padding: 5px 10px;
    color: #111827;
    selection-background-color: #dcfce7;
    selection-color: #166534;
    min-height: 22px;
}

QComboBox {
    combobox-popup: 0;
    background-color: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 7px;
    padding: 5px 10px;
    color: #111827;
    selection-background-color: #dcfce7;
    selection-color: #166534;
    min-height: 22px;
}

QLineEdit:hover, QComboBox:hover {
    border-color: #9ca3af;
}

QLineEdit:focus, QComboBox:focus, QComboBox:on {
    border-color: #16a34a;
}

QLineEdit::placeholder {
    color: #9ca3af;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border: none;
    background: transparent;
}

QComboBox::down-arrow {
    image: url("__CHEVRON_DARK__");
    width: 12px;
    height: 12px;
}

QFrame#ComboPopupContainer {
    background: transparent;
    border: none;
}

QComboBox QAbstractItemView {
    background-color: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 8px;
    padding: 0px;
    color: #111827;
    selection-background-color: #dcfce7;
    selection-color: #166534;
    outline: none;
}

QComboBox QAbstractItemView::item {
    border: none;
    background: transparent;
}

/* --- Context Menus --- */
QMenu {
    background-color: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 8px;
    padding: 4px;
    color: #111827;
}

QMenu::item {
    padding: 6px 14px;
    border-radius: 6px;
}

QMenu::item:selected {
    background-color: #dcfce7;
    color: #166534;
}

QMenu::separator {
    height: 1px;
    background-color: #e5e7eb;
    margin: 4px 8px;
}

/* --- Buttons --- */
QPushButton {
    background-color: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 7px;
    padding: 6px 14px;
    color: #374151;
    font-weight: 500;
    min-height: 20px;
}

QPushButton:hover {
    background-color: #f9fafb;
    border-color: #9ca3af;
    color: #111827;
}

QPushButton:pressed {
    background-color: #f3f4f6;
}

QPushButton:disabled {
    background-color: #f9fafb;
    color: #9ca3af;
    border-color: #e5e7eb;
}

QPushButton#PrimaryButton {
    background-color: #16a34a;
    border: 1px solid #15803d;
    color: #ffffff;
    font-weight: 600;
    padding: 6px 16px;
}

QPushButton#PrimaryButton:hover {
    background-color: #15803d;
    border-color: #166534;
}

QPushButton#PrimaryButton:pressed {
    background-color: #166534;
}

QPushButton#PrimaryButton:disabled {
    background-color: #e5e7eb;
    border-color: #d1d5db;
    color: #9ca3af;
}

QPushButton#DangerButton {
    background-color: #ffffff;
    border: 1px solid #fecaca;
    color: #dc2626;
    font-weight: 500;
}

QPushButton#DangerButton:hover {
    background-color: #fef2f2;
    border-color: #f87171;
    color: #b91c1c;
}

QPushButton#GhostButton {
    background-color: transparent;
    border: 1px solid transparent;
    color: #4b5563;
    padding: 5px 10px;
}

QPushButton#GhostButton:hover {
    background-color: #f3f4f6;
    color: #111827;
}

QPushButton#CaptureButton {
    background-color: #ffffff;
    border: 1px solid #16a34a;
    border-radius: 7px;
    padding: 6px 14px;
    color: #15803d;
    font-weight: 600;
    font-size: 13px;
}

QPushButton#CaptureButton:hover {
    background-color: #ecfdf5;
}

QPushButton#CaptureButton:disabled {
    background-color: #f9fafb;
    border-color: #e5e7eb;
    color: #9ca3af;
}

/* Mode Selector Cards in Settings */
QPushButton#ModeChoiceCard {
    background-color: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 9px;
    padding: 12px 14px;
    text-align: left;
    color: #374151;
}

QPushButton#ModeChoiceCard:hover {
    background-color: #f9fafb;
    border-color: #9ca3af;
}

QPushButton#ModeChoiceCard[active="true"] {
    background-color: #ecfdf5;
    border: 1.5px solid #16a34a;
    color: #14532d;
}

/* --- Tables & Lists (Clean flat full-bleed rows, no outer card clutter) --- */
QTableWidget {
    background-color: #ffffff;
    alternate-background-color: #ffffff;
    border: none;
    gridline-color: transparent;
    selection-background-color: #ecfdf5;
    selection-color: #111827;
    outline: none;
}

QTableWidget#BorderedTable {
    border: 1px solid #e5e7eb;
    border-radius: 8px;
}

QTableWidget::item {
    padding: 6px 12px;
    border-bottom: 1px solid #f3f4f6;
}

QTableWidget::item:hover {
    background-color: #f9fafb;
}

QTableWidget::item:selected {
    background-color: #ecfdf5;
    color: #111827;
}

QListWidget {
    background-color: #ffffff;
    border: 1px solid #e5e7eb;
    border-radius: 8px;
    outline: none;
    padding: 4px;
}

QListWidget::item {
    padding: 8px 10px;
    border-radius: 6px;
    margin: 1px 0px;
    color: #374151;
}

QListWidget::item:hover {
    background-color: #f3f4f6;
}

QListWidget::item:selected {
    background-color: #ecfdf5;
    color: #15803d;
    font-weight: 600;
}

QHeaderView {
    background-color: #f9fafb;
}

QHeaderView::section {
    background-color: #f9fafb;
    color: #6b7280;
    padding: 9px 12px;
    border: none;
    border-bottom: 1px solid #e5e7eb;
    font-weight: 600;
    font-size: 12px;
}

QTableCornerButton::section {
    background-color: #f9fafb;
    border: none;
}

/* --- Tabs --- */
QTabWidget::pane {
    border: 1px solid #e5e7eb;
    border-radius: 8px;
    background-color: #ffffff;
    top: -1px;
}

QTabBar::tab {
    background-color: transparent;
    color: #6b7280;
    padding: 8px 16px;
    border: 1px solid transparent;
    border-bottom: none;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    margin-right: 4px;
    font-weight: 500;
}

QTabBar::tab:hover {
    color: #111827;
    background-color: #f3f4f6;
}

QTabBar::tab:selected {
    background-color: #ffffff;
    color: #15803d;
    font-weight: 600;
    border-color: #e5e7eb;
}

/* --- Scrollbars --- */
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 4px 2px 4px 2px;
}

QScrollBar::handle:vertical {
    background: #d1d5db;
    min-height: 30px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover {
    background: #9ca3af;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
    height: 0px;
}

QScrollBar:horizontal {
    background: transparent;
    height: 8px;
    margin: 2px 4px 2px 4px;
}

QScrollBar::handle:horizontal {
    background: #d1d5db;
    min-width: 30px;
    border-radius: 4px;
}

QScrollBar::handle:horizontal:hover {
    background: #9ca3af;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: none;
    width: 0px;
}

/* --- Tooltip --- */
QToolTip {
    background-color: #111827;
    color: #ffffff;
    border: none;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
}
""".replace("__CHEVRON_DARK__", _CHEVRON_DARK)
