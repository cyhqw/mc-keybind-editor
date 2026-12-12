from __future__ import annotations

import io
import json
import re
import tomllib
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .i18n import (
    TARGET_LANGS,
    TranslationCatalog,
    normalize_lang_stem,
    parse_lang_bytes,
)
from .models import InstanceInfo, ModInfo, ModLoader, TranslationSourceKind

# Built-in vanilla Minecraft key prefixes / known keys as a safety net when vanilla assets are missing
_VANILLA_KEY_PREFIXES = (
    "key.hotbar.",
    "key.spectator",
    "key.smoothCamera",
    "key.fullscreen",
    "key.screenshot",
    "key.togglePerspective",
    "key.advancements",
    "key.saveToolbarActivator",
    "key.loadToolbarActivator",
    "key.socialInteractions",
    "key.quickActions",
)

_VANILLA_EXACT_KEYS = {
    "key.attack",
    "key.use",
    "key.forward",
    "key.left",
    "key.back",
    "key.right",
    "key.jump",
    "key.sneak",
    "key.sprint",
    "key.drop",
    "key.inventory",
    "key.chat",
    "key.playerlist",
    "key.pickItem",
    "key.command",
    "key.swapOffhand",
    "key.streamStartStop",
    "key.streamPauseUnpause",
    "key.streamCommercial",
    "key.streamToggleMic",
}


def _extract_namespaces_from_zip(zf: zipfile.ZipFile) -> List[str]:
    namespaces: set[str] = set()
    for name in zf.namelist():
        if name.startswith("assets/"):
            parts = name.split("/")
            if len(parts) >= 3 and parts[1]:
                ns = parts[1].lower()
                if ns != "minecraft":
                    namespaces.add(ns)
    return sorted(namespaces)


def _parse_fabric_mod_json(raw: bytes, source_path: Optional[Path], is_embedded: bool) -> Tuple[Optional[ModInfo], List[str]]:
    """Parse fabric.mod.json -> (ModInfo, list of nested jar paths)."""
    try:
        data = json.loads(raw.decode("utf-8-sig", errors="replace"))
    except json.JSONDecodeError:
        return None, []
    if not isinstance(data, dict):
        return None, []
    mod_id = str(data.get("id", "")).strip()
    if not mod_id:
        return None, []
    display_name = str(data.get("name") or mod_id).strip()
    nested: List[str] = []
    jars = data.get("jars")
    if isinstance(jars, list):
        for item in jars:
            if isinstance(item, dict) and isinstance(item.get("file"), str):
                nested.append(item["file"])
    return (
        ModInfo(
            mod_id=mod_id,
            display_name=display_name,
            source_path=source_path,
            loader=ModLoader.FABRIC,
            is_embedded=is_embedded,
        ),
        nested,
    )


def _parse_mods_toml(
    raw: bytes,
    loader: ModLoader,
    source_path: Optional[Path],
    is_embedded: bool,
) -> List[ModInfo]:
    """Parse META-INF/neoforge.mods.toml or META-INF/mods.toml."""
    text = raw.decode("utf-8-sig", errors="replace")
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        # Fallback regex for occasionally malformed legacy mods.toml
        mod_ids = re.findall(r'modId\s*=\s*"([^"]+)"', text)
        names = re.findall(r'displayName\s*=\s*"([^"]+)"', text)
        mods: List[ModInfo] = []
        for idx, mid in enumerate(mod_ids):
            dname = names[idx] if idx < len(names) else mid
            mods.append(
                ModInfo(
                    mod_id=mid.strip(),
                    display_name=dname.strip(),
                    source_path=source_path,
                    loader=loader,
                    is_embedded=is_embedded,
                )
            )
        return mods

    mods_list = data.get("mods")
    if not isinstance(mods_list, list):
        return []
    result: List[ModInfo] = []
    for item in mods_list:
        if not isinstance(item, dict):
            continue
        mod_id = str(item.get("modId", "")).strip()
        if not mod_id:
            continue
        display_name = str(item.get("displayName") or mod_id).strip()
        result.append(
            ModInfo(
                mod_id=mod_id,
                display_name=display_name,
                source_path=source_path,
                loader=loader,
                is_embedded=is_embedded,
            )
        )
    return result


def _parse_mcmod_info(raw: bytes, source_path: Optional[Path], is_embedded: bool) -> List[ModInfo]:
    """Parse legacy 1.7.10 - 1.12.2 mcmod.info."""
    text = raw.decode("utf-8-sig", errors="replace")
    try:
        data = json.loads(text, strict=False)
    except json.JSONDecodeError:
        return []

    entries = []
    if isinstance(data, list):
        entries = data
    elif isinstance(data, dict):
        if isinstance(data.get("modList"), list):
            entries = data["modList"]
        elif isinstance(data.get("modlist"), list):
            entries = data["modlist"]

    result: List[ModInfo] = []
    for item in entries:
        if not isinstance(item, dict):
            continue
        mod_id = str(item.get("modid") or item.get("modId") or "").strip()
        if not mod_id:
            continue
        display_name = str(item.get("name") or mod_id).strip()
        result.append(
            ModInfo(
                mod_id=mod_id,
                display_name=display_name,
                source_path=source_path,
                loader=ModLoader.FORGE,
                is_embedded=is_embedded,
            )
        )
    return result


