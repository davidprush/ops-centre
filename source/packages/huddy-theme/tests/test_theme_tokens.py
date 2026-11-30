"""S2 §4.1: token fixtures, exports, hue guard, no #ffffff, no HUDdy in GitHub Dark, glyphs, wheel install."""

from __future__ import annotations

import json
import re

import pytest

import huddy_theme
from huddy_theme import GITHUB_DARK, HUDDY, checks, export, glyphs
from huddy_theme.palette import LEGACY_IDS, canonical, get, next_theme


def test_version_is_pep440_0_2_0():
    assert huddy_theme.__version__ == "0.2.0"
    from importlib.metadata import version

    assert version("huddy-theme") == "0.2.0"


def test_installed_from_wheel_not_source_tree():
    assert "site-packages" in huddy_theme.__file__


@pytest.mark.parametrize("theme_id", ["huddy", "github-dark"])
def test_tokens_byte_match_template_fixture(template_tokens, theme_id):
    assert checks.token_mismatches(get(theme_id), template_tokens[theme_id]) == []


def test_default_and_legacy_alias():
    assert huddy_theme.DEFAULT == "huddy"
    assert LEGACY_IDS == {"gods-eye-hud": "huddy"}
    assert canonical("gods-eye-hud") == "huddy"
    assert get("gods-eye-hud") is HUDDY
    assert get(None) is HUDDY and get("no-such-theme") is HUDDY
    assert next_theme("huddy") == "github-dark" and next_theme("github-dark") == "huddy"


def test_only_two_themes_ship_in_s2():
    assert [p.id for p in huddy_theme.PALETTES] == ["huddy", "github-dark"]


def test_ansi_palette_and_terminal_colours(template_tokens):
    assert list(export.HUDDY_ANSI) == template_tokens["huddy_ansi"]
    assert export.HUDDY_ANSI[15] == "#d6e4f2"
    assert export.HUDDY_TERMINAL["foreground"] == "#c2cfdc"
    assert export.HUDDY_TERMINAL["background"] == "#080e19"
    assert export.HUDDY_TERMINAL["cursor-color"] == "#5ee1ff" and export.HUDDY_TERMINAL["cursor-text"] == "#080e19"
    assert export.ansi("github-dark") is None


@pytest.mark.parametrize("theme_id", ["huddy", "github-dark"])
def test_css_export_contains_every_token(template_tokens, theme_id):
    css = export.css(theme_id)
    want = template_tokens[theme_id]
    for role in ("background", "surface", "panel", "foreground", "muted", "primary", "success", "warning", "error",
                 "hairline", "on_accent", "ink_high"):
        assert want[role] in css, role
    names = export.css_variables(get(theme_id))
    for var in ("--color-bg", "--surface-solid", "--color-fg", "--color-accent", "--color-accent-fg", "--color-muted",
                "--color-up", "--color-warn", "--color-down", "--color-line"):
        assert var in names and var in css
    assert names["--color-bg"] == want["background"]
    assert names["--color-accent-fg"] == want["on_accent"]


def test_huddy_css_uses_soft_values_not_the_web_page_frame():
    css = export.css("huddy")
    assert "--color-bg: #080e19;" in css
    assert "--surface-solid: #0d192c;" in css and "--surface-2-solid: #112138;" in css
    assert "#03060b" not in css


@pytest.mark.parametrize("theme_id", ["huddy", "github-dark"])
def test_tcss_export_contains_every_token(template_tokens, theme_id):
    tcss = export.tcss(theme_id)
    want = template_tokens[theme_id]
    assert f"$background: {want['background']};" in tcss
    assert f"$surface: {want['surface']};" in tcss
    assert f"$panel: {want['panel']};" in tcss
    assert f"$foreground: {want['foreground']};" in tcss
    assert f"$primary: {want['primary']};" in tcss
    assert f"$text-muted: {want['muted']};" in tcss
    assert f"$block-cursor-foreground: {want['background']};" in tcss
    assert f"$block-cursor-background: {want['primary']};" in tcss


def test_shipped_data_files_match_the_code():
    assert huddy_theme.data_text("huddy-theme.css") == export.css_all()
    assert huddy_theme.data_text("huddy.tcss") == export.tcss("huddy")
    assert huddy_theme.data_text("github-dark.tcss") == export.tcss("github-dark")
    tokens = json.loads(huddy_theme.data_text("tokens.json"))
    assert tokens["huddy"]["background"] == "#080e19" and tokens["github-dark"]["background"] == "#0d1117"
    assert tokens["huddy"]["ansi"][15] == "#d6e4f2"


def test_hue_guard_soft_contrast():
    assert checks.hue_guard(HUDDY) == []


def test_hue_guard_catches_a_hue_shift_and_a_changed_accent():
    from dataclasses import replace

    shifted = replace(HUDDY, background="#0e0819")  # same lightness, hue swung far away
    assert any("hue moved" in p for p in checks.hue_guard(shifted))
    recoloured = replace(HUDDY, primary="#5ee1fe")
    assert any("primary" in p for p in checks.hue_guard(recoloured))


def test_no_white_in_huddy_tokens_css_tcss_ansi():
    assert checks.palette_white(HUDDY) == []
    assert checks.find_white([export.css("huddy"), export.tcss("huddy"), *export.HUDDY_ANSI,
                              *export.HUDDY_TERMINAL.values()]) == []
    assert checks.find_white(["#FFFFFF"]) == ["#FFFFFF"]
    assert checks.find_white(["color: #fff;"]) == ["color: #fff;"]


def test_no_leftover_huddy_colours_in_github_dark():
    assert checks.leftover_huddy(GITHUB_DARK.tokens().values()) == []
    assert checks.leftover_huddy([export.css("github-dark"), export.tcss("github-dark")]) == []
    assert checks.leftover_huddy(["#5ee1ff"]) == ["#5ee1ff"]


def test_glyphs_and_ascii_mode():
    assert glyphs.GLYPHS == ("◆", "◇", "■", "□")
    assert glyphs.asciify("◆ on ◇ off") == "(*) on ( ) off"
    assert glyphs.glyph("■", ascii_mode=True) == "#"
    assert glyphs.glyph("■") == "■"


def test_all_tokens_are_lower_case_hex():
    for p in huddy_theme.PALETTES:
        assert checks.all_hex(p.tokens().values()) == []
        assert all(v == v.lower() for v in p.tokens().values())


def test_run_all_checks_pass():
    assert {k: v for k, v in checks.run_all().items() if v} == {}


def test_sources_contain_no_private_addresses_or_work_paths():
    from importlib.resources import files

    root = files("huddy_theme")
    work = "/Volumes/" + "Work"
    private = re.compile(r"\b(?:10\.\d+|192\.168|172\.(?:1[6-9]|2\d|3[01])|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d+\.\d+\b")
    seen = 0
    stack = [root]
    while stack:
        node = stack.pop()
        for child in node.iterdir():
            if child.is_dir():
                if child.name != "__pycache__":
                    stack.append(child)
                continue
            if not child.name.endswith((".py", ".css", ".tcss", ".json", ".typed")):
                continue
            text = child.read_text(encoding="utf-8")
            seen += 1
            assert work not in text, child.name
            assert "Desktop" not in text, child.name
            assert not private.search(text), child.name
    assert seen >= 8
