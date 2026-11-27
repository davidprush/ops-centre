"""HUDdy and GitHub Dark palettes (Template 1.1 §2.1 / §2.1.1, NuzeHub TUI 0.2.3 ``themes.py``).

The field names (``id`` .. ``branches``) are the NuzeHub TUI 0.2.3 ``Palette`` fields. The extra roles (ink-high,
hairline, pane border, selected tint, text on accent) are frozen tokens from Template 1.1, not derived at run time.
Nothing here needs Textual; ``Palette.textual()`` imports it only when called (the ``huddy-theme[tui]`` extra).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from typing import Any

from .colour import contrast_ratio, mix

DEFAULT = "huddy"
LEGACY_IDS = {"gods-eye-hud": "huddy"}  # the pre-rename id of HUDdy; still accepted wherever a theme id is read


def canonical(theme_id: str) -> str:
    """A theme id with the legacy ``gods-eye-hud`` mapped to ``huddy``; any other id is returned unchanged."""
    return LEGACY_IDS.get(theme_id, theme_id)


@dataclass(frozen=True)
class Palette:
    id: str
    name: str
    dark: bool
    background: str
    surface: str
    panel: str
    foreground: str
    muted: str
    primary: str
    secondary: str
    accent: str
    success: str
    warning: str
    error: str
    branches: tuple[str, ...]
    # Template 1.1 extra roles. Empty means "derive": ink-high = foreground, hairline = panel,
    # pane border = $primary 40% on the background, selected tint = $primary 12% on the surface, on-accent = background.
    ink_high: str = ""
    hairline: str = ""
    pane_border: str = ""
    selected_tint: str = ""
    on_accent: str = ""

    def __post_init__(self) -> None:
        derived = {
            "ink_high": self.foreground,
            "hairline": self.panel,
            "pane_border": mix(self.background, self.primary, 0.4),
            "selected_tint": mix(self.surface, self.primary, 0.12),
            "on_accent": self.background,
        }
        for key, value in derived.items():
            if not getattr(self, key):
                object.__setattr__(self, key, value)

    # Accessors with the Template's role names.
    @property
    def text(self) -> str:
        return self.foreground

    @property
    def up(self) -> str:
        return self.success

    @property
    def warn(self) -> str:
        return self.warning

    @property
    def down(self) -> str:
        return self.error

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["branches"] = list(self.branches)
        return data

    def tokens(self) -> dict[str, str]:
        """Every colour role as ``role -> #rrggbb`` (branches as ``branch-1`` .. ``branch-8``)."""
        out = {k: v for k, v in self.to_dict().items() if isinstance(v, str) and v.startswith("#")}
        for i, colour in enumerate(self.branches, start=1):
            out[f"branch-{i}"] = colour
        return out

    def selection_tokens(self) -> dict[str, str]:
        return selection_tokens(self)

    def theme_variables(self) -> dict[str, str]:
        """The extra Textual variables every app gets (also used by the TCSS exporter)."""
        out = {
            "text-muted": self.muted,
            "footer-key-foreground": self.accent,
            "ink-high": self.ink_high,
            "hairline": self.hairline,
            "pane-border": self.pane_border,
            "selected-tint": self.selected_tint,
            "on-accent": self.on_accent,
            "block-cursor-blurred-foreground": self.foreground,
            "block-cursor-blurred-background": self.selected_tint,
        }
        out.update(selection_tokens(self))
        return out

    def textual(self, variables: Mapping[str, str] | None = None) -> Any:
        """A ``textual.theme.Theme`` for this palette (needs the ``huddy-theme[tui]`` extra).

        Template 1.1 §2.5: ``block-cursor-foreground`` is the background and ``block-cursor-background`` the primary
        for every dark theme whose background reaches 4.5:1 on its primary."""
        from textual.theme import Theme

        merged = self.theme_variables()
        if variables:
            merged.update(variables)
        return Theme(
            name=self.id,
            primary=self.primary,
            secondary=self.secondary,
            accent=self.accent,
            foreground=self.foreground,
            background=self.background,
            surface=self.surface,
            panel=self.panel,
            warning=self.warning,
            error=self.error,
            success=self.success,
            dark=self.dark,
            variables=merged,
        )


def selection_tokens(p: Palette) -> dict[str, str]:
    """Template 1.1 §2.5 selection rule: on an accent-filled item the text is the theme background, for every dark
    theme whose background reaches 4.5:1 on its primary. Other themes keep Textual's automatic contrast."""
    if p.dark and contrast_ratio(p.background, p.primary) >= 4.5:
        return {"block-cursor-foreground": p.background, "block-cursor-background": p.primary}
    return {}


# ---- the two S2 themes (frozen tokens; tests compare them with the Template 1.1 fixture) ---------------------------
HUDDY = Palette(
    "huddy",
    "HUDdy",
    True,
    "#080e19",
    "#0d192c",
    "#112138",
    "#c2cfdc",
    "#7d93ad",
    "#5ee1ff",
    "#93a8bf",
    "#5ee1ff",
    "#3dffa8",
    "#ffb547",
    "#ff5470",
    ("#5ee1ff", "#3dffa8", "#ffb547", "#ff5470", "#93a8bf", "#7d93ad", "#3ef0ff", "#64d2ff"),
    ink_high="#d6e4f2",
    hairline="#1b2e41",
    pane_border="#275e6d",
    selected_tint="#142c3d",
    on_accent="#080e19",
)

