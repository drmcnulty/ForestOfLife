"""Render UI screenshots without opening a window (useful for layout checks).

Usage:  uv run python tools/screenshot.py [output_dir] [ring_index]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pygame  # noqa: E402

from game.app import App  # noqa: E402


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("screenshots")
    ring_index = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    out.mkdir(parents=True, exist_ok=True)

    app = App()
    app._update(0.0)
    app._draw()
    pygame.image.save(app.screen, str(out / "1_setup.png"))

    # Configure the run from the command line, then let it play out.
    app.tile_slider.set_value(app.tile_values[min(ring_index, len(app.tile_values) - 1)])
    total = int(app.tile_slider.value)
    app.tree_slider.set_value(max(1, total // 3))
    app.lifespan_slider.set_value(14)
    app.dead_lifespan_slider.set_value(6)
    app.fire_slider.set_value(1.0)
    app._draw()
    pygame.image.save(app.screen, str(out / "2_setup_changed.png"))

    app._start_simulation()
    app.speed_slider.set_value(10.0)
    for _ in range(45):
        app._update(1 / 60)
        app._draw()
    app.hover_cell = (0, 0)  # exercise the hover readout for the screenshot
    app._draw()
    pygame.image.save(app.screen, str(out / "3_running.png"))

    for _ in range(400):
        app._update(1 / 60)
        if app.sim is None or app.sim.ended:
            break
    app._draw()
    pygame.image.save(app.screen, str(out / "4_ended.png"))

    print("wrote:", ", ".join(sorted(str(p.name) for p in out.glob("*.png"))))
    pygame.quit()


if __name__ == "__main__":
    main()
