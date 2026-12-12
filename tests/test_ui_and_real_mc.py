from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtWidgets import QApplication

from mc_keybind_editor.core.models import KeyFormat, ModLoader
from mc_keybind_editor.core.scanner import scan_minecraft_root
from mc_keybind_editor.core.service import load_instance
from mc_keybind_editor.ui.main_window import MainWindow
from tests.fixtures import build_synthetic_minecraft

REAL_MC_PATH = Path(r"D:\Program Files\Tencent\QQNT\obj\slr\Minecraft\.minecraft")


class TestUIAndRealMinecraft(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QApplication.instance() or QApplication([])
        # Keep saved-directory records out of the real user profile during tests.
        cls._settings_dir = tempfile.TemporaryDirectory()
        os.environ["MC_KEYBIND_EDITOR_SETTINGS"] = str(
            Path(cls._settings_dir.name) / "settings.json"
        )

    @classmethod
    def tearDownClass(cls) -> None:
        os.environ.pop("MC_KEYBIND_EDITOR_SETTINGS", None)
        cls._settings_dir.cleanup()

    def test_main_window_smoke_on_synthetic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mc_root = build_synthetic_minecraft(Path(tmp) / ".minecraft")
            win = MainWindow(initial_root=mc_root)
            self.assertEqual(win.instance_combo.count(), 4)
            self.assertEqual(win.instance_combo.currentIndex(), 0)
            self.assertTrue(bool(win.instance_combo.currentText()))
            self.assertGreater(win.action_table.rowCount(), 0)

            # The chosen root is remembered in the MC directory dropdown,
            # followed by a separator and the inline "+ 添加目录" action item.
            self.assertEqual(win.root_combo.count(), 3)
            self.assertEqual(win.root_combo.currentData(), str(mc_root))
            self.assertEqual(win.root_combo.itemData(2), win._ADD_ROOT_SENTINEL)

            # A later launch with no argument restores the last saved root.
            win2 = MainWindow()
            self.assertEqual(win2.root_combo.currentData(), str(mc_root))
            self.assertIsNotNone(win2._minecraft_root)
            self.assertEqual(win2._minecraft_root, mc_root)
            win2.close()

            # Filter to unbound only
            idx = win.status_combo.findData("unbound")
            win.status_combo.setCurrentIndex(idx)
            self.assertGreaterEqual(win.action_table.rowCount(), 1)

            # Technical columns are always visible (fixed complex layout) and Settings menu is removed
            self.assertFalse(win.action_table.isColumnHidden(4))
            self.assertFalse(win.action_table.isColumnHidden(5))
            self.assertEqual(win.stack.count(), 3)

            # Collapsed sidebar buttons should be exact 40x40 squares
            win.show()
            self._app.processEvents()
            self.assertEqual(win.btn_rail_instance.width(), 40)
            self.assertEqual(win.btn_rail_instance.height(), 40)
            for btn in win._nav_buttons.values():
                self.assertEqual(btn.width(), 40)
                self.assertEqual(btn.height(), 40)

            # Sync page allow-missing checkbox toggles missing-table checkbox column
            win._switch_page(win.PAGE_SYNC)
            self.assertFalse(win.sync_page.allow_missing_chk.isChecked())
            self.assertTrue(win.sync_page.missing_table.isColumnHidden(0))
            win.sync_page.allow_missing_chk.setChecked(True)
            self.assertFalse(win.sync_page.missing_table.isColumnHidden(0))

            # Profiles page exposes allow-missing checkbox
            win._switch_page(win.PAGE_PROFILES)
            self.assertFalse(win.profiles_page.allow_missing_chk.isChecked())
            win.close()

    @unittest.skipUnless(REAL_MC_PATH.is_dir(), "Real .minecraft path not present")
    def test_real_minecraft_readonly_scan_and_load(self) -> None:
        instances = scan_minecraft_root(REAL_MC_PATH)
        self.assertGreaterEqual(len(instances), 10)
        by_name = {i.name: i for i in instances}

        # Verify key real instances across 1.7.10, 1.20.1, 1.21.1, 26.3
        if "1.7.10-Forge_10.13.4.1614" in by_name:
            inst17 = by_name["1.7.10-Forge_10.13.4.1614"]
            self.assertEqual(inst17.mc_version, "1.7.10")
            self.assertEqual(inst17.loader, ModLoader.FORGE)
            self.assertEqual(inst17.key_format, KeyFormat.LEGACY_LWJGL2)
            loaded17 = load_instance(inst17)
            self.assertGreater(len(loaded17.bindings), 15)
            self.assertEqual(loaded17.binding_map()["key.forward"].mod_id, "minecraft")

        if "26.3-NeoForge_26.3.0.118" in by_name:
            inst26 = by_name["26.3-NeoForge_26.3.0.118"]
            self.assertEqual(inst26.mc_version, "26.3")
            self.assertEqual(inst26.loader, ModLoader.NEOFORGE)
            self.assertEqual(inst26.key_format, KeyFormat.MODERN_GLFW)
            loaded26 = load_instance(inst26)
            self.assertGreater(len(loaded26.bindings), 20)
            self.assertEqual(loaded26.binding_map()["key.forward"].display_name, "向前移动")

        if "1.21.1-Fabric" in by_name:
            inst21 = by_name["1.21.1-Fabric"]
            self.assertEqual(inst21.loader, ModLoader.FABRIC)
            loaded21 = load_instance(inst21)
            self.assertGreater(len(loaded21.bindings), 20)


if __name__ == "__main__":
    unittest.main()
