"""S2 §4.1: selection rule, fallback maps, contrast, force_truecolor()."""

from __future__ import annotations

import pytest

from huddy_theme import GITHUB_DARK, HUDDY, checks, palette
from huddy_theme.colour import contrast_ratio
from huddy_theme.terminal import force_truecolor, kitty_env, truecolor

# ---- selection rule (Template 1.1 §2.5) ----------------------------------------------------------------------------


@pytest.mark.parametrize("p", [HUDDY, GITHUB_DARK], ids=lambda p: p.id)
def test_selection_rule_tokens(p):
    sel = palette.selection_tokens(p)
    assert sel == {"block-cursor-foreground": p.background, "block-cursor-background": p.primary}
    assert contrast_ratio(p.background, p.primary) >= 4.5


def test_selection_text_values():
    assert palette.selection_tokens(HUDDY)["block-cursor-foreground"] == "#080e19"
    assert palette.selection_tokens(GITHUB_DARK)["block-cursor-foreground"] == "#0d1117"
    assert palette.selection_tokens(GITHUB_DARK)["block-cursor-background"] == "#4493f8"


def test_selection_rule_not_applied_to_light_or_failing_themes():
    from dataclasses import replace

    light = replace(HUDDY, id="light", dark=False)
    assert palette.selection_tokens(light) == {}
    failing = replace(HUDDY, id="dim", primary="#1b2e41")
    assert palette.selection_tokens(failing) == {}


@pytest.mark.parametrize("p", [HUDDY, GITHUB_DARK], ids=lambda p: p.id)
def test_textual_theme_sets_block_cursor(p):
    pytest.importorskip("textual")
    theme = p.textual()
    assert theme.name == p.id
    assert theme.variables["block-cursor-foreground"] == p.background
    assert theme.variables["block-cursor-background"] == p.primary
    assert theme.variables["block-cursor-blurred-background"] == p.selected_tint
    assert theme.variables["text-muted"] == p.muted
    assert theme.variables["pane-border"] == p.pane_border
    assert p.textual({"x-extra": "#000000"}).variables["x-extra"] == "#000000"


def test_foreground_on_accent_helper_flags_and_passes():
    bad = "Tabs Tab.-active { color: $foreground; }\n.chip { background: $primary; color: $foreground; }"
    flagged = checks.foreground_on_accent(bad)
    assert "Tabs Tab.-active" in flagged and ".chip" in flagged
    good = ".chip { background: $primary; color: $background; }\nScreen { color: $foreground; }"
    assert checks.foreground_on_accent(good) == []


def test_shipped_tcss_has_no_foreground_on_accent():
    from huddy_theme import export

    for tid in ("huddy", "github-dark"):
        assert checks.foreground_on_accent(export.tcss(tid)) == []

# ---- fallback maps (Template §6.4) ---------------------------------------------------------------------------------


def test_fallback_maps_byte_identical_to_template(template_tokens):
    assert palette.FALLBACK_256 == template_tokens["fallback_256"]
    assert palette.FALLBACK_16 == template_tokens["fallback_16"]
    assert palette.FALLBACK_ROLES == ("bg", "surface", "panel", "pane", "focus", "text", "muted", "up", "warn", "down")


def test_xterm_rgb_matches_template_hexes(template_tokens):
    for index, hexval in template_tokens["fallback_256_hex"].items():
        assert "#{:02x}{:02x}{:02x}".format(*palette.xterm_rgb(int(index))) == hexval
    with pytest.raises(ValueError):
        palette.xterm_rgb(15)


def test_embedded_palettes_match_rich_when_installed():
    rich_palettes = pytest.importorskip("rich._palettes")
    from rich.color import ANSI_COLOR_NAMES

    for i in range(16, 256):
        assert tuple(rich_palettes.EIGHT_BIT_PALETTE[i]) == palette.xterm_rgb(i)
    for name in palette.ANSI_NAMES:
        assert tuple(rich_palettes.STANDARD_PALETTE[ANSI_COLOR_NAMES[name]]) == palette.STANDARD_RGB[
            palette.ANSI_NAMES.index(name)]


