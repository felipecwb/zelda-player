"""
Input simulation for RetroArch.

Platform support:
  - macOS: Quartz CGEvents (pyobjc) — full keyboard simulation
  - Linux: xdotool or ydotool — keyboard via X11/Wayland
  - Fallback: cliclick (macOS only)

RetroArch maps keyboard keys to SNES gamepad controls per the
retroarch.cfg player1 bindings.
"""

from __future__ import annotations

import shutil
import subprocess
import time
from dataclasses import dataclass, field
from typing import Optional

from .config import detect_platform

PLATFORM = detect_platform()

# ── SNES controller → keyboard key mapping ──
# This is the default RetroArch mapping; users can override via config.
# The key names here are internal — they map to platform-specific key
# codes below.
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

# ── macOS key codes (Carbon/HIToolbox/Events.h) ──
MAC_KEY_CODES = {
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5,
    "z": 6, "x": 7, "c": 8, "v": 9, "b": 11,
    "q": 12, "w": 13, "e": 14, "r": 15, "y": 16, "t": 17,
    "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23,
    "=": 24, "9": 25, "7": 26, "-": 27, "8": 28, "0": 29,
    "rightshift": 60, "leftshift": 56,
    "enter": 36, "return": 36,
    "tab": 48, "space": 49,
    "up": 126, "down": 125, "left": 123, "right": 124,
    "escape": 53,
    "f1": 122, "f2": 120, "f3": 99, "f4": 118,
    "f5": 96, "f6": 97, "f7": 98, "f8": 100,
    "f9": 101, "f10": 109, "f11": 103, "f12": 111,
}

# ── xdotool key names (X11 keysyms) ──
XDOTOOL_KEY_NAMES = {
    "up": "Up",
    "down": "Down",
    "left": "Left",
    "right": "Right",
    "enter": "Return", "return": "Return",
    "rightshift": "Shift_R", "leftshift": "Shift_L",
    "tab": "Tab", "space": "space",
    "escape": "Escape",
    # Letter and number keys are the same in xdotool
}


