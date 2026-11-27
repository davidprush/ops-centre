"""huddy-theme: the single source of the HUDdy Soft Contrast and GitHub Dark tokens.

Web CSS variables, Textual TCSS / ``Palette.textual()``, terminal palettes (truecolor ANSI, 256, 16), glyphs,
``force_truecolor()`` and check helpers. Importing it starts nothing and reads nothing.
"""

from __future__ import annotations

from .colour import contrast_ratio, hue, hue_distance, mix
from .glyphs import EMPTY, GLYPHS, OFF, ON, SQUARE
from .palette import (
    BY_ID,
    DEFAULT,
    FALLBACK_16,
    FALLBACK_256,
    GITHUB_DARK,
    HUDDY,
    LEGACY_IDS,
    NAMES,
    PALETTES,
    Palette,
    canonical,
    fallback_colours,
    fallback_palette,
    get,
    next_theme,
    selection_tokens,
)
from .terminal import force_truecolor, kitty_env, truecolor

__version__ = "0.1.0"
SOURCE = f"huddy-theme {__version__}"

__all__ = [
    "BY_ID", "DEFAULT", "EMPTY", "FALLBACK_16", "FALLBACK_256", "GITHUB_DARK", "GLYPHS", "HUDDY", "LEGACY_IDS",
    "NAMES", "OFF", "ON", "PALETTES", "SOURCE", "SQUARE", "Palette", "__version__", "canonical", "contrast_ratio",
    "fallback_colours", "fallback_palette", "force_truecolor", "get", "hue", "hue_distance", "kitty_env", "mix",
    "next_theme", "selection_tokens", "truecolor",
]


def data_text(name: str) -> str:
    """Text of a shipped data file (``huddy-theme.css``, ``huddy.tcss``, ``github-dark.tcss``, ``tokens.json``)."""
    from importlib.resources import files

    return (files(__package__) / "data" / name).read_text(encoding="utf-8")
