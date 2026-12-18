"""Check helpers every app can run in its own tests (Template 1.1 V11, V14, V15; Soft Contrast Spec §5).

Each helper returns a list of human-readable problems; an empty list means the check passed.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

from .colour import contrast_ratio, hue_distance, is_hex
from .palette import FALLBACK_256, GITHUB_DARK, HUDDY, Palette, fallback_colours

# HUDdy 1.0 -> 1.1 (Soft Contrast Spec 1.0 §2). Changed tokens must stay within ±2° HSL hue.
HUDDY_1_0_CHANGED: dict[str, tuple[str, str]] = {
    "background": ("#03060b", "#080e19"),
    "surface": ("#0a1322", "#0d192c"),
    "panel": ("#0f1c30", "#112138"),
    "foreground": ("#d6e4f2", "#c2cfdc"),
    "hairline": ("#172634", "#1b2e41"),
    "on_accent": ("#03060b", "#080e19"),
}
# ink-high went from #ffffff (no hue) to #d6e4f2; it is checked as "no #ffffff", not by hue.
HUDDY_1_0_UNCHANGED: dict[str, str] = {
    "muted": "#7d93ad",
    "secondary": "#93a8bf",
    "primary": "#5ee1ff",
    "accent": "#5ee1ff",
    "success": "#3dffa8",
    "warning": "#ffb547",
    "error": "#ff5470",
    "pane_border": "#275e6d",
    "selected_tint": "#142c3d",
}
HUDDY_1_0_BRANCHES: tuple[str, ...] = ("#5ee1ff", "#3dffa8", "#ffb547", "#ff5470", "#93a8bf", "#7d93ad", "#3ef0ff",
                                       "#64d2ff")

# Colours that belong to HUDdy only; none may appear in GitHub Dark.
HUDDY_ONLY: frozenset[str] = frozenset({
    "#5ee1ff", "#3ef0ff", "#64d2ff", "#3dffa8", "#ffb547", "#ff5470", "#93a8bf", "#7d93ad", "#080e19", "#0d192c",
    "#112138", "#c2cfdc", "#d6e4f2", "#1b2e41", "#275e6d", "#142c3d", "#03060b",
})
WHITE = re.compile(r"#(?:ffffff|fff)(?![0-9a-fA-F])", re.IGNORECASE)


def _hex(v: object) -> object:
    """Lower-case hex colour strings only; names and other values compare exactly."""
    return v.lower() if isinstance(v, str) and v.startswith("#") else v


def token_mismatches(p: Palette, expected: Mapping[str, object]) -> list[str]:
    """Every role in ``expected`` (``branches`` as a list) that differs from palette ``p``.

    Exact match; hex colours are compared lower-case.
    """
    have = p.to_dict()
    problems = []
    for key, want in expected.items():
        got = have.get(key)
        if isinstance(want, list):
            got = list(got) if isinstance(got, (list, tuple)) else got
            want = [_hex(w) for w in want]
        else:
            want = _hex(want)
        if got != want:
            problems.append(f"{p.id}.{key}: {got!r} != {want!r}")
    return problems


def hue_guard(p: Palette = HUDDY, tolerance: float = 2.0) -> list[str]:
    """HUDdy 1.0 -> 1.1: changed tokens within ``tolerance`` degrees of hue; accent, status, branches unchanged."""
    problems = []
    have = p.to_dict()
    for key, (old, new) in HUDDY_1_0_CHANGED.items():
        if have[key] != new:
            problems.append(f"{key}: {have[key]} is not the 1.1 value {new}")
        d = hue_distance(old, str(have[key]))
        if d is None or d > tolerance:
            problems.append(f"{key}: hue moved {d} degrees from {old} (limit {tolerance})")
    for key, old in HUDDY_1_0_UNCHANGED.items():
        if have[key] != old:
            problems.append(f"{key}: changed from {old} to {have[key]} (must not change)")
    if tuple(p.branches) != HUDDY_1_0_BRANCHES:
        problems.append("branches changed (must not change)")
    return problems


def find_white(values: Iterable[str]) -> list[str]:
    """Every value that is or contains ``#ffffff`` / ``#fff``."""
    return [v for v in values if WHITE.search(v)]


