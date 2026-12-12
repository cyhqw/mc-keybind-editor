from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .keycodes import detect_key_format_for_version, parse_mc_version
from .models import InstanceInfo, ModLoader

_NON_VERSION_JSON_NAMES = {
    "usercache.json",
    "usernamecache.json",
    "realms_persistence.json",
    "debug-profile.json",
    "sjmclcfg.json",
    "irisUpdateInfo.json",
    "patchouli_data.json",
    "ponders_watched_azimuth.json",
    "launcher_profiles.json",
}

_MC_VER_PATTERN = re.compile(r"\b(1\.\d+(?:\.\d+)?|2[5-9]\.\d+(?:\.\d+)?)\b")


def _is_version_json_data(data: Any) -> bool:
    if not isinstance(data, dict):
        return False
    return any(
        k in data
        for k in ("libraries", "mainClass", "inheritsFrom", "patches", "assetIndex", "minecraftArguments", "arguments")
    )


def _find_version_json(version_dir: Path) -> Optional[Path]:
    """Locate the primary Minecraft version metadata JSON in a versions/<name> directory."""
    exact = version_dir / f"{version_dir.name}.json"
    if exact.is_file():
        return exact

    candidates: List[Path] = []
    for p in sorted(version_dir.glob("*.json")):
        if p.name in _NON_VERSION_JSON_NAMES:
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        except (OSError, json.JSONDecodeError):
            continue
        if _is_version_json_data(data):
            candidates.append(p)

    if not candidates:
        return None
    # Prefer the JSON whose stem is closest to folder name or has highest modification time
    folder_lower = version_dir.name.lower()
    for c in candidates:
        if c.stem.lower() in folder_lower or folder_lower in c.stem.lower():
            return c
    return candidates[0]


def _extract_version_and_loader_from_json(
    data: Dict[str, Any], folder_name: str
) -> Tuple[str, ModLoader, str, Optional[str]]:
    """Extract (mc_version, loader, loader_version, asset_index_id) from version JSON."""
    mc_version = ""
    loader = ModLoader.VANILLA
    loader_version = ""
    asset_index_id: Optional[str] = None

    # Asset index
    asset_index = data.get("assetIndex")
    if isinstance(asset_index, dict) and asset_index.get("id"):
        asset_index_id = str(asset_index["id"])
    elif data.get("assets"):
        asset_index_id = str(data["assets"])

    # 1) HMCL / MultiMC style patches array
    patches = data.get("patches")
    if isinstance(patches, list):
        for patch in patches:
            if not isinstance(patch, dict):
                continue
            pid = str(patch.get("id", "")).lower()
            pver = str(patch.get("version", ""))
            if pid == "game" and pver:
                mc_version = pver
            elif pid == "fabric":
                loader = ModLoader.FABRIC
                loader_version = pver
            elif pid == "neoforge":
                loader = ModLoader.NEOFORGE
                loader_version = pver
            elif pid == "forge":
                loader = ModLoader.FORGE
                loader_version = pver

    # 2) Official / Prism / PCL inheritsFrom or clientVersion
    if not mc_version:
        for key in ("clientVersion", "inheritsFrom"):
            val = data.get(key)
            if isinstance(val, str) and parse_mc_version(val):
                m = _MC_VER_PATTERN.search(val)
                if m:
                    mc_version = m.group(1)
                    break

    # 3) Inspect libraries & mainClass for loader detection (and version clues)
    libraries = data.get("libraries") or []
    lib_names: List[str] = []
    if isinstance(libraries, list):
        for lib in libraries:
            if isinstance(lib, dict) and isinstance(lib.get("name"), str):
                lib_names.append(lib["name"])

    main_class = str(data.get("mainClass", ""))

    if loader == ModLoader.VANILLA:
        for name in lib_names:
            low = name.lower()
            if "net.fabricmc:fabric-loader:" in low:
                loader = ModLoader.FABRIC
                loader_version = name.split(":")[-1]
                break
            if "net.neoforged:neoforge:" in low or "net.neoforged.fancymodloader:" in low:
                loader = ModLoader.NEOFORGE
                if "net.neoforged:neoforge:" in low:
                    loader_version = name.split(":")[-1]
                break
            if "net.minecraftforge:forge:" in low or "net.minecraftforge:fmlloader:" in low:
                loader = ModLoader.FORGE
                ver_part = name.split(":")[-1]
                if "-" in ver_part:
                    parts = ver_part.split("-", 1)
                    if not mc_version and parse_mc_version(parts[0]):
                        mc_version = parts[0]
                    loader_version = parts[1]
                else:
                    loader_version = ver_part
                break

    if loader == ModLoader.VANILLA:
        low_mc = main_class.lower()
        if "fabricmc" in low_mc:
            loader = ModLoader.FABRIC
        elif "neoforged" in low_mc:
            loader = ModLoader.NEOFORGE
        elif "minecraftforge" in low_mc or "cpw.mods.fml" in low_mc or "modlauncher" in low_mc:
            # Check arguments for neoforge vs forge
            args_str = json.dumps(data.get("arguments", ""), ensure_ascii=False).lower()
            if "neoforge" in args_str:
                loader = ModLoader.NEOFORGE
            else:
                loader = ModLoader.FORGE

    # 4) Fallback MC version from libraries (e.g. fabric-intermediary or forge artifact), json id, or folder name
    if not mc_version:
        for name in lib_names:
            low = name.lower()
            if "net.fabricmc:intermediary:" in low:
                mc_version = name.split(":")[-1]
                break
    if not mc_version:
        for candidate in (str(data.get("id", "")), folder_name):
            m = _MC_VER_PATTERN.search(candidate)
            if m:
                mc_version = m.group(1)
                break
    if not mc_version and asset_index_id:
        # Map known asset index IDs when version string wasn't in folder name (e.g. GTNH, FO)
        if asset_index_id == "1.7.10":
            mc_version = "1.7.10"
        elif parse_mc_version(asset_index_id):
            mc_version = asset_index_id
        elif asset_index_id.isdigit():
            idx_num = int(asset_index_id)
            if idx_num >= 30:
                mc_version = "26.x"
            elif idx_num >= 17:
                mc_version = "1.21.x"
            elif idx_num >= 5:
                mc_version = "1.20.x"

    # Also detect loader from folder name if still vanilla and folder strongly indicates it
    if loader == ModLoader.VANILLA:
        low_name = f"{data.get('id', '')} {folder_name}".lower()
        if "neoforge" in low_name:
            loader = ModLoader.NEOFORGE
        elif "fabric" in low_name:
            loader = ModLoader.FABRIC
        elif "forge" in low_name:
            loader = ModLoader.FORGE

    return (mc_version or "unknown"), loader, loader_version, asset_index_id


