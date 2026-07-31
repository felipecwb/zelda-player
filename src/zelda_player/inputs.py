"""
Input simulation for RetroArch via macOS Quartz CGEvents.

Uses CoreGraphics keyboard events for full keyboard simulation,
including letter keys that cliclick can't handle.

RetroArch maps keyboard keys to SNES gamepad controls per the
retroarch.cfg player1 bindings.
"""

from __future__ import annotations

import shutil
import subprocess
import time
from dataclasses import dataclass, field
from typing import Optional

# ── SNES controller → keyboard key mapping (from retroarch.cfg) ──
SNES_TO_KEYBOARD = {
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
    "a": "x",
    "b": "z",
    "x": "s",
    "y": "a",
    "l": "q",
    "r": "w",
    "select": "rightshift",
    "start": "enter",
}

# macOS key codes for CGEventCreateKeyboardEvent
# Reference: Carbon/HIToolbox/Events.h
KEY_CODES = {
    "a": 0,
    "s": 1,
    "d": 2,
    "f": 3,
    "h": 4,
    "g": 5,
    "z": 6,
    "x": 7,
    "c": 8,
    "v": 9,
    "b": 11,
    "q": 12,
    "w": 13,
    "e": 14,
    "r": 15,
    "y": 16,
    "t": 17,
    "1": 18,
    "2": 19,
    "3": 20,
    "4": 21,
    "6": 22,
    "5": 23,
    "=": 24,
    "9": 25,
    "7": 26,
    "-": 27,
    "8": 28,
    "0": 29,
    "rightshift": 60,
    "leftshift": 56,
    "enter": 36,
    "return": 36,
    "tab": 48,
    "space": 49,
    "up": 126,
    "down": 125,
    "left": 123,
    "right": 124,
    "escape": 53,
    "f1": 122,
    "f2": 120,
    "f3": 99,
    "f4": 118,
    "f5": 96,
    "f6": 97,
    "f7": 98,
    "f8": 100,
    "f9": 101,
    "f10": 109,
    "f11": 103,
    "f12": 111,
}


@dataclass
class InputController:
    """
    Simulates keyboard inputs to control RetroArch.

    Uses macOS Quartz CGEvents for reliable keyboard simulation,
    including letter keys. Requires Accessibility permission for
    the terminal/Python process.
    """

    method: str = "quartz"  # "quartz" or "cliclick"
    _cliclick_path: Optional[str] = field(default=None, init=False)
    _quartz_available: bool = field(default=False, init=False)

    def __post_init__(self):
        # Try to import Quartz
        try:
            from Quartz import CGEventCreateKeyboardEvent

            self._quartz_available = True
            self.method = "quartz"
        except ImportError:
            pass

        if not self._quartz_available:
            self._cliclick_path = shutil.which("cliclick")
            if self._cliclick_path:
                self.method = "cliclick"
            else:
                self.method = "none"

    def _get_key_code(self, key: str) -> int:
        """Get the macOS key code for a key name."""
        key_lower = key.lower()
        if key_lower not in KEY_CODES:
            raise ValueError(f"Unknown key: {key} (no macOS key code)")
        return KEY_CODES[key_lower]

    def _quartz_key_event(self, key: str, down: bool) -> None:
        """Send a keyboard event using Quartz CGEvent."""
        from Quartz import (
            CGEventCreateKeyboardEvent,
            CGEventPost,
            kCGHIDEventTap,
        )

        key_code = self._get_key_code(key)
        event = CGEventCreateKeyboardEvent(None, key_code, down)
        CGEventPost(kCGHIDEventTap, event)

    def _cliclick_key_event(self, key: str, down: bool) -> None:
        """Send a keyboard event using cliclick (limited key support)."""
        # cliclick only supports kp: for a limited set of keys
        # and kd:/ku: only for modifiers
        # For non-modifier keys, use kp: (key press = down + up)
        cliclick_keys = {
            "up": "arrow-up",
            "down": "arrow-down",
            "left": "arrow-left",
            "right": "arrow-right",
            "enter": "return",
            "return": "return",
            "space": "space",
            "tab": "tab",
            "escape": "esc",
        }
        ck = cliclick_keys.get(key.lower())
        if ck:
            subprocess.run(
                ["cliclick", f"kp:{ck}"],
                capture_output=True,
                timeout=2,
            )
        else:
            # Use 't:' (type text) for letter keys — sends key down+up
            subprocess.run(
                ["cliclick", f"t:{key}"],
                capture_output=True,
                timeout=2,
            )

    def key_down(self, key_name: str) -> None:
        """Send key down event for a keyboard key name."""
        if self.method == "quartz":
            self._quartz_key_event(key_name, down=True)
        elif self.method == "cliclick":
            self._cliclick_key_event(key_name, down=True)

    def key_up(self, key_name: str) -> None:
        """Send key up event for a keyboard key name."""
        if self.method == "quartz":
            self._quartz_key_event(key_name, down=False)
        elif self.method == "cliclick":
            pass  # cliclick kp: already handles down+up

    def key_down_snes(self, snes_button: str) -> None:
        """Press a SNES button (key down)."""
        key = SNES_TO_KEYBOARD.get(snes_button)
        if not key:
            raise ValueError(f"Unknown SNES button: {snes_button}")
        self.key_down(key)

    def key_up_snes(self, snes_button: str) -> None:
        """Release a SNES button (key up)."""
        key = SNES_TO_KEYBOARD.get(snes_button)
        if not key:
            raise ValueError(f"Unknown SNES button: {snes_button}")
        self.key_up(key)

    def tap(self, snes_button: str, duration: float = 0.05) -> None:
        """Tap a SNES button (press, hold briefly, release)."""
        key = SNES_TO_KEYBOARD.get(snes_button)
        if not key:
            raise ValueError(f"Unknown SNES button: {snes_button}")

        self.key_down(key)
        time.sleep(duration)
        self.key_up(key)

    def press(self, snes_button: str, duration: float = 0.05) -> None:
        """Alias for tap()."""
        self.tap(snes_button, duration)

    def hold(
        self,
        snes_button: str,
        duration: float = 0.5,
        release: bool = True,
    ) -> None:
        """Hold a SNES button for a duration (seconds)."""
        self.key_down_snes(snes_button)
        time.sleep(duration)
        if release:
            self.key_up_snes(snes_button)

    def move(self, direction: str, duration: float = 0.3) -> None:
        """Move in a cardinal direction for a duration."""
        if direction not in ("up", "down", "left", "right"):
            raise ValueError(f"Invalid direction: {direction}")
        self.hold(direction, duration)

    def sequence(self, actions: list[tuple[str, float]]) -> None:
        """
        Execute a sequence of (button, duration) tuples.
        Each action: press button, hold for duration, release.
        """
        for button, duration in actions:
            self.hold(button, duration)

    def combo(self, buttons: list[str], duration: float = 0.05) -> None:
        """Press multiple buttons simultaneously."""
        for btn in buttons:
            self.key_down_snes(btn)
        time.sleep(duration)
        for btn in reversed(buttons):
            self.key_up_snes(btn)

    def wait(self, seconds: float) -> None:
        """Wait for the given duration."""
        time.sleep(seconds)

    def focus_retroarch(self) -> None:
        """Bring RetroArch to the front (needed for keyboard input)."""
        subprocess.run(
            ["osascript", "-e", 'tell application "RetroArch" to activate'],
            capture_output=True,
            timeout=3,
        )
        time.sleep(0.5)
