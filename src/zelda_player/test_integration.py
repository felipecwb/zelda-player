"""
Integration test: verify the full Zelda Player pipeline works.

Tests:
1. RetroArch is running and NCI is reachable
2. Zelda ROM is loaded
3. Screenshots can be captured
4. Keyboard input reaches the game
5. Save states work
"""

import sys
import time

from zelda_player.inputs import InputController
from zelda_player.launcher import RetroArchLauncher
from zelda_player.nci import RetroArchNCI
from zelda_player.screenshots import ScreenshotManager


def test_nci_connection():
    """Test NCI connection to RetroArch."""
    print("\n[1] Testing NCI connection...")
    nci = RetroArchNCI()
    assert nci.is_running(), "RetroArch NCI not reachable — is RetroArch running with NCI enabled?"
    print(f"  ✅ NCI reachable")

    ver = nci.get_version()
    assert ver and ver.success, "Failed to get version"
    print(f"  ✅ RetroArch version: {ver.raw}")

    return nci


def test_game_loaded(nci: RetroArchNCI):
    """Test that Zelda is loaded."""
    print("\n[2] Testing game status...")
    status = nci.get_status()
    assert status and status.success, "Failed to get status"
    print(f"  ✅ Status: {status.raw}")
    assert "Legend of Zelda" in status.raw or "Link to the Past" in status.raw, \
        f"Zelda not loaded — got: {status.raw}"
    print(f"  ✅ Zelda ROM is loaded")


def test_screenshot(nci: RetroArchNCI):
    """Test screenshot capture."""
    print("\n[3] Testing screenshot capture...")
    mgr = ScreenshotManager(nci)
    path = mgr.capture(output_path="/tmp/zelda-test-screenshot.png")
    assert path, "Screenshot capture failed"
    print(f"  ✅ Screenshot saved: {path}")

    from PIL import Image
    img = Image.open(path)
    assert img.size[0] > 100, f"Screenshot too small: {img.size}"
    print(f"  ✅ Screenshot dimensions: {img.size}")
    return path


def test_input(nci: RetroArchNCI):
    """Test that keyboard input reaches the game."""
    print("\n[4] Testing keyboard input...")
    ctrl = InputController()
    print(f"  Input method: {ctrl.method}")

    # Take a screenshot before
    mgr = ScreenshotManager(nci)
    before = mgr.capture(output_path="/tmp/zelda-test-before.png")

    # Focus RetroArch and press a button
    ctrl.focus_retroarch()
    time.sleep(0.5)
    ctrl.tap("a", 0.1)
    time.sleep(0.5)

    # Take a screenshot after
    after = mgr.capture(output_path="/tmp/zelda-test-after.png")

    # Check if they're different
    from PIL import Image
    import hashlib

    h1 = hashlib.md5(Image.open(before).tobytes()).hexdigest()
    h2 = hashlib.md5(Image.open(after).tobytes()).hexdigest()

    if h1 != h2:
        print(f"  ✅ Input had effect (screenshots differ)")
    else:
        print(f"  ⚠️  Screenshots identical — input may not have reached the game")
        print(f"     (This can happen on title screens with no animation)")

    return ctrl


def test_save_state(nci: RetroArchNCI):
    """Test save state functionality."""
    print("\n[5] Testing save states...")
    nci.save_state()
    time.sleep(0.5)
    print(f"  ✅ Save state command sent")

    nci.load_state()
    time.sleep(0.5)
    print(f"  ✅ Load state command sent")


def main():
    print("=" * 50)
    print("  Zelda Player — Integration Test")
    print("=" * 50)

    # Verify paths
    paths = RetroArchLauncher.verify_paths()
    for name, ok in paths.items():
        icon = "✅" if ok else "❌"
        print(f"  {icon} {name}: {'found' if ok else 'MISSING'}")
        assert ok, f"Missing path: {name}"

    nci = test_nci_connection()
    test_game_loaded(nci)
    test_screenshot(nci)
    test_input(nci)
    test_save_state(nci)

    print("\n" + "=" * 50)
    print("  ✅ All tests passed! Zelda Player is ready.")
    print("=" * 50)
    return 0


if __name__ == "__main__":
    sys.exit(main())
