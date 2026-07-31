"""
RetroArch launcher and configuration management.

Launches RetroArch with the Snes9X core and Zelda ROM, and manages
the NCI configuration in retroarch.cfg.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Optional

# ── Paths ──────────────────────────────────────────────
STEAM_RA_BASE = os.path.expanduser(
    "~/Library/Application Support/Steam/steamapps/common/RetroArch"
)
RA_BINARY = os.path.join(STEAM_RA_BASE, "RetroArch.app/Contents/MacOS/RetroArch")
RA_CONFIG = os.path.join(STEAM_RA_BASE, "config/retroarch.cfg")
RA_CORES = os.path.join(STEAM_RA_BASE, "cores")
SNES9X_CORE = os.path.join(RA_CORES, "snes9x_libretro.dylib")

# ROM path (found in the SNES playlist)
ZELDA_ROM = os.path.expanduser(
    "~/Games/SNES/Legend of Zelda, The - A Link to the Past (U) [!].zip"
    "#Legend of Zelda, The - A Link to the Past (U) [!].smc"
)


class RetroArchLauncher:
    """Manages RetroArch launching and configuration."""

    def __init__(
        self,
        binary: str = RA_BINARY,
        config: str = RA_CONFIG,
        core: str = SNES9X_CORE,
        rom: str = ZELDA_ROM,
    ):
        self.binary = binary
        self.config = config
        self.core = core
        self.rom = rom
        self._process: Optional[subprocess.Popen] = None

    @staticmethod
    def patch_config(key: str, value: str, config_path: str = RA_CONFIG) -> bool:
        """
        Set a key=value pair in retroarch.cfg.

        Returns True if the file was modified.
        """
        with open(config_path, "r") as f:
            lines = f.readlines()

        found = False
        new_lines = []
        for line in lines:
            stripped = line.strip()
            if stripped.startswith(f'{key} ='):
                new_lines.append(f'{key} = "{value}"\n')
                found = True
            else:
                new_lines.append(line)

        if not found:
            new_lines.append(f'{key} = "{value}"\n')

        with open(config_path, "w") as f:
            f.writelines(new_lines)
        return True

    def enable_nci(self, port: int = 55355) -> None:
        """Enable the Network Control Interface in retroarch.cfg."""
        self.patch_config("network_cmd_enable", "true")
        self.patch_config("network_cmd_port", str(port))

    def disable_nci(self) -> None:
        """Disable the NCI."""
        self.patch_config("network_cmd_enable", "false")

    def launch(
        self,
        load_rom: bool = True,
        fullscreen: bool = False,
        extra_args: Optional[list[str]] = None,
    ) -> subprocess.Popen:
        """
        Launch RetroArch with optional ROM loading.

        Args:
            load_rom: If True, pass -L core and the ROM path.
            fullscreen: If True, start in fullscreen (--fullscreen).
            extra_args: Additional CLI args.

        Returns:
            The subprocess.Popen handle.
        """
        cmd = [self.binary, f"--config={self.config}"]

        if load_rom:
            cmd.extend(["-L", self.core, self.rom])

        if fullscreen:
            cmd.append("--fullscreen")

        if extra_args:
            cmd.extend(extra_args)

        self._process = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return self._process

    def is_running(self) -> bool:
        """Check if the RetroArch process is still running."""
        if self._process:
            return self._process.poll() is None
        # Check if any RetroArch process exists
        result = subprocess.run(
            ["pgrep", "-f", "RetroArch.app"],
            capture_output=True,
        )
        return result.returncode == 0

    def quit(self) -> None:
        """Quit RetroArch gracefully."""
        if self._process:
            self._process.terminate()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
            self._process = None

    @staticmethod
    def verify_paths() -> dict[str, bool]:
        """Verify that all required paths exist."""
        return {
            "binary": os.path.isfile(RA_BINARY),
            "config": os.path.isfile(RA_CONFIG),
            "snes9x_core": os.path.isfile(SNES9X_CORE),
            "zelda_rom": os.path.isfile(ZELDA_ROM.split("#")[0]),
        }
