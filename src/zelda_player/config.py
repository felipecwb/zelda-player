"""
Platform detection and configuration.

Auto-discovers RetroArch, core, and ROM paths on macOS and Linux.
All paths can be overridden via environment variables or a config file.

Environment variables:
    ZELDA_RA_BINARY     — path to RetroArch executable
    ZELDA_RA_CONFIG      — path to retroarch.cfg
    ZELDA_RA_CORES       — path to cores directory
    ZELDA_SNES9X_CORE    — full path to Snes9X core
    ZELDA_ROM            — full path to Zelda ROM (with #archive member if zip)
    ZELDA_SCREENSHOT_DIR — screenshot directory
"""

from __future__ import annotations

import glob
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


def detect_platform() -> str:
    """Return 'macos', 'linux', or 'other'."""
    if sys.platform == "darwin":
        return "macos"
    elif sys.platform.startswith("linux"):
        return "linux"
    return "other"


PLATFORM = detect_platform()


# ── Core extension per platform ───────────────────────
CORE_EXT = ".dylib" if PLATFORM == "macos" else ".so"


# ── RetroArch binary candidates ───────────────────────

def _ra_binary_candidates() -> list[str]:
    cands = []
    if PLATFORM == "macos":
        # Steam install
        cands.append(os.path.expanduser(
            "~/Library/Application Support/Steam/steamapps/common/RetroArch/"
            "RetroArch.app/Contents/MacOS/RetroArch"
        ))
        # Homebrew
        cands.append("/opt/homebrew/bin/retroarch")
        cands.append("/usr/local/bin/retroarch")
        # Standalone .app
        cands.append("/Applications/RetroArch.app/Contents/MacOS/RetroArch")
    elif PLATFORM == "linux":
        # Steam install
        for steam_root in [
            os.path.expanduser("~/.steam/steam/steamapps/common/RetroArch"),
            os.path.expanduser("~/.local/share/Steam/steamapps/common/RetroArch"),
            os.path.expanduser("~/.var/app/com.valvesoftware.Steam/data/Steam/steamapps/common/RetroArch"),
        ]:
            cands.append(os.path.join(steam_root, "retroarch"))
        # Package manager
        cands.append("/usr/bin/retroarch")
        cands.append("/usr/local/bin/retroarch")
        cands.append(os.path.expanduser("~/.local/bin/retroarch"))
        # Flatpak
        cands.append(os.path.expanduser(
            "~/.var/app/org.libretro.RetroArch/bin/retroarch"
        ))
    return cands


def _ra_config_candidates() -> list[str]:
    cands = []
    if PLATFORM == "macos":
        cands.append(os.path.expanduser(
            "~/Library/Application Support/Steam/steamapps/common/RetroArch/config/retroarch.cfg"
        ))
        cands.append(os.path.expanduser("~/.config/retroarch/retroarch.cfg"))
        cands.append(os.path.expanduser(
            "~/Library/Application Support/RetroArch/retroarch.cfg"
        ))
    elif PLATFORM == "linux":
        # Standard XDG location
        cands.append(os.path.expanduser("~/.config/retroarch/retroarch.cfg"))
        # Steam install
        for steam_root in [
            os.path.expanduser("~/.steam/steam/steamapps/common/RetroArch"),
            os.path.expanduser("~/.local/share/Steam/steamapps/common/RetroArch"),
        ]:
            cands.append(os.path.join(steam_root, "config/retroarch.cfg"))
        # Flatpak
        cands.append(os.path.expanduser(
            "~/.var/app/org.libretro.RetroArch/config/retroarch/retroarch.cfg"
        ))
    return cands


def _ra_cores_candidates() -> list[str]:
    cands = []
    if PLATFORM == "macos":
        cands.append(os.path.expanduser(
            "~/Library/Application Support/Steam/steamapps/common/RetroArch/cores"
        ))
        cands.append(os.path.expanduser("~/.config/retroarch/cores"))
        cands.append(os.path.expanduser(
            "~/Library/Application Support/RetroArch/cores"
        ))
    elif PLATFORM == "linux":
        cands.append(os.path.expanduser("~/.config/retroarch/cores"))
        for steam_root in [
            os.path.expanduser("~/.steam/steam/steamapps/common/RetroArch"),
            os.path.expanduser("~/.local/share/Steam/steamapps/common/RetroArch"),
        ]:
            cands.append(os.path.join(steam_root, "cores"))
        cands.append("/usr/lib/libretro/cores")
        cands.append("/usr/share/libretro/cores")
        cands.append(os.path.expanduser(
            "~/.var/app/org.libretro.RetroArch/config/retroarch/cores"
        ))
    return cands


def _snes9x_core_candidates() -> list[str]:
    """Find the Snes9X core, trying different naming conventions."""
    cores_dirs = _ra_cores_candidates()
    cands = []
    # Try all naming variants
    names = [
        f"snes9x_libretro{CORE_EXT}",
        f"snes9x2010_libretro{CORE_EXT}",
        f"snes9x2005_libretro{CORE_EXT}",
        f"bsnes_libretro{CORE_EXT}",
    ]
    for d in cores_dirs:
        for n in names:
            cands.append(os.path.join(d, n))
    return cands


