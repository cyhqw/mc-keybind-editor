from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mc_keybind_editor.core.models import KeyFormat, ModLoader, TranslationSourceKind
from mc_keybind_editor.core.scanner import scan_minecraft_root
from mc_keybind_editor.core.service import load_instance
from tests.fixtures import build_synthetic_minecraft


class TestScannerAndI18n(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.mc_root = build_synthetic_minecraft(Path(self._tmp.name) / ".minecraft")
        self.instances = {inst.name: inst for inst in scan_minecraft_root(self.mc_root)}

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_instance_discovery_versions_and_loaders(self) -> None:
        self.assertIn("1.7.10-Forge_10.13.4.1614", self.instances)
        self.assertIn("1.20.1-Forge_47.4.29", self.instances)
        self.assertIn("1.21.1-Fabric", self.instances)
        self.assertIn("26.3-NeoForge_26.3.0.118", self.instances)

        i17 = self.instances["1.7.10-Forge_10.13.4.1614"]
        self.assertEqual(i17.mc_version, "1.7.10")
        self.assertEqual(i17.loader, ModLoader.FORGE)
        self.assertEqual(i17.key_format, KeyFormat.LEGACY_LWJGL2)

        i21 = self.instances["1.21.1-Fabric"]
        self.assertEqual(i21.mc_version, "1.21.1")
        self.assertEqual(i21.loader, ModLoader.FABRIC)
        self.assertEqual(i21.key_format, KeyFormat.MODERN_GLFW)

        i26 = self.instances["26.3-NeoForge_26.3.0.118"]
        self.assertEqual(i26.mc_version, "26.3")
        self.assertEqual(i26.loader, ModLoader.NEOFORGE)
        self.assertEqual(i26.key_format, KeyFormat.MODERN_GLFW)

    def test_1_7_10_legacy_lang_and_attribution(self) -> None:
        loaded = load_instance(self.instances["1.7.10-Forge_10.13.4.1614"])
        by_id = loaded.binding_map()

        # Vanilla zh_CN.lang
        self.assertEqual(by_id["key.forward"].display_name, "前进")
        self.assertEqual(by_id["key.forward"].mod_id, "minecraft")
        self.assertEqual(by_id["key.forward"].resolved_name.source_kind, TranslationSourceKind.VANILLA_ASSET)

        # Vanilla en_US.lang fallback when zh_CN missing
        self.assertEqual(by_id["key.drop"].display_name, "Drop Item")
        self.assertEqual(by_id["key.drop"].resolved_name.language, "en_us")
        self.assertFalse(by_id["key.drop"].is_bound)

        # Mod mcmod.info + .lang
        self.assertEqual(by_id["key.nei.recipe"].display_name, "查看合成配方")
        self.assertEqual(by_id["key.nei.recipe"].mod_id, "nei")
        self.assertEqual(by_id["key.nei.recipe"].mod_name, "NotEnoughItems")

        # Unknown mod + raw fallback
        self.assertEqual(by_id["key.mystery.unbound"].display_name, "key.mystery.unbound")
        self.assertEqual(by_id["key.mystery.unbound"].mod_id, "unknown")
        self.assertEqual(by_id["key.mystery.unbound"].mod_name, "未知")
        self.assertEqual(by_id["key.mystery.unbound"].resolved_name.source_kind, TranslationSourceKind.RAW_ID)

    def test_1_20_1_resourcepack_jij_properties_and_fallbacks(self) -> None:
        loaded = load_instance(self.instances["1.20.1-Forge_47.4.29"])
        by_id = loaded.binding_map()

        # Resource pack overrides mod zh_cn.json
        jei_entry = by_id["key.jei.toggleOverlay"]
        self.assertEqual(jei_entry.display_name, "资源包覆盖：切换物品栏")
        self.assertEqual(jei_entry.resolved_name.source_kind, TranslationSourceKind.RESOURCE_PACK)
        self.assertEqual(jei_entry.mod_id, "jei")

        # Embedded JiJ JAR
        emb = by_id["key.embedded.ping"]
        self.assertEqual(emb.display_name, "内嵌模组标记")
        self.assertEqual(emb.resolved_name.source_kind, TranslationSourceKind.EMBEDDED_JAR)
        self.assertEqual(emb.mod_id, "embeddedping")

        # .properties with unicode escapes
        props = by_id["key.props.action"]
        self.assertEqual(props.display_name, "属性文件动作")
        self.assertFalse(props.is_bound)

        # English fallback
        eng = by_id["key.only.english"]
        self.assertEqual(eng.display_name, "English Only Action")
        self.assertEqual(eng.resolved_name.language, "en_us")

        # Raw ID fallback
        raw = by_id["key.raw.fallback"]
        self.assertEqual(raw.display_name, "key.raw.fallback")
        self.assertEqual(raw.resolved_name.language, "raw")

    def test_1_21_1_fabric_nested_and_instance_resources(self) -> None:
        loaded = load_instance(self.instances["1.21.1-Fabric"])
        by_id = loaded.binding_map()

        # Instance language resource (kubejs/assets)
        kube = by_id["key.kube.menu"]
        self.assertEqual(kube.display_name, "实例自定义菜单")
        self.assertEqual(kube.resolved_name.source_kind, TranslationSourceKind.INSTANCE_RESOURCE)

        # Fabric nested jar
        zoom = by_id["key.fabriclib.zoom"]
        self.assertEqual(zoom.display_name, "镜头缩放")
        self.assertEqual(zoom.mod_id, "fabriclib")
        self.assertEqual(zoom.resolved_name.source_kind, TranslationSourceKind.EMBEDDED_JAR)

    def test_26_3_neoforge_modern_format(self) -> None:
        loaded = load_instance(self.instances["26.3-NeoForge_26.3.0.118"])
        by_id = loaded.binding_map()
        self.assertEqual(by_id["key.neomod.dash"].display_name, "疾速冲刺")
        self.assertEqual(by_id["key.neomod.dash"].mod_id, "neomod")
        self.assertEqual(by_id["key.neomod.dash"].mod_name, "Neo Dash Mod")
        self.assertEqual(by_id["key.sprint"].display_name, "疾跑")
        self.assertEqual(by_id["key.sprint"].mod_id, "minecraft")


if __name__ == "__main__":
    unittest.main()
