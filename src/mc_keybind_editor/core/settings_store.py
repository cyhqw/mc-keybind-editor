from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import List, Optional


def default_data_dir() -> Path:
    """Local data directory: mke/ next to the app (exe or source checkout)."""
    override = os.environ.get("MC_KEYBIND_EDITOR_DATA_DIR")
    if override:
        return Path(override)
    for base in _data_dir_candidates():
        try:
            data = base / "mke"
            data.mkdir(parents=True, exist_ok=True)
            return data
        except OSError:
            continue
    # Last resort: never let a directory problem block startup.
    return Path.home() / ".mc-keybind-editor"


def _data_dir_candidates() -> List[Path]:
    bases: List[Path] = []
    app_dir = _app_dir()
    if app_dir is not None:
        bases.append(app_dir)
    try:
        bases.append(Path.cwd())
    except OSError:
        pass
    return bases


def _app_dir() -> Optional[Path]:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    for parent in Path(__file__).resolve().parents:
        if (parent / "pyproject.toml").is_file():
            return parent
    return None


def default_settings_path() -> Path:
    override = os.environ.get("MC_KEYBIND_EDITOR_SETTINGS")
    if override:
        return Path(override)
    return default_data_dir() / "settings.json"


def path_key(path: Path) -> str:
    """Case-insensitive comparison key for paths (Windows-friendly)."""
    return os.path.normcase(str(path))


class AppSettings:
    """JSON-backed user settings: remembered .minecraft roots and last opened root."""

    MAX_ROOTS = 12

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path is not None else default_settings_path()
        self.minecraft_roots: List[Path] = []
        self.last_root: Optional[Path] = None
        self._load()

    def _load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(data, dict):
            return

        raw_roots = data.get("minecraft_roots")
        if isinstance(raw_roots, list):
            seen = set()
            for raw in raw_roots:
                if not isinstance(raw, str) or not raw.strip():
                    continue
                root = Path(raw)
                key = path_key(root)
                if key in seen:
                    continue
                seen.add(key)
                self.minecraft_roots.append(root)

        last = data.get("last_root")
        if isinstance(last, str) and last.strip():
            self.last_root = Path(last)

    def save(self) -> None:
        payload = {
            "minecraft_roots": [str(p) for p in self.minecraft_roots],
            "last_root": str(self.last_root) if self.last_root else "",
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            # Settings are a convenience; never block the app on write failures.
            pass

    def remember_root(self, root: Path) -> None:
        """Move a root to the front of the saved list and mark it as last opened."""
        root = Path(root)
        key = path_key(root)
        self.minecraft_roots = [p for p in self.minecraft_roots if path_key(p) != key]
        self.minecraft_roots.insert(0, root)
        del self.minecraft_roots[self.MAX_ROOTS:]
        self.last_root = root
        self.save()

    def forget_root(self, root: Path) -> None:
        key = path_key(root)
        self.minecraft_roots = [p for p in self.minecraft_roots if path_key(p) != key]
        if self.last_root is not None and path_key(self.last_root) == key:
            self.last_root = None
        self.save()

    def existing_roots(self) -> List[Path]:
        return [p for p in self.minecraft_roots if p.is_dir()]

    def startup_root(self) -> Optional[Path]:
        """Root to open on launch: last opened if it still exists, else first available."""
        if self.last_root is not None and self.last_root.is_dir():
            return self.last_root
        for root in self.minecraft_roots:
            if root.is_dir():
                return root
        return None
