from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional


class KeyFormat(str, Enum):
    """Keycode serialization format used by options.txt."""

    LEGACY_LWJGL2 = "legacy_lwjgl2"  # Minecraft 1.7.10 - 1.12.2
    MODERN_GLFW = "modern_glfw"      # Minecraft 1.13 - 26.3+


class ModLoader(str, Enum):
    """Supported Minecraft mod loaders."""

    VANILLA = "vanilla"
    FABRIC = "fabric"
    NEOFORGE = "neoforge"
    FORGE = "forge"
    UNKNOWN = "unknown"


class TranslationSourceKind(str, Enum):
    """Origin of an action's resolved display name."""

    RESOURCE_PACK = "resourcepack"
    INSTANCE_RESOURCE = "instance"
    MOD_JAR = "mod"
    EMBEDDED_JAR = "embedded_jar"
    VANILLA_ASSET = "vanilla"
    RAW_ID = "raw_id"


@dataclass(frozen=True)
class KeySpec:
    """Canonical representation of a key or mouse binding (cross-version)."""

    # Canonical modern-style key code:
    # - e.g. "key.keyboard.w", "key.mouse.left", "key.keyboard.unknown"
    # - or "legacy.code.<code>" if an unknown legacy integer had no known mapping
    canonical_code: str
    # Optional Forge / NeoForge modifier: None, "CONTROL", "SHIFT", "ALT"
    modifier: Optional[str] = None

    @property
    def is_unbound(self) -> bool:
        return self.canonical_code in ("", "key.keyboard.unknown", "legacy.code.0")

    @property
    def combo_id(self) -> str:
        """Stable identifier for conflict detection and keyboard view lookup."""
        if self.is_unbound:
            return "unbound"
        if self.modifier:
            return f"{self.modifier}+{self.canonical_code}"
        return self.canonical_code

    def to_dict(self) -> Dict[str, Optional[str]]:
        return {
            "canonical_code": self.canonical_code,
            "modifier": self.modifier,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Optional[str]]) -> "KeySpec":
        return cls(
            canonical_code=str(data.get("canonical_code") or "key.keyboard.unknown"),
            modifier=data.get("modifier") or None,
        )


UNBOUND_KEY = KeySpec(canonical_code="key.keyboard.unknown", modifier=None)


@dataclass
class ModInfo:
    """Metadata for a discovered mod or namespace owner."""

    mod_id: str
    display_name: str
    source_path: Optional[Path] = None
    loader: ModLoader = ModLoader.UNKNOWN
    is_embedded: bool = False
    namespaces: List[str] = field(default_factory=list)


@dataclass
class ResolvedName:
    """Display name resolution result with explicit provenance."""

    display_name: str
    language: str  # "zh_cn", "en_us", "raw"
    source_kind: TranslationSourceKind
    source_detail: str  # e.g. "resourcepack:Modernity-GTNH-UI.zip", "mod:jei", "vanilla:34"

    @property
    def source_label(self) -> str:
        kind_map = {
            TranslationSourceKind.RESOURCE_PACK: "资源包",
            TranslationSourceKind.INSTANCE_RESOURCE: "实例语言资源",
            TranslationSourceKind.MOD_JAR: "模组 JAR",
            TranslationSourceKind.EMBEDDED_JAR: "内嵌 JAR",
            TranslationSourceKind.VANILLA_ASSET: "原版语言资源",
            TranslationSourceKind.RAW_ID: "原始标识回退",
        }
        lang_map = {
            "zh_cn": "中文",
            "zh_tw": "繁中",
            "en_us": "英文回退",
            "raw": "原始标识",
        }
        kind_str = kind_map.get(self.source_kind, self.source_kind.value)
        lang_str = lang_map.get(self.language, self.language)
        if self.source_detail:
            return f"{kind_str} ({lang_str}) · {self.source_detail}"
        return f"{kind_str} ({lang_str})"


