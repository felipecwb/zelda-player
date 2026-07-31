"""
Screenshot capture and management for RetroArch.

Uses the NCI SCREENSHOT command to trigger RetroArch's internal screenshot,
then finds the most recently created file in the screenshot directory.
"""

from __future__ import annotations

import glob
import os
import time
from pathlib import Path
from typing import Optional

from .nci import RetroArchNCI


class ScreenshotManager:
    """Captures and retrieves screenshots from RetroArch via NCI."""

    def __init__(
        self,
        nci: RetroArchNCI,
        screenshot_dir: Optional[str] = None,
    ):
        self.nci = nci
        self._screenshot_dir = screenshot_dir

    def set_screenshot_dir(self, path: str) -> None:
        """Explicitly set the screenshot directory."""
        self._screenshot_dir = path

    @property
    def screenshot_dir(self) -> str:
        """Get the RetroArch screenshot directory."""
        if self._screenshot_dir:
            return self._screenshot_dir

        # Try to get it from RetroArch config param
        cache_dir = self.nci.get_config_param("cache_directory")
        if cache_dir:
            self._screenshot_dir = cache_dir
            return cache_dir

        # Auto-detect from platform candidates
        from .config import _screenshot_dir_candidates

        for c in _screenshot_dir_candidates():
            if os.path.isdir(c):
                self._screenshot_dir = c
                return c

        # Fallback: /tmp
        shot_dir = "/tmp/zelda-player-screenshots"
        os.makedirs(shot_dir, exist_ok=True)
        self._screenshot_dir = shot_dir
        return shot_dir

    def capture(self, output_path: Optional[str] = None) -> Optional[str]:
        """
        Take a screenshot via NCI and return the file path.

        The NCI SCREENSHOT command tells RetroArch to save a screenshot
        to its configured screenshot directory. We detect the new file
        by comparing before/after file listings.

        Args:
            output_path: If provided, copy the screenshot to this path.

        Returns:
            Path to the screenshot file, or None on failure.
        """
        shot_dir = self.screenshot_dir

        # Record existing screenshots before taking the new one
        before = set(self._list_pngs(shot_dir))

        # Send screenshot command
        self.nci.screenshot()

        # Wait for the new screenshot to appear (up to 3 seconds)
        for _ in range(30):
            time.sleep(0.1)
            after = set(self._list_pngs(shot_dir))
            new_files = after - before
            if new_files:
                # Get the most recent new file
                shot_path = max(new_files, key=os.path.getmtime)
                if output_path:
                    import shutil

                    shutil.copy2(shot_path, output_path)
                    return output_path
                return shot_path

        return None

    @staticmethod
    def _list_pngs(directory: str) -> list[str]:
        """List all PNG and JPG files in a directory."""
        files = glob.glob(os.path.join(directory, "*.png"))
        files.extend(glob.glob(os.path.join(directory, "*.jpg")))
        return files
