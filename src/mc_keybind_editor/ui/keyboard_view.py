from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..core.models import KeyBindingEntry

# (canonical_code, short_label, column_span)
KEYBOARD_ROWS: List[List[Tuple[str, str, int]]] = [
    [
        ("key.keyboard.escape", "Esc", 2),
        ("", "", 1),
        ("key.keyboard.f1", "F1", 2),
        ("key.keyboard.f2", "F2", 2),
        ("key.keyboard.f3", "F3", 2),
        ("key.keyboard.f4", "F4", 2),
        ("", "", 1),
        ("key.keyboard.f5", "F5", 2),
        ("key.keyboard.f6", "F6", 2),
        ("key.keyboard.f7", "F7", 2),
        ("key.keyboard.f8", "F8", 2),
        ("", "", 1),
        ("key.keyboard.f9", "F9", 2),
        ("key.keyboard.f10", "F10", 2),
        ("key.keyboard.f11", "F11", 2),
        ("key.keyboard.f12", "F12", 2),
    ],
    [
        ("key.keyboard.grave.accent", "`", 2),
        ("key.keyboard.1", "1", 2),
        ("key.keyboard.2", "2", 2),
        ("key.keyboard.3", "3", 2),
        ("key.keyboard.4", "4", 2),
        ("key.keyboard.5", "5", 2),
        ("key.keyboard.6", "6", 2),
        ("key.keyboard.7", "7", 2),
        ("key.keyboard.8", "8", 2),
        ("key.keyboard.9", "9", 2),
        ("key.keyboard.0", "0", 2),
        ("key.keyboard.minus", "-", 2),
        ("key.keyboard.equal", "=", 2),
        ("key.keyboard.backspace", "Bksp", 4),
    ],
    [
        ("key.keyboard.tab", "Tab", 3),
        ("key.keyboard.q", "Q", 2),
        ("key.keyboard.w", "W", 2),
        ("key.keyboard.e", "E", 2),
        ("key.keyboard.r", "R", 2),
        ("key.keyboard.t", "T", 2),
        ("key.keyboard.y", "Y", 2),
        ("key.keyboard.u", "U", 2),
        ("key.keyboard.i", "I", 2),
        ("key.keyboard.o", "O", 2),
        ("key.keyboard.p", "P", 2),
        ("key.keyboard.left.bracket", "[", 2),
        ("key.keyboard.right.bracket", "]", 2),
        ("key.keyboard.backslash", "\\", 3),
    ],
    [
        ("key.keyboard.caps.lock", "Caps", 4),
        ("key.keyboard.a", "A", 2),
        ("key.keyboard.s", "S", 2),
        ("key.keyboard.d", "D", 2),
        ("key.keyboard.f", "F", 2),
        ("key.keyboard.g", "G", 2),
        ("key.keyboard.h", "H", 2),
        ("key.keyboard.j", "J", 2),
        ("key.keyboard.k", "K", 2),
        ("key.keyboard.l", "L", 2),
        ("key.keyboard.semicolon", ";", 2),
        ("key.keyboard.apostrophe", "'", 2),
        ("key.keyboard.enter", "Enter", 4),
    ],
    [
        ("key.keyboard.left.shift", "L-Shift", 5),
        ("key.keyboard.z", "Z", 2),
        ("key.keyboard.x", "X", 2),
        ("key.keyboard.c", "C", 2),
        ("key.keyboard.v", "V", 2),
        ("key.keyboard.b", "B", 2),
        ("key.keyboard.n", "N", 2),
        ("key.keyboard.m", "M", 2),
        ("key.keyboard.comma", ",", 2),
        ("key.keyboard.period", ".", 2),
        ("key.keyboard.slash", "/", 2),
        ("key.keyboard.right.shift", "R-Shift", 5),
    ],
    [
        ("key.keyboard.left.control", "Ctrl", 3),
        ("key.keyboard.left.win", "Win", 3),
        ("key.keyboard.left.alt", "Alt", 3),
        ("key.keyboard.space", "Space", 12),
        ("key.keyboard.right.alt", "RAlt", 3),
        ("key.keyboard.right.control", "RCtrl", 3),
        ("key.keyboard.menu", "Fn", 3),
    ],
]

