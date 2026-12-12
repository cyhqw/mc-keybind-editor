from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mc_keybind_editor.core.models import KeySpec
from mc_keybind_editor.core.process_guard import RunningMinecraftProcess
from mc_keybind_editor.core.safe_io import MinecraftRunningError, SafeWriteError, save_instance_options
from mc_keybind_editor.core.scanner import scan_minecraft_root
from mc_keybind_editor.core.service import load_instance
from tests.fixtures import build_synthetic_minecraft


class TestSafeIOAndGuard(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.mc_root = build_synthetic_minecraft(Path(self._tmp.name) / ".minecraft")
        self.instances = {inst.name: inst for inst in scan_minecraft_root(self.mc_root)}

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_conflict_detection(self) -> None:
        loaded = load_instance(self.instances["26.3-NeoForge_26.3.0.118"])
        self.assertEqual(len(loaded.conflicts()), 0)
        # Bind sprint to same key as forward ("w")
        loaded.binding_map()["key.sprint"].key = KeySpec("key.keyboard.w")
        conflicts = loaded.conflicts()
        self.assertIn("key.keyboard.w", conflicts)
        self.assertEqual(len(conflicts["key.keyboard.w"]), 2)

    def test_running_minecraft_blocks_write(self) -> None:
        loaded = load_instance(self.instances["26.3-NeoForge_26.3.0.118"])
        original_text = loaded.info.options_path.read_text(encoding="utf-8")
        loaded.binding_map()["key.forward"].key = KeySpec("key.keyboard.up")

        fake_running = lambda: [RunningMinecraftProcess(pid=12345, summary="javaw.exe net.minecraft.client.main.Main")]
        with self.assertRaises(MinecraftRunningError):
            save_instance_options(loaded, process_detector=fake_running)

        # File must remain untouched
        self.assertEqual(loaded.info.options_path.read_text(encoding="utf-8"), original_text)

    def test_backup_atomic_write_and_verify(self) -> None:
        loaded = load_instance(self.instances["1.7.10-Forge_10.13.4.1614"])
        original_text = loaded.info.options_path.read_text(encoding="utf-8")
        loaded.binding_map()["key.forward"].key = KeySpec("key.keyboard.up")

        res = save_instance_options(loaded, process_detector=lambda: [])
        self.assertEqual(res.updated_count, 1)
        self.assertTrue(res.backup_path.is_file())
        self.assertEqual(res.backup_path.read_text(encoding="utf-8"), original_text)
        self.assertIn("key_key.forward:200\n", loaded.info.options_path.read_text(encoding="utf-8"))
        self.assertEqual(len(loaded.dirty_bindings()), 0)

    def test_rollback_on_verification_failure(self) -> None:
        loaded = load_instance(self.instances["26.3-NeoForge_26.3.0.118"])
        original_text = loaded.info.options_path.read_text(encoding="utf-8")
        loaded.binding_map()["key.forward"].key = KeySpec("key.keyboard.up")

        # Simulate disk corruption right after atomic replace before read-back verification
        def corrupt_file(p: Path) -> None:
            p.write_text("key_key.forward:key.keyboard.z\n", encoding="utf-8")

        with self.assertRaises(SafeWriteError):
            save_instance_options(
                loaded,
                process_detector=lambda: [],
                post_write_hook=corrupt_file,
            )

        # Original file must be restored verbatim
        self.assertEqual(loaded.info.options_path.read_text(encoding="utf-8"), original_text)


if __name__ == "__main__":
    unittest.main()
