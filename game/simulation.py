"""The cellular-automaton rules for the hexagonal forest."""

from __future__ import annotations

import random
from dataclasses import dataclass

from .config import (
    GRASS_FIRE_NEIGHBOURS,
    TREE_FIRE_NEIGHBOURS,
    TREE_GROWTH_NEIGHBOURS,
    TileState,
)
from .hexgrid import Cell, hexagon_cells, neighbours


@dataclass(slots=True)
class Tile:
    """A single hexagonal tile.

    ``age`` counts the number of turns the tile has spent in its current
    state; for trees it is compared against the configured lifespan, for dead
    trees against the configured dead lifespan, and for ash against the
    configured ash lifespan.
    """

    state: TileState = TileState.GRASS
    age: int = 0


class Simulation:
    """A hexagonal forest that advances one synchronous turn at a time.

    Transition rules (evaluated simultaneously for every tile, using the
    grid state at the *start* of the turn):

    * grass     -> tree      if >= 2 neighbours are trees
    * grass     -> fire      if >= 2 neighbours are on fire
    * tree      -> dead tree once its age reaches the configured lifespan
    * tree      -> fire      if >= 3 neighbours are on fire
    * dead tree -> fire      if >= 1 neighbour is on fire
    * dead tree -> grass     once its age reaches the configured dead lifespan
    * fire      -> ash
    * ash       -> grass     once its age reaches the configured ash lifespan

    In addition, before the transitions are evaluated, every tile that is not
    already burning has a ``fire_chance`` probability of spontaneously
    catching fire.
    """

    def __init__(
        self,
        radius: int,
        tree_count: int,
        lifespan: int,
        dead_lifespan: int,
        fire_chance: float,
        ash_lifespan: int = 1,
        seed: int | None = None,
    ) -> None:
        if radius < 0:
            raise ValueError("radius must be non-negative")
        self.radius = radius
        self.cells: list[Cell] = hexagon_cells(radius)
        self.lifespan = max(1, int(lifespan))
        self.dead_lifespan = max(1, int(dead_lifespan))
        self.ash_lifespan = max(1, int(ash_lifespan))
        self.fire_chance = min(max(float(fire_chance), 0.0), 1.0)
        self.rng = random.Random(seed)
        self.turn = 0
        self.ended = False
        self.end_reason = ""
        self.tiles: dict[Cell, Tile] = {cell: Tile() for cell in self.cells}
        self._plant_trees(int(tree_count))

    # ------------------------------------------------------------------ #
    # Setup
    # ------------------------------------------------------------------ #
    def _plant_trees(self, tree_count: int) -> None:
        """Randomly convert ``tree_count`` grass tiles into trees."""
        tree_count = max(0, min(int(tree_count), len(self.cells)))
        for cell in self.rng.sample(self.cells, tree_count):
            self.tiles[cell] = Tile(TileState.TREE, 0)

    # ------------------------------------------------------------------ #
    # Rules
    # ------------------------------------------------------------------ #
    def _neighbour_counts(self, cell: Cell) -> dict[TileState, int]:
        counts = {state: 0 for state in TileState}
        for neighbour in neighbours(cell):
            tile = self.tiles.get(neighbour)
            if tile is not None:
                counts[tile.state] += 1
        return counts

    def _next_tile(self, cell: Cell, tile: Tile) -> Tile:
        """The state ``tile`` will hold at the start of the next turn."""
        state = tile.state

        # Fire always advances on its own schedule; ash lingers for its own
        # configured lifespan before the tile regrows.
        if state is TileState.FIRE:
            return Tile(TileState.ASH, 0)
        if state is TileState.ASH:
            age = tile.age + 1
            if age >= self.ash_lifespan:
                return Tile(TileState.GRASS, 0)
            return Tile(TileState.ASH, age)

        counts = self._neighbour_counts(cell)

        if state is TileState.GRASS:
            if counts[TileState.FIRE] >= GRASS_FIRE_NEIGHBOURS:
                return Tile(TileState.FIRE, 0)
            if counts[TileState.TREE] >= TREE_GROWTH_NEIGHBOURS:
                return Tile(TileState.TREE, 0)
            return Tile(TileState.GRASS, tile.age)

        if state is TileState.TREE:
            if counts[TileState.FIRE] >= TREE_FIRE_NEIGHBOURS:
                return Tile(TileState.FIRE, 0)
            age = tile.age + 1
            if age >= self.lifespan:
                return Tile(TileState.DEAD_TREE, 0)
            return Tile(TileState.TREE, age)

        # DEAD_TREE
        if counts[TileState.FIRE] >= 1:
            return Tile(TileState.FIRE, 0)
        age = tile.age + 1
        if age >= self.dead_lifespan:
            return Tile(TileState.GRASS, 0)
        return Tile(TileState.DEAD_TREE, age)

    # ------------------------------------------------------------------ #
    # Stepping
    # ------------------------------------------------------------------ #
    def step(self) -> None:
        """Advance the simulation by exactly one turn."""
        if self.ended:
            return

        # 1. Spontaneous ignition happens before any transition is decided.
        if self.fire_chance > 0.0:
            for tile in self.tiles.values():
                if tile.state is not TileState.FIRE and self.rng.random() < self.fire_chance:
                    tile.state = TileState.FIRE
                    tile.age = 0

        # 2. Every tile decides its next state from the current grid, and all
        #    decisions are applied together at the end of the turn.
        self.tiles = {cell: self._next_tile(cell, tile) for cell, tile in self.tiles.items()}
        self.turn += 1

        if self.counts()[TileState.TREE] == 0:
            self.ended = True
            self.end_reason = "The forest has no living trees left."

    def end_manually(self) -> None:
        """Stop the simulation because the user asked us to."""
        self.ended = True
        self.end_reason = "Simulation ended by the user."

    # ------------------------------------------------------------------ #
    # Reporting
    # ------------------------------------------------------------------ #
    def counts(self) -> dict[TileState, int]:
        """How many tiles are in each state."""
        tally = {state: 0 for state in TileState}
        for tile in self.tiles.values():
            tally[tile.state] += 1
        return tally

    @property
    def tile_count(self) -> int:
        return len(self.cells)
