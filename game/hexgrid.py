"""Axial-coordinate helpers for a hexagon-shaped grid of pointy-top hexes.

Coordinates are the standard "axial" hex coordinates ``(q, r)`` with the
implicit cube coordinate ``s = -q - r``.  A hexagon of ``radius`` rings around
the origin therefore contains ``3 * radius * (radius + 1) + 1`` cells:
``1, 7, 19, 37, 61, 91, ...``.
"""

from __future__ import annotations

import math
from typing import Iterator

Cell = tuple[int, int]

#: The six axial neighbour offsets of a pointy-top hex.
AXIAL_DIRECTIONS: tuple[Cell, ...] = (
    (1, 0),
    (1, -1),
    (0, -1),
    (-1, 0),
    (-1, 1),
    (0, 1),
)

SQRT3 = math.sqrt(3.0)


def hexagon_cell_count(radius: int) -> int:
    """Number of cells in a hexagon of ``radius`` rings (centred hexagonal number)."""
    if radius < 0:
        raise ValueError("radius must be non-negative")
    return 3 * radius * (radius + 1) + 1


def hexagon_cells(radius: int) -> list[Cell]:
    """Every cell whose hex distance from the origin is at most ``radius``.

    The cells are ordered from the top row downwards, left to right.
    """
    if radius < 0:
        raise ValueError("radius must be non-negative")
    cells: list[Cell] = []
    for q in range(-radius, radius + 1):
        r_start = max(-radius, -q - radius)
        r_end = min(radius, -q + radius)
        for r in range(r_start, r_end + 1):
            cells.append((q, r))
    return cells


def neighbours(cell: Cell) -> Iterator[Cell]:
    """The six cells adjacent to ``cell`` (may lie outside the grid)."""
    q, r = cell
    for dq, dr in AXIAL_DIRECTIONS:
        yield (q + dq, r + dr)


def hex_to_pixel(cell: Cell, size: float) -> tuple[float, float]:
    """Offset of ``cell``'s centre from the grid centre, in pixels."""
    q, r = cell
    return size * SQRT3 * (q + r / 2.0), size * 1.5 * r


def pixel_to_hex(x: float, y: float, size: float) -> Cell:
    """The cell containing the pixel offset ``(x, y)`` (rounded to the nearest)."""
    q = (SQRT3 / 3.0 * x - y / 3.0) / size
    r = (2.0 / 3.0) * y / size
    return _cube_round(q, r)


def _cube_round(q: float, r: float) -> Cell:
    s = -q - r
    rq, rr, rs = round(q), round(r), round(s)
    dq, dr, ds = abs(rq - q), abs(rr - r), abs(rs - s)
    if dq > dr and dq > ds:
        rq = -rr - rs
    elif dr > ds:
        rr = -rq - rs
    return int(rq), int(rr)


def hex_corner_offsets(size: float) -> list[tuple[int, int]]:
    """The six corner offsets of a pointy-top hex of ``size``, relative to its centre.

    The offsets only depend on the size, so callers that draw many hexes of the
    same size can compute them once and translate them per tile.
    """
    corners: list[tuple[int, int]] = []
    for i in range(6):
        angle = math.radians(60 * i - 30)
        corners.append(
            (int(round(size * math.cos(angle))), int(round(size * math.sin(angle))))
        )
    return corners


def hex_corners(center: tuple[float, float], size: float) -> list[tuple[int, int]]:
    """The six corner points of a pointy-top hex centred on ``center``."""
    cx, cy = center
    return [
        (int(round(cx + dx)), int(round(cy + dy)))
        for dx, dy in hex_corner_offsets(size)
    ]