@dataclass
class InputController:
    """
    Simulates keyboard inputs to control RetroArch.

    Platform-specific backends:
      - macOS: Quartz CGEvents (requires pyobjc, Accessibility permission)
      - Linux: xdotool (X11) or ydotool (Wayland)
      - macOS fallback: cliclick (limited)
    """

    method: str = "auto"  # "quartz", "xdotool", "ydotool", "cliclick", "none"
    _tool_path: Optional[str] = field(default=None, init=False)
    _quartz_available: bool = field(default=False, init=False)

    def __post_init__(self):
        if self.method != "auto":
            return
        self._auto_detect()

    def _auto_detect(self) -> None:
        """Detect the best available input method for this platform."""
        if PLATFORM == "macos":
            # Try Quartz first
            try:
                from Quartz import CGEventCreateKeyboardEvent  # noqa: F401

                self._quartz_available = True
                self.method = "quartz"
                return
            except ImportError:
                pass

            # Fallback to cliclick
            self._tool_path = shutil.which("cliclick")
            if self._tool_path:
                self.method = "cliclick"
                return

            self.method = "none"

        elif PLATFORM == "linux":
            # Try xdotool (X11)
            self._tool_path = shutil.which("xdotool")
            if self._tool_path:
                self.method = "xdotool"
                return

            # Try ydotool (Wayland)
            self._tool_path = shutil.which("ydotool")
            if self._tool_path:
                self.method = "ydotool"
                return

            self.method = "none"
        else:
            self.method = "none"

    # ── macOS: Quartz ─────────────────────────────────

    def _quartz_key_event(self, key: str, down: bool) -> None:
        from Quartz import (
            CGEventCreateKeyboardEvent,
            CGEventPost,
            kCGHIDEventTap,
        )

        key_lower = key.lower()
        if key_lower not in MAC_KEY_CODES:
            raise ValueError(f"Unknown key for Quartz: {key}")
        code = MAC_KEY_CODES[key_lower]
        event = CGEventCreateKeyboardEvent(None, code, down)
        CGEventPost(kCGHIDEventTap, event)

    # ── macOS: cliclick ────────────────────────────────

    def _cliclick_key_event(self, key: str, down: bool) -> None:
        # cliclick kp: does down+up in one shot; kd:/ku: only for modifiers.
        # For non-modifier keys, we can only do kp: (full press).
        cliclick_keys = {
            "up": "arrow-up", "down": "arrow-down",
            "left": "arrow-left", "right": "arrow-right",
            "enter": "return", "return": "return",
            "space": "space", "tab": "tab", "escape": "esc",
        }
        ck = cliclick_keys.get(key.lower())
        if ck:
            subprocess.run(
                ["cliclick", f"kp:{ck}"],
                capture_output=True, timeout=2,
            )
        else:
            # Use 't:' (type text) for letter keys — sends key down+up
            subprocess.run(
                ["cliclick", f"t:{key}"],
                capture_output=True, timeout=2,
            )

    # ── Linux: xdotool ────────────────────────────────

    def _xdotool_key_event(self, key: str, down: bool) -> None:
        """Send key event via xdotool."""
        key_name = XDOTOOL_KEY_NAMES.get(key.lower(), key.lower())
        if down:
            subprocess.run(
                ["xdotool", "keydown", key_name],
                capture_output=True, timeout=2,
            )
        else:
            subprocess.run(
                ["xdotool", "keyup", key_name],
                capture_output=True, timeout=2,
            )

    # ── Linux: ydotool (Wayland) ────────────────────────

    def _ydotool_key_event(self, key: str, down: bool) -> None:
        """Send key event via ydotool (Wayland)."""
        # ydotool uses key codes (linux/input-event-codes.h)
        # Key down: ydotool key 1:CODE ; Key up: ydotool key 0:CODE
        from .linux_keycodes import YDOTOOL_KEY_CODES

        key_lower = key.lower()
        if key_lower not in YDOTOOL_KEY_CODES:
            raise ValueError(f"Unknown key for ydotool: {key}")
        code = YDOTOOL_KEY_CODES[key_lower]
        state = 1 if down else 0
        subprocess.run(
            ["ydotool", "key", f"{state}:{code}"],
            capture_output=True, timeout=2,
        )

    # ── Unified key event dispatch ────────────────────

    def key_down(self, key_name: str) -> None:
        """Send key down event for a keyboard key name."""
        if self.method == "quartz":
            self._quartz_key_event(key_name, down=True)
        elif self.method == "cliclick":
            self._cliclick_key_event(key_name, down=True)
        elif self.method == "xdotool":
            self._xdotool_key_event(key_name, down=True)
        elif self.method == "ydotool":
            self._ydotool_key_event(key_name, down=True)

    def key_up(self, key_name: str) -> None:
        """Send key up event for a keyboard key name."""
        if self.method == "quartz":
            self._quartz_key_event(key_name, down=False)
        elif self.method == "cliclick":
            pass  # cliclick kp: already handles down+up
        elif self.method == "xdotool":
            self._xdotool_key_event(key_name, down=False)
        elif self.method == "ydotool":
            self._ydotool_key_event(key_name, down=False)

    # ── SNES-level helpers ────────────────────────────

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
        """Execute a sequence of (button, duration) tuples."""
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
        if PLATFORM == "macos":
            subprocess.run(
                ["osascript", "-e", 'tell application "RetroArch" to activate'],
                capture_output=True, timeout=3,
            )
        elif PLATFORM == "linux":
            # Try xdotool windowactivate
            if self.method == "xdotool" and self._tool_path:
                # Find the RetroArch window
                result = subprocess.run(
                    ["xdotool", "search", "--name", "RetroArch"],
                    capture_output=True, timeout=3,
                )
                if result.returncode == 0 and result.stdout.strip():
                    window_id = result.stdout.strip().split(b"\n")[0].decode()
                    subprocess.run(
                        ["xdotool", "windowactivate", window_id],
                        capture_output=True, timeout=3,
                    )
            # ydotool doesn't have window management; wmctrl as fallback
            elif shutil.which("wmctrl"):
                subprocess.run(
                    ["wmctrl", "-a", "RetroArch"],
                    capture_output=True, timeout=3,
                )
        time.sleep(0.5)
