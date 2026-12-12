from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mc_keybind_editor.core.models import KeyFormat, KeySpec, UNBOUND_KEY
from mc_keybind_editor.core.options_parser import parse_options_text, render_options_text


class TestOptionsParser(unittest.TestCase):
    def test_legacy_lossless_roundtrip(self) -> None:
        raw = (
            "fov:0.15\n"
            "lang:zh_CN\n"
            "key_key.attack:-100\n"
            "key_key.forward:17\n"
            "key_key.drop:0\n"
            "soundCategory_master:0.8\n"
        )
        parsed = parse_options_text(raw, hint_format=KeyFormat.LEGACY_LWJGL2)
        self.assertEqual(parsed.detected_format, KeyFormat.LEGACY_LWJGL2)
        self.assertEqual(parsed.lang_code, "zh_CN")
        self.assertEqual(len(parsed.bindings), 3)

        by_id = {b.action_id: b for b in parsed.bindings}
        self.assertTrue(by_id["key.forward"].is_bound)
        self.assertFalse(by_id["key.drop"].is_bound)

        # Modify one binding, keep others untouched
        by_id["key.forward"].key = KeySpec("key.keyboard.up")
        by_id["key.attack"].key = UNBOUND_KEY

        rendered = render_options_text(parsed.raw_lines, parsed.bindings, parsed.detected_format)
        self.assertIn("fov:0.15\n", rendered)
        self.assertIn("soundCategory_master:0.8\n", rendered)
        self.assertIn("key_key.forward:200\n", rendered)
        self.assertIn("key_key.attack:0\n", rendered)
        self.assertIn("key_key.drop:0\n", rendered)

    def test_modern_resource_packs_and_modifiers(self) -> None:
        raw = (
            'resourcePacks:["vanilla","file/PackA.zip"]\n'
            "key_key.forward:key.keyboard.w\n"
            "key_key.jei.toggleOverlay:key.keyboard.o:CONTROL\n"
            "key_key.unused:key.keyboard.unknown\n"
        )
        parsed = parse_options_text(raw, hint_format=KeyFormat.MODERN_GLFW)
        self.assertEqual(parsed.detected_format, KeyFormat.MODERN_GLFW)
        self.assertEqual(parsed.enabled_resource_packs, ["vanilla", "file/PackA.zip"])
        by_id = {b.action_id: b for b in parsed.bindings}
        self.assertEqual(by_id["key.jei.toggleOverlay"].key, KeySpec("key.keyboard.o", "CONTROL"))
        self.assertFalse(by_id["key.unused"].is_bound)


if __name__ == "__main__":
    unittest.main()