NAV_KEYS: List[Tuple[str, str, int, int]] = [
    ("key.keyboard.insert", "Ins", 1, 0),
    ("key.keyboard.home", "Home", 1, 1),
    ("key.keyboard.page.up", "PgUp", 1, 2),
    ("key.keyboard.delete", "Del", 2, 0),
    ("key.keyboard.end", "End", 2, 1),
    ("key.keyboard.page.down", "PgDn", 2, 2),
    ("key.keyboard.up", "↑", 4, 1),
    ("key.keyboard.left", "←", 5, 0),
    ("key.keyboard.down", "↓", 5, 1),
    ("key.keyboard.right", "→", 5, 2),
]

MOUSE_SIDE_KEYS: List[Tuple[str, str]] = [
    ("key.mouse.4", "侧键4"),
    ("key.mouse.5", "侧键5"),
]

_MOUSE_BUTTON_CODES: Tuple[Tuple[str, str], ...] = (
    ("key.mouse.left", "鼠标左键"),
    ("key.mouse.middle", "鼠标中键"),
    ("key.mouse.right", "鼠标右键"),
)

_MOUSE_STATE_PALETTE: Dict[str, Dict[str, str]] = {
    "unbound": {"bg": "#ffffff", "border": "#d1d5db", "hover_bg": "#f9fafb", "hover_border": "#9ca3af"},
    "bound": {"bg": "#ecfdf5", "border": "#6ee7b7", "hover_bg": "#dcfce7", "hover_border": "#16a34a"},
    "conflict": {"bg": "#fef2f2", "border": "#f87171", "hover_bg": "#fee2e2", "hover_border": "#dc2626"},
    "selected": {"bg": "#16a34a", "border": "#15803d", "hover_bg": "#15803d", "hover_border": "#166534"},
    "filter": {"bg": "#111827", "border": "#111827", "hover_bg": "#1f2937", "hover_border": "#111827"},
}

# Clean modern light-hardware keycap styles
_KEYCAP_BASE = (
    "QPushButton {{ "
    "background-color: {bg}; color: {fg}; "
    "border: 1px solid {border}; border-bottom: 2px solid {bevel}; "
    "border-radius: 5px; font-weight: {weight}; font-size: 10px; "
    "font-family: 'Cascadia Mono', 'Consolas', 'Segoe UI', 'Microsoft YaHei UI', sans-serif; "
    "padding: 1px 1px; min-height: 0px; min-width: 0px; }}"
    "QPushButton:hover {{ background-color: {hover_bg}; border-color: {hover_border}; }}"
    "QPushButton:pressed {{ border-bottom-width: 1px; padding-top: 2px; }}"
)

_KEY_STYLES: Dict[str, str] = {
    "unbound": _KEYCAP_BASE.format(
        bg="#ffffff",
        fg="#6b7280",
        border="#e5e7eb",
        bevel="#d1d5db",
        weight="500",
        hover_bg="#f9fafb",
        hover_border="#9ca3af",
    ),
    "bound": _KEYCAP_BASE.format(
        bg="#ecfdf5",
        fg="#15803d",
        border="#a7f3d0",
        bevel="#6ee7b7",
        weight="600",
        hover_bg="#dcfce7",
        hover_border="#16a34a",
    ),
    "conflict": _KEYCAP_BASE.format(
        bg="#fef2f2",
        fg="#dc2626",
        border="#fca5a5",
        bevel="#ef4444",
        weight="700",
        hover_bg="#fee2e2",
        hover_border="#dc2626",
    ),
    "selected": _KEYCAP_BASE.format(
        bg="#16a34a",
        fg="#ffffff",
        border="#15803d",
        bevel="#166534",
        weight="700",
        hover_bg="#15803d",
        hover_border="#166534",
    ),
    "filter": _KEYCAP_BASE.format(
        bg="#111827",
        fg="#ffffff",
        border="#111827",
        bevel="#030712",
        weight="700",
        hover_bg="#1f2937",
        hover_border="#111827",
    ),
}


