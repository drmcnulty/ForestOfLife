"""Shared constants: tile states, colours and window/layout values."""

from __future__ import annotations

from enum import IntEnum


class TileState(IntEnum):
    """The five possible states of a hexagonal tile."""

    GRASS = 0
    TREE = 1
    DEAD_TREE = 2
    FIRE = 3
    ASH = 4


STATE_ORDER: tuple[TileState, ...] = (
    TileState.GRASS,
    TileState.TREE,
    TileState.DEAD_TREE,
    TileState.FIRE,
    TileState.ASH,
)

STATE_NAMES: dict[TileState, str] = {
    TileState.GRASS: "Grass",
    TileState.TREE: "Tree",
    TileState.DEAD_TREE: "Dead tree",
    TileState.FIRE: "Fire",
    TileState.ASH: "Ash",
}


# --------------------------------------------------------------------------- #
# Window / layout
# --------------------------------------------------------------------------- #
SCREEN_W = 1120
SCREEN_H = 760
FPS = 60

#: Largest hexagon radius offered by the tile-count slider (120 601 tiles).
MAX_RADIUS = 200

#: Simulation speed range, expressed in turns per second.
MIN_TURNS_PER_SECOND = 1.0 / 5.0  # one turn every 5 seconds
MAX_TURNS_PER_SECOND = 10.0
DEFAULT_TURNS_PER_SECOND = 0.5  # one turn every 2 seconds

#: Range offered by the tree-lifespan slider (in turns).
MIN_LIFESPAN = 2
MAX_LIFESPAN = 60
DEFAULT_LIFESPAN = 12

#: Range offered by the dead-tree-lifespan slider (in turns).
MIN_DEAD_LIFESPAN = 2
MAX_DEAD_LIFESPAN = 60
DEFAULT_DEAD_LIFESPAN = 8

#: Range offered by the ash-lifespan slider (in turns).
MIN_ASH_LIFESPAN = 1
MAX_ASH_LIFESPAN = 60
DEFAULT_ASH_LIFESPAN = 3

#: Selectable fire chances, in percent per tile per turn (0.01 % .. 1 %).
FIRE_CHANCE_VALUES: tuple[float, ...] = tuple(round(0.01 * step, 2) for step in range(1, 101))
MIN_FIRE_CHANCE = FIRE_CHANCE_VALUES[0]
MAX_FIRE_CHANCE = FIRE_CHANCE_VALUES[-1]
DEFAULT_FIRE_CHANCE = 0.5

#: How many burning neighbours grass needs before it catches fire itself.
GRASS_FIRE_NEIGHBOURS = 2
#: How many burning neighbours a tree needs before it catches fire.
TREE_FIRE_NEIGHBOURS = 3
#: How many tree neighbours grass needs before a new tree grows.
TREE_GROWTH_NEIGHBOURS = 2


class Palette:
    """Colour scheme used by every renderer."""

    BACKGROUND = (22, 26, 24)
    PANEL = (34, 40, 36)
    PANEL_LIGHT = (46, 54, 48)
    BORDER = (70, 82, 72)
    TEXT = (226, 232, 222)
    TEXT_DIM = (150, 160, 148)
    ACCENT = (108, 190, 116)
    ACCENT_DARK = (58, 122, 66)
    DANGER = (214, 96, 38)
    SLIDER_TRACK = (58, 66, 60)
    SLIDER_FILL = (96, 168, 104)
    SLIDER_KNOB = (214, 226, 210)
    OVERLAY = (12, 16, 14)

    #: fill / edge / detail colour for each tile state.
    TILE: dict[TileState, dict[str, tuple[int, int, int]]] = {
        TileState.GRASS: {
            "fill": (98, 150, 76),
            "edge": (72, 112, 56),
            "detail": (124, 176, 98),
        },
        TileState.TREE: {
            "fill": (40, 92, 52),
            "edge": (26, 62, 36),
            "detail": (78, 146, 84),
        },
        TileState.DEAD_TREE: {
            "fill": (122, 104, 82),
            "edge": (88, 74, 58),
            "detail": (166, 142, 110),
        },
        TileState.FIRE: {
            "fill": (212, 92, 36),
            "edge": (148, 58, 22),
            "detail": (250, 202, 96),
        },
        TileState.ASH: {
            "fill": (126, 126, 128),
            "edge": (94, 94, 96),
            "detail": (160, 160, 162),
        },
    }
