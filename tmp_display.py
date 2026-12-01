"""Throwaway probe: what does SDL actually do with the default (real) video driver?"""

import os

print("SDL_VIDEODRIVER env:", os.environ.get("SDL_VIDEODRIVER"))
print("SDL_AUDIODRIVER env:", os.environ.get("SDL_AUDIODRIVER"))

import pygame

pygame.init()
print("video driver in use:", pygame.display.get_driver())
info = pygame.display.Info()
print(f"display: {info.current_w}x{info.current_h} flag={info.flag} driver={info.driver}")
try:
    screen = pygame.display.set_mode((1120, 760))
    print("set_mode ok:", screen.get_size(), "window:", pygame.display.get_window_size())
    pygame.display.flip()
    print("flip ok")
except Exception as exc:  # pragma: no cover - diagnostic
    print("set_mode failed:", type(exc).__name__, exc)
pygame.quit()
