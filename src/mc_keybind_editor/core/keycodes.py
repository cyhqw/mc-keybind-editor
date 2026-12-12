from __future__ import annotations

import re
from typing import Dict, Optional, Tuple

from .models import KeyFormat, KeySpec, UNBOUND_KEY

# Complete LWJGL2 (MC 1.7.10 - 1.12.2) integer code -> Modern Minecraft key name mapping.
# Negative integers are mouse buttons: -100 = left (0), -99 = right (1), -98 = middle (2), etc.
LWJGL2_TO_MODERN: Dict[int, str] = {
    0: "key.keyboard.unknown",
    1: "key.keyboard.escape",
    2: "key.keyboard.1",
    3: "key.keyboard.2",
    4: "key.keyboard.3",
    5: "key.keyboard.4",
    6: "key.keyboard.5",
    7: "key.keyboard.6",
    8: "key.keyboard.7",
    9: "key.keyboard.8",
    10: "key.keyboard.9",
    11: "key.keyboard.0",
    12: "key.keyboard.minus",
    13: "key.keyboard.equal",
    14: "key.keyboard.backspace",
    15: "key.keyboard.tab",
    16: "key.keyboard.q",
    17: "key.keyboard.w",
    18: "key.keyboard.e",
    19: "key.keyboard.r",
    20: "key.keyboard.t",
    21: "key.keyboard.y",
    22: "key.keyboard.u",
    23: "key.keyboard.i",
    24: "key.keyboard.o",
    25: "key.keyboard.p",
    26: "key.keyboard.left.bracket",
    27: "key.keyboard.right.bracket",
    28: "key.keyboard.enter",
    29: "key.keyboard.left.control",
    30: "key.keyboard.a",
    31: "key.keyboard.s",
    32: "key.keyboard.d",
    33: "key.keyboard.f",
    34: "key.keyboard.g",
    35: "key.keyboard.h",
    36: "key.keyboard.j",
    37: "key.keyboard.k",
    38: "key.keyboard.l",
    39: "key.keyboard.semicolon",
    40: "key.keyboard.apostrophe",
    41: "key.keyboard.grave.accent",
    42: "key.keyboard.left.shift",
    43: "key.keyboard.backslash",
    44: "key.keyboard.z",
    45: "key.keyboard.x",
    46: "key.keyboard.c",
    47: "key.keyboard.v",
    48: "key.keyboard.b",
    49: "key.keyboard.n",
    50: "key.keyboard.m",
    51: "key.keyboard.comma",
    52: "key.keyboard.period",
    53: "key.keyboard.slash",
    54: "key.keyboard.right.shift",
    55: "key.keyboard.keypad.multiply",
    56: "key.keyboard.left.alt",
    57: "key.keyboard.space",
    58: "key.keyboard.caps.lock",
    59: "key.keyboard.f1",
    60: "key.keyboard.f2",
    61: "key.keyboard.f3",
    62: "key.keyboard.f4",
    63: "key.keyboard.f5",
    64: "key.keyboard.f6",
    65: "key.keyboard.f7",
    66: "key.keyboard.f8",
    67: "key.keyboard.f9",
    68: "key.keyboard.f10",
    69: "key.keyboard.num.lock",
    70: "key.keyboard.scroll.lock",
    71: "key.keyboard.keypad.7",
    72: "key.keyboard.keypad.8",
    73: "key.keyboard.keypad.9",
    74: "key.keyboard.keypad.subtract",
    75: "key.keyboard.keypad.4",
    76: "key.keyboard.keypad.5",
    77: "key.keyboard.keypad.6",
    78: "key.keyboard.keypad.add",
    79: "key.keyboard.keypad.1",
    80: "key.keyboard.keypad.2",
    81: "key.keyboard.keypad.3",
    82: "key.keyboard.keypad.0",
    83: "key.keyboard.keypad.decimal",
    87: "key.keyboard.f11",
    88: "key.keyboard.f12",
    100: "key.keyboard.f13",
    101: "key.keyboard.f14",
    102: "key.keyboard.f15",
    103: "key.keyboard.f16",
    104: "key.keyboard.f17",
    105: "key.keyboard.f18",
    113: "key.keyboard.f19",
    141: "key.keyboard.keypad.equal",
    156: "key.keyboard.keypad.enter",
    157: "key.keyboard.right.control",
    181: "key.keyboard.keypad.divide",
    183: "key.keyboard.print.screen",
    184: "key.keyboard.right.alt",
    197: "key.keyboard.pause",
    199: "key.keyboard.home",
    200: "key.keyboard.up",
    201: "key.keyboard.page.up",
    203: "key.keyboard.left",
    205: "key.keyboard.right",
    207: "key.keyboard.end",
    208: "key.keyboard.down",
    209: "key.keyboard.page.down",
    210: "key.keyboard.insert",
    211: "key.keyboard.delete",
    219: "key.keyboard.left.win",
    220: "key.keyboard.right.win",
    221: "key.keyboard.menu",
    # Mouse buttons in LWJGL2: -100 + button_index
    -100: "key.mouse.left",
    -99: "key.mouse.right",
    -98: "key.mouse.middle",
    -97: "key.mouse.4",
    -96: "key.mouse.5",
    -95: "key.mouse.6",
    -94: "key.mouse.7",
    -93: "key.mouse.8",
}