def palette_white(p: Palette) -> list[str]:
    return find_white(p.tokens().values())


def leftover_huddy(values: Iterable[str]) -> list[str]:
    """HUDdy colours found in ``values`` (for GitHub Dark tokens, CSS or TCSS)."""
    hexes = re.compile(r"#[0-9a-fA-F]{6}")
    found = []
    for v in values:
        found += [h.lower() for h in hexes.findall(v) if h.lower() in HUDDY_ONLY]
    return sorted(set(found))


_BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}")
_ACCENT_FILL = re.compile(r"(?:^|;)\s*background(?:-color)?\s*:\s*\$(?:primary|accent|block-cursor-background)\b")
_FG_TEXT = re.compile(r"(?:^|;)\s*color\s*:\s*\$(?:foreground|text)\b")


def foreground_on_accent(tcss_text: str) -> list[str]:
    """Selectors in a TCSS text that put ``$foreground`` text on an accent / primary fill (Template §2.5 forbids it).

    Rules that set only ``color: $foreground`` on a selector whose fill comes from elsewhere (for example
    ``Tab.-active``) are also reported when the selector names an active / highlighted / cursor state."""
    problems = []
    text = re.sub(r"/\*.*?\*/", "", tcss_text, flags=re.S)
    for selector, body in _BLOCK.findall(text):
        sel = " ".join(selector.split())
        if _FG_TEXT.search(body) and (
            _ACCENT_FILL.search(body) or re.search(r"-active|--highlight|--cursor|-highlighted|:focus", sel)
        ):
            problems.append(sel)
    return problems


def contrast_pairs(p: Palette) -> dict[str, tuple[str, str]]:
    """The text pairs that need 4.5:1 (Template V11 / Soft Contrast Spec §2)."""
    return {
        "text on background": (p.foreground, p.background),
        "text on surface": (p.foreground, p.surface),
        "text on panel": (p.foreground, p.panel),
        "ink-high on background": (p.ink_high, p.background),
        "muted on background": (p.muted, p.background),
        "muted on surface": (p.muted, p.surface),
        "accent on background": (p.primary, p.background),
        "accent on surface": (p.primary, p.surface),
        "title accent on background": (p.accent, p.background),
        "text-on-accent on primary": (p.on_accent, p.primary),
        "text-on-accent on success": (p.on_accent, p.success),
        "text-on-accent on warning": (p.on_accent, p.warning),
        "text-on-accent on error": (p.on_accent, p.error),
        "text on selected tint": (p.foreground, p.selected_tint),
        "up on surface": (p.success, p.surface),
        "warn on surface": (p.warning, p.surface),
        "down on surface": (p.error, p.surface),
    }


def contrast_failures(p: Palette, minimum: float = 4.5) -> list[str]:
    out = []
    for name, (fg, bg) in contrast_pairs(p).items():
        r = contrast_ratio(fg, bg)
        if r < minimum:
            out.append(f"{p.id}: {name} {fg} on {bg} = {r:.2f} < {minimum}")
    return out


def fallback_contrast_failures(theme_id: str, system: str, minimum: float = 4.5) -> list[str]:
    """Body text and text-on-accent in the 256 / 16-colour maps (Template §6.4 measured pairs)."""
    c = fallback_colours(theme_id, system)
    if c is None:
        return [f"{theme_id}: no {system} map"]
    pairs = {
        "text on bg": (c["text"], c["bg"]),
        "text on surface": (c["text"], c["surface"]),
        "focus on bg": (c["focus"], c["bg"]),
        "on-accent (bg on focus)": (c["bg"], c["focus"]),
        "muted on surface": (c["muted"], c["surface"]),
    }
    if system == "256":
        pairs["text on panel"] = (c["text"], c["panel"])
    out = []
    for name, (fg, bg) in pairs.items():
        r = contrast_ratio(fg, bg)
        if r < minimum:
            out.append(f"{theme_id}/{system}: {name} = {r:.2f}")
    return out