def _discover_embedded_jar_paths(zf: zipfile.ZipFile, fabric_nested: List[str]) -> List[str]:
    """Find embedded/JiJ JAR paths inside a mod JAR."""
    paths: set[str] = set(fabric_nested)
    names = set(zf.namelist())

    # Forge / NeoForge JarJar metadata
    if "META-INF/jarjar/metadata.json" in names:
        try:
            meta = json.loads(zf.read("META-INF/jarjar/metadata.json").decode("utf-8-sig", errors="replace"))
            if isinstance(meta, dict) and isinstance(meta.get("jars"), list):
                for j in meta["jars"]:
                    if isinstance(j, dict) and isinstance(j.get("path"), str):
                        paths.add(j["path"])
        except (OSError, json.JSONDecodeError, KeyError):
            pass

    # Convention paths for JiJ JARs
    for name in names:
        low = name.lower()
        if not low.endswith(".jar"):
            continue
        if low.startswith("meta-inf/jars/") or low.startswith("meta-inf/jarjar/"):
            paths.add(name)

    return sorted(p for p in paths if p in names)


def _inspect_jar(
    zf: zipfile.ZipFile,
    source_path: Optional[Path],
    source_label: str,
    catalog: TranslationCatalog,
    mods: Dict[str, ModInfo],
    namespace_to_mod: Dict[str, str],
    is_embedded: bool = False,
    depth: int = 0,
) -> None:
    """Inspect a mod JAR (and recursively its embedded JARs) for metadata & lang files."""
    if depth > 3:
        return

    names = set(zf.namelist())
    discovered_mods: List[ModInfo] = []
    fabric_nested: List[str] = []

    if "fabric.mod.json" in names:
        try:
            mod, fabric_nested = _parse_fabric_mod_json(zf.read("fabric.mod.json"), source_path, is_embedded)
            if mod:
                discovered_mods.append(mod)
        except (OSError, KeyError, zipfile.BadZipFile):
            pass

    if "META-INF/neoforge.mods.toml" in names:
        try:
            discovered_mods.extend(
                _parse_mods_toml(
                    zf.read("META-INF/neoforge.mods.toml"),
                    ModLoader.NEOFORGE,
                    source_path,
                    is_embedded,
                )
            )
        except (OSError, KeyError, zipfile.BadZipFile):
            pass
    elif "META-INF/mods.toml" in names:
        try:
            discovered_mods.extend(
                _parse_mods_toml(
                    zf.read("META-INF/mods.toml"),
                    ModLoader.FORGE,
                    source_path,
                    is_embedded,
                )
            )
        except (OSError, KeyError, zipfile.BadZipFile):
            pass

    if "mcmod.info" in names and not discovered_mods:
        try:
            discovered_mods.extend(_parse_mcmod_info(zf.read("mcmod.info"), source_path, is_embedded))
        except (OSError, KeyError, zipfile.BadZipFile):
            pass

    namespaces = _extract_namespaces_from_zip(zf)

    # Register discovered mods
    primary_mod_id: Optional[str] = None
    if discovered_mods:
        primary_mod_id = discovered_mods[0].mod_id
        for m in discovered_mods:
            m.namespaces = list(sorted(set(m.namespaces) | set(namespaces)))
            if m.mod_id not in mods or (mods[m.mod_id].is_embedded and not m.is_embedded):
                mods[m.mod_id] = m
            namespace_to_mod.setdefault(m.mod_id.lower(), m.mod_id)
        for ns in namespaces:
            # Prefer exact match mod_id == ns if multiple mods in one jar
            matched = next((m.mod_id for m in discovered_mods if m.mod_id.lower() == ns), primary_mod_id)
            if matched:
                namespace_to_mod.setdefault(ns, matched)
    elif len(namespaces) == 1:
        # Legacy 1.7.10 JAR without mcmod.info: use namespace as fallback mod_id
        ns = namespaces[0]
        primary_mod_id = ns
        mods.setdefault(
            ns,
            ModInfo(
                mod_id=ns,
                display_name=ns,
                source_path=source_path,
                loader=ModLoader.UNKNOWN,
                is_embedded=is_embedded,
                namespaces=[ns],
            ),
        )
        namespace_to_mod.setdefault(ns, ns)

    # Load language files from this JAR
    source_kind = TranslationSourceKind.EMBEDDED_JAR if is_embedded else TranslationSourceKind.MOD_JAR
    detail = primary_mod_id or source_label
    for name in zf.namelist():
        low = name.lower()
        if not low.startswith("assets/"):
            continue
        parts = name.split("/")
        if len(parts) < 4 or parts[2].lower() != "lang":
            continue
        filename = parts[-1]
        if not filename or Path(filename).suffix.lower() not in (".json", ".lang", ".properties"):
            continue
        lang = normalize_lang_stem(filename)
        if lang not in TARGET_LANGS:
            continue
        ns = parts[1].lower()
        owner_mod = namespace_to_mod.get(ns) or primary_mod_id
        if ns == "minecraft":
            owner_mod = primary_mod_id or "minecraft"
        try:
            raw = zf.read(name)
        except (OSError, KeyError, zipfile.BadZipFile):
            continue
        entries = parse_lang_bytes(filename, raw)
        catalog.add_entries(
            lang=lang,
            entries=entries,
            source_kind=source_kind,
            source_detail=detail,
            overwrite=not is_embedded,
            namespace=ns,
            mod_id=owner_mod,
        )

    # Recurse into embedded / JiJ JARs
    for nested_path in _discover_embedded_jar_paths(zf, fabric_nested):
        try:
            nested_bytes = zf.read(nested_path)
            with zipfile.ZipFile(io.BytesIO(nested_bytes), "r") as nested_zf:
                _inspect_jar(
                    zf=nested_zf,
                    source_path=source_path,
                    source_label=f"{source_label}!/{Path(nested_path).name}",
                    catalog=catalog,
                    mods=mods,
                    namespace_to_mod=namespace_to_mod,
                    is_embedded=True,
                    depth=depth + 1,
                )
        except (OSError, KeyError, zipfile.BadZipFile):
            continue


