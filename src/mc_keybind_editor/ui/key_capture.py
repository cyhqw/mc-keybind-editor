from __future__ import annotations

from typing import Dict, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QPushButton

from ..core.models import KeySpec

QT_KEY_TO_CANONICAL: Dict[int, str] = {
    Qt.Key.Key_Escape: "key.keyboard.escape",
    Qt.Key.Key_Tab: "key.keyboard.tab",
    Qt.Key.Key_Backtab: "key.keyboard.tab",
    Qt.Key.Key_Backspace: "key.keyboard.backspace",
    Qt.Key.Key_Return: "key.keyboard.enter",
    Qt.Key.Key_Enter: "key.keyboard.keypad.enter",
    Qt.Key.Key_Insert: "key.keyboard.insert",
    Qt.Key.Key_Delete: "key.keyboard.delete",
    Qt.Key.Key_Pause: "key.keyboard.pause",
    Qt.Key.Key_Print: "key.keyboard.print.screen",
    Qt.Key.Key_Home: "key.keyboard.home",
    Qt.Key.Key_End: "key.keyboard.end",
    Qt.Key.Key_Left: "key.keyboard.left",
    Qt.Key.Key_Up: "key.keyboard.up",
    Qt.Key.Key_Right: "key.keyboard.right",
    Qt.Key.Key_Down: "key.keyboard.down",
    Qt.Key.Key_PageUp: "key.keyboard.page.up",
    Qt.Key.Key_PageDown: "key.keyboard.page.down",
    Qt.Key.Key_Shift: "key.keyboard.left.shift",
    Qt.Key.Key_Control: "key.keyboard.left.control",
    Qt.Key.Key_Alt: "key.keyboard.left.alt",
    Qt.Key.Key_Meta: "key.keyboard.left.win",
    Qt.Key.Key_CapsLock: "key.keyboard.caps.lock",
    Qt.Key.Key_NumLock: "key.keyboard.num.lock",
    Qt.Key.Key_ScrollLock: "key.keyboard.scroll.lock",
    Qt.Key.Key_Space: "key.keyboard.space",
    Qt.Key.Key_QuoteLeft: "key.keyboard.grave.accent",
    Qt.Key.Key_AsciiTilde: "key.keyboard.grave.accent",
    Qt.Key.Key_Minus: "key.keyboard.minus",
    Qt.Key.Key_Underscore: "key.keyboard.minus",
    Qt.Key.Key_Equal: "key.keyboard.equal",
    Qt.Key.Key_Plus: "key.keyboard.equal",
    Qt.Key.Key_BracketLeft: "key.keyboard.left.bracket",
    Qt.Key.Key_BraceLeft: "key.keyboard.left.bracket",
    Qt.Key.Key_BracketRight: "key.keyboard.right.bracket",
    Qt.Key.Key_BraceRight: "key.keyboard.right.bracket",
    Qt.Key.Key_Backslash: "key.keyboard.backslash",
    Qt.Key.Key_Bar: "key.keyboard.backslash",
    Qt.Key.Key_Semicolon: "key.keyboard.semicolon",
    Qt.Key.Key_Colon: "key.keyboard.semicolon",
    Qt.Key.Key_Apostrophe: "key.keyboard.apostrophe",
    Qt.Key.Key_QuoteDbl: "key.keyboard.apostrophe",
    Qt.Key.Key_Comma: "key.keyboard.comma",
    Qt.Key.Key_Less: "key.keyboard.comma",
    Qt.Key.Key_Period: "key.keyboard.period",
    Qt.Key.Key_Greater: "key.keyboard.period",
    Qt.Key.Key_Slash: "key.keyboard.slash",
    Qt.Key.Key_Question: "key.keyboard.slash",
    Qt.Key.Key_Menu: "key.keyboard.menu",
}

for _i in range(1, 20):
    _k = getattr(Qt.Key, f"Key_F{_i}", None)
    if _k is not None:
        QT_KEY_TO_CANONICAL[_k] = f"key.keyboard.f{_i}"

for _ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    _k = getattr(Qt.Key, f"Key_{_ch}", None)
    if _k is not None:
        QT_KEY_TO_CANONICAL[_k] = f"key.keyboard.{_ch.lower()}"

for _d in "0123456789":
    _k = getattr(Qt.Key, f"Key_{_d}", None)
    if _k is not None:
        QT_KEY_TO_CANONICAL[_k] = f"key.keyboard.{_d}"

QT_MOUSE_TO_CANONICAL: Dict[Qt.MouseButton, str] = {
    Qt.MouseButton.LeftButton: "key.mouse.left",
    Qt.MouseButton.RightButton: "key.mouse.right",
    Qt.MouseButton.MiddleButton: "key.mouse.middle",
    Qt.MouseButton.BackButton: "key.mouse.4",
    Qt.MouseButton.ForwardButton: "key.mouse.5",
}


