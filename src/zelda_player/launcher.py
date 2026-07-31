"""
RetroArch launcher and configuration management.

Launches RetroArch with the Snes9X core and Zelda ROM, and manages
the NCI configuration in retroarch.cfg. Platform-agnostic — paths are
resolved via PlatformConfig (auto-detect or env vars).
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import time
from pathlib import Path
from typing import Optional

from .config import PlatformConfig, detect_platform


class RetroArchLauncher:
    """Manages RetroArch launching and configuration."""

    def __init__(self, config: Optional[PlatformConfig] = None):
        self.cfg = config or PlatformConfig.autodetect()
        self._process: Optional[subprocess.Popen] = None

    @property
    def binary(self) -> Optional[str]:
        return self.cfg.ra_binary

    @property
    def config(self) -> Optional[str]:
        return self.cfg.ra_config

    @property
    def core(self) -> Optional[str]:
        return self.cfg.snes9x_core

    @property
    def rom(self) -> Optional[str]:
        return self.cfg.rom

    @staticmethod
    def patch_config(key: str, value: str, config_path: str) -> bool:
        """
        Set a key=value pair in retroarch.cfg.

        Returns True if the file was modified.
        """
        if not config_path or not os.path.isfile(config_path):
            raise FileNotFoundError(f"Config file not found: {config_path}")

        with open(config_path, "r") as f:
            lines = f.readlines()

        found = False
        new_lines = []
        for line in lines:
            stripped = line.strip()
            if stripped.startswith(f"{key} ="):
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
        if not self.config:
            raise ValueError("RetroArch config path not configured")
        self.patch_config("network_cmd_enable", "true", self.config)
        self.patch_config("network_cmd_port", str(port), self.config)

    def disable_nci(self) -> None:
        """Disable the NCI."""
        if not self.config:
            raise ValueError("RetroArch config path not configured")
        self.patch_config("network_cmd_enable", "false", self.config)

    def enable_screenshot_dir(self) -> None:
        """Set a writable screenshot directory in retroarch.cfg."""
        if not self.config:
            raise ValueError("RetroArch config path not configured")
        if not self.cfg.screenshot_dir:
            # Default to a dir next to the config
            shot_dir = os.path.join(os.path.dirname(self.config), "screenshots")
        else:
            shot_dir = self.cfg.screenshot_dir
        os.makedirs(shot_dir, exist_ok=True)
        self.patch_config("screenshot_directory", shot_dir, self.config)
        self.cfg.screenshot_dir = shot_dir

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
            fullscreen: If True, start in fullscreen.
            extra_args: Additional CLI args.

        Returns:
            The subprocess.Popen handle.
        """
        if not self.binary:
            raise ValueError("RetroArch binary not configured")

        cmd = [self.binary]
        if self.config:
            cmd.append(f"--config={self.config}")

        if load_rom:
            if not self.core:
                raise ValueError("Snes9X core not configured")
            if not self.rom:
                raise ValueError("ROM not configured")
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
            ["pgrep", "-f", "retroarch"],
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

    def verify_paths(self) -> dict[str, bool]:
        """Verify that all required paths exist."""
        return self.cfg.verify()
