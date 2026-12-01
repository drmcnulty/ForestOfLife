"""Small pygame UI widgets: draggable sliders and push buttons."""

from __future__ import annotations

import math
from typing import Callable, Sequence

import pygame

from .config import Palette

RectLike = tuple[int, int, int, int]


class Button:
    """A simple clickable push button."""

    def __init__(
        self,
        rect: RectLike,
        text: str,
        font: pygame.font.Font,
        *,
        style: str = "neutral",
    ) -> None:
        self.rect = pygame.Rect(rect)
        self.text = text
        self.font = font
        self.style = style  # "primary" | "danger" | "neutral"
        self.hover = False
        self.enabled = True

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Return True when the button has been clicked."""
        if event.type == pygame.MOUSEMOTION:
            self.hover = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.enabled and self.rect.collidepoint(event.pos):
                return True
        return False

    def draw(self, surface: pygame.Surface) -> None:
        base = {
            "primary": Palette.ACCENT_DARK,
            "danger": (140, 62, 34),
            "neutral": Palette.PANEL_LIGHT,
        }[self.style]
        colour = tuple(min(255, int(c * 1.25)) for c in base) if self.hover else base
        pygame.draw.rect(surface, colour, self.rect, border_radius=8)
        pygame.draw.rect(surface, Palette.BORDER, self.rect, width=2, border_radius=8)
        label = self.font.render(self.text, True, Palette.TEXT)
        surface.blit(label, label.get_rect(center=self.rect.center))


class Slider:
    """A horizontal slider.

    Either supply an explicit list of selectable ``values`` (a discrete slider)
    or a numeric ``minimum``/``maximum`` range, optionally with ``integer``
    snapping and a ``log_scale`` mapping.
    """

    KNOB_RADIUS = 9
    LABEL_HEIGHT = 22
    TRACK_HEIGHT = 8

    def __init__(
        self,
        rect: RectLike,
        label: str,
        font: pygame.font.Font,
        *,
        values: Sequence[float] | None = None,
        minimum: float = 0.0,
        maximum: float = 1.0,
        initial: float | None = None,
        integer: bool = False,
        log_scale: bool = False,
        formatter: Callable[[float], str] | None = None,
        on_change: Callable[[float], None] | None = None,
    ) -> None:
        self.rect = pygame.Rect(rect)
        self.label = label
        self.font = font
        self.values: list[float] | None = list(values) if values is not None else None
        self.minimum = float(minimum)
        self.maximum = float(maximum)
        self.integer = integer
        self.log_scale = log_scale
        self.formatter = formatter or self._default_format
        self.on_change = on_change
        self.dragging = False
        self.hover = False

        if self.values is not None:
            if not self.values:
                raise ValueError("values must not be empty")
            self.minimum = float(min(self.values))
            self.maximum = float(max(self.values))
            self.index = 0 if initial is None else self._closest_index(initial)
            self._t = self.index / max(len(self.values) - 1, 1)
        else:
            start = self.minimum if initial is None else float(initial)
            self._t = self._t_from_value(start)

    # ------------------------------------------------------------------ #
    # Value mapping
    # ------------------------------------------------------------------ #
    def _closest_index(self, value: float) -> int:
        return min(range(len(self.values)), key=lambda i: abs(self.values[i] - value))

    def _t_from_value(self, value: float) -> float:
        value = min(max(value, self.minimum), self.maximum)
        if self.maximum <= self.minimum:
            return 0.0
        if self.log_scale:
            return math.log(value / self.minimum) / math.log(self.maximum / self.minimum)
        return (value - self.minimum) / (self.maximum - self.minimum)

    def _value_from_t(self, t: float) -> float:
        if self.values is not None:
            return self.values[self.index]
        if self.log_scale:
            value = self.minimum * (self.maximum / self.minimum) ** t
        else:
            value = self.minimum + t * (self.maximum - self.minimum)
        if self.integer:
            return float(int(round(value)))
        return value

    @property
    def value(self) -> float:
        return self._value_from_t(self._t)

    def set_range(self, minimum: float, maximum: float) -> None:
        """Change the numeric range, keeping the current value where possible."""
        value = self.value
        self.minimum = float(minimum)
        self.maximum = float(max(maximum, minimum))
        self._t = self._t_from_value(value)

    def set_value(self, value: float) -> None:
        """Move the slider to the closest selectable value."""
        old_value = self.value
        if self.values is not None:
            self.index = self._closest_index(value)
            self._t = self.index / max(len(self.values) - 1, 1)
        else:
            self._t = self._t_from_value(value)
        if self.value != old_value and self.on_change is not None:
            self.on_change(self.value)

    def _default_format(self, value: float) -> str:
        if self.integer:
            return str(int(round(value)))
        return f"{value:.2f}"

    # ------------------------------------------------------------------ #
    # Interaction
    # ------------------------------------------------------------------ #
    def _track_span(self) -> tuple[int, int]:
        left = self.rect.left + self.KNOB_RADIUS + 2
        return left, self.rect.right - self.KNOB_RADIUS - 2

    def _set_from_mouse(self, mx: int) -> None:
        left, right = self._track_span()
        t = 0.0 if right <= left else (mx - left) / (right - left)
        t = min(max(t, 0.0), 1.0)
        old_value = self.value
        if self.values is not None:
            self.index = round(t * (len(self.values) - 1))
            self._t = self.index / max(len(self.values) - 1, 1)
        else:
            self._t = t
        if self.value != old_value and self.on_change is not None:
            self.on_change(self.value)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.dragging = True
                self._set_from_mouse(event.pos[0])
        elif event.type == pygame.MOUSEMOTION:
            self.hover = self.rect.collidepoint(event.pos)
            if self.dragging:
                self._set_from_mouse(event.pos[0])
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = False

    # ------------------------------------------------------------------ #
    # Drawing
    # ------------------------------------------------------------------ #
    def draw(self, surface: pygame.Surface) -> None:
        label = self.font.render(self.label, True, Palette.TEXT_DIM)
        surface.blit(label, (self.rect.left, self.rect.top))

        value = self.font.render(self.formatter(self.value), True, Palette.TEXT)
        surface.blit(value, value.get_rect(topright=(self.rect.right, self.rect.top)))

        track_y = self.rect.top + self.LABEL_HEIGHT + 6
        left, right = self._track_span()
        knob_x = int(left + self._t * (right - left))
        track = pygame.Rect(left, track_y, max(1, right - left), self.TRACK_HEIGHT)
        pygame.draw.rect(surface, Palette.SLIDER_TRACK, track, border_radius=4)
        filled = pygame.Rect(track.left, track.top, max(1, knob_x - track.left), track.height)
        pygame.draw.rect(surface, Palette.SLIDER_FILL, filled, border_radius=4)
        knob_colour = (188, 198, 186)
        if self.hover or self.dragging:
            knob_colour = Palette.SLIDER_KNOB
        pygame.draw.circle(surface, knob_colour, (knob_x, track.centery), self.KNOB_RADIUS)
        pygame.draw.circle(surface, Palette.BORDER, (knob_x, track.centery), self.KNOB_RADIUS, 2)


def draw_text(
    surface: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    color: tuple[int, int, int],
    *,
    center: tuple[int, int] | None = None,
    topleft: tuple[int, int] | None = None,
    midtop: tuple[int, int] | None = None,
    topright: tuple[int, int] | None = None,
) -> None:
    """Convenience helper that blits rendered text at the requested anchor."""
    image = font.render(text, True, color)
    rect = image.get_rect()
    if center is not None:
        rect.center = center
    if topleft is not None:
        rect.topleft = topleft
    if midtop is not None:
        rect.midtop = midtop
    if topright is not None:
        rect.topright = topright
    surface.blit(image, rect)