GITHUB_DARK = Palette(
    "github-dark",
    "GitHub Dark",
    True,
    "#0d1117",
    "#161b22",
    "#30363d",
    "#e6edf3",
    "#8b949e",
    "#4493f8",
    "#bc8cff",
    "#39c5cf",
    "#3fb950",
    "#d29922",
    "#f85149",
    ("#58a6ff", "#bc8cff", "#39c5cf", "#3fb950", "#d29922", "#db6d28", "#f85149", "#ff7b72"),
    ink_high="#e6edf3",
    hairline="#30363d",
    pane_border="#234571",
    selected_tint="#1c293c",
    on_accent="#0d1117",
)

PALETTES: tuple[Palette, ...] = (HUDDY, GITHUB_DARK)
BY_ID: dict[str, Palette] = {p.id: p for p in PALETTES}
NAMES: list[str] = [p.id for p in PALETTES]

# HUDdy-only extras (Soft Contrast Spec 1.0 §2): ink-soft is the secondary; these are informational tokens.
HUDDY_EXTRAS: dict[str, str] = {
    "ink-soft": "#93a8bf",
    "corner-bracket": "#47aac2",
    "disabled": "#2e3744",
    "inactive": "#404c5c",
    "faint": "#5e7084",
}


def get(theme_id: str | None) -> Palette:
    """The palette for ``theme_id`` (legacy ids accepted); unknown or empty ids give the default, HUDdy."""
    return BY_ID.get(canonical(theme_id or DEFAULT), BY_ID[DEFAULT])


def next_theme(theme_id: str | None) -> str:
    """The id after ``theme_id`` in the theme list (wraps)."""
    current = get(theme_id).id
    return NAMES[(NAMES.index(current) + 1) % len(NAMES)]


# ---- 256- and 16-colour fallback maps (Template §6.4; byte-identical to NuzeHub TUI 0.2.3 FALLBACK_256 / _16) ------
FALLBACK_ROLES = ("bg", "surface", "panel", "pane", "focus", "text", "muted", "up", "warn", "down")
FALLBACK_256: dict[str, dict[str, int]] = {
    "huddy": dict(bg=16, surface=234, panel=236, pane=24, focus=81, text=189, muted=103, up=85, warn=215, down=203),
    "github-dark": dict(bg=16, surface=234, panel=236, pane=25, focus=69, text=195, muted=246, up=71, warn=172,
                        down=203),
}
FALLBACK_16: dict[str, str] = dict(bg="black", surface="blue", panel="bright_black", pane="cyan", focus="bright_cyan",
                                   text="bright_white", muted="white", up="bright_green", warn="bright_yellow",
                                   down="bright_red")

# The 16 standard colour names in ANSI order, and the RGB Rich 14 uses for them (its STANDARD_PALETTE). In a real
# terminal the terminal's own palette supplies these (HUDdy Ghostty: ANSI 15 = #d6e4f2); the values here are only the
# targets that make Rich's downgrade land on exactly the mapped index.
ANSI_NAMES: tuple[str, ...] = ("black", "red", "green", "yellow", "blue", "magenta", "cyan", "white",
                               "bright_black", "bright_red", "bright_green", "bright_yellow", "bright_blue",
                               "bright_magenta", "bright_cyan", "bright_white")
STANDARD_RGB: tuple[tuple[int, int, int], ...] = (
    (0, 0, 0), (170, 0, 0), (0, 170, 0), (170, 85, 0), (0, 0, 170), (170, 0, 170), (0, 170, 170), (170, 170, 170),
    (85, 85, 85), (255, 85, 85), (85, 255, 85), (255, 255, 85), (85, 85, 255), (255, 85, 255), (85, 255, 255),
    (255, 255, 255),
)
_CUBE = (0, 95, 135, 175, 215, 255)


def xterm_rgb(index: int) -> tuple[int, int, int]:
    """RGB of an xterm-256 index 16..255 (colour cube and grey ramp)."""
    if not 16 <= index <= 255:
        raise ValueError("xterm_rgb covers indexes 16..255; 0..15 come from the terminal palette")
    if index >= 232:
        v = 8 + 10 * (index - 232)
        return v, v, v
    i = index - 16
    return _CUBE[i // 36], _CUBE[(i // 6) % 6], _CUBE[i % 6]


def _hex3(t: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*t)


def fallback_colours(theme_id: str, system: str) -> dict[str, str] | None:
    """Role -> exact ``#rrggbb`` of the mapped 256/16 colour (``system`` is Rich's ``"256"`` or ``"standard"``), so a
    console's own downgrade lands on exactly the mapped index. None for truecolor or a theme without a map."""
    tid = canonical(theme_id)
    if tid not in FALLBACK_256:
        return None
    if system == "256":
        return {role: _hex3(xterm_rgb(i)) for role, i in FALLBACK_256[tid].items()}
    if system == "standard":
        return {role: _hex3(STANDARD_RGB[ANSI_NAMES.index(name)]) for role, name in FALLBACK_16.items()}
    return None


def fallback_palette(p: Palette, system: str) -> Palette:
    """``p`` with its roles replaced by the 256/16-colour map (same id and name), or ``p`` unchanged."""
    c = fallback_colours(p.id, system)
    if c is None:
        return p
    return replace(p, background=c["bg"], surface=c["surface"], panel=c["panel"], foreground=c["text"],
                   muted=c["muted"], primary=c["focus"], secondary=c["muted"], accent=c["focus"], success=c["up"],
                   warning=c["warn"], error=c["down"], ink_high=c["text"], hairline=c["panel"],
                   pane_border=c["pane"], selected_tint=c["surface"], on_accent=c["bg"])
