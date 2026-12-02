"""Colour helpers: hex parsing, mixing, WCAG contrast and HSL hue. Pure functions, no I/O.

``mix`` and ``contrast_ratio`` are the NuzeHub TUI 0.2.3 ``themes.py`` versions (MIT, David P. Rush), copied unchanged
so every app measures contrast the same way.
"""

from __future__ import annotations

import colorsys
import re

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def is_hex(value: str) -> bool:
    """True for a ``#rrggbb`` string."""
    return bool(_HEX.match(value))


def rgb(color: str) -> tuple[int, int, int]:
    """``#rrggbb`` -> (r, g, b)."""
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def hex_of(triplet: tuple[int, int, int]) -> str:
    """(r, g, b) -> ``#rrggbb``."""
    return "#{:02x}{:02x}{:02x}".format(*triplet)


def mix(c1: str, c2: str, t: float) -> str:
    """Blend two #rrggbb colours. t=0 returns c1 and t=1 returns c2."""
    left = [int(c1[i : i + 2], 16) for i in (1, 3, 5)]
    right = [int(c2[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(a + (b - a) * t):02x}" for a, b in zip(left, right, strict=False))


def luminance(color: str) -> float:
    """WCAG relative luminance of ``#rrggbb``."""

    def channel(value: int) -> float:
        s = value / 255
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = rgb(color)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(foreground: str, background: str) -> float:
    """WCAG contrast ratio of two ``#rrggbb`` colours (1.0 .. 21.0)."""
    lighter = max(luminance(foreground), luminance(background))
    darker = min(luminance(foreground), luminance(background))
    return (lighter + 0.05) / (darker + 0.05)


def hue(color: str) -> float | None:
    """HSL hue in degrees (0..360), or None for a grey (no hue)."""
    r, g, b = (v / 255 for v in rgb(color))
    h, _l, s = colorsys.rgb_to_hls(r, g, b)
    if s == 0:
        return None
    return h * 360.0


def hue_distance(a: str, b: str) -> float | None:
    """Smallest angle between the HSL hues of two colours, or None when either is grey."""
    ha, hb = hue(a), hue(b)
    if ha is None or hb is None:
        return None
    d = abs(ha - hb) % 360.0
    return min(d, 360.0 - d)