def qt_key_event_to_spec(event: QKeyEvent) -> Optional[KeySpec]:
    """Convert a Qt QKeyEvent into a canonical KeySpec."""
    qt_key = event.key()
    mods = event.modifiers()
    is_keypad = bool(mods & Qt.KeyboardModifier.KeypadModifier)
    if is_keypad:
        keypad_map = {
            Qt.Key.Key_0: "key.keyboard.keypad.0",
            Qt.Key.Key_1: "key.keyboard.keypad.1",
            Qt.Key.Key_2: "key.keyboard.keypad.2",
            Qt.Key.Key_3: "key.keyboard.keypad.3",
            Qt.Key.Key_4: "key.keyboard.keypad.4",
            Qt.Key.Key_5: "key.keyboard.keypad.5",
            Qt.Key.Key_6: "key.keyboard.keypad.6",
            Qt.Key.Key_7: "key.keyboard.keypad.7",
            Qt.Key.Key_8: "key.keyboard.keypad.8",
            Qt.Key.Key_9: "key.keyboard.keypad.9",
            Qt.Key.Key_Period: "key.keyboard.keypad.decimal",
            Qt.Key.Key_Slash: "key.keyboard.keypad.divide",
            Qt.Key.Key_Asterisk: "key.keyboard.keypad.multiply",
            Qt.Key.Key_Minus: "key.keyboard.keypad.subtract",
            Qt.Key.Key_Plus: "key.keyboard.keypad.add",
            Qt.Key.Key_Enter: "key.keyboard.keypad.enter",
            Qt.Key.Key_Return: "key.keyboard.keypad.enter",
        }
        if qt_key in keypad_map:
            return KeySpec(canonical_code=keypad_map[qt_key])

    nvk = event.nativeVirtualKey()
    if qt_key == Qt.Key.Key_Shift and nvk == 0xA1:
        return KeySpec(canonical_code="key.keyboard.right.shift")
    if qt_key == Qt.Key.Key_Control and nvk == 0xA3:
        return KeySpec(canonical_code="key.keyboard.right.control")
    if qt_key == Qt.Key.Key_Alt and nvk == 0xA5:
        return KeySpec(canonical_code="key.keyboard.right.alt")

    canonical = QT_KEY_TO_CANONICAL.get(qt_key)
    if not canonical:
        return None
    return KeySpec(canonical_code=canonical)


class KeyCaptureButton(QPushButton):
    """Interactive button that captures the next keyboard or mouse button press."""

    key_captured = Signal(object)  # emits KeySpec

    def __init__(self, idle_text: str = "修改键位", parent=None) -> None:
        super().__init__(idle_text, parent)
        self._idle_text = idle_text
        self.setObjectName("CaptureButton")
        self.setMinimumHeight(32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._listening = False
        self._modifier: Optional[str] = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.clicked.connect(self._toggle_listening)

    def set_capture_modifier(self, modifier: Optional[str]) -> None:
        self._modifier = modifier or None

    def is_listening(self) -> bool:
        return self._listening

    def start_listening(self) -> None:
        self._listening = True
        self.setText("请按键盘或鼠标键（Esc 取消）...")
        self.setStyleSheet(
            "QPushButton { background-color: #111827; border: 1.5px solid #16a34a; "
            "border-radius: 7px; color: #ffffff; font-weight: 600; padding: 6px 14px; }"
        )
        self.setFocus()
        self.grabKeyboard()

    def stop_listening(self) -> None:
        if self._listening:
            self._listening = False
            self.releaseKeyboard()
            self.setText(self._idle_text)
            self.setStyleSheet("")

    def _toggle_listening(self) -> None:
        if self._listening:
            self.stop_listening()
        else:
            self.start_listening()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self._listening:
            super().keyPressEvent(event)
            return
        if event.key() == Qt.Key.Key_Escape:
            self.stop_listening()
            event.accept()
            return
        spec = qt_key_event_to_spec(event)
        if spec is not None:
            final_spec = KeySpec(canonical_code=spec.canonical_code, modifier=self._modifier)
            self.stop_listening()
            self.key_captured.emit(final_spec)
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self._listening:
            super().mousePressEvent(event)
            return
        canonical = QT_MOUSE_TO_CANONICAL.get(event.button())
        if canonical:
            final_spec = KeySpec(canonical_code=canonical, modifier=self._modifier)
            self.stop_listening()
            self.key_captured.emit(final_spec)
        event.accept()
