# Zelda Player

An AI agent that plays **The Legend of Zelda: A Link to the Past** (SNES) through RetroArch using vision analysis and input simulation.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Zelda Player Agent                    │
│                                                          │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐           │
│  │ Observe  │──▶│ Orient   │──▶│ Decide   │            │
│  │ (vision) │   │ (LLM)    │   │ (LLM)    │            │
│  └──────────┘   └──────────┘   └────┬─────┘            │
│       ▲                             │                   │
│       │        ┌──────────┐          ▼                   │
│       │        │  Verify  │◀─── ┌──────────┐             │
│       └────────┘          │     │   Act    │             │
│              (vision)     │     │ (inputs) │             │
│                           └──────────┘                  │
│                                                          │
├─────────────────────────────────────────────────────────┤
│                     RetroArch Bridge                     │
│  ┌─────────────┐              ┌──────────────┐          │
│  │  NCI (UDP)  │              │   Keyboard   │          │
│  │ port 55355  │              │  Simulation  │          │
│  └─────────────┘              └──────────────┘          │
│  screenshots · save states · status · memory            │
│  pause · frame advance · fast forward                    │
└─────────────────────────────────────────────────────────┘
```

## Components

### RetroArch Bridge
- **NCI (Network Control Interface):** UDP commands on port 55355 for screenshots, save states, status queries, pause/frame-advance, and memory reads.
- **Keyboard Simulation:** macOS `cliclick` for gamepad inputs (RetroArch maps keyboard keys to SNES controls).

### Agent Loop (OODA)
1. **Observe** — Take a screenshot via NCI, analyze with vision model
2. **Orient** — Understand game state: location, HP, objective, obstacles
3. **Decide** — Choose next actions (move, fight, interact, navigate menus)
4. **Act** — Send keyboard inputs to RetroArch
5. **Verify** — Screenshot after actions to confirm results

## Setup

1. Install cliclick: `brew install cliclick`
2. Enable RetroArch NCI: set `network_cmd_enable = "true"` in retroarch.cfg (or use the CLI which patches it)
3. Install the package: `uv pip install -e .`

## Usage

```bash
# Full pipeline: launch RetroArch, load Zelda, play
zelda-player play

# Just launch RetroArch with Zelda loaded
zelda-player launch

# Take a screenshot and analyze game state
zelda-player screenshot

# Send a single command to RetroArch NCI
zelda-player cmd GET_STATUS

# Enable NCI in retroarch.cfg
zelda-player enable-nci
```

## SNES Controller Mapping (RetroArch P1)

| SNES Button | Keyboard Key |
|-------------|-------------|
| D-Pad Up/Down/Left/Right | ↑ ↓ ← → |
| A | x |
| B | z |
| X | s |
| Y | a |
| L | q |
| R | w |
| Select | Right Shift |
| Start | Enter |

## NCI Commands Available

**Action commands** (return responses): `VERSION`, `GET_STATUS`, `GET_CONFIG_PARAM`, `READ_CORE_MEMORY`, `WRITE_CORE_MEMORY`, `LOAD_STATE_SLOT`, `SAVE_FILES`, `LOAD_FILES`, `LOAD_CORE`, `SCREENSHOT`

**State/button commands** (no response): `MENU_TOGGLE`, `PAUSE_TOGGLE`, `FRAMEADVANCE`, `FAST_FORWARD`, `RESET`, `QUIT`, `SAVE_STATE`, `LOAD_STATE`, `STATE_SLOT_PLUS`, `STATE_SLOT_MINUS`
