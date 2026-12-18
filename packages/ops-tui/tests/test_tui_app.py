"""``ops`` TUI 0.1.0 behaviour: fleet view, offline fallback, theme switch, selection colours, MediaServer badge,
alerts acknowledgement and the read-only keys."""

from __future__ import annotations

import hashlib
import json
from importlib.metadata import version

from textual.widgets import DataTable, Static

import ops_tui
from ops_tui.app import ascii_text, wants_ascii
from ops_tui.cli import about


def cells(app) -> list[list[str]]:
    t = app.query_one("#fleet", DataTable)
    return [[str(c) for c in t.get_row_at(i)] for i in range(t.row_count)]


def text(app, wid: str) -> str:
    return str(app.query_one(wid, Static).render())


def digest(state) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(state.rglob("*")) if p.is_file()}


def test_versions_and_about():
    assert ops_tui.__version__ == "0.1.16" == version("ops-tui")
    out = about()
    assert "ops-core 0.11.0" in out and "ops-agent 0.11.2" in out and "default theme HUDdy" in out


async def test_fleet_rows_states_and_observe_badge(state, make_app):
    app = make_app(state)
    async with app.run_test(size=(120, 40)):
        rows = {r[1]: r for r in cells(app)}
        assert set(rows) == {"AirHub", "AlphaPro", "AirClient", "BotMachine", "MediaServer"}
        assert "UP" in rows["AirHub"][2] and rows["AirHub"][7] == "TB" and rows["AirHub"][6] == "—"
        assert "TIMEOUT" in rows["AlphaPro"][2] and rows["AlphaPro"][3] == "—"
        assert "INVALID" in rows["AirClient"][2]
        assert "UNDOCKED" in rows["BotMachine"][2] and rows["BotMachine"][7] == "Wi-Fi"
        assert "OBSERVE-ONLY" in rows["MediaServer"][8] and rows["MediaServer"][0] == "◇"
        assert "5 active" in text(app, "#alertline")  # 0.14.0: + the link alert
        assert "refreshed 20:43 ET" in text(app, "#statusbar") and "THEME" in text(app, "#statusbar")


async def test_offline_shows_local_agent_and_last_seen(tmp_path, make_app):
    import fleetfixtures

    def fake_local():
        return fleetfixtures.fake_sample("botmachine", tb="down")

    (tmp_path / "last-seen.json").write_text(json.dumps({"updated_at": "2026-11-26T01:40:00Z"}))
    app = make_app(tmp_path, local_sample=fake_local)
    async with app.run_test(size=(80, 24)):
        banner = text(app, "#banner")
        assert "OFFLINE" in banner and "last seen 20:40 ET" in banner
        rows = cells(app)
        assert len(rows) == 1 and rows[0][1] == "botmachine"


async def test_offline_without_agent_is_unknown(tmp_path, make_app):
    app = make_app(tmp_path)
    async with app.run_test(size=(80, 24)):
        assert "last seen never" in text(app, "#banner")
        assert "UNKNOWN" in cells(app)[0][2]


async def test_theme_switch_and_selection_colours(state, make_app):
    app = make_app(state)
    async with app.run_test(size=(120, 40)) as pilot:
        assert app.theme == "huddy"
        v = app.get_css_variables()
        assert v["block-cursor-background"].lower() == "#5ee1ff" and v["background"].lower() == "#080e19"
        await pilot.press("t")
        assert app.theme == "github-dark" and "GitHub Dark" in text(app, "#statusbar")
        v = app.get_css_variables()
        assert v["block-cursor-background"].lower() == "#4493f8" and v["background"].lower() == "#0d1117"
        await pilot.press("t")
        assert app.theme == "huddy"


