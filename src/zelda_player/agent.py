"""
The Zelda Agent — the core OODA game loop.

Observes the game via screenshots, orients via vision analysis,
decides next actions, acts via keyboard simulation, and verifies.

This is designed to be driven by an LLM agent (like Hermes) that
provides the vision analysis and decision-making. The agent module
provides the infrastructure; the LLM provides the intelligence.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .inputs import InputController
from .knowledge import GamePhase, GameState
from .nci import RetroArchNCI
from .screenshots import ScreenshotManager


# ── Action sequences ───────────────────────────────────

# SNES button press durations (seconds)
# These are tuned for SNES game speed (~60fps)
TAP = 0.05      # quick tap
SHORT = 0.1     # short press
MEDIUM = 0.2    # medium press
LONG = 0.5      # long press (hold)


@dataclass
class GameAction:
    """A single game action to perform."""

    button: str          # SNES button or direction
    duration: float = TAP
    description: str = ""

    def to_dict(self) -> dict:
        return {"button": self.button, "duration": self.duration, "description": self.description}


@dataclass
class ZeldaAgent:
    """
    The Zelda ALttP agent.

    This class manages the game loop. The actual vision analysis and
    decision-making is done by the calling LLM — this class provides
    the infrastructure to interact with the game.
    """

    nci: RetroArchNCI = field(default_factory=RetroArchNCI)
    inputs: InputController = field(default_factory=InputController)
    screenshots: ScreenshotManager = field(init=False)
    state: GameState = field(default_factory=GameState)

    # Working directory for screenshots and logs
    work_dir: Path = field(default_factory=lambda: Path("/tmp/zelda-player"))

    def __post_init__(self):
        self.screenshots = ScreenshotManager(self.nci)
        self.work_dir.mkdir(parents=True, exist_ok=True)

    # ── Observation ──────────────────────────────────

    def observe(self) -> Optional[str]:
        """
        Take a screenshot and return its path.

        Returns:
            Path to the screenshot file, or None on failure.
        """
        shot_path = str(self.work_dir / f"frame_{self.state.steps_taken:06d}.png")
        result = self.screenshots.capture(output_path=shot_path)
        if result:
            self.state.last_screenshot = result
            return result
        return None

    def get_game_status(self) -> Optional[dict]:
        """Query RetroArch for current game status."""
        resp = self.nci.get_status()
        if resp and resp.success:
            # Format: GET_STATUS PLAYING system_id,game_basename,crc32=XXXXXXXX
            # or: GET_STATUS PAUSED ...
            parts = resp.raw.split(maxsplit=2)
            if len(parts) >= 2:
                status = parts[1]
                game_info = parts[2] if len(parts) > 2 else ""
                return {"status": status, "game_info": game_info, "raw": resp.raw}
        return None

    # ── Memory read (game state from RAM) ─────────────

    def read_ram(self, address: int, num_bytes: int) -> Optional[bytes]:
        """Read bytes from core memory (SNES address space)."""
        resp = self.nci.read_core_memory(address, num_bytes)
        if resp and resp.success:
            # Parse hex bytes from response
            # Format: READ_CORE_MEMORY <address> <byte1> <byte2> ...
            parts = resp.raw.split()
            if len(parts) > 2:
                hex_bytes = parts[2:]
                return bytes(int(h, 16) for h in hex_bytes)
        return None

    # ── Action ────────────────────────────────────────

    def act(self, actions: list[GameAction]) -> None:
        """Execute a sequence of game actions."""
        for action in actions:
            self.inputs.hold(action.button, action.duration)
            time.sleep(0.03)  # small gap between inputs
        self.state.steps_taken += len(actions)

    def move(self, direction: str, duration: float = MEDIUM) -> None:
        """Move in a direction."""
        self.act([GameAction(direction, duration, f"move {direction}")])

    def tap_button(self, button: str, duration: float = TAP) -> None:
        """Tap a single button."""
        self.act([GameAction(button, duration, f"tap {button}")])

    def advance_dialog(self) -> None:
        """Press A repeatedly to advance dialog."""
        for _ in range(3):
            self.tap_button("a", TAP)
            time.sleep(0.15)

    def open_menu(self) -> None:
        """Open the start menu."""
        self.tap_button("start")

    def close_menu(self) -> None:
        """Close the start menu (press start again or B)."""
        self.tap_button("start")

    # ── Save / Load ───────────────────────────────────

    def save_state(self, slot: Optional[int] = None) -> None:
        """Save state to a slot (or current slot if None)."""
        if slot is not None:
            # Navigate to the right slot
            current = 1
            # We don't know current slot, so we just use SAVE_STATE
            # For specific slots, use LOAD_STATE_SLOT (which also works for saves in RA)
            # Actually, NCI doesn't have SAVE_STATE_SLOT, so we use state slot navigation
            self.nci.state_slot_minus()  # reset-ish
            for _ in range(slot - 1):
                self.nci.state_slot_plus()
        self.nci.save_state()

    def load_state(self, slot: Optional[int] = None) -> None:
        """Load state from a slot."""
        if slot is not None:
            self.nci.load_state_slot(slot)
        else:
            self.nci.load_state()

    # ── The main loop (driven externally) ─────────────

    def step(self, actions: list[GameAction]) -> Optional[str]:
        """
        Execute one OODA step: act, then observe.

        Returns the screenshot path from the observation phase.
        """
        self.act(actions)
        time.sleep(0.3)  # let animations settle
        return self.observe()

    def run_loop(
        self,
        max_steps: int = 1000,
        step_callback: Optional[callable] = None,
    ) -> None:
        """
        Run the agent loop.

        The step_callback is called each iteration with (agent, screenshot_path)
        and should return a list of GameActions to execute. If it returns None
        or [], the loop stops.
        """
        for i in range(max_steps):
            screenshot = self.observe()
            if not screenshot:
                print(f"Step {i}: Failed to capture screenshot")
                time.sleep(1)
                continue

            if step_callback is None:
                print(f"Step {i}: Screenshot saved to {screenshot}")
                print("  (no callback provided — stopping)")
                break

            actions = step_callback(self, screenshot)
            if not actions:
                print(f"Step {i}: No actions returned — stopping")
                break

            self.act(actions)
            time.sleep(0.3)

        print(f"\nAgent finished after {self.state.steps_taken} total actions")