class _KeyCapButton(QPushButton):
    """Keycap button that paints multi-binding / conflict counts in the bottom-right corner."""

    def __init__(self, label: str, parent=None) -> None:
        super().__init__(label, parent)
        self._badge_count: int = 0
        self._badge_conflict: bool = False
        self._badge_state: str = "unbound"

    def set_badge(self, count: int, is_conflict: bool, state: str) -> None:
        if (
            self._badge_count == count
            and self._badge_conflict == is_conflict
            and self._badge_state == state
        ):
            return
        self._badge_count = count
        self._badge_conflict = is_conflict
        self._badge_state = state
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self._badge_count <= 1:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        font = QFont(self.font())
        font.setPixelSize(8)
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)

        if self._badge_state in ("selected", "filter"):
            color = QColor("#ffffff")
        elif self._badge_conflict:
            color = QColor("#dc2626")
        else:
            color = QColor("#15803d")
        painter.setPen(color)

        badge_rect = self.rect().adjusted(0, 0, -3, -3)
        painter.drawText(
            badge_rect,
            int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom),
            str(self._badge_count),
        )
        painter.end()


class _GeometricMouseWidget(QWidget):
    """Minimal geometric mouse graphic with interactive left, middle (wheel), and right regions."""

    button_clicked = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(76, 102)
        self.setMouseTracking(True)
        self._states: Dict[str, str] = {
            "key.mouse.left": "unbound",
            "key.mouse.middle": "unbound",
            "key.mouse.right": "unbound",
        }
        self._tooltips: Dict[str, str] = {
            code: f"{label}（未绑定）" for code, label in _MOUSE_BUTTON_CODES
        }
        self._hover_code: Optional[str] = None

    def set_button_state(self, code: str, state: str, tooltip: str) -> None:
        changed = self._states.get(code) != state
        self._states[code] = state
        self._tooltips[code] = tooltip
        if self._hover_code == code:
            self.setToolTip(tooltip)
        if changed:
            self.update()

    def _geometry_paths(self) -> Tuple[QPainterPath, QPainterPath, Dict[str, QPainterPath]]:
        w = float(self.width())
        h = float(self.height())
        body_rect = QRectF(5.0, 2.0, w - 10.0, h - 4.0)
        radius = body_rect.width() * 0.46

        body_path = QPainterPath()
        body_path.addRoundedRect(body_rect, radius, radius)

        split_y = body_rect.top() + body_rect.height() * 0.47
        cx = body_rect.center().x()

        wheel_w = 12.0
        wheel_h = 24.0
        wheel_rect = QRectF(cx - wheel_w / 2.0, body_rect.top() + 10.0, wheel_w, wheel_h)
        wheel_path = QPainterPath()
        wheel_path.addRoundedRect(wheel_rect, wheel_w / 2.0, wheel_w / 2.0)

        wheel_cutout = QPainterPath()
        wheel_cutout.addRoundedRect(
            wheel_rect.adjusted(-2.5, -2.5, 2.5, 2.5),
            (wheel_w + 5.0) / 2.0,
            (wheel_w + 5.0) / 2.0,
        )

        left_clip = QPainterPath()
        left_clip.addRect(QRectF(body_rect.left(), body_rect.top(), cx - body_rect.left() - 1.0, split_y - body_rect.top() - 1.0))
        left_path = body_path.intersected(left_clip).subtracted(wheel_cutout)

        right_clip = QPainterPath()
        right_clip.addRect(QRectF(cx + 1.0, body_rect.top(), body_rect.right() - cx - 1.0, split_y - body_rect.top() - 1.0))
        right_path = body_path.intersected(right_clip).subtracted(wheel_cutout)

        palm_clip = QPainterPath()
        palm_clip.addRect(QRectF(body_rect.left(), split_y + 1.0, body_rect.width(), body_rect.bottom() - split_y - 1.0))
        palm_path = body_path.intersected(palm_clip)

        return body_path, palm_path, {
            "key.mouse.left": left_path,
            "key.mouse.right": right_path,
            "key.mouse.middle": wheel_path,
        }

    def _hit_test(self, pos: QPointF) -> Optional[str]:
        _body, _palm, regions = self._geometry_paths()
        # Check middle wheel first so it takes priority over adjacent areas
        for code in ("key.mouse.middle", "key.mouse.left", "key.mouse.right"):
            if regions[code].contains(pos):
                return code
        return None

    def mouseMoveEvent(self, event) -> None:
        hit = self._hit_test(event.position())
        if hit != self._hover_code:
            self._hover_code = hit
            self.setCursor(Qt.CursorShape.PointingHandCursor if hit else Qt.CursorShape.ArrowCursor)
            self.setToolTip(self._tooltips.get(hit, "") if hit else "")
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        if self._hover_code is not None:
            self._hover_code = None
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.setToolTip("")
            self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            hit = self._hit_test(event.position())
            if hit:
                self.button_clicked.emit(hit)
                event.accept()
                return
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        body_path, palm_path, regions = self._geometry_paths()

        # Subtle mouse base background
        painter.fillPath(body_path, QColor("#f3f4f6"))

        # Palm rest (bottom half)
        painter.fillPath(palm_path, QColor("#ffffff"))
        painter.setPen(QPen(QColor("#d1d5db"), 1.0))
        painter.drawPath(palm_path)

        # Left, Right, and Middle (wheel) buttons
        for code in ("key.mouse.left", "key.mouse.right", "key.mouse.middle"):
            state = self._states.get(code, "unbound")
            pal = _MOUSE_STATE_PALETTE[state]
            is_hover = self._hover_code == code
            fill = QColor(pal["hover_bg"] if is_hover else pal["bg"])
            border = QColor(pal["hover_border"] if is_hover else pal["border"])
            painter.fillPath(regions[code], fill)
            painter.setPen(QPen(border, 1.2 if is_hover else 1.0))
            painter.drawPath(regions[code])

        # Outer silhouette stroke for crisp geometric definition
        painter.setPen(QPen(QColor("#d1d5db"), 1.1))
        painter.drawPath(body_path)
        painter.end()