async def test_selection_and_detail(state, make_app):
    app = make_app(state)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("down", "down", "down", "down", "enter")
        d = text(app, "#detail-text")
        assert "MediaServer (mediaserver)" in d and "observe-only: sampled, never changed" in d
        assert "last seen 20:43 ET" in d and "temperature unknown" in d and "work absent" in d
        assert "sample-media 3.0.0" in d and "ROLES" in d
        await pilot.press("escape", "up", "enter")
        d = text(app, "#detail-text")
        assert "BotMachine" in d and "sample-index 0.4.0 · warn" in d and "Thunderbolt down" in d


async def test_settings_and_library_tabs(state, make_app):
    app = make_app(state)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("3")
        s = text(app, "#settings-text")
        assert "SETTINGS (read-only)" in s and "--state-dir" in s and "from default" in s
        await pilot.press("4")
        assert "Library: no data yet" in text(app, "#library-text")


async def test_reserved_keys_change_nothing(state, make_app):
    before = digest(state)
    app = make_app(state)
    async with app.run_test(size=(120, 40)) as pilot:
        calls: list[list[str]] = []
        app.launcher = calls.append
        for key, want in (("m", "the TUI never moves roles"), ("D", "Deploy card"), ("L", "Launch")):
            await pilot.press(key)
            assert want in text(app, "#activity")
        assert all(c[0] == "/usr/bin/open" for c in calls)
        await pilot.press("r")
    assert digest(state) == before


async def test_alerts_acknowledge(state, make_app):
    app = make_app(state)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("a")
        await pilot.pause()
        await pilot.press("enter")
        await pilot.press("escape")
        await pilot.pause()
        assert "acknowledged 1 alert" in text(app, "#activity")
        assert "4 unacked" in text(app, "#alertline")  # 0.14.0: + the link alert
    assert json.loads((state / "acks.json").read_text()) == ["health:airclient:unknown:invalid"]


async def test_menu_is_see_through_and_routes(state, make_app):
    app = make_app(state)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("f10")
        await pilot.pause()
        assert app.screen.styles.background.a < 1.0  # the Fleet stays visible behind the menu
        await pilot.press("escape")
        assert app.screen is app.screen_stack[0]


async def test_live_heartbeat_only_when_live(state, make_app):
    app = make_app(state, live=True)
    async with app.run_test(size=(80, 24)):
        assert (state / "ui-open").exists() and (state / "last-seen.json").exists()


def test_ascii_fallback():
    assert ascii_text("◆◇■□") == "*+x."
    assert wants_ascii("ascii") and not wants_ascii("utf-8")


async def test_ascii_mode_has_no_unicode_glyphs(state, make_app):
    app = make_app(state, ascii_mode=True)
    async with app.run_test(size=(80, 24)):
        for row in cells(app):
            assert all(ord(ch) < 128 for cell in row for ch in cell), row


async def test_slate_opt_in_theme(state, make_app):
    """S24: HUDdy Slate only when asked for; dark text on the accent; 't' leaves it for HUDdy, never cycles back."""
    app = make_app(state, theme_id="slate")
    async with app.run_test(size=(120, 40)) as pilot:
        assert app.theme == "slate" and "HUDdy Slate" in text(app, "#statusbar")
        v = app.get_css_variables()
        assert v["block-cursor-background"].lower() == "#78c8dc" and v["background"].lower() == "#090e18"
        assert v["block-cursor-foreground"].lower() == "#090e18"
        await pilot.press("t")
        assert app.theme == "huddy"
        await pilot.press("t")
        assert app.theme == "github-dark"
        await pilot.press("t")
        assert app.theme == "huddy"


async def test_default_theme_menu_has_no_slate(state, make_app):
    from ops_tui.app import PickMenu

    app = make_app(state)
    async with app.run_test(size=(120, 40)) as pilot:
        app.action_themes()
        await pilot.pause()
        assert isinstance(app.screen, PickMenu)
        assert [o[0] for o in app.screen.options] == ["huddy", "github-dark"]
    app = make_app(state, theme_id="slate")
    async with app.run_test(size=(120, 40)) as pilot:
        app.action_themes()
        await pilot.pause()
        assert [o[0] for o in app.screen.options] == ["huddy", "github-dark", "slate"]