def _rom_candidates() -> list[str]:
    """Search common ROM directories for Zelda ALttP."""
    patterns = [
        "Legend of Zelda*Link to the Past*",
        "Zelda*A Link to the Past*",
        "Zelda*Link*Past*",
    ]
    search_dirs = []

    if PLATFORM == "macos":
        search_dirs.extend([
            os.path.expanduser("~/Games/SNES"),
            os.path.expanduser("~/Documents/SNES"),
            os.path.expanduser("~/Downloads"),
            os.path.expanduser("~/ROMs/SNES"),
            os.path.expanduser("~/Library/Application Support/Steam/steamapps/common/RetroArch/roms"),
        ])
    elif PLATFORM == "linux":
        search_dirs.extend([
            os.path.expanduser("~/Games/SNES"),
            os.path.expanduser("~/roms/snes"),
            os.path.expanduser("~/ROMs/SNES"),
            os.path.expanduser("~/Downloads"),
            os.path.expanduser("~/.steam/steam/steamapps/common/RetroArch/roms"),
            os.path.expanduser("~/.local/share/Steam/steamapps/common/RetroArch/roms"),
            os.path.expanduser("~/Documents/SNES"),
        ])

    rom_exts = [".sfc", ".smc", ".snes", ".zip"]
    cands = []

    for d in search_dirs:
        if not os.path.isdir(d):
            continue
        for pattern in patterns:
            for ext in rom_exts:
                matches = glob.glob(os.path.join(d, f"{pattern}*{ext}"))
                cands.extend(matches)
            # Also try without extension pattern in zip (archive member)
            for z in glob.glob(os.path.join(d, f"{pattern}*.zip")):
                # Add the zip with archive member hint
                for member_ext in [".smc", ".sfc"]:
                    base = os.path.basename(z).replace(".zip", "")
                    cands.append(f"{z}#{base}{member_ext}")

    # Deduplicate
    seen = set()
    unique = []
    for c in cands:
        if c not in seen:
            seen.add(c)
            unique.append(c)
    return unique


def _screenshot_dir_candidates() -> list[str]:
    cands = []
    if PLATFORM == "macos":
        cands.append(os.path.expanduser(
            "~/Library/Application Support/Steam/steamapps/common/RetroArch/screenshots"
        ))
        cands.append(os.path.expanduser("~/.config/retroarch/screenshots"))
    elif PLATFORM == "linux":
        cands.append(os.path.expanduser("~/.config/retroarch/screenshots"))
        for steam_root in [
            os.path.expanduser("~/.steam/steam/steamapps/common/RetroArch"),
            os.path.expanduser("~/.local/share/Steam/steamapps/common/RetroArch"),
        ]:
            cands.append(os.path.join(steam_root, "screenshots"))
        cands.append(os.path.expanduser(
            "~/.var/app/org.libretro.RetroArch/config/retroarch/screenshots"
        ))
    return cands


# ── Environment variable helpers ──────────────────────

def _env_or_first_found(env_var: str, candidates: list[str]) -> Optional[str]:
    """Return env var value or first existing path from candidates."""
    env_val = os.environ.get(env_var)
    if env_val:
        return env_val
    for c in candidates:
        # For paths with # (archive members), check the file part
        check_path = c.split("#")[0]
        if os.path.isfile(check_path) or os.path.isdir(check_path):
            return c
    return None


@dataclass
class PlatformConfig:
    """
    Resolved configuration for the current platform.

    All fields can be None if auto-detection fails — the user must
    provide explicit paths via env vars or CLI options.
    """

    platform: str = field(default_factory=detect_platform)
    ra_binary: Optional[str] = None
    ra_config: Optional[str] = None
    ra_cores_dir: Optional[str] = None
    snes9x_core: Optional[str] = None
    rom: Optional[str] = None
    screenshot_dir: Optional[str] = None

    @classmethod
    def autodetect(cls) -> "PlatformConfig":
        """Auto-detect all paths from environment and filesystem."""
        return cls(
            platform=PLATFORM,
            ra_binary=_env_or_first_found("ZELDA_RA_BINARY", _ra_binary_candidates()),
            ra_config=_env_or_first_found("ZELDA_RA_CONFIG", _ra_config_candidates()),
            ra_cores_dir=_env_or_first_found("ZELDA_RA_CORES", _ra_cores_candidates()),
            snes9x_core=_env_or_first_found("ZELDA_SNES9X_CORE", _snes9x_core_candidates()),
            rom=_env_or_first_found("ZELDA_ROM", _rom_candidates()),
            screenshot_dir=_env_or_first_found("ZELDA_SCREENSHOT_DIR", _screenshot_dir_candidates()),
        )

    def verify(self) -> dict[str, bool]:
        """Check which required paths exist."""
        return {
            "binary": bool(self.ra_binary and os.path.isfile(self.ra_binary.split("#")[0])),
            "config": bool(self.ra_config and os.path.isfile(self.ra_config)),
            "snes9x_core": bool(self.snes9x_core and os.path.isfile(self.snes9x_core.split("#")[0])),
            "rom": bool(self.rom and os.path.isfile(self.rom.split("#")[0])),
        }

    def summary(self) -> str:
        """Human-readable summary of resolved paths."""
        lines = [f"Platform: {self.platform}"]
        for name, val in [
            ("RetroArch binary", self.ra_binary),
            ("Config", self.ra_config),
            ("Cores dir", self.ra_cores_dir),
            ("Snes9X core", self.snes9x_core),
            ("ROM", self.rom),
            ("Screenshot dir", self.screenshot_dir),
        ]:
            status = val if val else "(not found — set via env var or CLI)"
            lines.append(f"  {name}: {status}")
        return "\n".join(lines)
