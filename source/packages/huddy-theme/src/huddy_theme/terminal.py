"""Full colour from the environment only (Template 1.1 §6.1-6.2), copied from NuzeHub TUI 0.2.3 ``remote.py``.

ssh does not forward ``COLORTERM``, so without ``force_truecolor()`` a TUI reached over ssh from Ghostty falls back to
256 or 16 colours. Nothing here asks the terminal anything; only the environment is read.
"""

from __future__ import annotations

import os
from collections.abc import Mapping, MutableMapping

TRUECOLOR = ("truecolor", "24bit")
KITTY_TERMS = ("xterm-ghostty", "xterm-kitty")


def kitty_env(env: Mapping[str, str] | None = None) -> bool:
    """The environment names a Kitty-graphics (and 24-bit colour) terminal: TERM xterm-ghostty / xterm-kitty,
    TERM_PROGRAM ghostty, or KITTY_WINDOW_ID set."""
    e = os.environ if env is None else env
    return ((e.get("TERM") or "").strip().lower() in KITTY_TERMS
            or (e.get("TERM_PROGRAM") or "").strip().lower() == "ghostty"
            or bool((e.get("KITTY_WINDOW_ID") or "").strip()))


def truecolor(env: Mapping[str, str] | None = None) -> bool:
    """24-bit colour from the environment: COLORTERM truecolor / 24bit, a TERM naming ``direct`` or ``truecolor``, or
    a Kitty-graphics terminal (``kitty_env``)."""
    e = os.environ if env is None else env
    term = (e.get("TERM") or "").strip().lower()
    return ((e.get("COLORTERM") or "").strip().lower() in TRUECOLOR or "direct" in term or "truecolor" in term
            or kitty_env(e))


def force_truecolor(env: MutableMapping[str, str] | None = None) -> bool:
    """When the environment says 24-bit colour (``truecolor``) but ``COLORTERM`` does not, set
    ``COLORTERM=truecolor`` in this process. Call it before the Textual App (and its console) is created.

    Returns whether truecolor is in force. Never forces without a signal, and never when ``NO_COLOR`` is set."""
    e: MutableMapping[str, str] = os.environ if env is None else env
    if (e.get("NO_COLOR") or "") != "" or not truecolor(e):
        return False
    if (e.get("COLORTERM") or "").strip().lower() not in TRUECOLOR:
        e["COLORTERM"] = "truecolor"
    return True


def colour_env(env: Mapping[str, str] | None = None) -> dict[str, str]:
    """``TERM``, ``TERM_PROGRAM``, ``COLORTERM`` and ``NO_COLOR`` as seen (``<unset>`` when missing), for logs."""
    e = os.environ if env is None else env
    return {k: e.get(k, "<unset>") for k in ("TERM", "TERM_PROGRAM", "COLORTERM", "NO_COLOR")}