def fallback_distinct(theme_id: str, system: str) -> list[str]:
    """bg, surface and panel must be three different colours in the 256 / 16 maps."""
    c = fallback_colours(theme_id, system)
    if c is None:
        return [f"{theme_id}: no {system} map"]
    trio = (c["bg"], c["surface"], c["panel"])
    return [] if len(set(trio)) == 3 else [f"{theme_id}/{system}: bg/surface/panel not distinct {trio}"]


def all_hex(values: Iterable[str]) -> list[str]:
    """Values that are not ``#rrggbb``."""
    return [v for v in values if not is_hex(v)]


def run_all() -> dict[str, list[str]]:
    """Every check above for both S2 themes; ``{check: problems}``."""
    out: dict[str, list[str]] = {
        "hue-guard": hue_guard(HUDDY),
        "no-white-in-huddy": palette_white(HUDDY),
        "no-huddy-in-github-dark": leftover_huddy(GITHUB_DARK.tokens().values()),
        "contrast-huddy": contrast_failures(HUDDY),
        "contrast-github-dark": [f for f in contrast_failures(GITHUB_DARK) if "muted on" not in f],
    }
    for tid in FALLBACK_256:
        for system in ("256", "standard"):
            out[f"fallback-distinct-{tid}-{system}"] = fallback_distinct(tid, system)
            out[f"fallback-contrast-{tid}-{system}"] = fallback_contrast_failures(tid, system)
    return out


# ---- HUDdy Slate contrast table (Ops Brief S24 §2): (label, foreground, background, value, required) ----
SLATE_CONTRAST: tuple[tuple[str, str, str, float, float], ...] = (
    ("body on panel", "#d9e4f1", "#090e18", 15.00, 7.0),
    ("body on surface", "#d9e4f1", "#10192b", 13.64, 7.0),
    ("body on panel-2", "#d9e4f1", "#16233c", 12.18, 7.0),
    ("ink-high on panel", "#e2ebf6", "#090e18", 16.04, 7.0),
    ("ink-high on selected tint", "#e2ebf6", "#1a2a3d", 12.10, 4.5),
    ("body on selected tint", "#d9e4f1", "#1a2a3d", 11.31, 4.5),
    ("muted on panel", "#7d93ad", "#090e18", 6.11, 4.5),
    ("muted on surface", "#7d93ad", "#10192b", 5.56, 4.5),
    ("secondary on panel", "#93a8bf", "#090e18", 7.90, 4.5),
    ("accent on panel", "#78c8dc", "#090e18", 10.20, 4.5),
    ("accent on surface", "#78c8dc", "#10192b", 9.28, 4.5),
    ("text on accent", "#090e18", "#78c8dc", 10.20, 4.5),
    ("up on surface", "#3dffa8", "#10192b", 13.44, 4.5),
    ("warn on surface", "#ffb547", "#10192b", 9.99, 4.5),
    ("danger on surface", "#ff5470", "#10192b", 5.65, 4.5),
    ("unfocused pane border vs panel", "#355866", "#090e18", 2.52, 1.0),
)


def slate_contrast_report() -> list[tuple[str, float, float, bool]]:
    """Each S24 §2 pair as (label, measured ratio rounded to 2 places, required, meets)."""
    out = []
    for label, fg, bg, _value, need in SLATE_CONTRAST:
        r = round(contrast_ratio(fg, bg), 2)
        out.append((label, r, need, r >= need))
    return out


def slate_contrast_mismatches() -> list[str]:
    """Pairs whose measured ratio differs from the S24 §2 table (to 2 places) or misses its requirement."""
    bad = []
    for (label, fg, bg, value, need), (_l, r, _n, ok) in zip(SLATE_CONTRAST, slate_contrast_report(), strict=True):
        if abs(r - value) > 0.005 or not ok:
            bad.append(f"{label}: {fg} on {bg} = {r} (table {value}, needs {need})")
    return bad
