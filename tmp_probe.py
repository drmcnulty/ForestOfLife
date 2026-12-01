"""Throwaway probe: measure frame times and simulate clicking Start."""

import os
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from game.app import App
from game.config import SCREEN_W

app = App()


def frame() -> float:
    started = time.perf_counter()
    app._handle_events()
    app._update(1 / 60)
    app._draw()
    return (time.perf_counter() - started) * 1000.0


times = [frame() for _ in range(30)]
print(f"setup screen: max {max(times):.1f} ms  avg {sum(times) / len(times):.1f} ms")

# Click the Start button.
centre = app.start_button.rect.center
pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=centre))
pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=centre))
frame()
print(f"after Start click: mode={app.mode} sim={app.sim is not None} speed={app.speed_slider.value:.2f} tps")

times = [frame() for _ in range(120)]
print(f"running: max {max(times):.1f} ms  avg {sum(times) / len(times):.1f} ms  turn={app.sim.turn}")

# Largest grid, fastest speed.
app._to_setup()
app.tile_slider.set_value(app.tile_values[-1])
app.tree_slider.set_value(int(app.tile_values[-1]))
app._start_simulation()
app.speed_slider.set_value(10.0)
times = [frame() for _ in range(120)]
print(f"331 tiles @10 tps: max {max(times):.1f} ms  avg {sum(times) / len(times):.1f} ms  turn={app.sim.turn}")

# What the default settings look like over the first 20 seconds of real time.
app._to_setup()
app._start_simulation()
sim_seconds = 0.0
for _ in range(1200):  # 20 s at 60 fps
    app._update(1 / 60)
    sim_seconds += 1 / 60
print(f"after {sim_seconds:.0f} s at default speed: turn={app.sim.turn} counts={app.sim.counts()}")
pygame.quit()
