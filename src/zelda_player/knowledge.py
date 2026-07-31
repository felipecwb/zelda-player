"""
Zelda ALttP game knowledge and constants.

Contains information about the game structure, dungeon order, items,
and strategies that the agent uses to make decisions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class GamePhase(Enum):
    """Major phases of ALttP progression."""

    INTRO = "intro"                      # Title screen, naming Link
    UNCLE = "uncle"                      # Uncle's basement, get sword
    HYRULE_CASTLE = "hyrule_castle"      # Rescue Zelda
    SANCTUARY = "sanctuary"              # Deliver Zelda to Sanctuary
    KAKARIKO_EAST = "kakariko_east"      # Eastern Palace approach
    EASTERN_PALACE = "eastern_palace"    # First dungeon
    DESERT_PALACE = "desert_palace"      # Second dungeon
    TOWER_OF_HER_A = "tower_of_hera_a"   # Tower of Hera (Light World)
    MASTERSWORD = "mastersword"          # Get Master Sword
    HYRULE_CASTLE_TOWER = "castle_tower" # Agahnim fight
    DARK_WORLD = "dark_world"           # Dark World exploration
    DARK_PALACES = "dark_palaces"       # Dark World dungeons
    GANONS_TOWER = "ganons_tower"        # Final dungeon
    CREDITS = "credits"                  # Game complete


# Dungeon order (Light World)
LIGHT_WORLD_DUNGEONS = [
    "Eastern Palace",
    "Desert Palace",
    "Tower of Hera",
]

# Dungeon order (Dark World)
DARK_WORLD_DUNGEONS = [
    "Dark Palace",
    "Waterfall Dungeon",
    "Skull Woods",
    "Thieves' Town",
    "Ice Palace",
    "Misery Mire",
    "Turtle Rock",
]

# Key items and their locations (simplified progression)
CRITICAL_ITEMS = {
    "Lantern": "Eastern Palace area / shops",
    "Boomerang": "Kakariko Village shop",
    "Bombs": "Various shops / drops",
    "Fighter's Sword": "Uncle's basement",
    "Bow": "Eastern Palace",
    "Pegasus Boots": "Eastern Palace",
    "Magic Hammer": "Desert Palace",
    "Fire Rod": "Desert Palace",
    "Ice Rod": "Lake Hylia cave",
    "Hookshot": "Great Swamp / Dark Palace",
    "Power Glove": "Desert Palace",
    "Titan's Mitt": "Dark World dungeon",
    "Magic Cape": "Dark World shop",
    "Magic Mirror": "Death Mountain / Great Swamp",
    "Moon Pearl": "Tower of Hera",
    "Master Sword": "Lost Woods (after 3 pendants)",
    "Lamp": "Starting area",
    "Flute": "Kakariko Village (boy + birds)",
    "Shovel": "Kakariko Village (borrow)",
    "Book of Mudora": "Kakariko Village library",
    "Magic Powder": "Magic Shop (mushroom first)",
    "Bug Catching Net": "Kakariko Village (sick kid)",
    "Cane of Somaria": "Dark World dungeon",
    "Cane of Byrna": "Dark World cave",
}

# Pendant order (Light World dungeons → pendants)
PENDANTS = {
    "Eastern Palace": "Courage (green)",
    "Desert Palace": "Power (red)",
    "Tower of Hera": "Wisdom (blue)",
}

# Crystals (Dark World dungeons → maidens)
CRYSTAL_DUNGEONS = {
    "Dark Palace": "1st Maiden",
    "Waterfall Dungeon": "2nd Maiden",
    "Skull Woods": "3rd Maiden",
    "Thieves' Town": "4th Maiden",
    "Ice Palace": "5th Maiden",
    "Misery Mire": "6th Maiden",
    "Turtle Rock": "7th Maiden",
}


@dataclass
class GameState:
    """Tracks what the agent knows about the current game state."""

    phase: GamePhase = GamePhase.INTRO
    current_location: str = "unknown"
    has_sword: bool = False
    pendants_collected: list[str] = field(default_factory=list)
    crystals_collected: list[str] = field(default_factory=list)
    inventory: list[str] = field(default_factory=list)
    hearts: int = 3
    max_hearts: int = 3
    magic: int = 0
    max_magic: int = 0
    rupees: int = 0
    keys: int = 0
    current_objective: str = "Start the game"
    steps_taken: int = 0
    last_screenshot: Optional[str] = None
    stuck_count: int = 0
    notes: list[str] = field(default_factory=list)

    def summary(self) -> str:
        """Human-readable state summary."""
        return (
            f"Phase: {self.phase.value} | "
            f"Location: {self.current_location} | "
            f"Hearts: {self.hearts}/{self.max_hearts} | "
            f"Rupees: {self.rupees} | "
            f"Pendants: {', '.join(self.pendants_collected) or 'none'} | "
            f"Crystals: {len(self.crystals_collected)}/7 | "
            f"Objective: {self.current_objective}"
        )
