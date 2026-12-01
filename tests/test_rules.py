"""Rule + rendering checks.

Run with:  uv run python tests/test_rules.py
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pygame  # noqa: E402

from game.config import TileState  # noqa: E402
from game.hexgrid import (  # noqa: E402
    hexagon_cell_count,
    hexagon_cells,
    hex_to_pixel,
    neighbours,
    pixel_to_hex,
)
from game.simulation import Simulation, Tile  # noqa: E402

CENTER = (0, 0)


def make(
    radius: int = 1,
    tree_count: int = 0,
    lifespan: int = 99,
    dead_lifespan: int = 99,
    fire_chance: float = 0.0,
    ash_lifespan: int = 1,
) -> Simulation:
    return Simulation(
        radius, tree_count, lifespan, dead_lifespan, fire_chance, ash_lifespan=ash_lifespan, seed=1
    )


def set_states(sim: Simulation, states: dict[tuple[int, int], TileState]) -> None:
    for cell, state in states.items():
        sim.tiles[cell] = Tile(state, 0)


def advance(sim: Simulation, turns: int = 1) -> None:
    """Step the simulation, ignoring the "no trees left" end condition."""
    for _ in range(turns):
        sim.ended = False
        sim.step()


# --------------------------------------------------------------------------- #
# Grid geometry
# --------------------------------------------------------------------------- #
def test_hexagon_counts() -> None:
    expected = [1, 7, 19, 37, 61, 91, 127]
    for radius, count in enumerate(expected):
        assert hexagon_cell_count(radius) == count, (radius, hexagon_cell_count(radius))
        assert len(hexagon_cells(radius)) == count
    # Every interior cell has exactly six in-grid neighbours.
    sim = make(radius=3)
    for cell in [(0, 0), (1, -1), (-2, 2)]:
        live = [n for n in neighbours(cell) if n in sim.tiles]
        assert len(live) == 6, (cell, live)


def test_pixel_round_trip() -> None:
    size = 17.5
    for cell in hexagon_cells(4):
        x, y = hex_to_pixel(cell, size)
        assert pixel_to_hex(x, y, size) == cell, cell


# --------------------------------------------------------------------------- #
# Transitions
# --------------------------------------------------------------------------- #
def test_grass_needs_two_tree_neighbours() -> None:
    """TREE_GROWTH_NEIGHBOURS is 2: a lone tree cannot seed a grass tile."""
    sim = make()
    set_states(sim, {(1, 0): TileState.TREE})
    sim.step()
    assert sim.tiles[CENTER].state is TileState.GRASS  # one tree neighbour is not enough

    sim = make()
    set_states(sim, {(1, 0): TileState.TREE, (0, 1): TileState.TREE})
    sim.step()
    assert sim.tiles[CENTER].state is TileState.TREE  # two tree neighbours are enough

    # With no tree neighbour at all, grass stays grass.
    sim = make()
    set_states(sim, {(1, 0): TileState.GRASS})
    sim.step()
    assert sim.tiles[CENTER].state is TileState.GRASS


def test_grass_needs_two_fire_neighbours() -> None:
    sim = make()
    set_states(sim, {(1, 0): TileState.FIRE})
    sim.step()
    assert sim.tiles[CENTER].state is TileState.GRASS  # one burning neighbour is not enough

    sim = make()
    set_states(sim, {(1, 0): TileState.FIRE, (0, 1): TileState.FIRE})
    sim.step()
    assert sim.tiles[CENTER].state is TileState.FIRE


def test_tree_lifespan() -> None:
    sim = make(lifespan=3)
    sim.tiles[CENTER] = Tile(TileState.TREE, 0)
    for turn in range(1, 3):
        sim.step()
        assert sim.tiles[CENTER].state is TileState.TREE, turn
        assert sim.tiles[CENTER].age == turn
    sim.step()
    assert sim.tiles[CENTER].state is TileState.DEAD_TREE
    # TREE_GROWTH_NEIGHBOURS is 2, so a lone tree cannot seed the surrounding
    # grass; once it dies the forest has no living trees left and the run ends.
    assert sim.ended
    assert sim.counts()[TileState.TREE] == 0


def test_tree_burns_with_three_fire_neighbours() -> None:
    sim = make()
    set_states(
        sim,
        {
            CENTER: TileState.TREE,
            (1, 0): TileState.FIRE,
            (0, 1): TileState.FIRE,
            (-1, 1): TileState.FIRE,
        },
    )
    sim.step()
    assert sim.tiles[CENTER].state is TileState.FIRE

    sim = make()
    set_states(sim, {CENTER: TileState.TREE, (1, 0): TileState.FIRE, (0, 1): TileState.FIRE})
    sim.step()
    assert sim.tiles[CENTER].state is TileState.TREE


def test_dead_tree_burns_from_one_fire() -> None:
    sim = make()
    set_states(sim, {CENTER: TileState.DEAD_TREE, (1, 0): TileState.FIRE})
    sim.step()
    assert sim.tiles[CENTER].state is TileState.FIRE

    sim = make()
    set_states(sim, {CENTER: TileState.DEAD_TREE})
    sim.step()
    assert sim.tiles[CENTER].state is TileState.DEAD_TREE


def test_dead_tree_lifespan() -> None:
    """A dead tree decomposes into grass once it has been dead long enough."""
    sim = make(dead_lifespan=3)
    sim.tiles[CENTER] = Tile(TileState.DEAD_TREE, 0)
    for turn in range(1, 3):
        advance(sim)
        assert sim.tiles[CENTER].state is TileState.DEAD_TREE, turn
        assert sim.tiles[CENTER].age == turn, turn
    advance(sim)
    assert sim.tiles[CENTER].state is TileState.GRASS
    assert sim.tiles[CENTER].age == 0


def test_dead_tree_burns_before_it_decays() -> None:
    """The fire rule wins over decomposition in the very last turn of its life."""
    sim = make(dead_lifespan=2)
    sim.tiles[CENTER] = Tile(TileState.DEAD_TREE, 1)
    sim.tiles[(1, 0)] = Tile(TileState.FIRE, 0)
    sim.step()
    assert sim.tiles[CENTER].state is TileState.FIRE


def test_tree_becomes_grass_through_the_full_cycle() -> None:
    """tree -> dead tree -> grass, with both lifespans honoured."""
    sim = make(lifespan=2, dead_lifespan=2)
    sim.tiles[CENTER] = Tile(TileState.TREE, 0)
    advance(sim)
    assert sim.tiles[CENTER].state is TileState.TREE
    advance(sim)
    assert sim.tiles[CENTER].state is TileState.DEAD_TREE
    advance(sim)
    assert sim.tiles[CENTER].state is TileState.DEAD_TREE
    advance(sim)
    assert sim.tiles[CENTER].state is TileState.GRASS


def test_fire_to_ash_to_grass() -> None:
    sim = make()
    set_states(sim, {CENTER: TileState.FIRE})
    advance(sim)
    assert sim.tiles[CENTER].state is TileState.ASH
    advance(sim)
    assert sim.tiles[CENTER].state is TileState.GRASS


def test_ash_lifespan() -> None:
    """Ash lingers for its configured lifespan before the tile regrows to grass."""
    sim = make(ash_lifespan=4)
    sim.tiles[CENTER] = Tile(TileState.FIRE, 0)
    advance(sim)  # fire -> ash
    assert sim.tiles[CENTER].state is TileState.ASH
    assert sim.tiles[CENTER].age == 0
    for turn in range(1, 4):
        advance(sim)
        assert sim.tiles[CENTER].state is TileState.ASH, turn
        assert sim.tiles[CENTER].age == turn, turn
    advance(sim)
    assert sim.tiles[CENTER].state is TileState.GRASS
    assert sim.tiles[CENTER].age == 0


def test_spontaneous_ignition_chance_one() -> None:
    sim = make(radius=2, fire_chance=1.0)
    sim.step()
    counts = sim.counts()
    assert counts[TileState.ASH] == hexagon_cell_count(2), counts


def test_spontaneous_ignition_chance_zero() -> None:
    sim = make(radius=3, tree_count=20, fire_chance=0.0)
    assert sim.counts()[TileState.TREE] == 20
    for _ in range(5):
        sim.step()
    assert sim.counts()[TileState.FIRE] == 0


def test_updates_are_synchronous() -> None:
    """A tile that catches fire this turn must not burn its neighbours until the next."""
    sim = make(radius=2)
    set_states(sim, {CENTER: TileState.FIRE, (1, 0): TileState.FIRE})
    advance(sim)
    # Only the two grass tiles that touch *both* burning tiles ignite.
    assert sim.tiles[(1, -1)].state is TileState.FIRE
    assert sim.tiles[(0, 1)].state is TileState.FIRE
    assert sim.tiles[(2, 0)].state is TileState.GRASS  # only one burning neighbour
    assert sim.tiles[(2, -1)].state is TileState.GRASS  # its second fire appears next turn
    advance(sim)
    assert sim.tiles[CENTER].state is TileState.GRASS  # ash regrows
    assert sim.tiles[(1, -1)].state is TileState.ASH
    assert sim.tiles[(2, -1)].state is TileState.GRASS  # never reached by the fire


def test_end_by_user() -> None:
    sim = make(radius=1, tree_count=4)
    sim.end_manually()
    assert sim.ended and "user" in sim.end_reason
    before = sim.turn
    sim.step()
    assert sim.turn == before


def test_tree_count_cannot_exceed_grid() -> None:
    sim = make(radius=1, tree_count=9999)
    assert sim.counts()[TileState.TREE] == hexagon_cell_count(1)


def test_fire_chance_range() -> None:
    """The fire-chance slider is limited to 0.01 % .. 1 % in 0.01 % steps."""
    from game.config import DEFAULT_FIRE_CHANCE, DEFAULT_TURNS_PER_SECOND, FIRE_CHANCE_VALUES

    assert len(FIRE_CHANCE_VALUES) == 100
    assert FIRE_CHANCE_VALUES[0] == 0.01
    assert FIRE_CHANCE_VALUES[-1] == 1.0
    assert all(abs(value * 100 - round(value * 100)) < 1e-9 for value in FIRE_CHANCE_VALUES)
    assert FIRE_CHANCE_VALUES[0] <= DEFAULT_FIRE_CHANCE <= FIRE_CHANCE_VALUES[-1]
    assert DEFAULT_TURNS_PER_SECOND == 0.5  # one turn every 2 seconds


def test_setup_defaults_match_config() -> None:
    from game.app import App
    from game.config import (
        DEFAULT_ASH_LIFESPAN,
        DEFAULT_DEAD_LIFESPAN,
        DEFAULT_FIRE_CHANCE,
        DEFAULT_LIFESPAN,
        DEFAULT_TURNS_PER_SECOND,
        FIRE_CHANCE_VALUES,
        MAX_ASH_LIFESPAN,
        MAX_DEAD_LIFESPAN,
        MAX_LIFESPAN,
        MIN_ASH_LIFESPAN,
        MIN_DEAD_LIFESPAN,
        MIN_LIFESPAN,
    )

    pygame.init()
    app = App()
    assert app.fire_slider.values == list(FIRE_CHANCE_VALUES)
    assert abs(app.fire_slider.value - DEFAULT_FIRE_CHANCE) < 1e-9
    assert abs(app.speed_slider.value - DEFAULT_TURNS_PER_SECOND) < 1e-9
    assert app.tree_slider.maximum == app.tile_count
    assert (app.lifespan_slider.minimum, app.lifespan_slider.maximum) == (MIN_LIFESPAN, MAX_LIFESPAN)
    assert abs(app.lifespan_slider.value - DEFAULT_LIFESPAN) < 1e-9
    assert (app.dead_lifespan_slider.minimum, app.dead_lifespan_slider.maximum) == (
        MIN_DEAD_LIFESPAN,
        MAX_DEAD_LIFESPAN,
    )
    assert abs(app.dead_lifespan_slider.value - DEFAULT_DEAD_LIFESPAN) < 1e-9
    assert (app.ash_lifespan_slider.minimum, app.ash_lifespan_slider.maximum) == (
        MIN_ASH_LIFESPAN,
        MAX_ASH_LIFESPAN,
    )
    assert abs(app.ash_lifespan_slider.value - DEFAULT_ASH_LIFESPAN) < 1e-9
    # Every setup control stays inside the settings panel.
    for slider in app.setup_sliders:
        assert app.panel.contains(slider.rect), slider.label
    pygame.quit()


def test_single_tile_grid_and_degenerate_slider() -> None:
    """A one-tile grid is legal: the tree slider collapses to a single value."""
    import pygame

    from game.widgets import Slider

    pygame.init()
    slider = Slider(
        (0, 0, 200, 44), "trees", pygame.font.Font(None, 20), minimum=1, maximum=1, integer=True
    )
    assert slider.value == 1
    slider.set_range(1, 1)
    assert slider.value == 1

    sim = Simulation(0, 1, 3, 99, 0.0, seed=1)
    assert sim.counts()[TileState.TREE] == 1
    for _ in range(2):
        sim.step()
        assert sim.tiles[CENTER].state is TileState.TREE
    sim.step()
    assert sim.ended and sim.tiles[CENTER].state is TileState.DEAD_TREE


def test_large_grid_renders() -> None:
    """The largest grid the slider offers (200 rings, 120 601 tiles) still fits and draws."""
    from game.config import MAX_RADIUS
    from game.hexgrid import hexagon_cell_count
    from game.renderer import HexRenderer

    sim = Simulation(MAX_RADIUS, 120, 20, 99, 0.02, seed=7)
    assert sim.tile_count == hexagon_cell_count(MAX_RADIUS) == 120601
    renderer = HexRenderer()
    surface = pygame.Surface((1120, 580))
    area = surface.get_rect()
    size = renderer.fit_size(sim.radius, area)
    assert size > 0.0, size
    # Even at 200 rings the whole grid must fit inside the drawing area.
    assert size * math.sqrt(3.0) * (2 * MAX_RADIUS + 1) <= area.width, size
    assert size * (3 * MAX_RADIUS + 1) <= area.height, size
    renderer.draw_grid(surface, sim, size, area.center, None, sim.lifespan, sim.dead_lifespan)
    for _ in range(10):
        sim.step()


def test_tile_count_slider_offers_two_hundred_rings() -> None:
    """The tile-count slider runs up to 200 rings and the preview still fits its panel."""
    from game.app import App
    from game.config import MAX_RADIUS
    from game.hexgrid import hexagon_cell_count
    from game.renderer import HexRenderer

    assert MAX_RADIUS == 200
    assert hexagon_cell_count(MAX_RADIUS) == 120601

    pygame.init()
    app = App()
    assert app.tile_values == [hexagon_cell_count(r) for r in range(MAX_RADIUS + 1)]
    app.tile_slider.set_value(app.tile_values[-1])
    assert app.radius == MAX_RADIUS
    assert app.tile_count == 120601
    assert app.tree_slider.maximum == 120601

    # The preview of the largest grid must stay inside the preview area, which is
    # why it is allowed to shrink below the usual minimum hex size.
    size = HexRenderer().fit_size(app.preview_sim.radius, app.preview_area, min_size=0.2)
    width = size * math.sqrt(3.0) * (2 * MAX_RADIUS + 1)
    height = size * (3 * MAX_RADIUS + 1)
    assert width <= app.preview_area.width, width
    assert height <= app.preview_area.height, height
    app._draw()  # draws the 120 601-tile preview
    pygame.quit()


def test_grid_render_cache() -> None:
    """The forest is re-rendered when a turn advances, not on every frame."""
    from game.app import App

    pygame.init()
    app = App()
    app._start_simulation()
    app._update(0.0)
    app._draw()
    first_key = app.grid_cache_key
    assert first_key is not None

    app.paused = True
    for _ in range(5):
        app._update(1 / 60)
        app._draw()
    assert app.grid_cache_key == first_key, "a paused frame must not re-render the grid"

    app.paused = False
    app.speed_slider.set_value(10.0)
    app._update(0.5)
    app._draw()
    assert app.sim.turn > 0
    assert app.grid_cache_key != first_key, "advancing a turn must re-render the grid"

    # "Play again" builds a fresh forest without visiting the setup screen.
    previous_sim = app.sim
    app._start_simulation()
    app._draw()
    assert app.sim is not previous_sim
    assert app.grid_cache_key[0] is app.sim, "the new forest must not reuse the old render"
    pygame.quit()


def test_hover_picking() -> None:
    from game.renderer import HexRenderer

    renderer = HexRenderer()
    sim = make(radius=2)
    area = pygame.Rect(0, 0, 800, 600)
    size = renderer.fit_size(sim.radius, area)
    origin = area.center
    assert renderer.cell_at(origin, sim, size, origin) == CENTER
    x, y = hex_to_pixel((2, -1), size)
    assert renderer.cell_at((origin[0] + int(x), origin[1] + int(y)), sim, size, origin) == (2, -1)
    assert renderer.cell_at((0, 0), sim, size, origin) is None


# --------------------------------------------------------------------------- #
# Window sizing / scaling
# --------------------------------------------------------------------------- #
def test_window_planning() -> None:
    """A desktop smaller than the layout shrinks the window instead of clipping it."""
    from game.app import MIN_WINDOW_H, MIN_WINDOW_W, map_mouse, plan_window
    from game.config import SCREEN_H, SCREEN_W

    # Plenty of room: the design size, unscaled.
    assert plan_window(1920, 1080) == (1.0, (SCREEN_W, SCREEN_H))
    # Unknown desktop (headless driver): fall back to the design size.
    assert plan_window(0, 0) == (1.0, (SCREEN_W, SCREEN_H))

    # A 1366x768 laptop: everything must fit, aspect ratio preserved.
    scale, window = plan_window(1366, 768)
    assert 0.0 < scale < 1.0
    assert window[0] <= 1366 and window[1] <= 768
    assert abs(window[0] - SCREEN_W * scale) <= 1 and abs(window[1] - SCREEN_H * scale) <= 1
    # Window coordinates map back onto the layout coordinates: take a point in
    # layout space, scale it the way the window would show it, then map it back.
    assert map_mouse((0, 0), scale) == (0, 0)
    for layout_point in [(SCREEN_W // 2, SCREEN_H // 2), (40, SCREEN_H - 40), (SCREEN_W - 1, SCREEN_H - 1)]:
        window_point = (round(layout_point[0] * scale), round(layout_point[1] * scale))
        mapped = map_mouse(window_point, scale)
        assert all(abs(a - b) <= 1 for a, b in zip(mapped, layout_point)), (layout_point, mapped)
    assert map_mouse((10, 10), 1.0) == (10, 10)

    # A tiny desktop still gets a usable (uniformly scaled) window.
    scale, window = plan_window(800, 500)
    assert window[0] >= MIN_WINDOW_W and window[1] >= MIN_WINDOW_H
    assert abs(window[0] - SCREEN_W * scale) <= 1 and abs(window[1] - SCREEN_H * scale) <= 1


def test_scaled_ui_clicks_map() -> None:
    """With the UI scaled down, a click on the shrunken Start button still works."""
    from game.app import MODE_RUNNING, App, plan_window
    from game.config import SCREEN_H, SCREEN_W

    pygame.init()
    app = App()
    scale, window = plan_window(1366, 768)
    assert scale < 1.0
    app.scale, app.window_size = scale, window
    app.window = pygame.display.set_mode(window)
    app.screen = pygame.Surface((SCREEN_W, SCREEN_H))

    layout_centre = app.start_button.rect.center  # design coordinates
    click = (round(layout_centre[0] * scale), round(layout_centre[1] * scale))  # where the user clicks
    assert click[1] < window[1], "the button must be inside the shrunken window"

    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=click))
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=click))
    app._handle_events()
    assert app.mode == MODE_RUNNING and app.sim is not None

    app._update(1 / 60)
    app._draw()  # exercises the scaled blit
    app._refresh_caption(1.0)
    pygame.quit()


# --------------------------------------------------------------------------- #
# Headless UI smoke test
# --------------------------------------------------------------------------- #
def test_ui_smoke() -> None:
    from game.app import MODE_ENDED, MODE_RUNNING, App

    app = App()
    for _ in range(3):
        app._update(1 / 60)
        app._draw()
    app._start_simulation()
    app.speed_slider.set_value(10.0)  # fastest speed: 10 turns per second
    assert app.mode == MODE_RUNNING
    for _ in range(120):
        app._update(1 / 60)
        app._draw()
    assert app.sim is not None and app.sim.turn > 0
    app.sim.end_manually()
    app.mode = MODE_ENDED
    app._draw()
    app._to_setup()
    app._draw()
    pygame.quit()


def main() -> None:
    names = [name for name in sorted(globals()) if name.startswith("test_")]
    for name in names:
        globals()[name]()
        print(f"ok  {name}")
    print(f"\n{len(names)} checks passed")


if __name__ == "__main__":
    main()