def scan_mods_and_translations(
    instance: InstanceInfo, catalog: TranslationCatalog
) -> Tuple[Dict[str, ModInfo], Dict[str, str]]:
    """Scan instance mods/ directory (including JiJ JARs) and populate catalog & mod registry."""
    mods: Dict[str, ModInfo] = {
        "minecraft": ModInfo(
            mod_id="minecraft",
            display_name="Minecraft 原版",
            loader=ModLoader.VANILLA,
            namespaces=["minecraft"],
        )
    }
    namespace_to_mod: Dict[str, str] = {"minecraft": "minecraft"}

    mods_dir = instance.mods_dir
    if not mods_dir.is_dir():
        return mods, namespace_to_mod

    jar_files = sorted(
        (p for p in mods_dir.iterdir() if p.is_file() and p.suffix.lower() == ".jar"),
        key=lambda p: p.name.lower(),
    )

    for jar_path in jar_files:
        try:
            with zipfile.ZipFile(jar_path, "r") as zf:
                _inspect_jar(
                    zf=zf,
                    source_path=jar_path,
                    source_label=jar_path.name,
                    catalog=catalog,
                    mods=mods,
                    namespace_to_mod=namespace_to_mod,
                    is_embedded=False,
                    depth=0,
                )
        except (OSError, zipfile.BadZipFile):
            continue

    return mods, namespace_to_mod


def resolve_action_mod(
    action_id: str,
    catalog: TranslationCatalog,
    mods: Dict[str, ModInfo],
    namespace_to_mod: Dict[str, str],
) -> Tuple[str, str]:
    """Identify (mod_id, mod_display_name) for an action_id, or ('unknown', '未知')."""
    # 1) Vanilla check
    if action_id in catalog.vanilla_keys or action_id in _VANILLA_EXACT_KEYS:
        return "minecraft", mods["minecraft"].display_name
    if any(action_id.startswith(p) for p in _VANILLA_KEY_PREFIXES):
        return "minecraft", mods["minecraft"].display_name

    # 2) Direct mod attribution from mod / embedded JAR language files
    mod_id = catalog.key_to_mod.get(action_id)
    if mod_id and mod_id in mods:
        return mod_id, mods[mod_id].display_name

    # 3) Namespace attribution from any lang file (e.g. resourcepack or instance resource)
    ns = catalog.key_to_namespace.get(action_id)
    if ns:
        mapped = namespace_to_mod.get(ns)
        if mapped and mapped in mods:
            return mapped, mods[mapped].display_name

    # 4) Token heuristics from action_id matched ONLY against known discovered mods/namespaces
    # e.g. "key.jei.toggleOverlay", "jei.key.recipe", "key.curios.open.gui", "key.create:rotate"
    low = action_id.lower()
    tokens = [t for t in re.split(r"[.:/_-]+", low) if t and t not in ("key", "keys", "keybind", "binding", "category")]
    for token in tokens[:3]:
        if token in namespace_to_mod:
            mid = namespace_to_mod[token]
            if mid in mods:
                return mid, mods[mid].display_name
        if token in mods:
            return token, mods[token].display_name

    return "unknown", "未知"
