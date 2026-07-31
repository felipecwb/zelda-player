#!/usr/bin/env python3
"""
Zelda Player — Gameplay Driver

This script demonstrates the full OODA (Observe-Orient-Decide-Act) loop
for playing Zelda: A Link to the Past. It takes screenshots, saves them,
and optionally sends inputs based on a simple state machine.

For full autonomous play, this should be driven by an LLM that:
1. Receives screenshots
2. Analyzes game state via vision
3. Decides next actions
4. Sends keyboard inputs

Usage:
    python play.py                    # Interactive mode (takes screenshots, waits for commands)
    python play.py --auto             # Automatic mode (simple state machine)
    python play.py --screenshot-only   # Just take screenshots for analysis
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

# Add src to path for direct script execution
sys.path.insert(0, str(Path(__file__).parent / "src"))

from zelda_player.agent import GameAction, ZeldaAgent
from zelda_player.inputs import InputController
from zelda_player.knowledge import GamePhase, GameState
from zelda_player.nci import RetroArchNCI
from zelda_player.screenshots import ScreenshotManager


def interactive_mode(agent: ZeldaAgent, output_dir: Path):
    """Interactive mode: take screenshots, wait for user commands."""
    print("\n🎮 Interactive Mode")
    print("Commands: s=screenshot, w=up, a=left, s=down, d=right,")
    print("          A=button A, B=button B, Start=Enter, Select=RShift")
    print("          save=save state, load=load state, quit=exit")
    print()

    step = 0
    while True:
        try:
            cmd = input(f"[{step}] > ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting...")
            break

        if cmd == "quit" or cmd == "q":
            break
        elif cmd == "screenshot" or cmd == "s":
            path = agent.observe()
            if path:
                print(f"  📸 {path}")
            else:
                print("  ❌ Screenshot failed")
        elif cmd in ("up", "down", "left", "right"):
            agent.move(cmd, 0.3)
            print(f"  Moved {cmd}")
            time.sleep(0.3)
            path = agent.observe()
            if path:
                print(f"  📸 {path}")
        elif cmd == "a":
            agent.tap_button("a")
            print("  Pressed A")
            time.sleep(0.3)
        elif cmd == "b":
            agent.tap_button("b")
            print("  Pressed B")
            time.sleep(0.3)
        elif cmd == "start":
            agent.tap_button("start")
            print("  Pressed Start")
            time.sleep(0.5)
        elif cmd == "select":
            agent.tap_button("select")
            print("  Pressed Select")
            time.sleep(0.3)
        elif cmd == "save":
            agent.save_state()
            print("  💾 State saved")
        elif cmd == "load":
            agent.load_state()
            print("  💾 State loaded")
        elif cmd == "status":
            status = agent.get_game_status()
            if status:
                print(f"  {status['raw']}")
        elif cmd == "menu":
            agent.open_menu()
            print("  Menu opened")
            time.sleep(0.3)
        else:
            print(f"  Unknown command: {cmd}")

        step += 1


def auto_mode(agent: ZeldaAgent, output_dir: Path, max_steps: int):
    """Automatic mode: simple state machine for the title screen and intro."""
    print("\n🤖 Automatic Mode")
    print(f"Max steps: {max_steps}")
    print()

    state = GameState()

    for step in range(max_steps):
        # OBSERVE
        screenshot = agent.observe()
        if not screenshot:
            print(f"[{step}] Screenshot failed — retrying")
            time.sleep(1)
            continue

        # Save screenshot for later analysis
        shot_name = f"step_{step:04d}.png"
        shot_path = output_dir / shot_name
        import shutil

        shutil.copy2(screenshot, shot_path)

        print(f"[{step}] 📸 {shot_name} | Phase: {state.phase.value}")

        # ORIENT + DECIDE + ACT (simple state machine)
        if state.phase == GamePhase.INTRO:
            # On title screen — press Start
            print(f"       Action: Press Start (title screen)")
            agent.tap_button("start", 0.1)
            time.sleep(1)
            state.phase = GamePhase.UNCLE
        elif state.phase == GamePhase.UNCLE:
            # File select — press A to select first file
            print(f"       Action: Press A (file select)")
            agent.tap_button("a", 0.1)
            time.sleep(1)
            # If naming prompt, press Start to confirm
            agent.tap_button("start", 0.1)
            time.sleep(2)
            state.phase = GamePhase.HYRULE_CASTLE
        elif state.phase == GamePhase.HYRULE_CASTLE:
            # In-game — try moving around
            print(f"       Action: Move down (exploring)")
            agent.move("down", 0.5)
            time.sleep(0.5)
            agent.move("right", 0.5)
            time.sleep(0.5)
            state.phase = GamePhase.KAKARIKO_EAST
        else:
            # Default: move around and explore
            directions = ["down", "right", "up", "left"]
            d = directions[step % 4]
            print(f"       Action: Move {d}")
            agent.move(d, 0.3)
            time.sleep(0.5)

    print(f"\n✅ Completed {max_steps} steps")
    print(f"📸 Screenshots saved to: {output_dir}")


def screenshot_only_mode(agent: ZeldaAgent, output_dir: Path, count: int):
    """Just take screenshots for analysis."""
    print(f"\n📸 Screenshot Mode — taking {count} screenshots")
    for i in range(count):
        path = agent.observe()
        if path:
            import shutil

            dest = output_dir / f"frame_{i:04d}.png"
            shutil.copy2(path, dest)
            print(f"  [{i+1}/{count}] {dest}")
        time.sleep(1)


def main():
    parser = argparse.ArgumentParser(description="Zelda Player — Gameplay Driver")
    parser.add_argument(
        "--mode",
        choices=["interactive", "auto", "screenshot"],
        default="interactive",
        help="Run mode",
    )
    parser.add_argument("--max-steps", type=int, default=20, help="Max steps for auto mode")
    parser.add_argument("--count", type=int, default=5, help="Screenshot count for screenshot mode")
    parser.add_argument("--output-dir", default="/tmp/zelda-player", help="Output directory")
    parser.add_argument("--host", default="127.0.0.1", help="RetroArch NCI host")
    parser.add_argument("--port", type=int, default=55355, help="RetroArch NCI port")
    args = parser.parse_args()

    # Setup
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    nci = RetroArchNCI(host=args.host, port=args.port)
    if not nci.is_running():
        print("❌ RetroArch not running or NCI not enabled")
        print("   Run: zelda-player launch")
        sys.exit(1)

    agent = ZeldaAgent(nci=nci)

    # Ensure RetroArch has focus
    agent.inputs.focus_retroarch()
    time.sleep(0.5)

    if args.mode == "interactive":
        interactive_mode(agent, output_dir)
    elif args.mode == "auto":
        auto_mode(agent, output_dir, args.max_steps)
    elif args.mode == "screenshot":
        screenshot_only_mode(agent, output_dir, args.count)


if __name__ == "__main__":
    main()
