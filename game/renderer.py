"""Draws the hexagonal forest: tiles, per-state icons and hover picking."""

from __future__ import annotations

import math
import random

import pygame

from .config import Palette, TileState
from .hexgrid import (
    Cell,
    SQRT3,
    hex_corner_offsets,
    hex_to_pixel,
    pixel_to_hex,
)
from .simulation import Simulation, Tile


class HexRenderer:
    """Renders a :class:`Simulation` (or a bare grid) as pointy-top hexes."""

    def __init__(self) -> None:
        self._decor: dict[Cell, list[tuple[float, float, float, float]]] = {}
        self._corners: dict[float, list[tuple[int, int]]] = {}

    def _corner_offsets(self, size: float) -> list[tuple[int, int]]:
        """Corner offsets for a hex of ``size``, cached per size.

        The largest grid the tile-count slider offers is 120 601 tiles, and every
        one of them needs the same six corners; recomputing that trigonometry
        per tile costs more than the drawing itself, so it is done once.
        """
        key = round(size, 3)
        cached = self._corners.get(key)
        if cached is None:
            cached = hex_corner_offsets(key)
            self._corners[key] = cached
        return cached

    def _hex_points(self, center: tuple[float, float], size: float) -> list[tuple[int, int]]:
        cx, cy = center
        return [
            (int(round(cx + dx)), int(round(cy + dy)))
            for dx, dy in self._corner_offsets(size)
        ]

    # ------------------------------------------------------------------ #
    # Layout helpers
    # ------------------------------------------------------------------ #
    @staticmethod
    def fit_size(
        radius: int, area: pygame.Rect, max_size: float = 90.0, min_size: float = 0.5
    ) -> float:
        """Largest hex size that still fits the grid inside ``area``.

        ``min_size`` is the smallest size worth drawing; the setup preview passes
        a smaller value so that very large grids still fit inside its panel.
        """
        width, height = area.width - 24, area.height - 24
        if radius <= 0:
            return max(min_size, min(max_size, width / SQRT3, height))
        size = min(width / (SQRT3 * (2 * radius + 1)), height / (3 * radius + 1))
        return max(min_size, min(size, max_size))

    def cell_at(
        self,
        mouse: tuple[int, int],
        sim: Simulation,
        size: float,
        origin: tuple[int, int],
    ) -> Cell | None:
        """The grid cell under the mouse pointer, or None."""
        cell = pixel_to_hex(mouse[0] - origin[0], mouse[1] - origin[1], size)
        return cell if cell in sim.tiles else None

    # ------------------------------------------------------------------ #
    # Static decoration (grass tufts, ash specks) so tiles do not flicker
    # ------------------------------------------------------------------ #
    def _decoration(self, cell: Cell) -> list[tuple[float, float, float, float]]:
        cached = self._decor.get(cell)
        if cached is not None:
            return cached
        rng = random.Random((cell[0] * 73856093) ^ (cell[1] * 19349663) ^ 0x5EED)
        items = [
            (
                rng.uniform(-0.55, 0.55),
                rng.uniform(-0.5, 0.5),
                rng.uniform(0.12, 0.3),
                rng.uniform(0.0, math.pi),
            )
            for _ in range(4)
        ]
        self._decor[cell] = items
        return items

    # ------------------------------------------------------------------ #
    # Drawing
    # ------------------------------------------------------------------ #
    def draw_grid(
        self,
        surface: pygame.Surface,
        sim: Simulation,
        size: float,
        origin: tuple[int, int],
        hover_cell: Cell | None = None,
        lifespan: int | None = None,
        dead_lifespan: int | None = None,
        ash_lifespan: int | None = None,
    ) -> None:
        for cell in sim.cells:
            px, py = hex_to_pixel(cell, size)
            center = (origin[0] + px, origin[1] + py)
            self._draw_tile(
                surface, cell, center, size, sim.tiles[cell], lifespan, dead_lifespan, ash_lifespan
            )
        if hover_cell is not None and hover_cell in sim.tiles:
            self.draw_hover(surface, hover_cell, size, origin)

    def draw_hover(
        self, surface: pygame.Surface, cell: Cell, size: float, origin: tuple[int, int]
    ) -> None:
        """The white outline marking the tile currently under the pointer."""
        px, py = hex_to_pixel(cell, size)
        center = (origin[0] + px, origin[1] + py)
        pygame.draw.polygon(
            surface,
            (245, 245, 235),
            self._hex_points(center, size * 0.98),
            max(2, int(size * 0.08)),
        )

    def _draw_tile(
        self,
        surface: pygame.Surface,
        cell: Cell,
        center: tuple[float, float],
        size: float,
        tile: Tile,
        lifespan: int | None,
        dead_lifespan: int | None = None,
        ash_lifespan: int | None = None,
    ) -> None:
        colors = Palette.TILE[tile.state]
        points = self._hex_points(center, size * 0.98)
        pygame.draw.polygon(surface, colors["fill"], points)
        # A 1 px outline is kept down to very small hexes so the honeycomb stays
        # readable on the largest grids; the grid is only re-rendered once per
        # turn, so the extra outline is cheap.
        if size >= 3:
            pygame.draw.polygon(surface, colors["edge"], points, max(1, int(size * 0.06)))
        if size < 7:
            return
        cx, cy = center
        if tile.state is TileState.GRASS:
            self._draw_grass(surface, cell, cx, cy, size, colors["detail"])
        elif tile.state is TileState.TREE:
            self._draw_tree(surface, cx, cy, size, colors["detail"])
        elif tile.state is TileState.DEAD_TREE:
            self._draw_dead_tree(surface, cx, cy, size, colors["detail"])
        elif tile.state is TileState.FIRE:
            self._draw_fire(surface, cx, cy, size, colors["detail"])
        else:
            self._draw_ash(surface, cell, cx, cy, size, colors["detail"])
        if tile.state is TileState.TREE and lifespan:
            self._draw_age_ring(surface, cx, cy, size, tile.age, lifespan)
        elif tile.state is TileState.DEAD_TREE and dead_lifespan:
            # A lighter ring showing how close the dead wood is to decomposing.
            self._draw_age_ring(
                surface, cx, cy, size, tile.age, dead_lifespan, ring_colour=(196, 176, 142)
            )
        elif tile.state is TileState.ASH and ash_lifespan:
            # A pale ring showing how close the ash is to being overgrown.
            self._draw_age_ring(
                surface, cx, cy, size, tile.age, ash_lifespan, ring_colour=(176, 176, 180)
            )

    # ------------------------------------------------------------------ #
    # Per-state icons
    # ------------------------------------------------------------------ #
    def _draw_grass(self, surface, cell, cx, cy, size, color) -> None:
        width = max(1, int(size * 0.07))
        for dx, dy, length, angle in self._decoration(cell)[:3]:
            base_x, base_y = cx + dx * size, cy + dy * size
            tip_x = base_x + math.cos(angle - math.pi / 2) * length * size
            tip_y = base_y - length * size
            pygame.draw.line(surface, color, (base_x, base_y), (tip_x, tip_y), width)

    def _draw_tree(self, surface, cx, cy, size, color) -> None:
        pygame.draw.polygon(
            surface,
            color,
            [
                (cx, cy - 0.62 * size),
                (cx - 0.40 * size, cy + 0.18 * size),
                (cx + 0.40 * size, cy + 0.18 * size),
            ],
        )
        pygame.draw.polygon(
            surface,
            color,
            [
                (cx, cy - 0.30 * size),
                (cx - 0.30 * size, cy + 0.46 * size),
                (cx + 0.30 * size, cy + 0.46 * size),
            ],
        )
        trunk = pygame.Rect(
            int(cx - size * 0.07), int(cy + 0.40 * size), int(size * 0.14), int(size * 0.22)
        )
        pygame.draw.rect(surface, (58, 44, 30), trunk)

    def _draw_dead_tree(self, surface, cx, cy, size, color) -> None:
        width = max(1, int(size * 0.10))
        pygame.draw.line(surface, color, (cx, cy + 0.55 * size), (cx, cy - 0.55 * size), width)
        pygame.draw.line(
            surface, color, (cx, cy - 0.05 * size), (cx - 0.38 * size, cy - 0.42 * size), width
        )
        pygame.draw.line(
            surface, color, (cx, cy - 0.18 * size), (cx + 0.36 * size, cy - 0.52 * size), width
        )
        pygame.draw.line(
            surface, color, (cx, cy + 0.22 * size), (cx - 0.32 * size, cy + 0.02 * size), width
        )

    def _draw_fire(self, surface, cx, cy, size, color) -> None:
        pygame.draw.polygon(
            surface,
            color,
            [
                (cx, cy - 0.62 * size),
                (cx + 0.26 * size, cy - 0.16 * size),
                (cx + 0.16 * size, cy + 0.10 * size),
                (cx + 0.34 * size, cy + 0.42 * size),
                (cx - 0.30 * size, cy + 0.42 * size),
                (cx - 0.14 * size, cy - 0.06 * size),
                (cx - 0.26 * size, cy - 0.22 * size),
            ],
        )
        pygame.draw.circle(
            surface, (255, 238, 170), (cx, cy + 0.16 * size), max(1, int(size * 0.16))
        )

    def _draw_ash(self, surface, cell, cx, cy, size, color) -> None:
        radius = max(1, int(size * 0.08))
        for dx, dy, _, _ in self._decoration(cell):
            pygame.draw.circle(surface, color, (cx + dx * size, cy + dy * size), radius)

    def _draw_age_ring(
        self, surface, cx, cy, size, age, lifespan, ring_colour: tuple[int, int, int] = (14, 32, 18)
    ) -> None:
        """A dark arc that grows as a tree approaches the end of its lifespan."""
        fraction = min(1.0, max(0.0, age / max(1, lifespan)))
        if fraction <= 0.0:
            return
        radius = int(size * 0.82)
        box = pygame.Rect(int(cx - radius), int(cy - radius), radius * 2, radius * 2)
        pygame.draw.arc(
            surface,
            ring_colour,
            box,
            1.5 * math.pi - 2.0 * math.pi * fraction,
            1.5 * math.pi,
            max(1, int(size * 0.10)),
        )
