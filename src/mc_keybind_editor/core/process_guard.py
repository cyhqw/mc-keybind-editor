from __future__ import annotations

import platform
import subprocess
from dataclasses import dataclass
from typing import List

_MC_CMD_MARKERS = (
    "net.minecraft.client.main.main",
    "net.minecraft.launchwrapper.launch",
    "net.fabricmc.loader",
    "net.neoforged.",
    "cpw.mods.bootstraplauncher",
    "cpw.mods.modlauncher",
    "--assetindex",
    "--gamedir",
)


@dataclass(frozen=True)
class RunningMinecraftProcess:
    pid: int
    summary: str


def _looks_like_minecraft_java(cmdline: str) -> bool:
    low = cmdline.lower()
    if "java" not in low:
        return False
    return any(marker in low for marker in _MC_CMD_MARKERS)


def detect_running_minecraft_processes() -> List[RunningMinecraftProcess]:
    """Detect running Minecraft Java processes on Windows, macOS, and Linux."""
    system = platform.system().lower()
    processes: List[RunningMinecraftProcess] = []

    try:
        if system == "windows":
            # Query Java processes via PowerShell Get-CimInstance without opening a console window
            ps_cmd = (
                "Get-CimInstance Win32_Process -Filter \"Name='java.exe' OR Name='javaw.exe'\" "
                "| ForEach-Object { \"$($_.ProcessId)`t$($_.CommandLine)\" }"
            )
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                timeout=5,
                creationflags=creationflags,
            )
            if res.returncode == 0:
                for line in res.stdout.splitlines():
                    if "\t" not in line:
                        continue
                    pid_str, cmdline = line.split("\t", 1)
                    if pid_str.strip().isdigit() and _looks_like_minecraft_java(cmdline):
                        processes.append(
                            RunningMinecraftProcess(
                                pid=int(pid_str.strip()),
                                summary=cmdline.strip()[:160],
                            )
                        )
        else:
            # macOS and Linux
            res = subprocess.run(
                ["ps", "-eo", "pid,args"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if res.returncode == 0:
                for line in res.stdout.splitlines()[1:]:
                    parts = line.strip().split(None, 1)
                    if len(parts) != 2 or not parts[0].isdigit():
                        continue
                    pid_int = int(parts[0])
                    cmdline = parts[1]
                    if _looks_like_minecraft_java(cmdline):
                        processes.append(
                            RunningMinecraftProcess(
                                pid=pid_int,
                                summary=cmdline.strip()[:160],
                            )
                        )
    except (OSError, subprocess.SubprocessError):
        return []

    return processes


def is_minecraft_running() -> bool:
    return len(detect_running_minecraft_processes()) > 0
