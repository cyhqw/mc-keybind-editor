from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mc_keybind_editor.core.settings_store import AppSettings


class TestSettingsStore(unittest.TestCase):
    def test_remember_reload_and_forget(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            root_a = tmp / "a" / ".minecraft"
            root_b = tmp / "b" / ".minecraft"
            root_a.mkdir(parents=True)
            root_b.mkdir(parents=True)
            settings_path = tmp / "settings.json"

            store = AppSettings(settings_path)
            self.assertEqual(store.minecraft_roots, [])
            self.assertIsNone(store.startup_root())

            store.remember_root(root_a)
            store.remember_root(root_b)
            self.assertEqual(store.minecraft_roots, [root_b, root_a])
            self.assertEqual(store.last_root, root_b)
            self.assertTrue(settings_path.is_file())

            reloaded = AppSettings(settings_path)
            self.assertEqual(reloaded.minecraft_roots, [root_b, root_a])
            self.assertEqual(reloaded.startup_root(), root_b)

            # Re-remembering an existing root moves it to the front without duplicating.
            reloaded.remember_root(root_a)
            self.assertEqual(reloaded.minecraft_roots, [root_a, root_b])

            reloaded.forget_root(root_a)
            self.assertEqual(reloaded.minecraft_roots, [root_b])
            self.assertIsNone(reloaded.last_root)

    def test_missing_directories_and_corrupt_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            settings_path = tmp / "settings.json"
            settings_path.write_text("not json", encoding="utf-8")
            store = AppSettings(settings_path)
            self.assertEqual(store.minecraft_roots, [])

            missing = tmp / "gone" / ".minecraft"
            store.remember_root(missing)
            self.assertEqual(store.existing_roots(), [])
            self.assertIsNone(store.startup_root())

    def test_startup_root_falls_back_to_first_existing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            existing = tmp / "ok" / ".minecraft"
            existing.mkdir(parents=True)
            store = AppSettings(tmp / "settings.json")
            store.remember_root(tmp / "missing" / ".minecraft")
            store.remember_root(existing)
            # Make last_root point at a missing directory while an existing record remains.
            store.last_root = tmp / "missing" / ".minecraft"
            self.assertEqual(store.startup_root(), existing)


if __name__ == "__main__":
    unittest.main()
