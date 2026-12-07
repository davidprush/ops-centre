"""Ops Centre 0.14.0 (ops-web 0.14.0): the page side of Brainstorm's 17 defects.

The page is served by the real server from a real ops-collector cache (tools/fleetfixtures, fixed clock); BotMachine's
entries use replies captured from BotMachine's installed ops-agent 0.11.3 (``fixtures/s31/botmachine-*.json``).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from webhelpers import build_state, start

from ops_web import render
from ops_web.deploy_card import _row
from ops_web.deploy_card import et as deploy_et
from ops_web.keys_card import REFRESH_S, KeysBackend, checked_et, row_view
from ops_web.launch_actions import card_row
from ops_web.layout import default_layout
from ops_web.models_card import models_view
from ops_web.models_card import render as render_models
from ops_web.view import BOT_KEY_HINT, ONLINE_STATES, addresses, metrics, tiles_view

FIX = Path(__file__).resolve().parent / "fixtures" / "s31"
STATIC = Path(render.__file__).parent / "static"
M = {m.id: m for m in default_layout().machines}
NAMES = {m.id: m.name for m in default_layout().machines}


def real(name: str) -> dict[str, Any]:
    d: dict[str, Any] = json.loads((FIX / name).read_text())
    return d


def edit(state: Path, name: str, fn: Any) -> None:
    p = state / name
    d = json.loads(p.read_text())
    fn(d)
    p.write_text(json.dumps(d))


def host(d: dict[str, Any], hid: str) -> dict[str, Any]:
    h: dict[str, Any] = next(x for x in d["hosts"] if x["id"] == hid)
    return h


def stale_alert(key: str, rule: str, hid: str, text: str, level: str = "warn") -> dict[str, Any]:
    return {"key": key, "level": level, "rule": rule, "host": hid, "text": text, "first_seen": "2026-12-04T00:31:00Z",
            "last_seen": "2026-12-04T00:31:00Z", "first_seen_et": "Dec 3, 7:31 PM ET", "acked": False}


@pytest.fixture
def fleet(tmp_path: Path) -> tuple[Path, Path]:
    return build_state(tmp_path)


def api(state: Path, hm: Path, path: str = "/api/state") -> Any:
    srv, c = start(state, hm)
    try:
        body = c.get(path)
    finally:
        srv.shutdown()
        srv.server_close()
    return json.loads(body) if path.startswith("/api") else body


# ---- defect 3: one source of truth -----------------------------------------------------------------------------------
def test_card_live_header_and_oversight_read_one_status(fleet: tuple[Path, Path]) -> None:
    v = api(*fleet)
    live = {x["id"]: x for x in v["live"]}
    for c in v["cards"]:
        assert live[c["id"]]["state"] == c["badge"] and live[c["id"]]["tone"] == c["tone"], c["id"]
        if c["state"] not in ONLINE_STATES and not c["observe_only"]:
            assert c["link"] == "No path", c["id"]  # never the path of the attempt that failed
    online = sum(1 for c in v["cards"] if c["state"] in ONLINE_STATES)
    assert v["header"]["online"] == f"{online} of 5 online" == v["oversight"]["fleet_uptime"]


def test_a_mac_that_answered_never_shows_timeout(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    edit(state, "fleet.json", lambda d: host(d, "alphapro").update(
        state="ok", endpoint="wifi", reason="", failures=0, apps={},  # a fresh read: health has no app warnings
        sample=dict(real("botmachine-sample.json"), host="alphapro")))
    v = api(state, hm)
    card = next(c for c in v["cards"] if c["id"] == "alphapro")
    live = next(x for x in v["live"] if x["id"] == "alphapro")
    assert card["badge"] == live["state"] == "Healthy" and "Timeout" not in json.dumps(card)


# ---- defects 1 and 2: BotMachine's key --------------------------------------------------------------------------------
def test_botmachine_key_refused_points_to_the_ops_read_installer(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    edit(state, "fleet.json", lambda d: host(d, "botmachine").update(
        state="key-refused", endpoint="wifi", reason="wifi: key not accepted", sample=None))
    edit(state, "alerts.json", lambda d: d["alerts"].append(stale_alert(
        "conn:botmachine", "key-refused", "botmachine",
        "botmachine: ops-read key not installed there (SSHush \u203a Install on host)")))
    v = api(state, hm)
    card = next(c for c in v["cards"] if c["id"] == "botmachine")
    assert card["reason"] == BOT_KEY_HINT and "ops-read installer" in card["reason"]
    assert "block-ops-read-keydrop-r4.zsh" in card["reason"] and "Not SSHush Install on host" in card["reason"]
    texts = [a["text"] for a in v["alerts"]["items"] if a["host"] == "BotMachine" and "key" in a["text"]]
    assert texts == ["botmachine: ops-read key not accepted (install it with the ops-read installer, never SSHush "
                     "Install on host)"]


def test_stale_key_alert_goes_once_botmachine_answers(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    edit(state, "fleet.json", lambda d: host(d, "botmachine").update(
        state="ok", endpoint="wifi", reason="", failures=0, apps={}, sample=real("botmachine-sample.json")))
    edit(state, "alerts.json", lambda d: d["alerts"].append(stale_alert(
        "conn:botmachine", "key-refused", "botmachine", "botmachine: ops-read key not accepted")))
    v = api(state, hm)
    card = next(c for c in v["cards"] if c["id"] == "botmachine")
    assert card["badge"] == "Healthy" and card["reason"] == ""
    assert {m["label"]: m["value"] for m in card["metrics"]}["Swap"] == "0 MB"  # CPU, RAM and swap fill in
    assert not [a for a in v["alerts"]["items"] if a["host"] == "BotMachine" and "key" in a["text"]]


# ---- defect 4: the Thunderbolt alert, link line, TB row and chip agree -------------------------------------------------
def test_collector_link_alerts_never_contradict_the_link_strip(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    edit(state, "alerts.json", lambda d: d["alerts"].append(stale_alert(
        "link:airclient", "link", "airclient", "airclient docked (Thunderbolt link down -> up)")))
    v = api(state, hm)
    assert not [a for a in v["alerts"]["items"] if "docked" in a["text"]]
    for c in v["cards"]:
        tb = [r["value"] for r in c["addresses"] if r["label"] == "TB"]
        assert "\u2014" not in tb and "unknown" not in tb, c["id"]
        if c["link"] == "Via TB":
            assert tb and tb[0] != "link down", c["id"]


def test_tb_row_words() -> None:
    ac = M["airclient"]
    s = real("botmachine-sample.json")
    assert addresses(ac, {}, s) == [{"label": "TB", "value": "link up"}]
    assert addresses(ac, {}, s, "down") == [{"label": "TB", "value": "link down"}]
    assert addresses(ac, {}, None) == [{"label": "TB", "value": "link not confirmed"}]


# ---- defects 5 and 6: one threshold source, one format, a real scale --------------------------------------------------
def test_swap_alert_is_read_against_the_current_swap(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    edit(state, "alerts.json", lambda d: d["alerts"].append(stale_alert(
        "swap:airhub", "swap", "airhub", "airhub swap 1400 MB (stop above 1024)", "red")))
    assert not [a for a in api(state, hm)["alerts"]["items"] if "swap" in a["text"]]  # AirHub is at 0 MB now
    edit(state, "fleet.json", lambda d: host(d, "airhub")["sample"].update(swap_used_mb=1126.4))
    rows = [a for a in api(state, hm)["alerts"]["items"] if "swap" in a["text"]]
    assert [(a["level"], a["text"]) for a in rows] == [("warn", "airhub swap 1.10 GB (amber from 1.00 GB)")]


@pytest.mark.parametrize(("mb", "width", "value", "tone"), [
    (0.0, 0, "0 MB", "ok"), (300.0, 7, "300 MB", "ok"), (1105.9, 27, "1.08 GB", "warn"),
    (4096.0, 100, "4.00 GB", "down")])
def test_swap_bar_has_a_real_scale(mb: float, width: int, value: str, tone: str) -> None:
    sw = next(m for m in metrics({"swap_used_mb": mb}) if m["label"] == "Swap")
    assert (sw["width"], sw["value"], sw["tone"]) == (width, value, tone)  # 1 GB is a quarter bar, not a full one


# ---- REVIEW R1-R3 ------------------------------------------------------------------------------------------------------
def test_r1_keys_checked_is_the_read_time() -> None:
    from ops_web.keys_card import keys_view
    old = {"schema": "ops-keys/1", "state": "ok", "keys": [], "checked_at": "2026-11-28T15:00:00Z"}
    assert keys_view(old)["checked"] == "Nov 28, 10:00 AM ET"
    assert keys_view(old | {"read_at": "2026-12-05T17:20:00+00:00"})["checked"] == "Dec 5, 12:20 PM ET"
    t = datetime(2026, 12, 5, 17, 20, tzinfo=UTC)
    ns = SimpleNamespace(clock=lambda: t, cli=SimpleNamespace(keys_json=lambda now: dict(old)), latest=None,
                         latest_at=None)
    assert KeysBackend.refresh(ns)["read_at"] == "2026-12-05T17:20:00+00:00"  # type: ignore[arg-type]


def test_r2_research_swap_uses_the_one_format() -> None:
    from ops_web.research_card import _swap
    assert _swap(1.56) == ("1.6 MB", True)
    assert _swap(1105.9) == ("1.08 GB", True) and _swap(0.0)[0] == "0 MB"


def test_r3_failed_health_is_not_an_app_called_unknown() -> None:
    from ops_web.view import app_rows
    bad = {"app": "unknown", "summary": "invalid-health", "status": "unknown", "version": "0",
           "checks": [{"detail": "timed out", "id": "invalid-health", "status": "unknown"}]}
    rows = app_rows({"alphapro": {"apps": [bad]}}, "alphapro")
    assert rows == [{"app": "health check timed out", "version": "", "status": "unknown", "summary": "", "fail": "1"}]
    bad["checks"] = [{"detail": "invalid"}]
    assert app_rows({"x": {"apps": [bad]}}, "x")[0]["app"] == "health check reply not readable"
    ok = {"app": "sample-notes", "status": "ok", "version": "1.0.0", "summary": "fine"}
    assert app_rows({"x": {"apps": [ok]}}, "x")[0]["app"] == "sample-notes"


def test_r4_failed_health_row_and_fingerprint_cell_are_the_only_wrapping_rules(fleet: tuple[Path, Path]) -> None:
    """0.14.0 r2 (Harness check 8): the failed-health row wraps (only it); the fingerprint stays on one line at 1280+."""
    v = api(*fleet)
    c = dict(next(x for x in v["cards"] if x["apps"]))
    bad = {"app": "health check reply not readable", "version": "", "status": "unknown", "summary": "", "fail": "1"}
    c["apps"] = [dict(c["apps"][0]), bad]
    html = render.card(c)
    assert html.count('class="app afail"') == 1 and html.count('class="app"') == 1
    css = (Path(render.__file__).parent / "static" / "ops.css").read_text()
    assert ".app.afail .aname, .app.afail .an { white-space: normal; overflow: visible; text-overflow: clip; }" in css
    assert "@media (min-width: 1280px) { .keys .kx td:nth-child(3) { white-space: nowrap; } .keys .kx td:nth-child(3) wbr { display: none; } }" in css
    assert ".app .aname, .app .an { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }" in css


# ---- defect 7: Keys and Deploy refresh, with a date -------------------------------------------------------------------
def test_keys_listing_is_read_again_when_old() -> None:
    t = [datetime(2026, 12, 5, 15, 0, tzinfo=UTC)]
    reads: list[datetime] = []

    def refresh() -> dict[str, Any]:
        reads.append(t[0])
        ns.latest, ns.latest_at = {"checked_at": t[0].isoformat()}, t[0]
        return ns.latest

    ns = SimpleNamespace(latest=None, latest_at=None, clock=lambda: t[0], refresh=refresh)
    KeysBackend.doc(ns)  # type: ignore[arg-type]
    t[0] += timedelta(seconds=60)
    KeysBackend.doc(ns)  # type: ignore[arg-type]
    t[0] += timedelta(seconds=REFRESH_S)
    KeysBackend.doc(ns)  # type: ignore[arg-type]
    assert len(reads) == 2
    assert checked_et("2026-12-05T15:46:00Z") == "Dec 5, 10:46 AM ET" == deploy_et("2026-12-05T15:46:00Z")


# ---- defect 8: BotMachine in the Keys table -------------------------------------------------------------------------
def _key(purpose: str, on: list[str]) -> dict[str, Any]:
    return {"id": "k", "purpose": purpose, "type": "ed25519", "fingerprint": "SHA256:x", "comment": "c",
            "created_at": "2026-12-04T15:00:00Z", "has_passphrase": False, "retired": False, "installed_on": on,
            "age_s": 60, "rekey_pending": None}


def test_keys_rows_name_botmachine() -> None:
    assert row_view(_key("ops-read", ["airhub"]), "", "ok")["installed_on"] == \
        "AirHub, BotMachine (ops-read installer; login ok)"  # 0.14.1 item 6
    assert row_view(_key("ops-read", []), "", "key-refused")["installed_on"] == \
        "BotMachine (ops-read installer; key not accepted)"
    for p in ("ops-act", "ops-models"):
        assert row_view(_key(p, []), "", "ok")["installed_on"] == "not BotMachine (read-only host)"
    assert row_view(_key("mesh-sync", ["airhub"]), "", "ok")["installed_on"] == "AirHub"  # 0.14.1 item 6


# ---- defect 9: Dirlume -------------------------------------------------------------------------------------------------
def test_dirlume_tile_shows_work_ssd_and_index() -> None:
    rows = {r["k"]: r for r in tiles_view({"dirlume": {"state": "idle", "index_age_s": 3600,
                                                       "work_ssd": "mounted \u00b7 599 GB free"}}, {})["dirlume"]}
    assert rows["Work SSD"]["v"] == "mounted \u00b7 599 GB free" and rows["Work SSD"]["tone"] == "ok"
    assert rows["Index"]["v"] == "60m ago"
    rows = {r["k"]: r for r in tiles_view({"dirlume": {"state": "idle", "index": "none"}}, {})["dirlume"]}
    assert rows["Index"]["v"] == "no index yet" and rows["Work SSD"]["v"] == "not reported"


# ---- defects 10, 11, 14: Models -------------------------------------------------------------------------------------
def _models(airhub_models: list[dict[str, Any]], **kw: Any) -> dict[str, Any]:
    bm = real("botmachine-models.json")  # BotMachine's real reply: Ollama down, LM Studio down, nothing on disk
    ah = {"schema": "ops-models/1", "host": "airhub", "ollama": {"state": "up", "models": airhub_models},
          "lmstudio": {"state": "absent"}, "ram": {"free_gb": 14.5, "total_gb": 24}, "swap_used_mb": 0.0}
    ap = {"schema": "ops-models/1", "host": "alphapro", "ollama": {"state": "up", "models": [
        {"name": "qwen3:30b", "size_gb": 18.6, "loaded": False}]}, "lmstudio": {"state": "absent"},
        "ram": {"free_gb": 40, "total_gb": 64}, "swap_used_mb": 1105.9}
    d: dict[str, Any] = {"hosts": [ah, ap, bm], "this_mac": "airhub",
                         "catalog": [{"name": "gemma4:12b", "size_gb": 8.1}, {"name": "qwen3:8b", "size_gb": 5.2}]}
    d.update(kw)
    return d


def test_default_route_is_an_installed_model_on_a_mac_that_answered() -> None:
    mv = models_view(_models([{"name": "qwen3:8b", "size_gb": 5.2, "loaded": False}]), NAMES, False, {}, "airhub")
    r = mv["routes"][0]
    assert mv["default_route"] is True and r["app"] == "Any app" and r["model"] == "qwen3:8b" and \
        r["label"] == "Local Ollama"
    d = _models([])
    d["hosts"][1]["swap_used_mb"] = 0.0
    r = models_view(d, NAMES, False, {}, "airhub")["routes"][0]
    assert r["model"] == "qwen3:30b" and "AlphaPro" in r["label"]  # AlphaPro's installed model, over the tunnel
    mv = models_view(_models([]), NAMES, False, {}, "airhub")  # AlphaPro at 1.08 GB swap: over the load guard
    r = mv["routes"][0]
    assert r["model"] == "no route now" and "qwen3:30b" in r["label"] and "guard 300 MB" in r["label"]
    assert all("gemma4" not in x["model"] and "gemma4" not in x["label"] for x in mv["routes"])  # never a catalogue name


def test_no_column_for_a_mac_with_no_model_server_and_use_names_the_mac() -> None:
    mv = models_view(_models([{"name": "qwen3:8b", "size_gb": 5.2, "loaded": False}]), NAMES, False, {}, "airhub")
    assert [m["name"] for m in mv["machines"]] == ["AirHub", "AlphaPro"] and mv["hidden"] == "AirClient, BotMachine"
    html = render_models(mv, "huddy")
    assert "No column: AirClient, BotMachine" in html and "\u2014</td><td" not in html.replace('"', "")
    assert "Use on AirHub" in html and "Use on this Mac" not in html
    assert "amber" in html and "1.08 GB" in html and "model load guard 300 MB" in html
    mv = models_view(_models([]), NAMES, False, {}, "alphapro")
    assert "Use on AlphaPro" not in render_models(mv, "huddy")  # its own column has no Use button


# ---- defect 12: Deploy says which themes are not current ---------------------------------------------------------------
def test_deploy_row_names_the_stale_themes() -> None:
    pack = {"ghostty/huddy": "h1", "btop/huddy.theme": "h2", "vscode/huddy.json": "h3"}
    apps = {"ghostty/huddy": "ghostty", "btop/huddy.theme": "btop", "vscode/huddy.json": "vscode"}
    inv = {"brew": {"state": "ok", "formulae": {}, "casks": {}}, "settings": {},
           "themes": {"ghostty/huddy": "h1", "btop/huddy.theme": "old"}, "collected_at": "2026-12-05T15:46:00Z"}
    r = _row("airhub", {"name": "AirHub"}, inv, {"brew": [], "cask": []}, {}, pack, "", apps)
    assert r["current"] == 1 and r["stale"] == ["btop", "VS Code"] and r["collected"] == "Dec 5, 10:46 AM ET"


# ---- defect 13: launchers --------------------------------------------------------------------------------------------
def test_other_macs_cards_have_no_launcher() -> None:
    assert "Open btop" in card_row("airhub", "airhub") and " disabled" not in card_row("airhub", "airhub")
    assert card_row("alphapro", "airhub") == "" == card_row("airclient", "airhub")


# ---- defect 14: no lone dash ------------------------------------------------------------------------------------------
def test_ethernet_card_has_no_lone_dash() -> None:
    assert addresses(M["mediaserver"], {}, None) == [{"label": "LINK", "value": "Ethernet"}]


# ---- defects 16 and 17: header --------------------------------------------------------------------------------------
def _v(**kw: Any) -> dict[str, Any]:
    v = {"status": "live", "alerts": {"filter": "all"}, "header": {"kicker": "k", "title": "t", "subtitle": "s",
                                                                  "fleet": "Fleet \u00b7 5 computers",
                                                                  "online": "4 of 5 online", "last_check": "x"}}
    v.update(kw)
    return v


def test_grokbot_button_sits_with_the_theme_switch() -> None:
    h = render.header(_v(grokbot_window=True), "huddy")
    assert re.search(r'<div class="hdr-tools"><a class="gentry"[^>]*>Grok Bot window \u2197</a><nav class="theme-toggle"',
                     h)
    # 0.14.1 item 5: always there (0.14.0 showed it only with a Grok Bot config, so David's Macs never had it)
    assert re.search(r'<div class="hdr-tools"><a class="gentry"', render.header(_v(), "huddy"))
    css = (STATIC / "ops.css").read_text()
    gentry = " ".join(re.findall(r"\.gentry\s*\{([^}]*)\}", css))
    assert "position: absolute" not in gentry and "position: fixed" not in gentry


def test_theme_switch_says_slate() -> None:
    h = render.header(_v(), "huddy")
    assert ">HUDdy</a>" in h and ">Slate</a>" in h and "GitHub Dark" not in h
    assert 'data-theme-set="huddy" aria-current="true"' in h  # HUDdy is the default
    js = (STATIC / "ops.js").read_text() + (STATIC / "boot.js").read_text()
    assert js.count("'github-dark'") >= 2 and "#ffffff" not in js.lower()


@pytest.fixture
def page(fleet: tuple[Path, Path]) -> Iterator[str]:
    yield str(api(*fleet, path="/"))


def test_page_shell_has_no_floating_gentry_and_no_white(page: str) -> None:
    head, _, rest = page.partition('<header class="top">')
    assert "gentry" not in head and "#ffffff" not in page.lower()
