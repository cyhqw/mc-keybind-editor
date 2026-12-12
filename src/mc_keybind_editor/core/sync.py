from __future__ import annotations

from typing import Optional, Set

from .models import (
    KeyBindingEntry,
    LoadedInstance,
    ResolvedName,
    SyncItem,
    SyncPreview,
    TranslationSourceKind,
    UNBOUND_KEY,
)


def preview_instance_sync(
    source: LoadedInstance,
    target: LoadedInstance,
    mod_filter: Optional[Set[str]] = None,
) -> SyncPreview:
    """Compute a deterministic sync preview from source instance to target instance.

    Rules:
    - Match strictly by stable action_id.
    - Never infer cross-mod semantic correspondence from similar names.
    - If both source and target have known non-unknown mod_ids and they differ, treat as not matched.
    - Actions absent in target are reported in `missing_in_target` and never fabricated.
    """
    target_map = target.binding_map()
    preview = SyncPreview(
        source_name=source.info.name,
        target_name=target.info.name,
    )

    for src_entry in source.bindings:
        if mod_filter is not None and src_entry.mod_id not in mod_filter:
            continue

        tgt_entry = target_map.get(src_entry.action_id)
        if tgt_entry is None:
            preview.missing_in_target.append(
                SyncItem(
                    action_id=src_entry.action_id,
                    display_name=src_entry.display_name,
                    mod_id=src_entry.mod_id,
                    mod_name=src_entry.mod_name,
                    source_key=src_entry.key,
                    target_key=None,
                    status="missing_in_target",
                )
            )
            continue

        # Reject cross-mod collision when both sides know their mod_id and they differ
        if (
            src_entry.mod_id != "unknown"
            and tgt_entry.mod_id != "unknown"
            and src_entry.mod_id != tgt_entry.mod_id
        ):
            preview.missing_in_target.append(
                SyncItem(
                    action_id=src_entry.action_id,
                    display_name=src_entry.display_name,
                    mod_id=src_entry.mod_id,
                    mod_name=src_entry.mod_name,
                    source_key=src_entry.key,
                    target_key=None,
                    status="missing_in_target",
                )
            )
            continue

        if tgt_entry.key == src_entry.key:
            preview.unchanged.append(
                SyncItem(
                    action_id=src_entry.action_id,
                    display_name=tgt_entry.display_name,
                    mod_id=tgt_entry.mod_id,
                    mod_name=tgt_entry.mod_name,
                    source_key=src_entry.key,
                    target_key=tgt_entry.key,
                    status="unchanged",
                )
            )
        else:
            preview.updates.append(
                SyncItem(
                    action_id=src_entry.action_id,
                    display_name=tgt_entry.display_name,
                    mod_id=tgt_entry.mod_id,
                    mod_name=tgt_entry.mod_name,
                    source_key=src_entry.key,
                    target_key=tgt_entry.key,
                    status="update",
                )
            )

    return preview


def apply_sync_preview(
    preview: SyncPreview,
    target: LoadedInstance,
    selected_action_ids: Optional[Set[str]] = None,
    include_missing: bool = False,
) -> int:
    """Apply matched updates (and optionally missing entries) from SyncPreview to target LoadedInstance in memory."""
    target_map = target.binding_map()
    applied = 0
    for item in preview.updates:
        if selected_action_ids is not None and item.action_id not in selected_action_ids:
            continue
        entry = target_map.get(item.action_id)
        if entry is not None:
            entry.key = item.source_key
            applied += 1
    if include_missing:
        for item in preview.missing_in_target:
            if selected_action_ids is not None and item.action_id not in selected_action_ids:
                continue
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
