from __future__ import annotations

import io
import json
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from .models import InstanceInfo, ResolvedName, TranslationSourceKind

_UNICODE_ESCAPE_RE = re.compile(r"\\u([0-9a-fA-F]{4})")

LANG_ALIASES: Dict[str, str] = {
    "zh_cn": "zh_cn",
    "zh-cn": "zh_cn",
    "zh_hans": "zh_cn",
    "zh_tw": "zh_tw",
    "zh-tw": "zh_tw",
    "zh_hk": "zh_tw",
    "en_us": "en_us",
    "en-us": "en_us",
    "en_gb": "en_us",
}

TARGET_LANGS = {"zh_cn", "zh_tw", "en_us"}


def normalize_lang_stem(filename: str) -> Optional[str]:
    """Normalize a language filename like 'zh_CN.lang' or 'en_us.json' to canonical lang code."""
    stem = Path(filename).stem.lower()
    return LANG_ALIASES.get(stem)


def parse_lang_bytes(filename: str, raw_bytes: bytes) -> Dict[str, str]:
    """Parse .json, .lang, or .properties language file bytes into {key: value}."""
    suffix = Path(filename).suffix.lower()
    text = raw_bytes.decode("utf-8-sig", errors="replace")

    if suffix == ".json":
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                return {str(k): str(v) for k, v in data.items() if isinstance(v, (str, int, float))}
        except json.JSONDecodeError:
            return {}
        return {}

    if suffix in (".lang", ".properties"):
        result: Dict[str, str] = {}
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or stripped.startswith("!"):
                continue
            if "=" in line:
                k, v = line.split("=", 1)
            elif suffix == ".properties" and ":" in line:
                k, v = line.split(":", 1)
            else:
                continue
            key = k.strip()
            val = v.strip()
            if suffix == ".properties" and "\\u" in val:
                val = _UNICODE_ESCAPE_RE.sub(lambda m: chr(int(m.group(1), 16)), val)
            if key:
                result[key] = val
        return result

    return {}


@dataclass
class TranslationHit:
    value: str
    language: str
    source_kind: TranslationSourceKind
    source_detail: str


@dataclass
class TranslationCatalog:
    """Layered translation catalog keeping highest-priority translation per (lang, key)."""

    # lang ("zh_cn", "zh_tw", "en_us") -> {key: TranslationHit}
    layers: Dict[str, Dict[str, TranslationHit]] = field(
        default_factory=lambda: {"zh_cn": {}, "zh_tw": {}, "en_us": {}}
    )
    # Track vanilla keys discovered from vanilla assets/jar
    vanilla_keys: set[str] = field(default_factory=set)
    # Track key -> (mod_id, is_embedded) from mod & embedded JAR lang files
    key_to_mod: Dict[str, str] = field(default_factory=dict)
    # Track key -> namespace from assets/<namespace>/lang/*
    key_to_namespace: Dict[str, str] = field(default_factory=dict)

    def add_entries(
        self,
        lang: str,
        entries: Dict[str, str],
        source_kind: TranslationSourceKind,
        source_detail: str,
        overwrite: bool = True,
        namespace: Optional[str] = None,
        mod_id: Optional[str] = None,
    ) -> None:
        bucket = self.layers.setdefault(lang, {})
        for k, v in entries.items():
            if not k:
                continue
            if overwrite or k not in bucket:
                bucket[k] = TranslationHit(
                    value=v,
                    language=lang,
                    source_kind=source_kind,
                    source_detail=source_detail,
                )
            if source_kind == TranslationSourceKind.VANILLA_ASSET:
                self.vanilla_keys.add(k)
            if namespace and k not in self.key_to_namespace:
                self.key_to_namespace[k] = namespace
            if mod_id and k not in self.key_to_mod:
                self.key_to_mod[k] = mod_id

    def resolve(self, action_id: str) -> ResolvedName:
        """Resolve action display name: zh_cn -> zh_tw -> en_us -> raw action_id."""
        for lang in ("zh_cn", "zh_tw", "en_us"):
            hit = self.layers.get(lang, {}).get(action_id)
            if hit is not None and hit.value.strip():
                return ResolvedName(
                    display_name=hit.value,
                    language=hit.language,
                    source_kind=hit.source_kind,
                    source_detail=hit.source_detail,
                )
        return ResolvedName(
            display_name=action_id,
            language="raw",
            source_kind=TranslationSourceKind.RAW_ID,
            source_detail="",
        )


