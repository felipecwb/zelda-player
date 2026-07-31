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
    zelda-player map-keys        # Show SNES→keyboard mapping
    zelda-player config          # Show resolved platform configuration
    zelda-player press <BTN>     # Press a SNES button

Environment variables (override auto-detection):
    ZELDA_RA_BINARY     — RetroArch executable path
    ZELDA_RA_CONFIG      — retroarch.cfg path
    ZELDA_RA_CORES       — cores directory
    ZELDA_SNES9X_CORE    — Snes9X core path
    ZELDA_ROM            — ROM path (with #archive member if zip)
    ZELDA_SCREENSHOT_DIR — screenshot directory
"""

from __future__ import annotations

import os
import sys
import time

import click

from .agent import GameAction, ZeldaAgent
from .config import PlatformConfig, detect_platform
from .inputs import SNES_TO_KEYBOARD, InputController
from .knowledge import GamePhase, GameState
from .launcher import RetroArchLauncher
from .nci import DEFAULT_HOST, DEFAULT_PORT, RetroArchNCI

PLATFORM = detect_platform()


def _get_config(ctx) -> PlatformConfig:
    """Get PlatformConfig from context or create one."""
    if "config" not in ctx.obj:
        ctx.obj["config"] = PlatformConfig.autodetect()
    return ctx.obj["config"]


@click.group()
@click.option("--host", default=DEFAULT_HOST, help="RetroArch NCI host")
@click.option("--port", default=DEFAULT_PORT, type=int, help="RetroArch NCI port")
@click.option("--ra-binary", default=None, help="Override RetroArch binary path")
@click.option("--ra-config", default=None, help="Override retroarch.cfg path")
@click.option("--core", default=None, help="Override Snes9X core path")
@click.option("--rom", default=None, help="Override ROM path")
@click.option("--screenshot-dir", default=None, help="Override screenshot directory")
@click.pass_context
def cli(ctx, host, port, ra_binary, ra_config, core, rom, screenshot_dir):
    """Zelda Player — AI agent for Zelda: A Link to the Past via RetroArch."""
    ctx.ensure_object(dict)
    ctx.obj["host"] = host
    ctx.obj["port"] = port

    # Build platform config, applying any CLI overrides
    cfg = PlatformConfig.autodetect()
    if ra_binary:
        cfg.ra_binary = ra_binary
    if ra_config:
        cfg.ra_config = ra_config
    if core:
        cfg.snes9x_core = core
    if rom:
        cfg.rom = rom
    if screenshot_dir:
        cfg.screenshot_dir = screenshot_dir
    ctx.obj["config"] = cfg


@cli.command()
@click.pass_context
def verify(ctx):
    """Verify all paths and dependencies exist."""
    cfg = _get_config(ctx)

    click.echo("=" * 55)
    click.echo("  Zelda Player — Environment Verification")
    click.echo(f"  Platform: {cfg.platform}")
    click.echo("=" * 55)

    # Check paths
    paths = cfg.verify()
    all_ok = True
    for name, exists in paths.items():
        icon = "✅" if exists else "❌"
        click.echo(f"  {icon} {name}: {'found' if exists else 'MISSING'}")
        if not exists:
            all_ok = False

    # Check input method
    import shutil

    ctrl = InputController()
    icon = "✅" if ctrl.method != "none" else "❌"
    click.echo(f"  {icon} input method: {ctrl.method}")

    if PLATFORM == "macos":
        cliclick = shutil.which("cliclick")
        icon = "✅" if cliclick else "⚠️ "
        click.echo(f"  {icon} cliclick: {cliclick or 'not found (fallback)'}")
    elif PLATFORM == "linux":
        for tool in ["xdotool", "ydotool", "wmctrl"]:
            path = shutil.which(tool)
            icon = "✅" if path else "⚠️ "
            click.echo(f"  {icon} {tool}: {path or 'not found'}")

    # Check NCI config
    if cfg.ra_config and os.path.isfile(cfg.ra_config):
        with open(cfg.ra_config, "r") as f:
            config_text = f.read()
        nci_enabled = 'network_cmd_enable = "true"' in config_text
        icon = "✅" if nci_enabled else "⚠️ "
        click.echo(f"  {icon} NCI enabled: {nci_enabled}")
    else:
        click.echo(f"  ⚠️  NCI enabled: unknown (config not found)")

    # Check NCI reachability
    nci = RetroArchNCI()
    if nci.is_running():
        click.echo(f"  ✅ RetroArch NCI: reachable")
        status = nci.get_status()
        if status:
            click.echo(f"     Status: {status.raw}")
    else:
        click.echo(f"  ⚠️  RetroArch NCI: not reachable (is RetroArch running?)")

    click.echo("=" * 55)
    if all_ok and ctrl.method != "none":
        click.echo("  ✅ All checks passed — ready to play!")
    else:
        click.echo("  ❌ Some checks failed — see above")
        sys.exit(1)


@cli.command()
@click.pass_context
def config(ctx):
    """Show resolved platform configuration."""
    cfg = _get_config(ctx)
    click.echo(cfg.summary())


@cli.command(name="enable-nci")
@click.pass_context
def enable_nci(ctx):
    """Enable RetroArch Network Control Interface in config."""
    launcher = RetroArchLauncher(_get_config(ctx))
    launcher.enable_nci()
    launcher.enable_screenshot_dir()
    click.echo("✅ NCI enabled in retroarch.cfg (port 55355)")
    click.echo("✅ Screenshot directory configured")
    click.echo("   Restart RetroArch for changes to take effect.")


@cli.command(name="disable-nci")
@click.pass_context
def disable_nci(ctx):
    """Disable RetroArch NCI in config."""
    launcher = RetroArchLauncher(_get_config(ctx))
    launcher.disable_nci()
    click.echo("✅ NCI disabled in retroarch.cfg")


@cli.command()
@click.option("--fullscreen/--windowed", default=False, help="Launch fullscreen")
@click.pass_context
def launch(ctx, fullscreen):
    """Launch RetroArch with Zelda loaded."""
    host = ctx.obj.get("host", DEFAULT_HOST)
    port = ctx.obj.get("port", DEFAULT_PORT)
    cfg = _get_config(ctx)

    launcher = RetroArchLauncher(cfg)

    # Ensure NCI is enabled
    click.echo("Enabling NCI...")
    try:
        launcher.enable_nci()
        launcher.enable_screenshot_dir()
    except FileNotFoundError as e:
        click.echo(f"❌ {e}", err=True)
        click.echo("   Set ZELDA_RA_CONFIG or --ra-config to point to your retroarch.cfg", err=True)
        sys.exit(1)

    # Verify paths
    paths = launcher.verify_paths()
    for name, ok in paths.items():
        if not ok:
            click.echo(f"❌ Missing: {name}", err=True)
            if name == "rom":
                click.echo("   Set ZELDA_ROM or --rom to point to your Zelda ROM", err=True)
            elif name == "snes9x_core":
                click.echo("   Set ZELDA_SNES9X_CORE or --core to point to the Snes9X core", err=True)
            elif name == "binary":
                click.echo("   Set ZELDA_RA_BINARY or --ra-binary to point to the RetroArch binary", err=True)
            click.echo(f"   Run 'zelda-player config' to see what was detected.", err=True)
            sys.exit(1)

    click.echo(f"Launching RetroArch with Snes9X + Zelda...")
    click.echo(f"  Binary: {launcher.binary}")
    click.echo(f"  Core:   {launcher.core}")
    click.echo(f"  ROM:    {launcher.rom.split('#')[0] if launcher.rom else '?'}")

    proc = launcher.launch(load_rom=True, fullscreen=fullscreen)

    click.echo(f"\nRetroArch PID: {proc.pid}")
    click.echo("Waiting for NCI to become available...")

    nci = RetroArchNCI(host=host, port=port)
    for i in range(30):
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

    cfg = _get_config(ctx)
    from .screenshots import ScreenshotManager

    mgr = ScreenshotManager(nci, screenshot_dir=cfg.screenshot_dir)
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
    click.echo("=" * 45)
    for snes, key in sorted(SNES_TO_KEYBOARD.items()):
        click.echo(f"  {snes:10s}  →  {key}")
    click.echo("=" * 45)


@cli.command()
@click.option("--max-steps", default=10, help="Max steps before stopping")
@click.pass_context
def play(ctx, max_steps):
    """Start the autonomous play loop."""
    host = ctx.obj.get("host", DEFAULT_HOST)
    port = ctx.obj.get("port", DEFAULT_PORT)

    nci = RetroArchNCI(host=host, port=port)
    if not nci.is_running():
        click.echo("❌ RetroArch not running or NCI not enabled", err=True)
        click.echo("   Run 'zelda-player launch' first.", err=True)
        sys.exit(1)

    agent = ZeldaAgent(nci=nci)

    click.echo("=" * 50)
    click.echo("  Zelda Player — Autonomous Play Mode")
    click.echo("=" * 50)
    click.echo(f"  Platform: {PLATFORM}")
    click.echo(f"  Input: {agent.inputs.method}")
    click.echo(f"  Max steps: {max_steps}")
    click.echo(f"  NCI: {host}:{port}")

    status = agent.get_game_status()
    if status:
        click.echo(f"  Game: {status['raw']}")
    click.echo("=" * 50)

    # Ensure RetroArch has focus
    agent.inputs.focus_retroarch()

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
    inputs = InputController()
    click.echo(f"Input method: {inputs.method}")
    click.echo(f"Pressing {button} for {duration}s...")
    inputs.hold(button, duration)
    click.echo("Done.")


if __name__ == "__main__":
    cli()
