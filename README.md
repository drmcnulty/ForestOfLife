# ForestOfLife
![Animated Webp Simulation Demo at 2 FPS](FOL_Demo_Anim.webp)

A Conway's-Game-of-Life-style forest simulation on a **hexagonal grid**, written in
Python with **pygame**. Each hexagonal tile is `grass`, `tree`, `dead tree`, `fire`
or `ash`, and every tile changes state according to its six neighbours and the
number of turns that have passed.

## AI Disclosure
This simulation was initiated from [initial_prompt.md](initial_prompt.md), which contains the vast majority of human-written content in this repository. I used [Strata](https://github.com/Niko1221/Strata) v0.1.44.1 (dated, I know) to run *qwen3.8-flash-next-iq3_s* locally on a RTX4090 (24GB) with 64GB DDR5 System RAM backing up the experts in VRAM. I organized the project in VSCode, using Kline to connect and run Strata. 

Time-to-MVP was less than the time I spent brushing my teeth while Strata worked. There were a few minor tweaks made after the initial prompt, and my machine BSOD'd once (memory? possibly bad thermal paste job on the CPU?).

My house is heated by firewood in the winter, and it was amusing to heat the house with an agent slop-coding a simulation of a forest fire :-)

## Installation Instructions

1. Clone the repository:

   ```powershell
   git clone <repository-url>
   cd ForestOfLife
   ```

