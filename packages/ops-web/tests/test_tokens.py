"""Token parity with huddy-theme 0.1.0: the served CSS variables are huddy_theme's own, the layout uses no colour
literals, there is no #ffffff anywhere, dark text sits on the accent, and text pairs meet 4.5:1."""

from __future__ import annotations

import re

import pytest
from webhelpers import Client

from huddy_theme import GITHUB_DARK, HUDDY, contrast_ratio
from huddy_theme.export import css_all, css_variables
from ops_web import assets

HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
WHITE = re.compile(r"#fff(?:fff)?\b|(?<![\w-])white(?![\w-])|rgb\(\s*255\s*,\s*255\s*,\s*255", re.I)
BRIEF_HUDDY = {  # Brief S8 section 2 / Spec 2.1 section 11
    "--color-bg": "#080e19", "--surface-solid": "#0d192c", "--surface-2-solid": "#112138",
    "--color-line": "#1b2e41", "--color-pane": "#275e6d", "--color-fg": "#c2cfdc", "--color-ink-high": "#d6e4f2",
    "--color-muted": "#7d93ad", "--color-secondary": "#93a8bf", "--color-accent": "#5ee1ff",
    "--color-accent-fg": "#080e19", "--color-up": "#3dffa8", "--color-warn": "#ffb547", "--color-down": "#ff5470",
}


def blocks(css: str) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for m in re.finditer(r'\[data-theme="([a-z-]+)"\]\s*\{([^}]*)\}', css):
        out[m.group(1)] = dict(re.findall(r"(--[a-z0-9-]+):\s*([^;]+);", m.group(2)))
    return out


def test_stylesheet_starts_with_huddy_theme_css() -> None:
    css = assets.stylesheet().decode()
    assert css.startswith(css_all())
    assert "huddy-theme 0.1.0" in css.splitlines()[0]


def test_variables_match_both_palettes() -> None:
    b = blocks(assets.stylesheet().decode())
    assert b["huddy"] == css_variables(HUDDY)
    assert b["github-dark"] == css_variables(GITHUB_DARK)
    for k, v in BRIEF_HUDDY.items():
        assert b["huddy"][k] == v, k
    assert ":root, [data-theme=\"huddy\"]" in assets.theme_css()  # HUDdy is the default


def test_layout_has_no_colour_literals_or_idle_animation() -> None:
    lay = assets.layout_css()
    assert HEX.findall(lay) == []
    assert not re.search(r"@keyframes|animation\s*:|transition\s*:", lay)


@pytest.mark.parametrize("path", ["/", "/?theme=github-dark", "/partial", "/static/ops.css", "/static/ops.js",
                                  "/static/boot.js", "/api/state"])
def test_zero_white(client: Client, path: str) -> None:
    assert not WHITE.search(client.get(path)), path


def test_zero_white_offline(offline_client: Client) -> None:
    assert not WHITE.search(offline_client.get("/"))


def test_dark_text_on_accent() -> None:
    lay = assets.layout_css()
    for sel in ('.theme-toggle a[aria-current="true"]', '.filter[aria-current="true"]'):
        rule = re.search(re.escape(sel) + r"\s*\{([^}]*)\}", lay)
        assert rule and "background: var(--accent)" in rule.group(1) and "color: var(--on-accent)" in rule.group(1)
    for p in (HUDDY, GITHUB_DARK):
        assert p.on_accent == p.background
        assert contrast_ratio(p.on_accent, p.primary) >= 4.5


@pytest.mark.parametrize("p", [HUDDY, GITHUB_DARK], ids=["huddy", "github-dark"])
def test_text_contrast(p: object) -> None:
    from huddy_theme import Palette

    assert isinstance(p, Palette)
    texts = (p.foreground, p.ink_high, p.muted, p.secondary, p.primary, p.success, p.warning, p.error)
    for bg in (p.background, p.surface):
        for fg in texts:
            assert contrast_ratio(fg, bg) >= 4.5, (p.id, fg, bg)
    for bg in (p.primary, p.warning, p.error):  # tags and the selected toggle: dark text on a bright fill
        assert contrast_ratio(p.on_accent, bg) >= 4.5, (p.id, bg)
