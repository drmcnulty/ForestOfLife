"""Application shell: setup screen, simulation screen and end-of-run overlay."""

from __future__ import annotations

import os
import sys

import pygame

from .config import (
    DEFAULT_ASH_LIFESPAN,
    DEFAULT_DEAD_LIFESPAN,
    DEFAULT_FIRE_CHANCE,
    DEFAULT_LIFESPAN,
    DEFAULT_TURNS_PER_SECOND,
    FIRE_CHANCE_VALUES,
    FPS,
    MAX_ASH_LIFESPAN,
    MAX_DEAD_LIFESPAN,
    MAX_LIFESPAN,
    MAX_RADIUS,
    MAX_TURNS_PER_SECOND,
    MIN_ASH_LIFESPAN,
    MIN_DEAD_LIFESPAN,
    MIN_LIFESPAN,
    MIN_TURNS_PER_SECOND,
    SCREEN_H,
    SCREEN_W,
    STATE_NAMES,
    STATE_ORDER,
    Palette,
    TileState,
)
from .hexgrid import hexagon_cell_count, neighbours
from .renderer import HexRenderer
from .simulation import Simulation
from .widgets import Button, Slider, draw_text

MODE_SETUP = "setup"
MODE_RUNNING = "running"
MODE_ENDED = "ended"

RULES_TEXT = (
    "Grass  ->  Tree   if 2+ neighbours are trees",
    "Grass  ->  Fire   if 2+ neighbours are on fire",
    "Tree   ->  Dead   at the end of its lifespan",
    "Tree   ->  Fire   if 3+ neighbours are on fire",
    "Dead   ->  Fire   if 1+ neighbour is on fire",
    "Dead   ->  Grass  at the end of its lifespan",
    "Fire   ->  Ash    at the end of its lifespan",
    "Ash    ->  Grass  at the end of its lifespan",
    "Any tile may also catch fire spontaneously.",
)

WINDOW_TITLE = "Forest of Life \u2014 a hexagonal Game of Life"

#: Space left on the desktop for the window frame, title bar and task bar when
#: deciding how large the window may be.
WINDOW_MARGIN_X = 24
WINDOW_MARGIN_Y = 96
#: Never shrink the window below this; the UI is scaled instead of clipped.
MIN_WINDOW_W = 640
MIN_WINDOW_H = 420

#: Mouse events whose coordinates need translating when the UI is scaled down.
MOUSE_EVENT_TYPES = frozenset(
    {pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION, pygame.MOUSEWHEEL}
)


def desktop_size() -> tuple[int, int]:
    """The current desktop resolution, or ``(0, 0)`` when it cannot be read."""
    if pygame.display.get_driver() in ("dummy", "offscreen"):
        return 0, 0  # headless drivers report a pretend resolution
    try:
        info = pygame.display.Info()
    except pygame.error:
        return 0, 0
    width, height = int(info.current_w), int(info.current_h)
    if width < 16 or height < 16:
        return 0, 0
    return width, height


def plan_window(
    desk_w: int,
    desk_h: int,
    design_w: int = SCREEN_W,
    design_h: int = SCREEN_H,
) -> tuple[float, tuple[int, int]]:
    """Choose a window size that keeps the whole interface reachable.

    Returns a ``(scale, (window_w, window_h))`` pair.  The interface is always
    laid out at the design resolution and then scaled uniformly, so a desktop
    smaller than the design size shrinks the window instead of pushing the
    controls (notably the Start button) off screen.
    """
    if desk_w <= 0 or desk_h <= 0:
        return 1.0, (design_w, design_h)
    available_w = max(MIN_WINDOW_W, desk_w - WINDOW_MARGIN_X)
    available_h = max(MIN_WINDOW_H, desk_h - WINDOW_MARGIN_Y)
    scale = min(1.0, available_w / design_w, available_h / design_h)
    # Never shrink past the smallest usable size, even if that means a very
    # small desktop is slightly overflowed.  Scaling stays uniform so window
    # coordinates still map exactly onto the layout.
    scale = max(scale, MIN_WINDOW_W / design_w, MIN_WINDOW_H / design_h)
    return scale, (round(design_w * scale), round(design_h * scale))


