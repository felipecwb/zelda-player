"""
RetroArch Network Control Interface (NCI) client.

Communicates with RetroArch over UDP on port 55355 (default).
Supports both action commands (which return responses) and
state/button commands (which are fire-and-forget).
"""

from __future__ import annotations

import socket
import time
from dataclasses import dataclass, field
from typing import Optional

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 55355
DEFAULT_TIMEOUT = 3.0  # seconds to wait for a response


@dataclass
class NCIResponse:
    """Response from a RetroArch NCI command."""

    command: str
    raw: str
    success: bool = True
    error: Optional[str] = None

    def __repr__(self) -> str:
        status = "OK" if self.success else "ERR"
        return f"<NCIResponse [{status}] {self.command}: {self.raw}>"


class RetroArchNCI:
    """Client for RetroArch's Network Control Interface."""

    def __init__(
        self,
        host: str = DEFAULT_HOST,
        port: int = DEFAULT_PORT,
        timeout: float = DEFAULT_TIMEOUT,
    ):
        self.host = host
        self.port = port
        self.timeout = timeout

    def send(self, command: str, wait_response: bool = True) -> Optional[NCIResponse]:
        """
        Send a command to RetroArch over UDP.

        Args:
            command: The NCI command string (e.g. "GET_STATUS", "SCREENSHOT")
            wait_response: If True, wait up to self.timeout for a response.
                Action commands return responses; state commands don't.

        Returns:
            NCIResponse if a response was received, None otherwise.
        """
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.settimeout(self.timeout if wait_response else 0.5)
            payload = command.encode("ascii")
            sock.sendto(payload, (self.host, self.port))

            if not wait_response:
                return None

            try:
                data, _ = sock.recvfrom(4096)
                raw = data.decode("ascii", errors="replace").strip()
                return NCIResponse(
                    command=command,
                    raw=raw,
                    success=not raw.endswith("-1"),
                )
            except socket.timeout:
                # State commands don't respond — that's fine
                return None
        finally:
            sock.close()

    # ── Convenience methods ──────────────────────────────────

    def get_status(self) -> Optional[NCIResponse]:
        """Get current emulation status (PLAYING/PAUSED, game info)."""
        return self.send("GET_STATUS")

    def get_version(self) -> Optional[NCIResponse]:
        """Get RetroArch version."""
        return self.send("VERSION")

    def screenshot(self) -> Optional[NCIResponse]:
        """Take a screenshot (saved to RetroArch's screenshot directory)."""
        return self.send("SCREENSHOT")

    def pause_toggle(self) -> None:
        """Toggle pause."""
        self.send("PAUSE_TOGGLE", wait_response=False)

    def frame_advance(self) -> None:
        """Advance one frame while paused."""
        self.send("FRAMEADVANCE", wait_response=False)

    def fast_forward_toggle(self) -> None:
        """Toggle fast forward."""
        self.send("FAST_FORWARD", wait_response=False)

    def reset(self) -> None:
        """Reset the current game."""
        self.send("RESET", wait_response=False)

    def save_state(self) -> None:
        """Save state to current slot."""
        self.send("SAVE_STATE", wait_response=False)

    def load_state(self) -> None:
        """Load state from current slot."""
        self.send("LOAD_STATE", wait_response=False)

    def load_state_slot(self, slot: int) -> Optional[NCIResponse]:
        """Load a save state from a specific slot (1-based)."""
        return self.send(f"LOAD_STATE_SLOT {slot}")

    def state_slot_plus(self) -> None:
        """Increment the save state slot."""
        self.send("STATE_SLOT_PLUS", wait_response=False)

    def state_slot_minus(self) -> None:
        """Decrement the save state slot."""
        self.send("STATE_SLOT_MINUS", wait_response=False)

    def save_files(self) -> Optional[NCIResponse]:
        """Save SRAM to disk."""
        return self.send("SAVE_FILES")

    def load_files(self) -> Optional[NCIResponse]:
        """Load SRAM from disk."""
        return self.send("LOAD_FILES")

    def read_core_memory(self, address: int, num_bytes: int) -> Optional[NCIResponse]:
        """Read bytes from core memory (system address space)."""
        return self.send(f"READ_CORE_MEMORY {address:x} {num_bytes}")

    def write_core_memory(self, address: int, data: bytes) -> Optional[NCIResponse]:
        """Write bytes to core memory (system address space)."""
        hex_data = " ".join(f"{b:02X}" for b in data)
        return self.send(f"WRITE_CORE_MEMORY {address:x} {hex_data}")

    def read_core_ram(self, address: int, num_bytes: int) -> Optional[NCIResponse]:
        """Read bytes from core RAM (achievement address space)."""
        return self.send(f"READ_CORE_RAM {address:x} {num_bytes}")

    def quit(self) -> None:
        """Quit RetroArch."""
        self.send("QUIT", wait_response=False)

    def is_running(self) -> bool:
        """Check if RetroArch is running and NCI is reachable."""
        resp = self.get_version()
        return resp is not None and resp.success

    def get_config_param(self, param: str) -> Optional[str]:
        """Query a configuration parameter value."""
        resp = self.send(f"GET_CONFIG_PARAM {param}")
        if resp and resp.success:
            # Response format: "GET_CONFIG_PARAM <param> <value>"
            parts = resp.raw.split(maxsplit=2)
            if len(parts) >= 3:
                return parts[2]
        return None

    def get_screenshot_dir(self) -> Optional[str]:
        """Get the screenshot directory path."""
        return self.get_config_param("cache_directory")
