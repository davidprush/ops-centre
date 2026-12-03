"""0.13.6: the Library tab (no "ago" without an age; the Dirlume tile and the Drives card the web shows, from the same
data) and the 16-colour bar contrast (computed from the exported SVG, WCAG 2.x relative luminance)."""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

import pytest

import fleetfixtures
from ops_tui import data as fleetdata

FIXED = fleetfixtures.fixed_now()
DASH = "\u2014"


def backups_line(text: str) -> str:
    return next(x for x in text.splitlines() if x.startswith("Backups"))


@pytest.mark.parametrize("check", ["not mounted", "no access", "no destination"])
def test_backups_without_an_age_has_no_ago(check: str) -> None:
    line = backups_line(fleetdata.library_text({"backups": {"tool": "Time Machine", "check": check,
                                                            "last_snapshot_age_s": None}}))
    assert line == f"Backups \u00b7 Time Machine: last snapshot {DASH} \u00b7 check {check}"
    assert "ago" not in line


def test_backups_with_an_age_says_ago() -> None:
    line = backups_line(fleetdata.library_text({"backups": {"tool": "Time Machine", "check": None,
                                                            "last_snapshot_age_s": 7200}}))
    assert line == f"Backups \u00b7 Time Machine: last snapshot 2 h ago \u00b7 check {DASH}"


def test_backups_check_ok_with_age() -> None:
    line = backups_line(fleetdata.library_text({"backups": {"tool": "restic", "check": "ok",
                                                            "last_snapshot_age_s": 3000}}))
    assert line == "Backups \u00b7 restic: last snapshot 50 min ago \u00b7 check ok"


DIRLUME = {"version": "2.0.0-a4", "state": "paused", "index_age_s": 600, "pending": 3, "plan_approved": True,
           "undo_journals": 2, "work_ssd": "mounted"}


def test_dirlume_tile_rows_match_the_web_tile() -> None:
    from ops_web.view import tiles_view

    t = fleetdata.library_text({"dirlume": DIRLUME})
    assert "Dirlume \u00b7 2.0.0-a4" in t
    assert "  State paused \u00b7 Index 10 min ago \u00b7 Pending plan items 3" in t
    assert "  Plan hash approved yes \u00b7 Undo journals 2 \u00b7 Work SSD mounted" in t
    web = {r["k"]: r["v"] for r in tiles_view({"dirlume": DIRLUME}, {})["dirlume"]}
    for k in ("State", "Pending plan items", "Plan hash approved", "Undo journals", "Work SSD"):
        assert f"{k} {web[k]}" in t, k
    assert web["Version"] in t


def test_dirlume_without_data_says_so_and_without_age_has_no_ago() -> None:
    t = fleetdata.library_text({"backups": {"tool": "restic", "check": "ok", "last_snapshot_age_s": 60}})
    assert "Dirlume \u00b7 no data yet" in t
    t = fleetdata.library_text({"dirlume": {**DIRLUME, "index_age_s": None, "plan_approved": None}})
    assert f"Index {DASH} \u00b7" in t and f"Plan hash approved {DASH}" in t and "Index \u2014 ago" not in t


def hosts_with_drives() -> list[dict[str, Any]]:
    hub = fleetfixtures.fake_sample("airhub")
    hub["volumes"] = {"work": "mounted-writable", "models": "mounted-writable"}
    hub["disks"] = [{"volume": "Work", "free_gb": 412.4}, {"volume": "Models", "free_gb": 880.0}]
    alpha = fleetfixtures.fake_sample("alphapro")
    alpha["volumes"] = {"work": "absent"}
    return [{"id": "airhub", "state": "ok", "sample": hub}, {"id": "alphapro", "state": "ok", "sample": alpha},
            {"id": "airclient", "state": "ok", "sample": fleetfixtures.fake_sample("airclient")}]


def test_drives_card_rows_come_from_the_web_layout_and_rows() -> None:
    from ops_web.layout import default_layout
    from ops_web.view import drive_rows

    lines = fleetdata.drive_lines(hosts_with_drives())
    assert lines == ["AirHub \u00b7 SSD Work: mounted \u00b7 412 GB free", "AirHub \u00b7 SSD Models: mounted \u00b7 880 GB free",
                     "AlphaPro \u00b7 SMB Work: absent"]
    lay = {m.id: m for m in default_layout().machines}
    web = drive_rows(lay["airhub"], hosts_with_drives()[0]["sample"])
    assert [f"AirHub \u00b7 {r['kind']} {r['name']}: {r['state']} \u00b7 {r['free']}" for r in web] == lines[:2]


