from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional

from .models import LoadedInstance
from .options_parser import parse_options_file, render_options_text
from .process_guard import RunningMinecraftProcess, detect_running_minecraft_processes


class MinecraftRunningError(RuntimeError):
    """Raised when attempting to write options.txt while Minecraft is running."""

    def __init__(self, processes: List[RunningMinecraftProcess]) -> None:
        self.processes = processes
        pids = ", ".join(str(p.pid) for p in processes)
        super().__init__(
            f"检测到 Minecraft 正在运行（PID: {pids}）。为防止配置被覆盖或损坏，请先退出游戏后再保存。"
        )


class SafeWriteError(RuntimeError):
    """Raised when atomic write or read-back verification fails (after rollback)."""


@dataclass
class SaveResult:
    options_path: Path
    backup_path: Path
    updated_count: int


def _create_backup(options_path: Path, backup_dir: Optional[Path] = None) -> Path:
    target_dir = backup_dir if backup_dir is not None else (options_path.parent / ".mc-keybind-backups")
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup_path = target_dir / f"options_{stamp}.txt"
    shutil.copy2(options_path, backup_path)
    return backup_path


def _verify_written_options(
    options_path: Path,
    loaded: LoadedInstance,
) -> None:
    """Read back options.txt from disk and verify every keybind matches expected state."""
    reloaded = parse_options_file(options_path, hint_format=loaded.info.key_format)
    reloaded_map = {b.action_id: b.key for b in reloaded.bindings}
    for entry in loaded.bindings:
        actual = reloaded_map.get(entry.action_id)
        if actual != entry.key:
            raise SafeWriteError(
                f"回读校验失败：动作 '{entry.action_id}' 期望 {entry.key}，实际读回 {actual}。"
            )


def save_instance_options(
    loaded: LoadedInstance,
    process_detector: Callable[[], List[RunningMinecraftProcess]] = detect_running_minecraft_processes,
    backup_dir: Optional[Path] = None,
    post_write_hook: Optional[Callable[[Path], None]] = None,
) -> SaveResult:
    """Safely write updated keybindings to options.txt with process guard, backup, atomic replace, and verification."""
    running = process_detector()
    if running:
        raise MinecraftRunningError(running)

    options_path = loaded.info.options_path
    if not options_path.is_file():
        raise SafeWriteError(f"目标配置文件不存在：{options_path}")

    updated_count = len(loaded.dirty_bindings())
    backup_path = _create_backup(options_path, backup_dir=backup_dir)

    new_content = render_options_text(
        raw_lines=loaded.raw_options_lines,
        bindings=loaded.bindings,
        key_format=loaded.info.key_format,
    )

    tmp_path: Optional[Path] = None
    try:
        fd, tmp_name = tempfile.mkstemp(
            prefix=".options_tmp_",
            suffix=".txt",
            dir=str(options_path.parent),
        )
        tmp_path = Path(tmp_name)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(new_content)
            fh.flush()
            os.fsync(fh.fileno())

        os.replace(tmp_path, options_path)
        tmp_path = None

        if post_write_hook is not None:
            post_write_hook(options_path)

        _verify_written_options(options_path, loaded)
    except Exception as exc:
        # Clean up temp file if still present
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        # Roll back to backup so original file is always preserved
        try:
            shutil.copy2(backup_path, options_path)
        except OSError as restore_exc:
            raise SafeWriteError(f"写入失败且恢复备份失败：{exc} / {restore_exc}") from exc
        if isinstance(exc, SafeWriteError):
            raise
        raise SafeWriteError(f"写入 options.txt 失败，已自动恢复原文件：{exc}") from exc

    # Commit in-memory state after verified write
    loaded.raw_options_lines = new_content.splitlines()
    for entry in loaded.bindings:
        entry.original_key = entry.key
        entry.is_new = False

    return SaveResult(
        options_path=options_path,
        backup_path=backup_path,
        updated_count=updated_count,
    )