class KeyboardMouseView(QFrame):
    """Clean light-hardware interactive keyboard & mouse map."""

    key_filter_toggled = Signal(str)  # emits canonical_code or "" when cleared

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ContentPanel")

        self._buttons: Dict[str, _KeyCapButton] = {}
        self._base_labels: Dict[str, str] = {}
        self._active_filter_key: str = ""
        self._selected_action_key: str = ""
        self._bindings_by_code: Dict[str, List[KeyBindingEntry]] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(8)

        # Body: Main Keyboard | subtle divider | Nav Cluster | subtle divider | Mouse Cluster
        body = QHBoxLayout()
        body.setSpacing(8)

        kb_grid = QGridLayout()
        kb_grid.setSpacing(3)
        kb_grid.setContentsMargins(0, 0, 0, 0)
        for row_idx, row in enumerate(KEYBOARD_ROWS):
            col_idx = 0
            for code, label, span in row:
                if code:
                    btn = self._make_key_button(code, label)
                    kb_grid.addWidget(btn, row_idx, col_idx, 1, span)
                col_idx += span
        body.addLayout(kb_grid, stretch=18)

        div1 = QFrame()
        div1.setObjectName("VDivider")
        body.addWidget(div1)

        nav_grid = QGridLayout()
        nav_grid.setSpacing(3)
        nav_grid.setContentsMargins(0, 0, 0, 0)
        for r in range(6):
            nav_grid.setRowMinimumHeight(r, 26)
        for code, label, r, c in NAV_KEYS:
            btn = self._make_key_button(code, label)
            btn.setMinimumWidth(32)
            nav_grid.addWidget(btn, r, c)
        body.addLayout(nav_grid, stretch=3)

        div2 = QFrame()
        div2.setObjectName("VDivider")
        body.addWidget(div2)

        mouse_col = QVBoxLayout()
        mouse_col.setContentsMargins(0, 0, 0, 0)
        mouse_col.setSpacing(6)

        m_title = QLabel("鼠标")
        m_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        m_title.setObjectName("MutedLabel")
        mouse_col.addWidget(m_title)

        self._mouse_widget = _GeometricMouseWidget()
        self._mouse_widget.button_clicked.connect(self._on_key_clicked)
        mouse_col.addWidget(self._mouse_widget, alignment=Qt.AlignmentFlag.AlignHCenter)

        side_row = QHBoxLayout()
        side_row.setContentsMargins(0, 0, 0, 0)
        side_row.setSpacing(4)
        for code, label in MOUSE_SIDE_KEYS:
            btn = self._make_key_button(code, label)
            btn.setMinimumHeight(30)
            btn.setMinimumWidth(40)
            side_row.addWidget(btn)
        mouse_col.addLayout(side_row)
        mouse_col.addStretch()
        body.addLayout(mouse_col, stretch=2)

        outer.addLayout(body)
        self._refresh_styles()

    def _make_key_button(self, code: str, label: str) -> _KeyCapButton:
        btn = _KeyCapButton(label)
        btn.setMinimumHeight(26)
        btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(lambda _checked=False, c=code: self._on_key_clicked(c))
        self._buttons[code] = btn
        self._base_labels[code] = label
        return btn

    def _on_key_clicked(self, code: str) -> None:
        if self._active_filter_key == code:
            self._active_filter_key = ""
        else:
            self._active_filter_key = code
        self._refresh_styles()
        self.key_filter_toggled.emit(self._active_filter_key)

    def clear_key_filter(self) -> None:
        if self._active_filter_key:
            self._active_filter_key = ""
            self._refresh_styles()
            self.key_filter_toggled.emit("")

    def active_key_code(self) -> str:
        return self._active_filter_key

    def set_selected_action_key(self, canonical_code: str) -> None:
        self._selected_action_key = canonical_code
        self._refresh_styles()

    def update_bindings(self, bindings: List[KeyBindingEntry]) -> None:
        grouped: Dict[str, List[KeyBindingEntry]] = {}
        for b in bindings:
            if b.is_bound:
                grouped.setdefault(b.key.canonical_code, []).append(b)
        self._bindings_by_code = grouped
        self._refresh_styles()

    def entries_for_code(self, canonical_code: str) -> List[KeyBindingEntry]:
        return list(self._bindings_by_code.get(canonical_code, []))

    def _compute_key_visual(self, code: str, base_label: str) -> Tuple[str, int, bool, str]:
        entries = self._bindings_by_code.get(code, [])
        count = len(entries)

        combo_counts: Dict[str, int] = {}
        for e in entries:
            combo_counts[e.key.combo_id] = combo_counts.get(e.key.combo_id, 0) + 1
        has_conflict = any(v > 1 for v in combo_counts.values())

        if entries:
            tip_lines = [f"• {e.display_name} [{e.mod_name}]" for e in entries[:12]]
            if len(entries) > 12:
                tip_lines.append(f"... 共 {len(entries)} 项动作")
            header_tag = "存在键位冲突：\n" if has_conflict else ""
            tooltip = header_tag + "\n".join(tip_lines)
        else:
            tooltip = f"{base_label}（未绑定）"

        if code == self._active_filter_key:
            state = "filter"
        elif code == self._selected_action_key:
            state = "selected"
        elif has_conflict:
            state = "conflict"
        elif entries:
            state = "bound"
        else:
            state = "unbound"

        return state, count, has_conflict, tooltip

    def _refresh_styles(self) -> None:
        for code, btn in self._buttons.items():
            state, count, has_conflict, tooltip = self._compute_key_visual(code, self._base_labels[code])
            btn.setToolTip(tooltip)
            btn.setStyleSheet(_KEY_STYLES[state])
            btn.set_badge(count, has_conflict, state)

        for code, base_label in _MOUSE_BUTTON_CODES:
            state, _count, _has_conflict, tooltip = self._compute_key_visual(code, base_label)
            self._mouse_widget.set_button_state(code, state, tooltip)
