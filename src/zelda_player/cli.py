"""
CLI interface for the Zelda Player.

Usage:
    zelda-player verify          # Check all paths and dependencies
    zelda-player enable-nci      # Enable RetroArch NCI in config
    zelda-player launch          # Launch RetroArch with Zelda
    zelda-player status          # Query RetroArch status via NCI
    zelda-player cmd <CMD>       # Send a raw NCI command
    zelda-player screenshot      # Take a screenshot
    zelda-player play            # Full autonomous play loop
    zelda-player map-keys       # Show SNES→keyboard mapping
"""

from __future__ import annotations

import json
import os
import sys
import time

import click

from .agent import GameAction, ZeldaAgent
from .inputs import SNES_TO_KEYBOARD, InputController
from .knowledge import GamePhase, GameState
from .launcher import (
    RA_BINARY,
    RA_CONFIG,
    RA_CORES,
    SNES9X_CORE,
    ZELDA_ROM,
    RetroArchLauncher,
)
from .nci import DEFAULT_HOST, DEFAULT_PORT, RetroArchNCI


@click.group()
@click.option("--host", default=DEFAULT_HOST, help="RetroArch NCI host")
@click.option("--port", default=DEFAULT_PORT, type=int, help="RetroArch NCI port")
@click.pass_context
def cli(ctx, host, port):
    """Zelda Player — AI agent for Zelda: A Link to the Past via RetroArch."""
    ctx.ensure_object(dict)
    ctx.obj["host"] = host
    ctx.obj["port"] = port


@cli.command()
def verify():
    """Verify all paths and dependencies exist."""
    click.echo("═" * 50)
    click.echo("  Zelda Player — Environment Verification")
    click.echo("═" * 50)

    # Check paths
    paths = RetroArchLauncher.verify_paths()
    all_ok = True
    for name, exists in paths.items():
        icon = "✅" if exists else "❌"
        click.echo(f"  {icon} {name}: {'found' if exists else 'MISSING'}")
        if not exists:
            all_ok = False

    # Check cliclick
    import shutil

    cliclick = shutil.which("cliclick")
    icon = "✅" if cliclick else "⚠️ "
    click.echo(f"  {icon} cliclick: {cliclick or 'not found (will use AppleScript)'}")

    # Check NCI config
    with open(RA_CONFIG, "r") as f:
        config = f.read()
    nci_enabled = 'network_cmd_enable = "true"' in config
    icon = "✅" if nci_enabled else "⚠️ "
    click.echo(f"  {icon} NCI enabled: {nci_enabled}")

    # Check NCI reachability (if RetroArch is running)
    nci = RetroArchNCI()
    if nci.is_running():
        click.echo(f"  ✅ RetroArch NCI: reachable")
        status = nci.get_status()
        if status:
            click.echo(f"     Status: {status.raw}")
    else:
        click.echo(f"  ⚠️  RetroArch NCI: not reachable (is RetroArch running?)")

    click.echo("═" * 50)
    if all_ok:
        click.echo("  ✅ All paths verified — ready to play!")
    else:
        click.echo("  ❌ Some paths missing — check above")
        sys.exit(1)


@cli.command(name="enable-nci")
def enable_nci():
    """Enable RetroArch Network Control Interface in config."""
    launcher = RetroArchLauncher()
    launcher.enable_nci()
    click.echo("✅ NCI enabled in retroarch.cfg (port 55355)")
    click.echo("   Restart RetroArch for changes to take effect.")


@cli.command(name="disable-nci")
def disable_nci():
    """Disable RetroArch NCI in config."""
    launcher = RetroArchLauncher()
    launcher.disable_nci()
    click.echo("✅ NCI disabled in retroarch.cfg")


@cli.command()
@click.option("--fullscreen/--windowed", default=False, help="Launch fullscreen")
@click.pass_context
def launch(ctx, fullscreen):
    """Launch RetroArch with Zelda loaded."""
    host = ctx.obj.get("host", DEFAULT_HOST)
    port = ctx.obj.get("port", DEFAULT_PORT)

    launcher = RetroArchLauncher()

    # Ensure NCI is enabled
    click.echo("Enabling NCI...")
    launcher.enable_nci(port)

    # Verify paths
    paths = RetroArchLauncher.verify_paths()
    for name, ok in paths.items():
        if not ok:
            click.echo(f"❌ Missing: {name}", err=True)
            sys.exit(1)

    click.echo(f"Launching RetroArch with Snes9X + Zelda...")
    click.echo(f"  Binary: {RA_BINARY}")
    click.echo(f"  Core:   {SNES9X_CORE}")
    click.echo(f"  ROM:    {ZELDA_ROM.split('#')[0]}")

    proc = launcher.launch(load_rom=True, fullscreen=fullscreen)

    click.echo(f"\nRetroArch PID: {proc.pid}")
    click.echo("Waiting for NCI to become available...")

    nci = RetroArchNCI(host=host, port=port)
    for i in range(30):  # 30 seconds
        time.sleep(1)
        if nci.is_running():
            click.echo(f"✅ RetroArch NCI reachable after {i+1}s")
            status = nci.get_status()
            if status:
                click.echo(f"   Status: {status.raw}")
            return
    click.echo("⚠️  NCI not reachable after 30s — check RetroArch manually", err=True)