MODERN_TO_LWJGL2: Dict[str, int] = {v: k for k, v in LWJGL2_TO_MODERN.items()}

VALID_MODIFIERS = {"CONTROL", "SHIFT", "ALT"}

KEY_DISPLAY_LABELS: Dict[str, str] = {
    "key.keyboard.unknown": "未绑定",
    "key.mouse.left": "鼠标左键",
    "key.mouse.right": "鼠标右键",
    "key.mouse.middle": "鼠标中键",
    "key.mouse.4": "鼠标侧键 4",
    "key.mouse.5": "鼠标侧键 5",
    "key.mouse.6": "鼠标键 6",
    "key.mouse.7": "鼠标键 7",
    "key.mouse.8": "鼠标键 8",
    "key.keyboard.escape": "Esc",
    "key.keyboard.tab": "Tab",
    "key.keyboard.caps.lock": "Caps Lock",
    "key.keyboard.left.shift": "Left Shift",
    "key.keyboard.right.shift": "Right Shift",
    "key.keyboard.left.control": "Left Ctrl",
    "key.keyboard.right.control": "Right Ctrl",
    "key.keyboard.left.alt": "Left Alt",
    "key.keyboard.right.alt": "Right Alt",
    "key.keyboard.left.win": "Left Win",
    "key.keyboard.right.win": "Right Win",
    "key.keyboard.space": "Space",
    "key.keyboard.enter": "Enter",
    "key.keyboard.backspace": "Backspace",
    "key.keyboard.grave.accent": "`",
    "key.keyboard.minus": "-",
    "key.keyboard.equal": "=",
    "key.keyboard.left.bracket": "[",
    "key.keyboard.right.bracket": "]",
    "key.keyboard.backslash": "\\",
    "key.keyboard.semicolon": ";",
    "key.keyboard.apostrophe": "'",
    "key.keyboard.comma": ",",
    "key.keyboard.period": ".",
    "key.keyboard.slash": "/",
    "key.keyboard.insert": "Insert",
    "key.keyboard.delete": "Delete",
    "key.keyboard.home": "Home",
    "key.keyboard.end": "End",
    "key.keyboard.page.up": "Page Up",
    "key.keyboard.page.down": "Page Down",
    "key.keyboard.up": "↑",
    "key.keyboard.down": "↓",
    "key.keyboard.left": "←",
    "key.keyboard.right": "→",
    "key.keyboard.print.screen": "PrtSc",
    "key.keyboard.scroll.lock": "ScrLk",
    "key.keyboard.pause": "Pause",
    "key.keyboard.num.lock": "NumLock",
    "key.keyboard.menu": "Menu",
    "key.keyboard.keypad.0": "Num 0",
    "key.keyboard.keypad.1": "Num 1",
    "key.keyboard.keypad.2": "Num 2",
    "key.keyboard.keypad.3": "Num 3",
    "key.keyboard.keypad.4": "Num 4",
    "key.keyboard.keypad.5": "Num 5",
    "key.keyboard.keypad.6": "Num 6",
    "key.keyboard.keypad.7": "Num 7",
    "key.keyboard.keypad.8": "Num 8",
    "key.keyboard.keypad.9": "Num 9",
    "key.keyboard.keypad.decimal": "Num .",
    "key.keyboard.keypad.divide": "Num /",
    "key.keyboard.keypad.multiply": "Num *",
    "key.keyboard.keypad.subtract": "Num -",
    "key.keyboard.keypad.add": "Num +",
    "key.keyboard.keypad.enter": "Num Enter",
    "key.keyboard.keypad.equal": "Num =",
}

MODIFIER_DISPLAY: Dict[str, str] = {
    "CONTROL": "Ctrl",
    "SHIFT": "Shift",
    "ALT": "Alt",
}

_VERSION_RE = re.compile(r"(\d+)\.(\d+)(?:\.(\d+))?")
_INT_RE = re.compile(r"^-?\d+$")


def parse_mc_version(version_str: str) -> Optional[Tuple[int, int, int]]:
    """Parse Minecraft version like '1.7.10', '1.21.1', '26.3' into (major, minor, patch)."""
    if not version_str:
        return None
    m = _VERSION_RE.search(version_str)
    if not m:
        return None
    major = int(m.group(1))
    minor = int(m.group(2))
    patch = int(m.group(3)) if m.group(3) is not None else 0
    return (major, minor, patch)