@pytest.mark.parametrize("theme_id", ["huddy", "github-dark"])
@pytest.mark.parametrize("system", ["256", "standard"])
def test_fallback_hierarchy_distinct(theme_id, system):
    assert checks.fallback_distinct(theme_id, system) == []


@pytest.mark.parametrize("theme_id", ["huddy", "github-dark"])
@pytest.mark.parametrize("system", ["256", "standard"])
def test_fallback_contrast(theme_id, system):
    assert checks.fallback_contrast_failures(theme_id, system) == []


def test_fallback_palette_replaces_roles():
    p256 = palette.fallback_palette(HUDDY, "256")
    assert p256.id == "huddy" and p256.background == "#000000" and p256.surface == "#1c1c1c"
    assert p256.panel == "#303030" and p256.primary == "#5fd7ff" and p256.pane_border == "#005f87"
    assert palette.fallback_palette(HUDDY, "truecolor") is HUDDY
    assert palette.fallback_colours("nope", "256") is None
    assert palette.selection_tokens(p256)["block-cursor-foreground"] == "#000000"

# ---- contrast (V11) ------------------------------------------------------------------------------------------------


def test_contrast_huddy_all_pairs():
    assert checks.contrast_failures(HUDDY) == []


def test_contrast_github_dark_text_pairs():
    assert checks.contrast_failures(GITHUB_DARK) == []


def test_contrast_values_match_template():
    assert round(contrast_ratio("#c2cfdc", "#080e19"), 2) == 12.19
    assert round(contrast_ratio("#080e19", "#5ee1ff"), 2) == 12.59
    assert round(contrast_ratio("#0d1117", "#4493f8"), 2) == 6.11
    assert round(contrast_ratio("#d6e4f2", "#080e19"), 2) == 14.94

# ---- force_truecolor() (Template §6.1) -----------------------------------------------------------------------------


@pytest.mark.parametrize("env", [
    {"TERM": "xterm-ghostty"},
    {"TERM": "xterm-kitty"},
    {"TERM": "xterm-256color", "TERM_PROGRAM": "ghostty"},
    {"TERM": "xterm-256color", "KITTY_WINDOW_ID": "1"},
    {"TERM": "xterm-direct"},
    {"TERM": "xterm-truecolor"},
], ids=lambda e: "-".join(f"{k}={v}" for k, v in e.items()))
def test_force_truecolor_sets_colorterm_when_signal_present(env):
    e = dict(env)
    assert "COLORTERM" not in e
    assert force_truecolor(e) is True
    assert e["COLORTERM"] == "truecolor"


def test_force_truecolor_keeps_existing_colorterm():
    e = {"TERM": "xterm-ghostty", "COLORTERM": "24bit"}
    assert force_truecolor(e) is True and e["COLORTERM"] == "24bit"


@pytest.mark.parametrize("env", [{}, {"TERM": "xterm-256color"}, {"TERM": "screen-256color"}, {"TERM": "dumb"},
                                 {"TERM": "xterm-256color", "COLORTERM": "yes"}])
def test_force_truecolor_does_nothing_without_signal(env):
    e = dict(env)
    before = dict(e)
    assert force_truecolor(e) is False
    assert e == before


def test_force_truecolor_never_overrides_no_color():
    e = {"TERM": "xterm-ghostty", "NO_COLOR": "1"}
    assert force_truecolor(e) is False
    assert "COLORTERM" not in e and e["NO_COLOR"] == "1"


def test_truecolor_detection_helpers():
    assert truecolor({"COLORTERM": "truecolor"}) and truecolor({"COLORTERM": "24BIT "})
    assert not truecolor({"TERM": "xterm-256color"})
    assert kitty_env({"TERM_PROGRAM": "Ghostty"})
    assert not kitty_env({"TERM": "xterm"})


def test_force_truecolor_defaults_to_os_environ(monkeypatch):
    monkeypatch.setenv("COLORTERM", "")  # recorded, so the real value comes back after the test
    monkeypatch.setenv("NO_COLOR", "")
    monkeypatch.setenv("TERM", "xterm-ghostty")
    import os

    assert force_truecolor() is True
    assert os.environ["COLORTERM"] == "truecolor"