def _find_client_jar(version_dir: Path, version_json_path: Optional[Path]) -> Optional[Path]:
    if version_json_path is not None:
        sibling = version_json_path.with_suffix(".jar")
        if sibling.is_file():
            return sibling
    exact = version_dir / f"{version_dir.name}.jar"
    if exact.is_file():
        return exact
    jars = sorted(version_dir.glob("*.jar"))
    return jars[0] if jars else None


def scan_minecraft_root(minecraft_root: Path) -> List[InstanceInfo]:
    """Scan a .minecraft root directory and discover all instances containing options.txt."""
    root = Path(minecraft_root).resolve()
    if not root.is_dir():
        return []

    instances: List[InstanceInfo] = []

    # 1) Version-isolated instances under .minecraft/versions/<name>/options.txt
    versions_dir = root / "versions"
    if versions_dir.is_dir():
        for entry in sorted(versions_dir.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_dir():
                continue
            options_path = entry / "options.txt"
            if not options_path.is_file():
                continue

            vjson = _find_version_json(entry)
            mc_version = "unknown"
            loader = ModLoader.UNKNOWN
            loader_version = ""
            asset_index_id: Optional[str] = None

            if vjson is not None:
                try:
                    data = json.loads(vjson.read_text(encoding="utf-8", errors="replace"))
                    mc_version, loader, loader_version, asset_index_id = (
                        _extract_version_and_loader_from_json(data, entry.name)
                    )
                except (OSError, json.JSONDecodeError):
                    pass

            if mc_version == "unknown":
                m = _MC_VER_PATTERN.search(entry.name)
                if m:
                    mc_version = m.group(1)

            client_jar = _find_client_jar(entry, vjson)
            key_format = detect_key_format_for_version(mc_version)

            instances.append(
                InstanceInfo(
                    name=entry.name,
                    minecraft_root=root,
                    instance_dir=entry,
                    options_path=options_path,
                    mc_version=mc_version,
                    loader=loader,
                    loader_version=loader_version,
                    key_format=key_format,
                    asset_index_id=asset_index_id,
                    version_json_path=vjson,
                    client_jar_path=client_jar,
                    is_root_instance=False,
                )
            )

    # 2) Root .minecraft/options.txt (non-isolated launcher instance)
    root_options = root / "options.txt"
    if root_options.is_file():
        instances.append(
            InstanceInfo(
                name=f"{root.name} (根目录实例)",
                minecraft_root=root,
                instance_dir=root,
                options_path=root_options,
                mc_version="unknown",
                loader=ModLoader.UNKNOWN,
                loader_version="",
                key_format=detect_key_format_for_version("unknown"),
                is_root_instance=True,
            )
        )

    return instances