@dataclass
class KeyBindingEntry:
    """A single keybind action entry within a Minecraft instance."""

    # Stable action identifier as stored in options.txt without the "key_" prefix
    # e.g. "key.forward", "key.jei.toggleOverlay"
    action_id: str
    # Raw value from options.txt before any user edits
    raw_value: str
    # Canonical parsed key spec (current value, may be edited in UI)
    key: KeySpec
    # Original key spec loaded from disk (for dirty tracking & revert)
    original_key: KeySpec
    # Whether the raw line included a Forge/NeoForge ":MODIFIER" suffix (e.g. ":NONE")
    had_modifier_suffix: bool = False
    # Mod attribution ("minecraft", mod_id, or "unknown")
    mod_id: str = "unknown"
    mod_name: str = "未知"
    # Resolved display name + provenance
    resolved_name: ResolvedName = field(
        default_factory=lambda: ResolvedName(
            display_name="",
            language="raw",
            source_kind=TranslationSourceKind.RAW_ID,
            source_detail="",
        )
    )
    # Whether this entry was newly added in memory (not yet present in options.txt on disk)
    is_new: bool = False

    @property
    def is_bound(self) -> bool:
        return not self.key.is_unbound

    @property
    def is_dirty(self) -> bool:
        return self.is_new or self.key != self.original_key

    @property
    def display_name(self) -> str:
        return self.resolved_name.display_name or self.action_id


@dataclass
class InstanceInfo:
    """Discovered Minecraft instance under a .minecraft root."""

    name: str
    minecraft_root: Path
    instance_dir: Path
    options_path: Path
    mc_version: str = "unknown"
    loader: ModLoader = ModLoader.UNKNOWN
    loader_version: str = ""
    key_format: KeyFormat = KeyFormat.MODERN_GLFW
    asset_index_id: Optional[str] = None
    version_json_path: Optional[Path] = None
    client_jar_path: Optional[Path] = None
    lang_code: str = "zh_cn"
    enabled_resource_packs: List[str] = field(default_factory=list)
    is_root_instance: bool = False

    @property
    def mods_dir(self) -> Path:
        return self.instance_dir / "mods"

    @property
    def resourcepacks_dir(self) -> Path:
        local = self.instance_dir / "resourcepacks"
        if local.is_dir():
            return local
        return self.minecraft_root / "resourcepacks"

    @property
    def loader_label(self) -> str:
        labels = {
            ModLoader.VANILLA: "Vanilla",
            ModLoader.FABRIC: "Fabric",
            ModLoader.NEOFORGE: "NeoForge",
            ModLoader.FORGE: "Forge",
            ModLoader.UNKNOWN: "未知",
        }
        base = labels.get(self.loader, self.loader.value)
        if self.loader_version:
            return f"{base} {self.loader_version}"
        return base


@dataclass
class LoadedInstance:
    """Full loaded state of an instance including parsed options, mods, and bindings."""

    info: InstanceInfo
    bindings: List[KeyBindingEntry] = field(default_factory=list)
    mods: Dict[str, ModInfo] = field(default_factory=dict)
    raw_options_lines: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def binding_map(self) -> Dict[str, KeyBindingEntry]:
        return {b.action_id: b for b in self.bindings}

    def dirty_bindings(self) -> List[KeyBindingEntry]:
        return [b for b in self.bindings if b.is_dirty]

    def conflicts(self) -> Dict[str, List[KeyBindingEntry]]:
        """Return mapping of combo_id -> list of bindings when >= 2 bound actions share a key."""
        groups: Dict[str, List[KeyBindingEntry]] = {}
        for entry in self.bindings:
            if not entry.is_bound:
                continue
            groups.setdefault(entry.key.combo_id, []).append(entry)
        return {k: v for k, v in groups.items() if len(v) > 1}


@dataclass
class KeyProfile:
    """Saved keybind profile (either global or scoped to a single mod)."""

    name: str
    scope: str  # "global" or "mod"
    mod_id: Optional[str] = None
    mod_name: Optional[str] = None
    bindings: Dict[str, KeySpec] = field(default_factory=dict)  # action_id -> KeySpec
    created_at: str = ""
    updated_at: str = ""
    source_instance: str = ""


@dataclass
class SyncItem:
    """Single action item in a modpack sync or profile apply preview."""

    action_id: str
    display_name: str
    mod_id: str
    mod_name: str
    source_key: KeySpec
    target_key: Optional[KeySpec]  # None if missing in target
    status: str  # "update", "unchanged", "missing_in_target"


@dataclass
class SyncPreview:
    """Preview of applying a profile or syncing from source instance to target instance."""

    source_name: str
    target_name: str
    updates: List[SyncItem] = field(default_factory=list)
    unchanged: List[SyncItem] = field(default_factory=list)
    missing_in_target: List[SyncItem] = field(default_factory=list)
