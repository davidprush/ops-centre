"""S24 (0.11.0): HUDdy Slate is an opt-in alternate. The default page is unchanged (no Slate link, HUDdy first); Slate
is served only when asked for (``?theme=slate``), with the Slate variables, dark text on the accent and no white."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from webhelpers import Client

from huddy_theme import GITHUB_DARK, SLATE
from huddy_theme.export import css_all, css_slate, css_variables
from ops_web import __version__, assets, render

WHITE = re.compile(r"#fff(?:fff)?\b|(?<![\w-])white(?![\w-])|rgb\(\s*255\s*,\s*255\s*,\s*255", re.I)
SLATE_WEB = {  # Brief S24 section 2 (web mapping: frame, panels, raised panels)
    "--color-bg": "#06090f", "--surface-solid": "#090e18", "--surface-2-solid": "#10192b",
    "--color-fg": "#d9e4f1", "--color-ink-high": "#e2ebf6", "--color-muted": "#7d93ad",
    "--color-secondary": "#93a8bf", "--color-accent": "#78c8dc", "--color-accent-fg": "#090e18",
    "--color-pane": "#355866", "--color-up": "#3dffa8", "--color-warn": "#ffb547", "--color-down": "#ff5470",
    "--glass": "rgba(9, 14, 24, 0.55)", "--glass-filter": "blur(16px) saturate(140%)",
}


def slate_block(css: str) -> dict[str, str]:
    m = re.search(r'\[data-theme="slate"\]\s*\{([^}]*)\}', css)
    assert m, "no slate block"
    return dict(re.findall(r"(--[a-z0-9-]+):\s*([^;]+);", m.group(1)))


def test_version_0_12_0() -> None:
    assert __version__ == "0.14.4"


def test_slate_is_opt_in_only() -> None:
    # 0.14.0 (defect 17): the switch says HUDdy | Slate; HUDdy is the default, Slate the opt-in
    assert render.THEMES == (("huddy", "HUDdy"), ("slate", "Slate"))
    assert render.THEME_IDS == ("huddy", "slate", "github-dark")
    assert render.theme_links("huddy") == render.THEMES == render.theme_links("slate")
    assert render.canon_theme("github-dark") == "slate" and render.canon_theme("nope") == "huddy"


def test_stylesheet_default_head_is_unchanged_then_slate_block() -> None:
    css = assets.stylesheet().decode()
    # 0.14.1 item 14: the default head is unchanged; the Slate block is GitHub Dark's (test_s32_web pins it to 0.13.11)
    assert css.startswith(css_all() + "\n" + assets.slate_css())
    assert ":root, [data-theme=\"huddy\"]" in css and ":root, [data-theme=\"slate\"]" not in css
    assert slate_block(css) == {k: v for k, v in css_variables(GITHUB_DARK).items()}
    assert css_slate() not in css and SLATE.id == "slate"


def test_slate_glass_rule_is_slate_only() -> None:
    lay = assets.layout_css()
    # 0.14.1 item 14: GitHub Dark never had the HUDdy Slate glass sheet; it is gone with that palette
    assert not re.search(r'\[data-theme="slate"\] \.approval', lay) and "var(--glass" not in lay
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", lay)


def test_default_page_is_huddy_and_names_no_github_dark(client: Client) -> None:
    for path in ("/", "/?theme=github-dark", "/partial", "/grokbot"):
        body = client.get(path)
        assert "GitHub Dark" not in body and 'data-theme="github-dark"' not in body, path
    assert 'data-theme="huddy"' in client.get("/") and 'data-theme="slate"' in client.get("/?theme=github-dark")


@pytest.mark.parametrize("path", ["/?theme=slate", "/partial?theme=slate", "/grokbot?theme=slate"])
def test_slate_on_request(client: Client, path: str) -> None:
    body = client.get(path)
    assert not WHITE.search(body), path
    if not path.startswith("/partial"):
        assert 'data-theme="slate"' in body
        assert 'data-theme-set="slate"' in body and 'data-theme-set="huddy"' in body


def test_slate_selected_link_is_dark_on_accent(client: Client) -> None:
    body = client.get("/?theme=slate")
    assert re.search(r'data-theme-set="slate"[^>]*aria-current="true"', body)
    lay = assets.layout_css()
    rule = re.search(re.escape('.theme-toggle a[aria-current="true"]') + r"\s*\{([^}]*)\}", lay)
    assert rule and "background: var(--accent)" in rule.group(1) and "color: var(--on-accent)" in rule.group(1)
    assert SLATE.on_accent == "#090e18" and SLATE.primary == "#78c8dc"


def test_scripts_accept_slate() -> None:
    js = Path(assets.__file__).parent / "static"
    assert "t !== 'slate'" in (js / "ops.js").read_text()
    assert "t === 'slate'" in (js / "boot.js").read_text()


def test_bind_refusal_names_0_12_2() -> None:
    from ops_web.server import NotLoopback, check_host

    with pytest.raises(NotLoopback, match=r"ops-web 0\.14\.4 binds to loopback only"):
        check_host("0.0.0.0")


@pytest.mark.parametrize("q", ["", "drow=fake-airhub", "select=airhub", "alerts=down"])
def test_partial_is_theme_independent(client: Client, q: str) -> None:
    """ops.js fetches /partial without ?theme=; asked by hand with a theme it gives the same bytes (budget)."""
    base = client.get("/partial" + ("?" + q if q else ""))
    for th in ("github-dark", "slate"):
        assert client.get(f"/partial?theme={th}" + ("&" + q if q else "")) == base
