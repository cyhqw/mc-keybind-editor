from __future__ import annotations

from typing import List

from .i18n import (
    TranslationCatalog,
    load_enabled_resource_packs,
    load_instance_language_resources,
    load_vanilla_translations,
)
from .keycodes import is_forge_supported_for_version
from .mod_resolver import resolve_action_mod, scan_mods_and_translations
from .models import InstanceInfo, LoadedInstance, ModLoader
from .options_parser import parse_options_file


def load_instance(instance: InstanceInfo) -> LoadedInstance:
    """Load an instance's options.txt, mods, language resources, and resolve all keybindings."""
    warnings: List[str] = []

    if instance.loader == ModLoader.FORGE and not is_forge_supported_for_version(instance.mc_version):
        warnings.append(
            f"当前实例为 Forge {instance.mc_version}（计划范围支持 1.21 以下的 Forge），已按兼容模式读取。"
        )

    parsed = parse_options_file(instance.options_path, hint_format=instance.key_format)
    instance.key_format = parsed.detected_format
    instance.lang_code = parsed.lang_code
    instance.enabled_resource_packs = parsed.enabled_resource_packs

    # Build layered translation catalog from lowest priority -> highest priority:
    # 1. Vanilla assets & client JAR
    # 2. Mod JARs & embedded (JiJ) JARs
    # 3. Instance language resources (kubejs, openloader, resources, paxi)
    # 4. Enabled resource packs (in options.txt order)
    catalog = TranslationCatalog()
    load_vanilla_translations(instance, catalog)
    mods, namespace_to_mod = scan_mods_and_translations(instance, catalog)
    load_instance_language_resources(instance, catalog)
    load_enabled_resource_packs(instance, catalog)

    for entry in parsed.bindings:
        mod_id, mod_name = resolve_action_mod(entry.action_id, catalog, mods, namespace_to_mod)
        entry.mod_id = mod_id
        entry.mod_name = mod_name
        entry.resolved_name = catalog.resolve(entry.action_id)

    return LoadedInstance(
        info=instance,
        bindings=parsed.bindings,
        mods=mods,
        raw_options_lines=parsed.raw_lines,
        warnings=warnings,
    )