@cli.command()
@click.pass_context
def status(ctx):
    """Query RetroArch status via NCI."""
    host = ctx.obj.get("host", DEFAULT_HOST)
    port = ctx.obj.get("port", DEFAULT_PORT)

    nci = RetroArchNCI(host=host, port=port)
    if not nci.is_running():
        click.echo("❌ RetroArch not running or NCI not enabled", err=True)
        sys.exit(1)

    resp = nci.get_status()
    click.echo(f"Status: {resp.raw if resp else 'no response'}")

    ver = nci.get_version()
    if ver:
        click.echo(f"Version: {ver.raw}")

    # Try to get screenshot dir
    screenshot_dir = nci.get_config_param("cache_directory")
    if screenshot_dir:
        click.echo(f"Cache dir: {screenshot_dir}")


@cli.command()
@click.argument("command")
@click.pass_context
def cmd(ctx, command):
    """Send a raw NCI command to RetroArch."""
    host = ctx.obj.get("host", DEFAULT_HOST)
    port = ctx.obj.get("port", DEFAULT_PORT)

    nci = RetroArchNCI(host=host, port=port)
    resp = nci.send(command)

    if resp:
        click.echo(f"Response: {resp.raw}")
    else:
        click.echo("(no response — state command sent)")


@cli.command()
@click.option("--output", "-o", default=None, help="Output file path")
@click.pass_context
def screenshot(ctx, output):
    """Take a screenshot via NCI."""
    host = ctx.obj.get("host", DEFAULT_HOST)
    port = ctx.obj.get("port", DEFAULT_PORT)

    nci = RetroArchNCI(host=host, port=port)
    if not nci.is_running():
        click.echo("❌ RetroArch not running or NCI not enabled", err=True)
        sys.exit(1)

    from .screenshots import ScreenshotManager

    mgr = ScreenshotManager(nci)
    path = mgr.capture(output_path=output)

    if path:
        click.echo(f"✅ Screenshot: {path}")
    else:
        click.echo("❌ Screenshot failed", err=True)
        sys.exit(1)


@cli.command(name="map-keys")
def map_keys():
    """Show the SNES → keyboard mapping."""
    click.echo("\nSNES Controller → Keyboard Mapping (RetroArch P1)")
    click.echo("═" * 45)
    for snes, key in sorted(SNES_TO_KEYBOARD.items()):
        click.echo(f"  {snes:10s}  →  {key}")
    click.echo("═" * 45)


@cli.command()
@click.option("--max-steps", default=10, help="Max steps before stopping")
@click.pass_context
def play(ctx, max_steps):
    """
    Start the autonomous play loop.

    This requires RetroArch to be running with Zelda loaded and NCI enabled.
    The agent will take screenshots, analyze them, and send inputs.
    """
    host = ctx.obj.get("host", DEFAULT_HOST)
    port = ctx.obj.get("port", DEFAULT_PORT)

    nci = RetroArchNCI(host=host, port=port)
    if not nci.is_running():
        click.echo("❌ RetroArch not running or NCI not enabled", err=True)
        click.echo("   Run 'zelda-player launch' first.", err=True)
        sys.exit(1)

    agent = ZeldaAgent(nci=nci)

    click.echo("═" * 50)
    click.echo("  Zelda Player — Autonomous Play Mode")
    click.echo("═" * 50)
    click.echo(f"  Max steps: {max_steps}")
    click.echo(f"  NCI: {host}:{port}")

    # Check game status
    status = agent.get_game_status()
    if status:
        click.echo(f"  Game: {status['raw']}")
    click.echo("═" * 50)

    # Initial screenshot
    click.echo("\n[Step 0] Taking initial screenshot...")
    shot = agent.observe()
    if shot:
        click.echo(f"  Screenshot: {shot}")
        click.echo(f"\n  📸 Screenshot ready for analysis: {shot}")
        click.echo(f"  Use vision_analyze on this path to analyze game state.")
        click.echo(f"  Then provide actions to execute.")
    else:
        click.echo("  ❌ Failed to take screenshot", err=True)


@cli.command()
@click.argument("button")
@click.option("--duration", "-d", default=0.2, type=float, help="Hold duration (seconds)")
@click.pass_context
def press(ctx, button, duration):
    """Press a SNES button (up/down/left/right/a/b/x/y/l/r/select/start)."""
    host = ctx.obj.get("host", DEFAULT_HOST)
    port = ctx.obj.get("port", DEFAULT_PORT)

    inputs = InputController()
    click.echo(f"Pressing {button} for {duration}s...")
    inputs.hold(button, duration)
    click.echo("Done.")


if __name__ == "__main__":
    cli()