def _iter_zip_lang_files(
    zf: zipfile.ZipFile,
) -> Iterable[Tuple[str, str, str, bytes]]:
    """Yield (namespace, canonical_lang, filename, raw_bytes) from a ZIP/JAR."""
    for name in zf.namelist():
        low = name.lower()
        if not low.startswith("assets/"):
            continue
        parts = name.split("/")
        # assets/<namespace>/lang/<file>
        if len(parts) < 4 or parts[2].lower() != "lang":
            continue
        filename = parts[-1]
        if not filename or Path(filename).suffix.lower() not in (".json", ".lang", ".properties"):
            continue
        lang = normalize_lang_stem(filename)
        if lang not in TARGET_LANGS:
            continue
        namespace = parts[1].lower()
        try:
            raw = zf.read(name)
        except (OSError, KeyError, zipfile.BadZipFile):
            continue
        yield namespace, lang, filename, raw


def load_vanilla_translations(
    instance: InstanceInfo, catalog: TranslationCatalog
) -> None:
    """Load vanilla language files from .minecraft/assets/indexes & client JAR."""
    # 1) Client JAR (contains vanilla en_us.json / en_US.lang and sometimes others)
    if instance.client_jar_path and instance.client_jar_path.is_file():
        try:
            with zipfile.ZipFile(instance.client_jar_path, "r") as zf:
                for ns, lang, fname, raw in _iter_zip_lang_files(zf):
                    if ns != "minecraft":
                        continue
                    entries = parse_lang_bytes(fname, raw)
                    catalog.add_entries(
                        lang=lang,
                        entries=entries,
                        source_kind=TranslationSourceKind.VANILLA_ASSET,
                        source_detail=f"client.jar:{instance.client_jar_path.name}",
                        overwrite=True,
                        namespace="minecraft",
                        mod_id="minecraft",
                    )
        except (OSError, zipfile.BadZipFile):
            pass

    # 2) Asset Index (.minecraft/assets/indexes/<id>.json -> objects/<h[:2]>/<h>)
    if not instance.asset_index_id:
        return
    index_path = instance.minecraft_root / "assets" / "indexes" / f"{instance.asset_index_id}.json"
    objects_dir = instance.minecraft_root / "assets" / "objects"
    if not index_path.is_file() or not objects_dir.is_dir():
        return

    try:
        index_data = json.loads(index_path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError):
        return

    objects = index_data.get("objects")
    if not isinstance(objects, dict):
        return

    for asset_key, meta in objects.items():
        if not isinstance(meta, dict):
            continue
        low_key = str(asset_key).lower()
        if not low_key.startswith("minecraft/lang/"):
            continue
        filename = Path(asset_key).name
        if Path(filename).suffix.lower() not in (".json", ".lang", ".properties"):
            continue
        lang = normalize_lang_stem(filename)
        if lang not in TARGET_LANGS:
            continue
        file_hash = str(meta.get("hash", ""))
        if len(file_hash) < 2:
            continue
        obj_path = objects_dir / file_hash[:2] / file_hash
        if not obj_path.is_file():
            continue
        try:
            raw = obj_path.read_bytes()
        except OSError:
            continue
        entries = parse_lang_bytes(filename, raw)
        catalog.add_entries(
            lang=lang,
            entries=entries,
            source_kind=TranslationSourceKind.VANILLA_ASSET,
            source_detail=f"index:{instance.asset_index_id}",
            overwrite=True,
            namespace="minecraft",
            mod_id="minecraft",
        )


def _load_lang_dir(
    assets_root: Path,
    catalog: TranslationCatalog,
    source_kind: TranslationSourceKind,
    source_detail: str,
) -> None:
    """Load assets/<namespace>/lang/*.{json,lang,properties} from a directory."""
    if not assets_root.is_dir():
        return
    for ns_dir in sorted(assets_root.iterdir()):
        if not ns_dir.is_dir():
            continue
        lang_dir = ns_dir / "lang"
        if not lang_dir.is_dir():
            continue
        namespace = ns_dir.name.lower()
        for lang_file in sorted(lang_dir.iterdir()):
            if not lang_file.is_file():
                continue
            if lang_file.suffix.lower() not in (".json", ".lang", ".properties"):
                continue
            lang = normalize_lang_stem(lang_file.name)
            if lang not in TARGET_LANGS:
                continue
            try:
                raw = lang_file.read_bytes()
            except OSError:
                continue
            entries = parse_lang_bytes(lang_file.name, raw)
            catalog.add_entries(
                lang=lang,
                entries=entries,
                source_kind=source_kind,
                source_detail=source_detail,
                overwrite=True,
                namespace=namespace,
            )