2. **On Windows**, double-click `run_game.cmd` (or run it from a terminal) to
   install the dependencies and launch the game in one step:

   ```powershell
   .\run_game.cmd
   ```

   See [Running it](#running-it) below for the manual `uv` commands and other
   platforms.

## Running it

The project uses an [astral `uv`](https://docs.astral.sh/uv/) project with a local
virtual environment (`.venv`) and `pygame` pinned in `pyproject.toml`:

```powershell
uv sync          # creates .venv and installs pygame
uv run main.py   # launch the game
```

### Double-click on Windows

`run_game.cmd` does both of the above in one go — double-click it in Explorer.
It just calls `run_game.ps1`, which is the script that actually runs `uv sync`
and then `uv run main.py` from its own folder:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\run_game.ps1
```

Double-clicking the `.ps1` itself usually opens it in an editor rather than
running it (Windows has no default action for `.ps1`), so the `.cmd` is the file
to double-click; right-click → *Run with PowerShell* also works. If `uv` is
missing or `uv sync` fails, the script prints why and waits for Enter so the
window does not close before you can read it.

## Screens

### Setup screen

Six sliders, then **Start**:

| Slider | Range | Notes |
| --- | --- | --- |
| Tile count | 1, 7, 19, 37, 61, 91, … up to **120 601** (200 rings) | A hexagon of *r* rings around the centre always holds `3·r·(r+1)+1` tiles — that is the only tile count that tessellates outwards from a centre. A live preview of the chosen grid is drawn on the right; at large ring counts the preview hexes shrink to plain coloured cells so the whole grid still fits its panel. |
| Initial number of trees | 1 … tile count | Randomly placed trees; the maximum follows the tile count. |
| Tree lifespan | 2 … 60 turns | A tree becomes a dead tree once it has been alive this long. |
| Dead tree lifespan | 2 … 60 turns | A dead tree decomposes back into grass once it has been dead this long. |
| Ash lifespan | 1 … 60 turns | Ash left behind by a fire is overgrown by grass once it has lingered this long. |
| Fire chance | 0.01 … 1 % in 0.01 % steps (default 0.5 %) | Per tile, per turn, the probability of spontaneously catching fire. |

### Simulation screen

* The grid ticks forward at **1 turn per 2 seconds** by default; the slider at the
  bottom goes from **1 turn per 5 seconds** to **10 turns per second**
  (logarithmic).
* The top bar shows the turn number and a live count of every state; hovering a
  tile shows its coordinates, state and remaining lifespan.
* A dark arc drawn around each tree grows as the tree approaches the end of its
  lifespan; a pale arc around a dead tree grows as it approaches decomposition,
  and a pale grey arc around ash grows as it approaches being overgrown.
* **End Simulation** stops the run early; **Pause** (or `Space`) freezes it;
  `Esc` returns to the setup screen. The run also ends automatically as soon as
  no living trees remain, and a summary panel then offers **Run Again** or
  **Back to Setup**.

## Rules

Each turn, first every tile that is not already burning has a `fire_chance`
probability of catching fire. Then **every** tile decides its next state from the
grid as it was at the start of the turn, and all of those decisions are applied
together when the turn ends (so a fire never spreads more than one tile per turn).

| Current state | Becomes | Condition |
| --- | --- | --- |
| grass | tree | 2 or more neighbours are trees |
| grass | fire | 2 or more neighbours are on fire |
| tree | dead tree | its age reaches the configured lifespan |
| tree | fire | 3 or more neighbours are on fire |
| dead tree | fire | 1 or more neighbours are on fire |
| dead tree | grass | its age reaches the configured dead-tree lifespan |
| fire | ash | always, after one turn |
| ash | grass | its age reaches the configured ash lifespan |

Grass is deliberately hard to ignite: a single burning neighbour is not enough, so
open grass does not carry a fire — but a dead tree does, because dead wood catches
fire from a single burning neighbour. A dead tree that never catches fire rots away
after its own configured lifespan and the tile becomes grass again.

Regrowth is deliberately conservative: `TREE_GROWTH_NEIGHBOURS` is **2**, so a grass
tile only sprouts a tree when at least two of its neighbours are already trees. A lone
tree therefore cannot seed the surrounding grass on its own — new growth needs an
established stand. Combined with decomposition this lets a healthy forest thicken and
recover around existing clusters, but a forest reduced to isolated single trees cannot
regenerate, which is why the "no living trees left" end condition is reachable once
fire or old age fragments the stand.

Where two rules could apply at once (for example a tree that is both old enough
to die and surrounded by fire, or a dead tree that is both about to decay and next
to a fire), the fire rule wins.

## Performance

The largest grid the slider offers — 50 rings, 7 651 tiles — costs about
**17 ms per turn** to simulate, and stays smooth on screen: the forest is drawn
into an off-screen surface that is only rebuilt when a turn advances or the
layout changes, so every other frame is a single blit (the whole UI costs ~8 ms
per frame at 7 651 tiles, ~120 fps).  The setup screen's grid preview is cached
the same way and only rebuilt when the tile count changes, which keeps that
screen at half a millisecond a frame.  Hex corners are computed once per hex size
instead of once per tile.

Below 7 px per hex the tiles are drawn as flat coloured cells: the tree, dead
tree, fire and ash icons and the age rings only appear once there is room for
them, while the 1 px tile outlines are kept all the way down so the honeycomb
stays readable.  The setup preview is allowed to shrink below the usual 2 px
floor, so even 50 rings fit inside its panel.

## Layout

```
main.py                 entry point
run_game.ps1          uv sync + uv run main.py (Windows launcher script)
run_game.cmd          double-click wrapper that runs run_game.ps1
game/config.py          tile states, colours, window + slider ranges
game/hexgrid.py         axial hex coordinates, hexagon regions, neighbours, pixel <-> hex
game/simulation.py      the cellular automaton (pure logic, no pygame)
game/widgets.py         slider and button widgets
game/renderer.py        hex drawing, per-state icons, hover picking
game/app.py             screens, timing, HUD, grid render cache, end-of-run overlay
tests/test_rules.py     rule/geometry checks + headless UI smoke test
tools/screenshot.py     renders the screens to PNGs without opening a window
```

## Tests

```powershell
uv run python tests/test_rules.py
```

Every transition rule, the hexagon geometry, the synchronous update order, the
end conditions, the grid render cache and mouse picking are asserted, and the
whole UI is driven headlessly (setup screen → start → 120 frames → end overlay →
back to setup).

## Screenshots without a display

```powershell
uv run python tools/screenshot.py             # default: 91 tiles (5 rings)
uv run python tools/screenshot.py shots 50    # 7651 tiles (50 rings)
```

