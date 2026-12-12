from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mc_keybind_editor.core.keycodes import (
    detect_key_format_for_version,
    format_key_label,
    is_forge_supported_for_version,
    parse_raw_key_value,
    serialize_key_spec,
)
from mc_keybind_editor.core.models import KeyFormat, KeySpec, UNBOUND_KEY


class TestKeycodes(unittest.TestCase):
    def test_version_format_detection(self) -> None:
        self.assertEqual(detect_key_format_for_version("1.7.10"), KeyFormat.LEGACY_LWJGL2)
        self.assertEqual(detect_key_format_for_version("1.12.2"), KeyFormat.LEGACY_LWJGL2)
        self.assertEqual(detect_key_format_for_version("1.13.2"), KeyFormat.MODERN_GLFW)
        self.assertEqual(detect_key_format_for_version("1.20.1"), KeyFormat.MODERN_GLFW)
        self.assertEqual(detect_key_format_for_version("1.21.1"), KeyFormat.MODERN_GLFW)
        self.assertEqual(detect_key_format_for_version("26.3"), KeyFormat.MODERN_GLFW)

    def test_forge_version_policy(self) -> None:
        self.assertTrue(is_forge_supported_for_version("1.7.10"))
        self.assertTrue(is_forge_supported_for_version("1.20.1"))
        self.assertFalse(is_forge_supported_for_version("1.21"))
        self.assertFalse(is_forge_supported_for_version("26.3"))

    def test_legacy_parse_and_serialize(self) -> None:
        spec, has_mod = parse_raw_key_value("17", KeyFormat.LEGACY_LWJGL2)
        self.assertEqual(spec, KeySpec("key.keyboard.w"))
        self.assertFalse(has_mod)
        self.assertEqual(serialize_key_spec(spec, KeyFormat.LEGACY_LWJGL2), "17")

        mouse_spec, _ = parse_raw_key_value("-100", KeyFormat.LEGACY_LWJGL2)
        self.assertEqual(mouse_spec, KeySpec("key.mouse.left"))
        self.assertEqual(serialize_key_spec(mouse_spec, KeyFormat.LEGACY_LWJGL2), "-100")

        unbound_spec, _ = parse_raw_key_value("0", KeyFormat.LEGACY_LWJGL2)
        self.assertTrue(unbound_spec.is_unbound)
        self.assertEqual(serialize_key_spec(UNBOUND_KEY, KeyFormat.LEGACY_LWJGL2), "0")

        mod_spec, has_mod = parse_raw_key_value("19:CONTROL", KeyFormat.LEGACY_LWJGL2)
        self.assertEqual(mod_spec, KeySpec("key.keyboard.r", "CONTROL"))
        self.assertTrue(has_mod)
        self.assertEqual(serialize_key_spec(mod_spec, KeyFormat.LEGACY_LWJGL2), "19:CONTROL")
        self.assertEqual(format_key_label(mod_spec), "Ctrl + R")

    def test_modern_parse_and_serialize(self) -> None:
        spec, has_mod = parse_raw_key_value("key.keyboard.o:CONTROL", KeyFormat.MODERN_GLFW)
        self.assertEqual(spec, KeySpec("key.keyboard.o", "CONTROL"))
        self.assertTrue(has_mod)
        self.assertEqual(serialize_key_spec(spec, KeyFormat.MODERN_GLFW, preserve_modifier_suffix=True), "key.keyboard.o:CONTROL")

        unbound, has_mod = parse_raw_key_value("key.keyboard.unknown:NONE", KeyFormat.MODERN_GLFW)
        self.assertTrue(unbound.is_unbound)
        self.assertTrue(has_mod)
        self.assertEqual(
            serialize_key_spec(unbound, KeyFormat.MODERN_GLFW, preserve_modifier_suffix=True),
            "key.keyboard.unknown:NONE",
        )


if __name__ == "__main__":
    unittest.main()