def load_instance_language_resources(
    instance: InstanceInfo, catalog: TranslationCatalog
) -> None:
    """Load instance-level language resources (kubejs, openloader, resources, paxi, etc.)."""
    inst = instance.instance_dir
    candidate_assets_dirs: List[Tuple[Path, str]] = [
        (inst / "assets", "instance:assets"),
        (inst / "kubejs" / "assets", "instance:kubejs"),
        (inst / "resources", "instance:resources"),
    ]

    # Direct <instance>/resources/<namespace>/lang or <instance>/resources/assets/<namespace>/lang
    if (inst / "resources" / "assets").is_dir():
        candidate_assets_dirs.append((inst / "resources" / "assets", "instance:resources"))

    # OpenLoader / Paxi resource packs inside instance
    for sub_rel, label in (
        ("openloader/resources", "openloader"),
        ("config/openloader/resources", "openloader"),
        ("config/paxi/resourcepacks", "paxi"),
    ):
        sub_dir = inst / sub_rel
        if sub_dir.is_dir():
            for child in sorted(sub_dir.iterdir()):
                if child.is_dir():
                    if (child / "assets").is_dir():
                        candidate_assets_dirs.append((child / "assets", f"{label}:{child.name}"))
                elif child.is_file() and child.suffix.lower() == ".zip":
                    _load_zip_pack(
                        child,
                        catalog,
                        TranslationSourceKind.INSTANCE_RESOURCE,
                        f"{label}:{child.name}",
                    )

    for assets_dir, detail in candidate_assets_dirs:
        _load_lang_dir(assets_dir, catalog, TranslationSourceKind.INSTANCE_RESOURCE, detail)


def _load_zip_pack(
    zip_path: Path,
    catalog: TranslationCatalog,
    source_kind: TranslationSourceKind,
    source_detail: str,
) -> None:
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            for ns, lang, fname, raw in _iter_zip_lang_files(zf):
                entries = parse_lang_bytes(fname, raw)
                catalog.add_entries(
                    lang=lang,
                    entries=entries,
                    source_kind=source_kind,
                    source_detail=source_detail,
                    overwrite=True,
                    namespace=ns,
                )
    except (OSError, zipfile.BadZipFile):
        pass


def load_enabled_resource_packs(
    instance: InstanceInfo, catalog: TranslationCatalog
) -> None:
    """Load language files from resource packs enabled in options.txt (in MC priority order)."""
    if not instance.enabled_resource_packs:
        return

    rp_dirs = [instance.instance_dir / "resourcepacks"]
    root_rp = instance.minecraft_root / "resourcepacks"
    if root_rp != rp_dirs[0]:
        rp_dirs.append(root_rp)

    # In Minecraft options.txt, later entries in resourcePacks override earlier ones.
    for pack_entry in instance.enabled_resource_packs:
        if pack_entry in ("vanilla", "fabric", "mod_resources", "programer_art", "high_contrast"):
            continue
        pack_name = pack_entry.removeprefix("file/")
        for rp_dir in rp_dirs:
            candidate = rp_dir / pack_name
            if candidate.is_file() and candidate.suffix.lower() in (".zip", ".jar"):
                _load_zip_pack(
                    candidate,
                    catalog,
                    TranslationSourceKind.RESOURCE_PACK,
                    pack_name,
                )
                break
            elif candidate.is_dir():
                _load_lang_dir(
                    candidate / "assets",
                    catalog,
                    TranslationSourceKind.RESOURCE_PACK,
                    pack_name,
                )
                break


def load_lang_from_jar_bytes(
    jar_bytes: bytes,
    catalog: TranslationCatalog,
    source_kind: TranslationSourceKind,
    source_detail: str,
    mod_id: Optional[str] = None,
) -> List[str]:
    """Load language files from an in-memory JAR (used for embedded/JiJ JARs). Returns namespaces found."""
    namespaces: set[str] = set()
    try:
        with zipfile.ZipFile(io.BytesIO(jar_bytes), "r") as zf:
            for ns, lang, fname, raw in _iter_zip_lang_files(zf):
                namespaces.add(ns)
                entries = parse_lang_bytes(fname, raw)
                catalog.add_entries(
                    lang=lang,
                    entries=entries,
                    source_kind=source_kind,
                    source_detail=source_detail,
                    overwrite=True,
                    namespace=ns,
                    mod_id=mod_id,
                )
    except (OSError, zipfile.BadZipFile):
        pass
    return sorted(namespaces)
