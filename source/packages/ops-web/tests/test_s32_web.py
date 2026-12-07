"""Ops Centre 0.14.1 (ops-web 0.14.1): the page side of the 14 items of O1.1 (each test names its item)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from test_s31_web import NAMES, _models, _v
from webhelpers import build_state, start

from ops_web import assets, render
from ops_web.deploy_card import stale_names
from ops_web.keys_card import display_name, row_view, why_line, why_off
from ops_web.launch_actions import card_row
from ops_web.models_card import models_view
from ops_web.models_card import render as render_models
from ops_web.view import fleet_count, live_word

STATIC = Path(render.__file__).parent / "static"
FIX = Path(__file__).parent / "fixtures"


def text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html))


def card(html: str, mid: str) -> str:
    m = re.search(rf'<article class="[^"]*" id="?m-{mid}"?[ >].*?</article>', html, re.S)
    assert m, mid
    return m.group(0)


# ---- item 1: the pinned panel is measured to the bottom of the whole fleet column -----------------------------------
def test_item1_panel_fit_measures_the_fleet_column() -> None:
    js = (STATIC / "ops.js").read_text()
    assert "document.querySelector('.fleet .flm, .fleet .fleet-main') || document.querySelector('.fleet .cards')" in js


# ---- item 2: every installed model is listed; the default route is among them ------------------------------------
def test_item2_seventeen_installed_models_all_listed() -> None:
    names = [f"m{i:02d}:1b" for i in range(16)] + ["qwen2.5-coder:1.5b"]
    mv = models_view(_models([{"name": n, "size_gb": 1.0, "loaded": n == "qwen2.5-coder:1.5b"} for n in names]),
                     NAMES, False, {}, "airhub")
    html = render_models(mv, "huddy")
    for n in names:
        assert f"<th>{n}<" in html.replace('"', "") or f">{n}<" in html, n



def test_item2_rows_shown_by_0140_stay_in_alphabetical_order() -> None:
    """Regression rule: a catalogue-only row 0.14.0 showed (first 8 names, alphabetical) is still listed, same order."""
    names = [f"m{i:02d}:1b" for i in range(16)] + ["qwen2.5-coder:1.5b"]
    data = _models([{"name": n, "size_gb": 1.0, "loaded": False} for n in names])
    data["catalog"] = [{"name": "a-catalogue:1b", "size_gb": 2.0}]
    mv = models_view(data, NAMES, False, {}, "airhub")
    html = render_models(mv, "huddy")
    pos = [html.find(f">{n}<") for n in ["a-catalogue:1b"] + names]
    assert all(p > 0 for p in pos) and pos == sorted(pos)

# ---- item 3: the Deploy count and the named list agree --------------------------------------------------------------
def test_item3_stale_names_add_up_to_the_count() -> None:
    apps = ["Ghostty", "Ghostty", "btop", "VS Code", "Obsidian"]
    assert stale_names(apps) == ["Ghostty (2 files)", "btop", "VS Code", "Obsidian"]
    n = sum(int(m.group(1)) if (m := re.search(r"\((\d+) files\)", s)) else 1 for s in stale_names(apps))
    assert n == len(apps)


# ---- item 4: no lone dash ------------------------------------------------------------------------------------------
def test_item4_words_instead_of_dashes() -> None:
    assert live_word("hostkey-untrusted") == "reachable, key not pinned" and live_word("silent") == "no reading"
    mv = models_view(_models([{"name": "qwen3:8b", "size_gb": 5.2, "loaded": False}]), NAMES, False, {}, "airhub")
    html = render_models(mv, "huddy")
    assert not re.search(r'class="?st muted"?>\u2014<', html)  # the cells; the accepted "LM Studio \u2014" stays
    css = (STATIC / "ops.css").read_text()
    assert '.mx i.st.muted:empty::before { content: "not installed"; }' in css
    k = row_view({"id": "k", "purpose": "gh-main", "type": "ed25519", "fingerprint": "SHA256:x", "comment": "c",
                  "created_at": "2026-11-28T10:00:00-05:00", "has_passphrase": False, "retired": False,
                  "installed_on": [], "age_s": 60, "rekey_pending": False}, "")
    assert k["installed_on"] == "not installed"
    rc = (Path(render.__file__).parent / "research_card.py").read_text()
    assert '"research" if x["role"] else "none"' in rc


# ---- item 5: the Grok Bot window button is always beside the theme switch -----------------------------------------
def test_item5_grokbot_button_always_in_the_tool_row() -> None:
    for v in (_v(), _v(grokbot_window=False), _v(grokbot_window=True)):
        for theme in ("huddy", "slate"):
            assert re.search(r'<div class="hdr-tools"><a class="gentry"[^>]*>Grok Bot window \u2197</a>'
                             r'<nav class="theme-toggle"', render.header(v, theme))


# ---- item 6: display names -------------------------------------------------------------------------------------------
def test_item6_display_names() -> None:
    assert [display_name(x) for x in ("airclient", "alphapro", "airhub", "botmachine", "mediaserver", "other")] == \
        ["AirClient", "AlphaPro", "AirHub", "BotMachine", "MediaServer", "other"]
    a = {"machines": [{"id": "airclient", "name": "AirClient", "status": "ok", "stands_in_for": ""}],
         "pending": None, "show_dry": False}
    assert render.sel_name(a, "airclient") == "AirClient"
    assert render.sel_name({"machines": []}, "airclient") == "AirClient"


# ---- item 7: CPU / RAM / Swap aligned across a row ----------------------------------------------------------------
def test_item7_metrics_aligner_is_shipped() -> None:
    js = (STATIC / "ops.js").read_text()
    assert "window.opsAlignMetrics = align;" in js and "'.fleet .cards .card > .mts, .fleet .cards .card > .metrics'" in js


# ---- item 8: wrapped launcher buttons line up with the buttons --------------------------------------------------
def test_item8_launch_buttons_have_their_own_box() -> None:
    row = card_row("airhub", "airhub")
    assert re.search(r'<span class="ro">Ghostty</span><div class="lbtns">(<button[^>]*>[^<]*</button>)+</div>', row)
    css = (STATIC / "ops.css").read_text()
    assert ".launch-row > .lbtns { display: flex; flex-wrap: wrap; gap: 8px; min-width: 0; }" in css


# ---- item 9 ------------------------------------------------------------------------------------------------------
def test_item9_this_mac_has_its_space() -> None:
    assert 'content: " \\00b7  this Mac"' in (STATIC / "ops.css").read_text()


# ---- item 10: disabled Keys buttons say why --------------------------------------------------------------------------
def test_item10_reasons() -> None:
    assert why_line(why_off(None)) == "Rekey, Undo rekey, Copy public key, Retire: select a key first."
    sel = {"retired": "yes", "rekey_id": ""}
    assert why_line(why_off(sel)) == ("Rekey, Retire: the selected key is retired. "
                                     "Undo rekey: the selected key has no pending rekey.")
    js = (STATIC / "ops.js").read_text()
    for w in ("'select a key first'", "'the selected key has no pending rekey'", "'the selected key is retired'"):
        assert w in js


# ---- item 11: the count says trusted while a Mac's host key is not pinned --------------------------------------------
def test_item11_trusted_count() -> None:
    assert fleet_count(4, 5, {"a": {"state": "ok"}, "m": {"state": "hostkey-untrusted"}}) == "4 of 5 trusted"
    assert fleet_count(5, 5, {"a": {"state": "ok"}}) == "5 of 5 online"


# ---- item 13: a pulled Thunderbolt cable on all four surfaces -------------------------------------------------------
def _airclient_cable_out(tmp_path: Path, endpoint: str | None = None) -> tuple[str, dict[str, Any]]:
    state, hm = build_state(tmp_path, {"airhub": "healthy", "alphapro": "healthy", "airclient": "undocked",
                                       "botmachine": "healthy", "mediaserver": "healthy"})
    if endpoint:  # a collector session that still answers over the old TB endpoint
        f = json.loads((state / "fleet.json").read_text())
        for h in f["hosts"]:
            if h["id"] == "airclient":
                h["endpoint"] = endpoint
                h["state"] = "ok"
        (state / "fleet.json").write_text(json.dumps(f))
    srv, c = start(state, hm)
    try:
        return c.get("/"), json.loads(c.get("/api/state"))
    finally:
        srv.shutdown()
        srv.server_close()


def test_item13_cable_out_on_every_surface(tmp_path: Path) -> None:
    html, api = _airclient_cable_out(tmp_path)
    ac, ap = text(card(html, "airclient")), text(card(html, "alphapro"))
    assert "Via Wi-Fi" in ac and "Via TB" not in ac  # (a) the card
    assert "TB to" not in ac and "TB link down" in ac.replace("TBlink", "TB link")
    assert "TB to AirHub" in ap and "AirClient" not in ap.split("TB to", 1)[1][:40]  # (b) the peer's card
    links = {(x["from"], x["to"]): x["state"] for x in api["links"]}
    assert links[("alphapro", "airclient")] == "down" and links[("airhub", "alphapro")] == "up"  # (c) the strip
    cards = {c["id"]: c for c in api["cards"]}  # the model keeps card and strip in step (accepted Harness check 2)
    assert cards["alphapro"]["tb_peers"] == ["AirHub", "AirClient"] and cards["alphapro"]["tb_live_peers"] == ["AirHub"]
    assert 'class="seg tb down"' in html
    page = text(html)
    assert "AirHub \u2014 AirClient via AlphaPro (Thunderbolt Bridge)" not in page  # (d) the footnote
    assert "Thunderbolt Bridge links are up" not in page and "Thunderbolt Bridge not confirmed" in page


def test_item13_a_stale_tb_session_never_outvotes_the_live_link(tmp_path: Path) -> None:
    html, _ = _airclient_cable_out(tmp_path, endpoint="thunderbolt")
    ac = text(card(html, "airclient"))
    assert "Via TB" not in ac and "Via Wi-Fi" in ac and "TB to" not in ac


def test_item13_host_map_never_resurrects_a_tb_address() -> None:
    from ops_web.layout import default_layout
    from ops_web.view import addresses

    m = {x.id: x for x in default_layout().machines}["airclient"]
    addr = {"lan_address": "airclient.local", "thunderbolt_address": "198.51.100.33"}
    for sample, seg in (({"network": {"thunderbolt": {"link": "down"}}}, ""), (None, "down"),
                        ({"network": {"thunderbolt": {"link": "up"}}}, "down")):
        rows = addresses(m, addr, sample, seg)
        assert all("198.51.100.33" not in r["value"] for r in rows), sample
    up = addresses(m, addr, {"network": {"thunderbolt": {"link": "up", "address": "198.51.100.33"}}})
    assert any(r["value"] == "198.51.100.33" for r in up)


# ---- item 14: Slate is the approved GitHub Dark; HUDdy unchanged ------------------------------------------------------
def _block(css: str, selector: str) -> str:
    m = re.search(r"/\*[^*]*\*/\n" + re.escape(selector) + r" \{\n.*?\n\}\n", css, re.S)
    assert m, selector
    return m.group(0)


def _tokens(block: str) -> dict[str, str]:
    return dict(re.findall(r"^\s+(--[a-z0-9-]+): ([^;]+);$", block, re.M))


def test_item14_slate_tokens_are_the_0_13_11_github_dark_tokens() -> None:
    want = (FIX / "github-dark-0.13.11.css").read_text()  # captured from the released 0.13.11 (huddy_theme.export)
    got = _block(assets.theme_css(), '[data-theme="slate"]')
    assert _tokens(got) == _tokens(want) and len(_tokens(want)) >= 16
    body = lambda b: b.split("{", 1)[1]  # noqa: E731 - byte-identical apart from the selector and the label
    assert body(got) == body(want)
    assert got.startswith("/* Slate (slate): the GitHub Dark tokens */\n")


def test_item14_huddy_tokens_are_0_14_0s() -> None:
    want = (FIX / "huddy-0.14.0.css").read_text()
    assert _block(assets.theme_css(), ':root, [data-theme="huddy"]') == want


def test_item14_no_white_and_no_slate_only_glass() -> None:
    css = assets.theme_css() + (STATIC / "ops.css").read_text()
    assert "#ffffff" not in css.lower() and "#fff;" not in css.lower()
    assert '[data-theme="slate"] .approval' not in css
    assert "--glass" not in _block(assets.theme_css(), '[data-theme="slate"]')
