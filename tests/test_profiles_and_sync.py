from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mc_keybind_editor.core.models import KeySpec
from mc_keybind_editor.core.profiles import (
    ProfileStore,
    apply_profile_preview,
    create_global_profile,
    create_mod_profile,
    preview_apply_profile,
)
from mc_keybind_editor.core.safe_io import save_instance_options
from mc_keybind_editor.core.scanner import scan_minecraft_root
from mc_keybind_editor.core.service import load_instance
from mc_keybind_editor.core.sync import apply_sync_preview, preview_instance_sync
from tests.fixtures import build_synthetic_minecraft


class TestProfilesAndSync(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.mc_root = build_synthetic_minecraft(base / ".minecraft")
        self.store = ProfileStore(base / "profiles")
        self.instances = {inst.name: inst for inst in scan_minecraft_root(self.mc_root)}

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_global_and_mod_profiles(self) -> None:
        src = load_instance(self.instances["1.20.1-Forge_47.4.29"])
        tgt = load_instance(self.instances["26.3-NeoForge_26.3.0.118"])

        # Save global profile from 1.20.1
        g_prof = create_global_profile("常用全局方案", src)
        self.store.save_profile(g_prof)

        # Save JEI mod profile from 1.20.1
        m_prof = create_mod_profile("JEI 方案", "jei", src)
        self.store.save_profile(m_prof)

        listed = self.store.list_profiles()
        self.assertEqual(len(listed), 2)

        # Apply JEI mod profile onto 26.3 NeoForge
        preview = preview_apply_profile(m_prof, tgt)
        update_ids = {u.action_id for u in preview.updates}
        missing_ids = {m.action_id for m in preview.missing_in_target}
        self.assertEqual(update_ids, {"key.jei.toggleOverlay"})
        self.assertIn("key.props.action", missing_ids)
        self.assertIn("key.only.english", missing_ids)

        applied = apply_profile_preview(preview, tgt)
        self.assertEqual(applied, 1)
        self.assertEqual(tgt.binding_map()["key.jei.toggleOverlay"].key, KeySpec("key.keyboard.o", "CONTROL"))
        # Target's own neomod action untouched
        self.assertEqual(tgt.binding_map()["key.neomod.dash"].key, KeySpec("key.keyboard.v"))

    def test_modpack_sync_and_missing_actions(self) -> None:
        src = load_instance(self.instances["1.20.1-Forge_47.4.29"])
        tgt = load_instance(self.instances["26.3-NeoForge_26.3.0.118"])

        # Change forward in src to verify sync picks it up
        src.binding_map()["key.forward"].key = KeySpec("key.keyboard.i")

        preview = preview_instance_sync(src, tgt)
        update_ids = {u.action_id for u in preview.updates}
        missing_ids = {m.action_id for m in preview.missing_in_target}

        self.assertEqual(update_ids, {"key.forward", "key.jei.toggleOverlay"})
        # Actions only in 1.20.1 must appear in missing_in_target, never fabricated in target
        self.assertIn("key.embedded.ping", missing_ids)
        self.assertIn("key.raw.fallback", missing_ids)

        count = apply_sync_preview(preview, tgt)
        self.assertEqual(count, 2)
        self.assertEqual(tgt.binding_map()["key.forward"].key, KeySpec("key.keyboard.i"))
        self.assertNotIn("key.embedded.ping", tgt.binding_map())

    def test_profile_apply_with_include_missing_and_save(self) -> None:
        src = load_instance(self.instances["1.20.1-Forge_47.4.29"])
        tgt = load_instance(self.instances["26.3-NeoForge_26.3.0.118"])

        m_prof = create_mod_profile("JEI 方案", "jei", src)
        preview = preview_apply_profile(m_prof, tgt)
        self.assertIn("key.props.action", {m.action_id for m in preview.missing_in_target})
        self.assertNotIn("key.props.action", tgt.binding_map())

        applied = apply_profile_preview(preview, tgt, include_missing=True)
        self.assertEqual(applied, len(preview.updates) + len(preview.missing_in_target))
        added_entry = tgt.binding_map()["key.props.action"]
        self.assertTrue(added_entry.is_new)
        self.assertTrue(added_entry.is_dirty)

        result = save_instance_options(tgt, process_detector=lambda: [])
        self.assertGreaterEqual(result.updated_count, len(preview.missing_in_target))
        self.assertFalse(added_entry.is_new)

        reloaded = load_instance(self.instances["26.3-NeoForge_26.3.0.118"])
        self.assertIn("key.props.action", reloaded.binding_map())
        self.assertEqual(reloaded.binding_map()["key.props.action"].key, added_entry.key)

    def test_modpack_sync_with_include_missing_and_selection(self) -> None:
        src = load_instance(self.instances["1.20.1-Forge_47.4.29"])
        tgt = load_instance(self.instances["26.3-NeoForge_26.3.0.118"])

        preview = preview_instance_sync(src, tgt)
        self.assertIn("key.embedded.ping", {m.action_id for m in preview.missing_in_target})
        self.assertIn("key.raw.fallback", {m.action_id for m in preview.missing_in_target})

        # Select only one missing action to sync
        count = apply_sync_preview(
            preview,
            tgt,
            selected_action_ids={"key.embedded.ping"},
            include_missing=True,
        )
        self.assertEqual(count, 1)
        self.assertIn("key.embedded.ping", tgt.binding_map())
        self.assertNotIn("key.raw.fallback", tgt.binding_map())
        self.assertTrue(tgt.binding_map()["key.embedded.ping"].is_dirty)

        save_instance_options(tgt, process_detector=lambda: [])
        reloaded = load_instance(self.instances["26.3-NeoForge_26.3.0.118"])
        self.assertIn("key.embedded.ping", reloaded.binding_map())
        self.assertEqual(
            reloaded.binding_map()["key.embedded.ping"].key,
            src.binding_map()["key.embedded.ping"].key,
        )


if __name__ == "__main__":
    unittest.main()