def detect_key_format_for_version(version_str: str) -> KeyFormat:
    """Determine options.txt keybind format from MC version (1.7.10 - 26.3)."""
    parsed = parse_mc_version(version_str)
    if parsed is None:
        return KeyFormat.MODERN_GLFW
    major, minor, _ = parsed
    # MC 1.7.10 - 1.12.2 used LWJGL2 integer keycodes.
    # MC 1.13+ (including 1.20.x, 1.21.x, and 26.x year-based releases) use modern GLFW strings.
    if major == 1 and minor <= 12:
        return KeyFormat.LEGACY_LWJGL2
    return KeyFormat.MODERN_GLFW


def is_forge_supported_for_version(version_str: str) -> bool:
    """Per spec: Forge is supported for MC versions strictly below 1.21."""
    parsed = parse_mc_version(version_str)
    if parsed is None:
        return True
    major, minor, _ = parsed
    return major == 1 and minor < 21


def parse_raw_key_value(raw_value: str, key_format: KeyFormat) -> Tuple[KeySpec, bool]:
    """Parse an options.txt key value into (KeySpec, had_modifier_suffix).

    Supports:
    - Modern: 'key.keyboard.w', 'key.mouse.left', 'key.keyboard.unknown',
              'key.keyboard.r:CONTROL', 'key.keyboard.unknown:NONE'
    - Legacy: '17', '-100', '0', '34:CONTROL', '0:NONE'
    """
    raw = raw_value.strip()
    if not raw:
        return UNBOUND_KEY, False

    modifier: Optional[str] = None
    had_modifier_suffix = False
    base = raw

    if ":" in raw:
        parts = raw.rsplit(":", 1)
        suffix = parts[1].upper()
        if suffix in VALID_MODIFIERS or suffix == "NONE":
            base = parts[0].strip()
            had_modifier_suffix = True
            modifier = None if suffix == "NONE" else suffix

    # Even if key_format says modern, gracefully parse pure integer if encountered (and vice versa).
    if _INT_RE.match(base):
        code_int = int(base)
        if code_int == 0:
            return UNBOUND_KEY, had_modifier_suffix
        if code_int in LWJGL2_TO_MODERN:
            canonical = LWJGL2_TO_MODERN[code_int]
        elif -100 <= code_int <= -85:
            btn_num = code_int + 101  # -100 -> 1 (left), -97 -> 4
            canonical = f"key.mouse.{btn_num}"
        else:
            canonical = f"legacy.code.{code_int}"
        return KeySpec(canonical_code=canonical, modifier=modifier), had_modifier_suffix

    # Modern GLFW key string
    if base in ("", "key.keyboard.unknown", "NONE", "none"):
        return UNBOUND_KEY, had_modifier_suffix

    return KeySpec(canonical_code=base, modifier=modifier), had_modifier_suffix


def serialize_key_spec(
    key: KeySpec,
    key_format: KeyFormat,
    preserve_modifier_suffix: bool = False,
) -> str:
    """Serialize canonical KeySpec back to options.txt value for the target KeyFormat."""
    if key.is_unbound:
        if key_format == KeyFormat.LEGACY_LWJGL2:
            base = "0"
        else:
            base = "key.keyboard.unknown"
        if preserve_modifier_suffix:
            return f"{base}:NONE"
        return base

    if key_format == KeyFormat.LEGACY_LWJGL2:
        if key.canonical_code in MODERN_TO_LWJGL2:
            base = str(MODERN_TO_LWJGL2[key.canonical_code])
        elif key.canonical_code.startswith("legacy.code."):
            base = key.canonical_code.removeprefix("legacy.code.")
        elif key.canonical_code.startswith("key.mouse."):
            tail = key.canonical_code.removeprefix("key.mouse.")
            if tail.isdigit():
                base = str(int(tail) - 101)
            else:
                base = "0"
        else:
            # Unmappable modern-only key on legacy instance -> fallback unbound
            base = "0"
    else:
        if key.canonical_code.startswith("legacy.code."):
            base = "key.keyboard.unknown"
        else:
            base = key.canonical_code

    if key.modifier and key.modifier in VALID_MODIFIERS:
        return f"{base}:{key.modifier}"
    if preserve_modifier_suffix:
        return f"{base}:NONE"
    return base


def format_key_label(key: KeySpec) -> str:
    """Return a clean human-readable label for UI display."""
    if key.is_unbound:
        return "未绑定"

    code = key.canonical_code
    if code in KEY_DISPLAY_LABELS:
        base_label = KEY_DISPLAY_LABELS[code]
    elif code.startswith("key.keyboard."):
        tail = code.removeprefix("key.keyboard.")
        if len(tail) == 1:
            base_label = tail.upper()
        elif re.match(r"^f\d+$", tail):
            base_label = tail.upper()
        else:
            base_label = tail.replace(".", " ").title()
    elif code.startswith("key.mouse."):
        tail = code.removeprefix("key.mouse.")
        base_label = f"鼠标键 {tail}"
    elif code.startswith("legacy.code."):
        base_label = f"旧键码 {code.removeprefix('legacy.code.')}"
    else:
        base_label = code

    if key.modifier and key.modifier in MODIFIER_DISPLAY:
        return f"{MODIFIER_DISPLAY[key.modifier]} + {base_label}"
    return base_label
