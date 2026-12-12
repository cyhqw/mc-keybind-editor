from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from .models import (
    KeyBindingEntry,
    KeyProfile,
    KeySpec,
    LoadedInstance,
    ResolvedName,
    SyncItem,
    SyncPreview,
    TranslationSourceKind,
    UNBOUND_KEY,
)
from .settings_store import default_data_dir


def default_profiles_dir() -> Path:
    return default_data_dir() / "profiles"


def _slugify(name: str) -> str:
    cleaned = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", name.strip())
    return cleaned.strip("_") or "profile"


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class ProfileStore:
    """JSON-backed store for global and per-mod keybind profiles."""

    def __init__(self, root_dir: Optional[Path] = None) -> None:
        self.root_dir = Path(root_dir) if root_dir is not None else default_profiles_dir()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def _file_path(self, scope: str, name: str, mod_id: Optional[str] = None) -> Path:
        prefix = "global" if scope == "global" else f"mod_{_slugify(mod_id or 'unknown')}"
        return self.root_dir / f"{prefix}__{_slugify(name)}.json"

    def save_profile(self, profile: KeyProfile) -> Path:
        now = _now_iso()
        if not profile.created_at:
            profile.created_at = now
        profile.updated_at = now
        path = self._file_path(profile.scope, profile.name, profile.mod_id)
        payload = {
            "name": profile.name,
            "scope": profile.scope,
            "mod_id": profile.mod_id,
            "mod_name": profile.mod_name,
            "created_at": profile.created_at,
            "updated_at": profile.updated_at,
            "source_instance": profile.source_instance,
            "bindings": {k: v.to_dict() for k, v in profile.bindings.items()},
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def list_profiles(self, scope: Optional[str] = None, mod_id: Optional[str] = None) -> List[KeyProfile]:
        result: List[KeyProfile] = []
        if not self.root_dir.is_dir():
            return result
        for path in sorted(self.root_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(data, dict):
                continue
            p_scope = str(data.get("scope", ""))
            p_mod = data.get("mod_id")
            if scope and p_scope != scope:
                continue
            if mod_id and p_mod != mod_id:
                continue
            raw_bindings = data.get("bindings") or {}
            bindings: Dict[str, KeySpec] = {}
            if isinstance(raw_bindings, dict):
                for aid, spec in raw_bindings.items():
                    if isinstance(spec, dict):
                        bindings[str(aid)] = KeySpec.from_dict(spec)
            result.append(
                KeyProfile(
                    name=str(data.get("name", path.stem)),
                    scope=p_scope,
                    mod_id=str(p_mod) if p_mod is not None else None,
                    mod_name=str(data.get("mod_name")) if data.get("mod_name") is not None else None,
                    bindings=bindings,
                    created_at=str(data.get("created_at", "")),
                    updated_at=str(data.get("updated_at", "")),
                    source_instance=str(data.get("source_instance", "")),
                )
            )
        return result

    def delete_profile(self, profile: KeyProfile) -> bool:
        path = self._file_path(profile.scope, profile.name, profile.mod_id)
        if path.is_file():
            path.unlink()
            return True
        return False


def create_global_profile(name: str, instance: LoadedInstance) -> KeyProfile:
    """Capture all keybindings of an instance into a global profile."""
    return KeyProfile(
        name=name.strip(),
        scope="global",
        bindings={entry.action_id: entry.key for entry in instance.bindings},
        source_instance=instance.info.name,
    )


def create_mod_profile(name: str, mod_id: str, instance: LoadedInstance) -> KeyProfile:
    """Capture keybindings belonging to a single mod into a mod-scoped profile."""
    mod_info = instance.mods.get(mod_id)
    mod_name = mod_info.display_name if mod_info else mod_id
    bindings = {
        entry.action_id: entry.key
        for entry in instance.bindings
        if entry.mod_id == mod_id
    }
    return KeyProfile(
        name=name.strip(),
        scope="mod",
        mod_id=mod_id,
        mod_name=mod_name,
        bindings=bindings,
        source_instance=instance.info.name,
    )


def preview_apply_profile(profile: KeyProfile, target: LoadedInstance) -> SyncPreview:
    """Preview applying a global or mod profile onto a target instance.

    - Global profile: matches strictly by stable action_id.
    - Mod profile: matches strictly by both mod_id and action_id.
    """
    target_map = target.binding_map()
    preview = SyncPreview(
        source_name=f"方案: {profile.name}",
        target_name=target.info.name,
    )

    for action_id, source_key in profile.bindings.items():
        target_entry = target_map.get(action_id)
        if target_entry is None:
            preview.missing_in_target.append(
                SyncItem(
                    action_id=action_id,
                    display_name=action_id,
                    mod_id=profile.mod_id or "unknown",
                    mod_name=profile.mod_name or "未知",
                    source_key=source_key,
                    target_key=None,
                    status="missing_in_target",
                )
            )
            continue

        if profile.scope == "mod" and profile.mod_id and target_entry.mod_id != profile.mod_id:
            preview.missing_in_target.append(
                SyncItem(
                    action_id=action_id,
                    display_name=target_entry.display_name,
                    mod_id=profile.mod_id,
                    mod_name=profile.mod_name or profile.mod_id,
                    source_key=source_key,
                    target_key=None,
                    status="missing_in_target",
                )
            )
            continue

        if target_entry.key == source_key:
            preview.unchanged.append(
                SyncItem(
                    action_id=action_id,
                    display_name=target_entry.display_name,
                    mod_id=target_entry.mod_id,
                    mod_name=target_entry.mod_name,
                    source_key=source_key,
                    target_key=target_entry.key,
                    status="unchanged",
                )
            )
        else:
            preview.updates.append(
                SyncItem(
                    action_id=action_id,
                    display_name=target_entry.display_name,
                    mod_id=target_entry.mod_id,
                    mod_name=target_entry.mod_name,
                    source_key=source_key,
                    target_key=target_entry.key,
                    status="update",
                )
            )

    return preview


def apply_profile_preview(
    preview: SyncPreview,
    target: LoadedInstance,
    include_missing: bool = False,
) -> int:
    """Apply matched updates (and optionally missing entries) from a profile preview to the target instance in memory."""
    target_map = target.binding_map()
    applied = 0
    for item in preview.updates:
        entry = target_map.get(item.action_id)
        if entry is not None:
            entry.key = item.source_key
            applied += 1
    if include_missing:
        for item in preview.missing_in_target:
            entry = target_map.get(item.action_id)
            if entry is not None:
                entry.key = item.source_key
                applied += 1
            else:
                new_entry = KeyBindingEntry(
                    action_id=item.action_id,
                    raw_value="",
                    key=item.source_key,
                    original_key=UNBOUND_KEY,
                    had_modifier_suffix=item.source_key.modifier is not None,
                    mod_id=item.mod_id,
                    mod_name=item.mod_name,
                    resolved_name=ResolvedName(
                        display_name=item.display_name,
                        language="raw",
                        source_kind=TranslationSourceKind.RAW_ID,
                        source_detail="",
                    ),
                    is_new=True,
                )
                target.bindings.append(new_entry)
                target_map[item.action_id] = new_entry
                applied += 1
    return applied
