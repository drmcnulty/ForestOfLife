"""Throwaway probe: run the whole app as if the desktop were only 1366x768."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from game.app import App, plan_window
from game.config import SCREEN_H, SCREEN_W

pygame.init()
app = App()
scale, window = plan_window(1366, 768)
app.scale, app.window_size = scale, window
app.window = pygame.display.set_mode(window)
app.screen = pygame.Surface((SCREEN_W, SCREEN_H))
print(f"forced scale={scale:.3f} window={window}")


def click(pos: tuple[int, int]) -> None:
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos))
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=pos))
    app._handle_events()


def scaled(point: tuple[int, int]) -> tuple[int, int]:
    return round(point[0] * scale), round(point[1] * scale)


# 1. Drag the tile-count slider by clicking near its right end (window coords).
track = app.tile_slider.rect
before = app.tile_slider.value
click(scaled((track.right - 6, track.top + 30)))
print(f"tile slider {before} -> {app.tile_slider.value} (drag through scaled coords)")

# 2. Click Start, then drag the speed slider, then hover a tile.
click(scaled(app.start_button.rect.center))
print(f"start -> mode={app.mode}")
speed = app.speed_slider.rect
click(scaled((speed.left + 20, speed.top + 30)))
print(f"speed slider -> {app.speed_slider.value:.2f} turns/s")

for _ in range(60):
    app._update(1 / 60)
    app._draw()
print(f"turn reached {app.sim.turn}")

# 3. Hover picking through the scaled mouse mapping.
app._update(1 / 60)
print("hover cell from window-space pointer:", app.hover_cell)

# 4. Visual check of the shrunken window.
pygame.image.save(app.window, "screenshots/scaled_window.png")
pygame.image.save(app.screen, "screenshots/scaled_canvas.png")
print("wrote screenshots/scaled_window.png", pygame.image.load("screenshots/scaled_window.png").get_size())
pygame.quit()
