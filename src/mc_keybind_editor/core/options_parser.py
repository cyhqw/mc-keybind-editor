from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .keycodes import parse_raw_key_value, serialize_key_spec
from .models import KeyBindingEntry, KeyFormat, KeySpec

_INT_VAL_RE = re.compile(r"^-?\d+(?::(?:CONTROL|SHIFT|ALT|NONE))?$", re.IGNORECASE)


@dataclass
class ParsedOptions:
    """Lossless parsed representation of Minecraft options.txt."""

    raw_lines: List[str] = field(default_factory=list)
    detected_format: KeyFormat = KeyFormat.MODERN_GLFW
    lang_code: str = "zh_cn"
    enabled_resource_packs: List[str] = field(default_factory=list)
    bindings: List[KeyBindingEntry] = field(default_factory=list)
    # action_id -> line index in raw_lines
    action_line_indices: Dict[str, int] = field(default_factory=dict)


def _detect_format_from_raw_values(
    raw_values: List[str], hint_format: Optional[KeyFormat]
) -> KeyFormat:
    """Infer key format from actual options.txt values when possible, falling back to version hint."""
    modern_votes = 0
    legacy_votes = 0
    for val in raw_values:
        v = val.strip()
        if not v:
            continue
        if v.startswith("key."):
            modern_votes += 1
        elif _INT_VAL_RE.match(v):
            legacy_votes += 1
    if modern_votes > 0 and legacy_votes == 0:
        return KeyFormat.MODERN_GLFW
    if legacy_votes > 0 and modern_votes == 0:
        return KeyFormat.LEGACY_LWJGL2
    if modern_votes > legacy_votes:
        return KeyFormat.MODERN_GLFW
    if legacy_votes > modern_votes:
        return KeyFormat.LEGACY_LWJGL2
    return hint_format or KeyFormat.MODERN_GLFW


def parse_options_text(
    text: str, hint_format: Optional[KeyFormat] = None
) -> ParsedOptions:
    """Parse options.txt text while preserving every original line for lossless round-tripping."""
    raw_lines = text.splitlines()
    lang_code = "zh_cn"
    resource_packs: List[str] = []
    raw_key_items: List[Tuple[int, str, str]] = []

    for idx, line in enumerate(raw_lines):
        if ":" not in line:
            continue
        opt_name, opt_val = line.split(":", 1)
        if opt_name == "lang":
            lang_code = opt_val.strip() or "zh_cn"
        elif opt_name == "resourcePacks":
            try:
                parsed_packs = json.loads(opt_val.strip())
                if isinstance(parsed_packs, list):
                    resource_packs = [str(p) for p in parsed_packs]
            except json.JSONDecodeError:
                pass
        elif opt_name.startswith("key_"):
            action_id = opt_name[4:]
            if action_id:
                raw_key_items.append((idx, action_id, opt_val))

    detected_format = _detect_format_from_raw_values(
        [v for _, _, v in raw_key_items], hint_format
    )

    bindings: List[KeyBindingEntry] = []
    action_line_indices: Dict[str, int] = {}
    seen: Dict[str, int] = {}

    for idx, action_id, raw_val in raw_key_items:
        key_spec, had_mod_suffix = parse_raw_key_value(raw_val, detected_format)
        entry = KeyBindingEntry(
            action_id=action_id,
            raw_value=raw_val,
            key=key_spec,
            original_key=key_spec,
            had_modifier_suffix=had_mod_suffix,
        )
        # If duplicate key_ lines somehow exist, last one wins (matching MC behavior)
        if action_id in seen:
            bindings[seen[action_id]] = entry
        else:
            seen[action_id] = len(bindings)
            bindings.append(entry)
        action_line_indices[action_id] = idx

    return ParsedOptions(
        raw_lines=raw_lines,
        detected_format=detected_format,
        lang_code=lang_code,
        enabled_resource_packs=resource_packs,
        bindings=bindings,
        action_line_indices=action_line_indices,
    )


def parse_options_file(
    path: Path, hint_format: Optional[KeyFormat] = None
) -> ParsedOptions:
    """Read and parse an options.txt file using UTF-8 with safe fallback."""
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = path.read_text(encoding="utf-8", errors="replace")
    return parse_options_text(text, hint_format=hint_format)


def render_options_text(
    raw_lines: List[str],
    bindings: List[KeyBindingEntry],
    key_format: KeyFormat,
) -> str:
    """Produce updated options.txt content preserving all non-keybind lines and original formatting."""
    lines = list(raw_lines)
    by_action: Dict[str, KeyBindingEntry] = {b.action_id: b for b in bindings}
    updated_actions = set()

    for idx, line in enumerate(lines):
        if not line.startswith("key_") or ":" not in line:
            continue
        opt_name, _ = line.split(":", 1)
        action_id = opt_name[4:]
        entry = by_action.get(action_id)
        if entry is None:
            continue
        updated_actions.add(action_id)
        if not entry.is_dirty:
            # Keep original raw value byte-for-byte when untouched
            continue
        serialized = serialize_key_spec(
            entry.key,
            key_format=key_format,
            preserve_modifier_suffix=entry.had_modifier_suffix,
        )
        lines[idx] = f"key_{action_id}:{serialized}"

    # Append any new bindings not previously in raw_lines (rare, defensive)
    for entry in bindings:
        if entry.action_id not in updated_actions:
            serialized = serialize_key_spec(
                entry.key,
                key_format=key_format,
                preserve_modifier_suffix=entry.had_modifier_suffix,
            )
            lines.append(f"key_{entry.action_id}:{serialized}")

    return "\n".join(lines) + ("\n" if lines else "")
