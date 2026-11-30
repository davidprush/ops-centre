"""huddy-theme: the single source of the HUDdy Soft Contrast and GitHub Dark tokens, and (0.2.0) the opt-in HUDdy
Slate alternate and the HUDdy Themes 1.2 pack (``huddy_theme.pack``). HUDdy stays the default.

Web CSS variables, Textual TCSS / ``Palette.textual()``, terminal palettes (truecolor ANSI, 256, 16), glyphs,
``force_truecolor()`` and check helpers. Importing it starts nothing and reads nothing.
"""

from __future__ import annotations

from .colour import contrast_ratio, hue, hue_distance, mix
from .glyphs import EMPTY, GLYPHS, OFF, ON, SQUARE
from .palette import (
    ALL_BY_ID,
    ALL_PALETTES,
    BY_ID,
    DEFAULT,
    FALLBACK_16,
    FALLBACK_256,
    GITHUB_DARK,
    HUDDY,
    LEGACY_IDS,
    NAMES,
    OPT_IN,
    OPT_IN_IDS,
    PALETTES,
    SLATE,
    Palette,
    canonical,
    fallback_colours,
    fallback_palette,
    get,
    next_theme,
    selection_tokens,
)
from .terminal import force_truecolor, kitty_env, truecolor

__version__ = "0.2.0"
SOURCE = f"huddy-theme {__version__}"

__all__ = [
    "ALL_BY_ID", "ALL_PALETTES", "OPT_IN", "OPT_IN_IDS", "SLATE",
    "BY_ID", "DEFAULT", "EMPTY", "FALLBACK_16", "FALLBACK_256", "GITHUB_DARK", "GLYPHS", "HUDDY", "LEGACY_IDS",
    "NAMES", "OFF", "ON", "PALETTES", "SOURCE", "SQUARE", "Palette", "__version__", "canonical", "contrast_ratio",
    "fallback_colours", "fallback_palette", "force_truecolor", "get", "hue", "hue_distance", "kitty_env", "mix",
    "next_theme", "selection_tokens", "truecolor",
]


def data_text(name: str) -> str:
    """Text of a shipped data file (``huddy-theme.css``, ``huddy.tcss``, ``github-dark.tcss``, ``tokens.json``; 0.2.0:
    ``slate.tcss``, ``huddy-slate.css``, ``tokens-slate.json`` and the pack templates)."""
    from importlib.resources import files

    return (files(__package__) / "data" / name).read_text(encoding="utf-8")
