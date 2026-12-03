"""SVG snapshots (pytest-textual-snapshot): Fleet, Detail with a selection, Settings, the see-through menu, alerts and
offline, in HUDdy and GitHub Dark at 80x24 and 120x40."""

from __future__ import annotations

import pytest

import fleetfixtures
from ops_tui.app import OpsApp

FIXED = fleetfixtures.fixed_now()


def app(theme: str = "huddy", state: str = "state", **kw) -> OpsApp:
    return OpsApp(theme_id=theme, state=state, now=FIXED, live=False, color_system="truecolor",
                  local_sample=lambda: None, ascii_mode=kw.pop("ascii_mode", False), state_source="--state-dir", **kw)


SIZES = {"80x24": (80, 24), "120x40": (120, 40)}


@pytest.mark.parametrize("theme", ["huddy", "github-dark"])
@pytest.mark.parametrize("size", list(SIZES))
def test_fleet(snap_compare, snap_env, theme, size):
    assert snap_compare(app(theme), terminal_size=SIZES[size])


@pytest.mark.parametrize("theme", ["huddy", "github-dark"])
@pytest.mark.parametrize("size", list(SIZES))
def test_detail_selected(snap_compare, snap_env, theme, size):
    assert snap_compare(app(theme, select=4), terminal_size=SIZES[size], press=["enter"])


@pytest.mark.parametrize("theme", ["huddy", "github-dark"])
def test_fleet_selected_row(snap_compare, snap_env, theme):
    assert snap_compare(app(theme, select=3), terminal_size=(120, 40))


@pytest.mark.parametrize("theme", ["huddy", "github-dark"])
def test_menu_see_through(snap_compare, snap_env, theme):
    assert snap_compare(app(theme), terminal_size=(80, 24), press=["f10"])


def test_settings(snap_compare, snap_env):
    assert snap_compare(app(), terminal_size=(120, 40), press=["3"])


def test_alerts_dialog(snap_compare, snap_env):
    assert snap_compare(app(), terminal_size=(120, 40), press=["a"])


def test_offline(snap_compare, snap_env):
    assert snap_compare(app(state="empty-cache"), terminal_size=(80, 24))


def test_ascii_fleet(snap_compare, snap_env):
    assert snap_compare(app(ascii_mode=True), terminal_size=(80, 24))


# S24 (0.1.10): the opt-in HUDdy Slate (``--theme slate``); the HUDdy / GitHub Dark snapshots above are unchanged.
SLATE_SIZES = {"80x24": (80, 24), "120x40": (120, 40), "200x50": (200, 50)}


@pytest.mark.parametrize("size", list(SLATE_SIZES))
def test_slate_fleet(snap_compare, snap_env, size):
    assert snap_compare(app("slate"), terminal_size=SLATE_SIZES[size])


def test_slate_selected_row(snap_compare, snap_env):
    assert snap_compare(app("slate", select=3), terminal_size=(120, 40))


def test_slate_menu_see_through(snap_compare, snap_env):
    assert snap_compare(app("slate"), terminal_size=(80, 24), press=["f10"])


# 0.13.6: the Library tab with the Dirlume tile and the Drives card (HUDdy and Slate), and the 16-colour bars.
@pytest.mark.parametrize("theme", ["huddy", "slate"])
@pytest.mark.parametrize("size", list(SIZES))
def test_library_tab(snap_compare, snap_env, full_tiles, theme, size):
    full_tiles(snap_env / "state")
    assert snap_compare(app(theme), terminal_size=SIZES[size], press=["4"])


@pytest.mark.parametrize("theme", ["huddy", "slate"])
def test_ansi16_bars(snap_compare, snap_env, theme):
    assert snap_compare(OpsApp(theme_id=theme, state="state", now=FIXED, live=False, color_system="standard",
                               local_sample=lambda: None, ascii_mode=False, state_source="--state-dir"),
                        terminal_size=(80, 24))