def map_mouse(pos: tuple[int, int], scale: float) -> tuple[int, int]:
    """Translate window coordinates into design (layout) coordinates."""
    if scale >= 1.0:
        return int(pos[0]), int(pos[1])
    return int(round(pos[0] / scale)), int(round(pos[1] / scale))


class Fonts:
    """The handful of font sizes the UI needs."""

    def __init__(self) -> None:
        self.small = pygame.font.Font(None, 20)
        self.medium = pygame.font.Font(None, 27)
        self.large = pygame.font.Font(None, 42)
        self.huge = pygame.font.Font(None, 56)


class App:
    """Owns the pygame window, the UI widgets and the simulation lifecycle."""

    def __init__(self) -> None:
        pygame.init()
        self.scale, self.window_size = plan_window(*desktop_size())
        os.environ.setdefault("SDL_VIDEO_WINDOW_POS", "center")
        pygame.display.set_caption(WINDOW_TITLE)
        self.window = pygame.display.set_mode(self.window_size)
        # The interface is always laid out at the design resolution; when the
        # window has to be smaller we draw to a canvas and scale it up to fit.
        self.screen = self.window if self.scale >= 1.0 else pygame.Surface((SCREEN_W, SCREEN_H))
        self.clock = pygame.time.Clock()
        self.fonts = Fonts()
        self.renderer = HexRenderer()

        self.running = True
        self.mode = MODE_SETUP
        self.sim: Simulation | None = None
        self.paused = False
        self.turn_clock = 0.0
        self.hover_cell = None
        self._caption_clock = 0.0

        self.grid_area = pygame.Rect(0, 64, SCREEN_W, SCREEN_H - 64 - 116)
        self.bottom_bar = pygame.Rect(0, SCREEN_H - 116, SCREEN_W, 116)
        self.grid_size = 10.0
        self.grid_origin: tuple[int, int] = self.grid_area.center
        #: The forest is drawn into this off-screen surface and only re-rendered
        #: when a turn advances or the layout changes; every other frame just
        #: blits it.  Drawing thousands of hexes per frame is what makes the
        #: largest grids crawl, and the grid never changes between turns.
        self.grid_cache: pygame.Surface | None = None
        self.grid_cache_key: tuple | None = None
        #: The grass-only grid preview is likewise drawn once per tile-count
        #: change and blitted afterwards.
        self.preview_cache: pygame.Surface | None = None
        self.preview_size = 0.0

        self._build_setup_ui()
        self._build_simulation_ui()
        self._report_display()

    def _report_display(self) -> None:
        """Report what the window actually did.

        With a headless video driver the loop runs happily but no window ever
        appears, which looks exactly like a frozen game; say so out loud.
        """
        driver = pygame.display.get_driver()
        width, height = self.window_size
        print(f"video driver: {driver}   window: {width}x{height}   ui scale: {self.scale:.2f}")
        if driver in ("dummy", "offscreen"):
            print(
                f"WARNING: the '{driver}' video driver cannot open a window, so nothing will "
                "appear on screen even though the game is running. Unset SDL_VIDEODRIVER."
            )

    # ------------------------------------------------------------------ #
    # UI construction
    # ------------------------------------------------------------------ #
    def _build_setup_ui(self) -> None:
        self.panel = pygame.Rect(48, 112, 640, 540)
        self.preview_panel = pygame.Rect(712, 112, 360, 540)
        self.preview_area = pygame.Rect(724, 152, 336, 262)
        self.tile_values = [hexagon_cell_count(radius) for radius in range(MAX_RADIUS + 1)]

        x = self.panel.x + 32
        width = self.panel.width - 64
        self.tile_slider = Slider(
            (x, 172, width, 44),
            "1.  Tile count (rings radiating from the centre)",
            self.fonts.small,
            values=self.tile_values,
            initial=hexagon_cell_count(3),
            formatter=self._format_tile_count,
            on_change=self._on_tile_count_change,
        )
        self.tree_slider = Slider(
            (x, 250, width, 44),
            "2.  Initial number of trees",
            self.fonts.small,
            minimum=1,
            maximum=self.tile_count,
            initial=max(1, self.tile_count // 4),
            integer=True,
            formatter=lambda value: f"{int(value)} trees",
        )
        self.lifespan_slider = Slider(
            (x, 328, width, 44),
            "3.  Tree lifespan",
            self.fonts.small,
            minimum=MIN_LIFESPAN,
            maximum=MAX_LIFESPAN,
            initial=DEFAULT_LIFESPAN,
            integer=True,
            formatter=lambda value: f"{int(value)} turns",
        )
        self.dead_lifespan_slider = Slider(
            (x, 406, width, 44),
            "4.  Dead tree lifespan",
            self.fonts.small,
            minimum=MIN_DEAD_LIFESPAN,
            maximum=MAX_DEAD_LIFESPAN,
            initial=DEFAULT_DEAD_LIFESPAN,
            integer=True,
            formatter=lambda value: f"{int(value)} turns",
        )
        self.ash_lifespan_slider = Slider(
            (x, 484, width, 44),
            "5.  Ash lifespan",
            self.fonts.small,
            minimum=MIN_ASH_LIFESPAN,
            maximum=MAX_ASH_LIFESPAN,
            initial=DEFAULT_ASH_LIFESPAN,
            integer=True,
            formatter=lambda value: f"{int(value)} turns",
        )
        self.fire_slider = Slider(
            (x, 562, width, 44),
            "6.  Fire chance (per tile, per turn)",
            self.fonts.small,
            values=FIRE_CHANCE_VALUES,
            initial=DEFAULT_FIRE_CHANCE,
            formatter=lambda value: f"{value:.2f} %",
        )
        self.setup_sliders = (
            self.tile_slider,
            self.tree_slider,
            self.lifespan_slider,
            self.dead_lifespan_slider,
            self.ash_lifespan_slider,
            self.fire_slider,
        )
        self.start_button = Button(
            (self.panel.x + (self.panel.width - 280) // 2, 668, 280, 56),
            "Start",
            self.fonts.medium,
            style="primary",
        )
        self._refresh_preview()

    def _build_simulation_ui(self) -> None:
        self.speed_slider = Slider(
            (40, self.bottom_bar.y + 16, 500, 44),
            "Simulation speed",
            self.fonts.small,
            minimum=MIN_TURNS_PER_SECOND,
            maximum=MAX_TURNS_PER_SECOND,
            initial=DEFAULT_TURNS_PER_SECOND,
            log_scale=True,
            formatter=lambda value: f"{value:.2f} turns/s  ({1.0 / value:.2f} s per turn)",
        )
        self.pause_button = Button(
            (572, self.bottom_bar.y + 28, 150, 52), "Pause", self.fonts.medium
        )
        self.end_button = Button(
            (738, self.bottom_bar.y + 28, 220, 52),
            "End Simulation",
            self.fonts.medium,
            style="danger",
        )
        self.setup_button = Button(
            (974, self.bottom_bar.y + 28, 126, 52), "Setup", self.fonts.medium
        )
        self.again_button = Button(
            (SCREEN_W // 2 - 250, 500, 230, 54), "Run Again", self.fonts.medium, style="primary"
        )
        self.back_button = Button(
            (SCREEN_W // 2 + 20, 500, 230, 54), "Back to Setup", self.fonts.medium
        )

    # ------------------------------------------------------------------ #
    # Setup helpers
    # ------------------------------------------------------------------ #
    @property
    def tile_count(self) -> int:
        return int(self.tile_slider.value)

    @property
    def radius(self) -> int:
        return self.tile_values.index(int(self.tile_slider.value))

    def _format_tile_count(self, value: float) -> str:
        count = int(value)
        rings = self.tile_values.index(count)
        plural = "ring" if rings == 1 else "rings"
        return f"{count} tiles  ({rings} {plural})"

    def _on_tile_count_change(self, new_value: float) -> None:
        self.tree_slider.set_range(1, int(new_value))
        self._refresh_preview()

    def _refresh_preview(self) -> None:
        """Rebuild the small grass-only grid shown next to the sliders.

        The preview is rendered once into its own surface: the setup screen would
        otherwise redraw thousands of hexes on every frame.
        """
        self.preview_sim = Simulation(self.radius, 0, 999, 999, 0.0)
        self.preview_size = self.renderer.fit_size(
            self.preview_sim.radius, self.preview_area, min_size=0.2
        )
        self.preview_cache = pygame.Surface(self.preview_area.size)
        self.preview_cache.fill(Palette.PANEL)
        self.renderer.draw_grid(
            self.preview_cache,
            self.preview_sim,
            self.preview_size,
            (self.preview_area.width // 2, self.preview_area.height // 2),
        )

    def _start_simulation(self) -> None:
        self.sim = Simulation(
            radius=self.radius,
            tree_count=int(self.tree_slider.value),
            lifespan=int(self.lifespan_slider.value),
            dead_lifespan=int(self.dead_lifespan_slider.value),
            fire_chance=float(self.fire_slider.value) / 100.0,
            ash_lifespan=int(self.ash_lifespan_slider.value),
        )
        self.mode = MODE_RUNNING
        self.paused = False
        self.turn_clock = 0.0
        self.hover_cell = None

    def _to_setup(self) -> None:
        self.sim = None
        self.mode = MODE_SETUP
        self.paused = False
        self.hover_cell = None
        self.grid_cache = None
        self.grid_cache_key = None
        self._refresh_preview()

    # ------------------------------------------------------------------ #
    # Main loop
    # ------------------------------------------------------------------ #
    def run(self) -> None:
        while self.running:
            delta = self.clock.tick(FPS) / 1000.0
            self._handle_events()
            self._update(delta)
            self._draw()
            self._refresh_caption(delta)
        pygame.quit()

    def _rescale(self, event: pygame.event.Event) -> pygame.event.Event:
        """Map mouse coordinates from the window onto the design layout."""
        if self.scale >= 1.0 or event.type not in MOUSE_EVENT_TYPES:
            return event
        data = dict(event.dict)
        if "pos" in data:
            data["pos"] = map_mouse(data["pos"], self.scale)
        if "rel" in data:
            data["rel"] = (round(data["rel"][0] / self.scale), round(data["rel"][1] / self.scale))
        return pygame.event.Event(event.type, data)

    def _refresh_caption(self, delta: float) -> None:
        """Show live status in the title bar so the window is visibly alive."""
        self._caption_clock += delta
        if self._caption_clock < 0.5:
            return
        self._caption_clock = 0.0
        if self.mode == MODE_SETUP:
            status = "setup"
        elif self.sim is not None:
            status = f"turn {self.sim.turn}"
            if self.sim.ended:
                status += " (complete)"
            elif self.paused:
                status += " (paused)"
        else:
            status = self.mode
        pygame.display.set_caption(f"{WINDOW_TITLE}  [{status} | {self.clock.get_fps():.0f} fps]")

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            event = self._rescale(event)
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if self.mode == MODE_SETUP:
                        self.running = False
                    else:
                        self._to_setup()
                elif event.key == pygame.K_SPACE and self.mode == MODE_RUNNING:
                    self.paused = not self.paused

            if self.mode == MODE_SETUP:
                for slider in self.setup_sliders:
                    slider.handle_event(event)
                if self.start_button.handle_event(event):
                    self._start_simulation()
                continue

            self.speed_slider.handle_event(event)
            if self.pause_button.handle_event(event) and self.sim and not self.sim.ended:
                self.paused = not self.paused
            if self.end_button.handle_event(event) and self.sim and not self.sim.ended:
                self.sim.end_manually()
                self.mode = MODE_ENDED
            if self.setup_button.handle_event(event):
                self._to_setup()
            if self.mode == MODE_ENDED:
                if self.again_button.handle_event(event):
                    self._start_simulation()
                elif self.back_button.handle_event(event):
                    self._to_setup()

    # ------------------------------------------------------------------ #
    # Update
    # ------------------------------------------------------------------ #
    def _update(self, delta: float) -> None:
        if self.sim is not None:
            self._layout_grid()
        self._update_buttons()

        if self.mode == MODE_RUNNING and self.sim is not None and not self.paused:
            interval = 1.0 / self.speed_slider.value
            self.turn_clock += min(delta, 0.5)
            steps = 0
            while self.turn_clock >= interval and steps < 20:
                self.sim.step()
                self.turn_clock -= interval
                steps += 1
                if self.sim.ended:
                    self.mode = MODE_ENDED
                    self.turn_clock = 0.0
                    break

        if self.sim is not None:
            pointer = map_mouse(pygame.mouse.get_pos(), self.scale)
            self.hover_cell = self.renderer.cell_at(
                pointer, self.sim, self.grid_size, self.grid_origin
            )

    def _layout_grid(self) -> None:
        assert self.sim is not None
        self.grid_size = self.renderer.fit_size(self.sim.radius, self.grid_area)
        self.grid_origin = self.grid_area.center

    def _update_buttons(self) -> None:
        running = self.sim is not None and not self.sim.ended
        self.end_button.enabled = running
        self.pause_button.enabled = running
        self.pause_button.text = "Resume" if self.paused else "Pause"

    # ------------------------------------------------------------------ #
    # Drawing
    # ------------------------------------------------------------------ #
    def _draw(self) -> None:
        self.screen.fill(Palette.BACKGROUND)
        if self.mode == MODE_SETUP:
            self._draw_setup()
        else:
            self._draw_simulation()
        if self.scale < 1.0:
            pygame.transform.smoothscale(self.screen, self.window_size, self.window)
        pygame.display.flip()

    def _draw_setup(self) -> None:
        draw_text(self.screen, "Forest of Life", self.fonts.huge, Palette.TEXT, midtop=(SCREEN_W // 2, 22))
        draw_text(
            self.screen,
            "A Conway-style forest simulation on a hexagonal grid",
            self.fonts.medium,
            Palette.TEXT_DIM,
            midtop=(SCREEN_W // 2, 84),
        )

        pygame.draw.rect(self.screen, Palette.PANEL, self.panel, border_radius=12)
        pygame.draw.rect(self.screen, Palette.BORDER, self.panel, width=2, border_radius=12)
        draw_text(
            self.screen,
            "Simulation settings",
            self.fonts.medium,
            Palette.TEXT,
            topleft=(self.panel.x + 32, self.panel.y + 20),
        )
        for slider in self.setup_sliders:
            slider.draw(self.screen)
        self.start_button.draw(self.screen)

        pygame.draw.rect(self.screen, Palette.PANEL, self.preview_panel, border_radius=12)
        pygame.draw.rect(self.screen, Palette.BORDER, self.preview_panel, width=2, border_radius=12)
        draw_text(
            self.screen,
            "Grid preview",
            self.fonts.medium,
            Palette.TEXT,
            topleft=(self.preview_panel.x + 20, self.preview_panel.y + 18),
        )
        self.screen.blit(self.preview_cache, self.preview_area.topleft)

        y = self.preview_panel.y + 322
        draw_text(self.screen, "Transition rules", self.fonts.small, Palette.TEXT, topleft=(self.preview_panel.x + 20, y))
        y += 30
        for line in RULES_TEXT:
            draw_text(self.screen, line, self.fonts.small, Palette.TEXT_DIM, topleft=(self.preview_panel.x + 20, y))
            y += 22

    def _draw_simulation(self) -> None:
        sim = self.sim
        assert sim is not None
        self._draw_grid(sim)
        self._draw_hud()
        self._draw_bottom_bar()
        if self.paused and not sim.ended:
            draw_text(self.screen, "PAUSED", self.fonts.large, (255, 238, 190), center=self.grid_area.center)
        if sim.ended:
            self._draw_end_overlay()

    def _draw_grid(self, sim: Simulation) -> None:
        """Draw the forest, re-rendering the tiles only when they may have changed.

        The grid is cached at ``(simulation, turn, hex size, area)``; a turn is
        the only thing that changes tile states, so a run at ten turns per second
        re-renders ten times a second instead of sixty.  The simulation object is
        part of the key by identity, which also covers "Play again" starting a
        fresh forest without visiting the setup screen.
        """
        key = (sim, sim.turn, round(self.grid_size, 3), self.grid_area.size)
        if self.grid_cache is None or self.grid_cache_key != key:
            self.grid_cache = pygame.Surface(self.grid_area.size)
            self.grid_cache.fill(Palette.BACKGROUND)
            self.renderer.draw_grid(
                self.grid_cache,
                sim,
                self.grid_size,
                (self.grid_area.width // 2, self.grid_area.height // 2),
                None,
                sim.lifespan,
                sim.dead_lifespan,
                sim.ash_lifespan,
            )
            self.grid_cache_key = key
        self.screen.blit(self.grid_cache, self.grid_area.topleft)
        if self.hover_cell is not None and self.hover_cell in sim.tiles:
            self.renderer.draw_hover(self.screen, self.hover_cell, self.grid_size, self.grid_origin)

    def _draw_hud(self) -> None:
        sim = self.sim
        assert sim is not None
        pygame.draw.rect(self.screen, Palette.PANEL, (0, 0, SCREEN_W, 64))
        pygame.draw.line(self.screen, Palette.BORDER, (0, 64), (SCREEN_W, 64), 2)
        draw_text(self.screen, f"Turn {sim.turn}", self.fonts.large, Palette.TEXT, topleft=(24, 12))

        counts = sim.counts()
        x = 230
        for state in STATE_ORDER:
            pygame.draw.rect(self.screen, Palette.TILE[state]["fill"], (x, 24, 16, 16), border_radius=3)
            draw_text(
                self.screen,
                f"{STATE_NAMES[state]} {counts[state]}",
                self.fonts.small,
                Palette.TEXT_DIM,
                topleft=(x + 24, 24),
            )
            x += 172

    def _draw_bottom_bar(self) -> None:
        sim = self.sim
        assert sim is not None
        pygame.draw.rect(self.screen, Palette.PANEL, self.bottom_bar)
        pygame.draw.line(
            self.screen, Palette.BORDER, (0, self.bottom_bar.y), (SCREEN_W, self.bottom_bar.y), 2
        )
        self.speed_slider.draw(self.screen)
        self.pause_button.draw(self.screen)
        self.end_button.draw(self.screen)
        self.setup_button.draw(self.screen)

        if self.hover_cell is not None:
            tile = sim.tiles[self.hover_cell]
            q, r = self.hover_cell
            if tile.state is TileState.TREE:
                detail = f"   age {tile.age}/{sim.lifespan}"
            elif tile.state is TileState.DEAD_TREE:
                detail = f"   decays in {max(0, sim.dead_lifespan - tile.age)} turns"
            elif tile.state is TileState.ASH:
                detail = f"   clears in {max(0, sim.ash_lifespan - tile.age)} turns"
            else:
                detail = ""
            live = sum(1 for n in neighbours(self.hover_cell) if n in sim.tiles)
            status = (
                f"Tile (q={q}, r={r})   state: {STATE_NAMES[tile.state]}{detail}   "
                f"on-grid neighbours: {live}"
            )
        else:
            status = "Hover a tile for details.   Space = pause/resume,   Esc = back to setup."
        draw_text(
            self.screen, status, self.fonts.small, Palette.TEXT_DIM, topleft=(40, self.bottom_bar.y + 76)
        )

    def _draw_end_overlay(self) -> None:
        sim = self.sim
        assert sim is not None
        veil = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        veil.fill((Palette.OVERLAY[0], Palette.OVERLAY[1], Palette.OVERLAY[2], 210))
        self.screen.blit(veil, (0, 0))

        box = pygame.Rect(SCREEN_W // 2 - 300, 200, 600, 380)
        pygame.draw.rect(self.screen, Palette.PANEL, box, border_radius=14)
        pygame.draw.rect(self.screen, Palette.BORDER, box, width=2, border_radius=14)
        draw_text(
            self.screen,
            "Simulation complete",
            self.fonts.large,
            Palette.TEXT,
            midtop=(SCREEN_W // 2, box.y + 24),
        )
        draw_text(
            self.screen, sim.end_reason, self.fonts.medium, Palette.DANGER, midtop=(SCREEN_W // 2, box.y + 80)
        )
        draw_text(
            self.screen,
            f"Turns simulated: {sim.turn}      Tiles: {sim.tile_count}",
            self.fonts.medium,
            Palette.TEXT,
            midtop=(SCREEN_W // 2, box.y + 118),
        )

        counts = sim.counts()
        y = box.y + 156
        for state in STATE_ORDER:
            pygame.draw.rect(
                self.screen, Palette.TILE[state]["fill"], (box.x + 120, y + 4, 16, 16), border_radius=3
            )
            draw_text(
                self.screen,
                f"{STATE_NAMES[state]}: {counts[state]}",
                self.fonts.small,
                Palette.TEXT_DIM,
                topleft=(box.x + 146, y + 4),
            )
            y += 26

        self.again_button.draw(self.screen)
        self.back_button.draw(self.screen)


def run_diagnostics() -> int:
    """Print what the display layer is actually going to do, then exit."""
    pygame.init()
    driver = pygame.display.get_driver()
    desk = desktop_size()
    scale, window = plan_window(*desk)
    print(f"SDL_VIDEODRIVER = {os.environ.get('SDL_VIDEODRIVER', 'unset')!r}")
    print(f"video driver    = {driver}")
    print(f"desktop         = {'unknown' if desk == (0, 0) else f'{desk[0]}x{desk[1]}'}")
    print(f"window          = {window[0]}x{window[1]}   ui scale {scale:.2f}")
    if driver in ("dummy", "offscreen"):
        print(
            "PROBLEM: this video driver cannot open a window, so the game runs but "
            "nothing is drawn.\n"
            "         Fix it in PowerShell with:  Remove-Item Env:SDL_VIDEODRIVER"
        )
        pygame.quit()
        return 1
    print("OK: a window should be visible.")
    pygame.quit()
    return 0


def main(argv: list[str] | None = None) -> None:
    if argv is None:
        argv = sys.argv[1:]
    if "--check" in argv:
        raise SystemExit(run_diagnostics())
    try:
        App().run()
    except KeyboardInterrupt:
        print("\nStopped with Ctrl+C.")
    except pygame.error as exc:
        print(
            f"Could not open a window: {exc}\n"
            "Check the SDL_VIDEODRIVER environment variable "
            f"(currently {os.environ.get('SDL_VIDEODRIVER', 'unset')!r})."
        )
    finally:
        pygame.quit()