def test_drives_offline_host_is_unknown_and_offline_view_has_none() -> None:
    hosts = hosts_with_drives()
    hosts[0]["state"] = "timeout"
    assert fleetdata.drive_lines(hosts)[:2] == ["AirHub \u00b7 SSD Work: unknown", "AirHub \u00b7 SSD Models: unknown"]
    assert fleetdata.drive_lines([]) == []
    assert "Drives" not in fleetdata.library_text({"backups": {"check": "ok"}}, hosts=[])


def test_library_text_has_all_sections_in_order() -> None:
    t = fleetdata.library_text({"backups": {"tool": "Time Machine", "check": "not mounted"}, "dirlume": DIRLUME},
                               hosts=hosts_with_drives())
    lines = t.splitlines()
    assert lines[0] == "Library" and lines.index("Drives") > lines.index("Dirlume \u00b7 2.0.0-a4") > 1
    assert "last snapshot \u2014 \u00b7 check not mounted" in t and " ago \u00b7 check" not in t


async def test_library_tab_shows_dirlume_and_drives(state, make_app, full_tiles) -> None:
    from textual.widgets import Static

    full_tiles(state)
    app = make_app(state)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("4")
        text = str(app.query_one("#library-text", Static).render())
        assert "Dirlume \u00b7 2.0.0-a4" in text and "AirHub \u00b7 SSD Work: mounted \u00b7 412 GB free" in text
        assert "last snapshot \u2014 \u00b7 check not mounted" in text


# ---- 16-colour bar contrast (computed) --------------------------------------------------------------------------
CW, RH = 12.2, 24.4


def lum(h: str) -> float:
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))

    def f(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(a: str, b: str) -> float:
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def svg_cells(svg: str) -> tuple[dict[tuple[int, int], tuple[str, str]], dict[tuple[int, int], str]]:
    """Textual's SVG export -> {(row, col): (glyph, fg)} and {(row, col): bg}."""
    css = {m[1]: m[2] for m in re.finditer(r"\.terminal-\d+-(r\d+) \{ fill: (#[0-9a-fA-F]{6})", svg)}
    bg: dict[tuple[int, int], str] = {}
    for m in re.finditer(r'<rect fill="(#[0-9a-fA-F]{6})" x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="[\d.]+"', svg):
        x, y, w = float(m[2]), float(m[3]), float(m[4])
        for c in range(round(x / CW), round((x + w) / CW)):
            bg[(round((y - 1.5) / RH), c)] = m[1].lower()
    cells: dict[tuple[int, int], tuple[str, str]] = {}
    for m in re.finditer(r'<text class="terminal-\d+-(r\d+)" x="([\d.]+)" y="([\d.]+)" textLength="[\d.]+"[^>]*>([^<]*)</text>',
                         svg):
        row, c0 = round((float(m[3]) - 20) / RH), round(float(m[2]) / CW)
        for i, ch in enumerate(html.unescape(m[4])):
            cells[(row, c0 + i)] = (ch, css.get(m[1], "?").lower())
    return cells, bg


async def bar_pairs(make_app, state: Path, theme: str, system: str) -> list[tuple[float, str, str, str]]:
    app = make_app(state, theme_id=theme, color_system=system)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        svg = app.export_screenshot()
    cells, bg = svg_cells(svg)
    out = []
    for (row, col), (ch, fg) in cells.items():
        if row in (0, 23) and ch.strip() and fg != "?" and (row, col) in bg:
            out.append((ratio(fg, bg[(row, col)]), ch, fg, bg[(row, col)]))
    return out


@pytest.mark.parametrize("theme", ["huddy", "slate", "github-dark"])
async def test_16_colour_bars_reach_4_5_to_1(state, make_app, theme: str) -> None:
    pairs = await bar_pairs(make_app, state, theme, "standard")
    assert len(pairs) > 40
    worst = min(pairs)
    assert worst[0] >= 4.5, worst
    assert all(fg != "#ffffff" for _, _, fg, _ in pairs)
    label = [p for p in pairs if p[2] == "#aaaaaa"]
    assert label and min(label)[0] >= 4.5 and {p[3] for p in label} == {"#0000aa"}
    assert round(ratio("#aaaaaa", "#0000aa"), 2) == 5.72 and round(ratio("#aaaaaa", "#555555"), 2) == 3.21


async def test_truecolor_bars_are_unchanged_by_the_16_colour_fallback(state, make_app) -> None:
    app = make_app(state)
    async with app.run_test(size=(80, 24)):
        assert not app.has_class("-ansi16")
    pairs = await bar_pairs(make_app, state, "huddy", "truecolor")
    assert min(pairs)[0] >= 4.5 and "#0000aa" not in {p[3] for p in pairs}
