"""Option and section glyphs (Template 1.1, confirmed at V13) and their ASCII-mode stand-ins (Template §6.5)."""

from __future__ import annotations

ON = "◆"  # selected option
OFF = "◇"  # unselected option
SQUARE = "■"  # section / panel bullet
EMPTY = "□"  # empty slot
GLYPHS: tuple[str, ...] = (ON, OFF, SQUARE, EMPTY)

ASCII: dict[str, str] = {ON: "(*)", OFF: "( )", SQUARE: "#", EMPTY: "-", "▲": "+", "▼": "-", "⚠": "!"}


def glyph(char: str, ascii_mode: bool = False) -> str:
    """``char`` itself, or its ASCII stand-in in ASCII mode."""
    return ASCII.get(char, char) if ascii_mode else char


def asciify(text: str) -> str:
    """Replace every glyph in ``text`` with its ASCII stand-in."""
    for k, v in ASCII.items():
        text = text.replace(k, v)
    return text
