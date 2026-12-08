"""Fake-fleet rendering (online, timeout, invalid JSON, undocked, MediaServer observe-only), link topology, tiles,
alerts and the calm collector-offline / stale fallback."""

from __future__ import annotations

import json
import re
from datetime import timedelta
from pathlib import Path

from webhelpers import FIXED, LIVE_NOW, Client, build_state, start

from ops_web.layout import LayoutError, default_layout, load_layout, parse
from ops_web.server import app_for

IDS = ["airhub", "alphapro", "airclient", "botmachine", "mediaserver"]


def card(html: str, mid: str) -> str:
    m = re.search(rf'<article class="[^"]*" id="?m-{mid}"?[ >].*?</article>', html, re.S)  # S19: compacted markup
    assert m, mid
    return m.group(0)


def test_five_cards_in_infographic_order(client: Client) -> None:
    html = client.get("/")
    assert re.findall(r'<article class="card[^"]*" id="?m-([a-z]+)', html) == IDS
    for name in ("AirHub", "AlphaPro", "AirClient", "BotMachine", "MediaServer"):
        assert f'<div class=cna>{name}</div>' in html  # S19: card-name is spelled cna in the compacted fleet card
    assert "Operations Centre \u00b7 Live" in html
    assert "3 of 5 online" in html


def test_fake_fleet_states(client: Client) -> None:
    html = client.get("/")
    assert 'class="chip ok">Healthy<' in card(html, "airhub")
    assert 'class="chip down">Timeout<' in card(html, "alphapro")
    assert 'class="chip warn">Invalid reply<' in card(html, "airclient")
    assert 'class="chip warn">Undocked<' in card(html, "botmachine")
    ms = card(html, "mediaserver")
    assert 'data-observe-only=true' in ms and "Observe-only" in ms and 'class="chip ok">Healthy<' in ms
    for mid in IDS[:4]:
        assert "data-observe-only" not in card(html, mid)


def test_card_contents(client: Client) -> None:
    html = client.get("/")
    ah = card(html, "airhub")
    assert "MacBook Air M5 24GB" in ah
    # 0.13.9: host labels carry a <wbr> break point after each dot (they wrap there instead of an ellipsis)
    assert "host-a.<wbr>example.<wbr>test" in ah and "tb.<wbr>host-a.<wbr>example.<wbr>test" in ah
    assert "tb.host-a.example.test" in ah.replace("<wbr>", "")
    for label in ("CPU", "RAM", "Swap"):
        assert f'<i class=ml>{label}</i>' in ah  # S19: compacted spelling of <span class="mlab">
    assert '<i class=ml>Temp</i>' not in ah  # 0.13.11: no Temp row without a reading
    assert "0 MB" in ah and "up 4d 4h" in ah  # 0.14.0: the one swap format
    assert "Second Brain Wikipedia library" in ah and "ops collector" in ah
    assert ah.count('class=lock') >= 2 + 2  # pinned roles + two pinned drives
    assert ">Work<" in ah.replace('<svg', '<').replace("</svg>", "") or "Work" in ah
    assert "Models" in ah and 'class=dpl' in ah
    assert "sample-notes" in ah and "1.0.0" in ah
    ap = card(html, "alphapro")  # 0.13.3: AlphaPro's Work is an smb mount of AirHub's Work
    assert ap.count('class=dpl') == 1 and "SMB" in ap and "Work" in ap and "Models" not in ap
    assert 'class=dpl' not in card(html, "airclient")
    assert "Minecraft server" in card(html, "botmachine")
    assert "media serving" in card(html, "mediaserver")
    assert "\u25c6" in ah and "\u25cf" in ah  # class glyphs: pinned-policy, service


def test_link_badges_and_topology(client: Client) -> None:
    html = client.get("/")
    assert 'class="lch tb">Via TB<' in card(html, "airhub")
    assert 'class="lch lan">Ethernet<' in card(html, "botmachine")
    assert 'class="lch lan">Ethernet<' in card(html, "mediaserver")
    links = json.loads(client.get("/api/state"))["links"]  # S19: the strip's data-from / data-to are not rendered
    pairs = {(x["from"], x["to"]) for x in links if x["kind"] == "tb"}
    assert html.count('class="seg tb ') == 2
    assert pairs == {("airhub", "alphapro"), ("alphapro", "airclient")}
    assert ("airhub", "airclient") not in pairs and ("airclient", "airhub") not in pairs
    assert "AirHub \u2014 AirClient: the Thunderbolt Bridge via AlphaPro is not confirmed, so that path uses Wi-Fi" in html
    assert 'class="seg lan lan"' in html
    lay = default_layout()
    assert set(map(frozenset, lay.thunderbolt)) == {frozenset({"alphapro", "airhub"}),
                                                     frozenset({"alphapro", "airclient"})}
    assert lay.tb_peers("airhub") == ["alphapro"] and lay.tb_peers("airclient") == ["alphapro"]


def test_wifi_path_when_undocked(tmp_path: Path) -> None:
    state, hm = build_state(tmp_path, {"airhub": "healthy", "alphapro": "healthy", "airclient": "undocked",
                                       "botmachine": "healthy", "mediaserver": "healthy"})
    srv, c = start(state, hm)
    try:
        html = c.get("/")
        api_links = json.loads(c.get("/api/state"))["links"]
    finally:
        srv.shutdown()
        srv.server_close()
    ac = card(html, "airclient")
    assert 'class="lch wifi">Via Wi-Fi<' in ac and 'class="chip warn">Undocked<' in ac
    assert "5 of 5 online" in html
    assert 'class="seg tb down"' in html and 'class="seg tb up"' in html
    with_state = {(x["from"], x["to"]): x["state"] for x in api_links}
    assert with_state[("alphapro", "airclient")] == "down" and with_state[("airhub", "alphapro")] == "up"
    assert "Thunderbolt Bridge not confirmed" in html


def test_all_links_up_info_alert(tmp_path: Path) -> None:
    state, hm = build_state(tmp_path, {h: "healthy" for h in IDS}, usage=10.0)
    srv, c = start(state, hm)
    try:
        html = c.get("/")
    finally:
        srv.shutdown()
        srv.server_close()
    assert "Thunderbolt Bridge links are up" in html and 'class="alert info"' in html


def test_live_strip_oversight_and_alerts(client: Client) -> None:
    html = client.get("/")
    assert html.count('class="dot-row"') == 5
    assert "Live system status" in html and "Alerts feed" in html and "Oversight" in html
    assert "Online now" in html and "Fleet uptime" not in html and "8:43 PM ET" in html  # 01:43 UTC on Nov 26 = 8:43 PM ET on Nov 25
    assert "weekly usage 88.0%" in html
    assert 'class="alert warn"' in html
    assert 'href="?alerts=red"' in html and 'href="?alerts=warn"' in html


def test_red_alert_and_filter(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    data = json.loads((state / "alerts.json").read_text())
    # 0.14.0: a swap alert is re-read against AirHub's current swap (0 MB here), so the red one is a usage alert
    data["alerts"].insert(0, {"key": "usage", "level": "red", "rule": "usage", "host": "",
                              "text": "weekly usage 92.0% (red from 90%)", "first_seen": "2026-11-26T01:40:00Z",
                              "last_seen": "2026-11-26T01:43:00Z", "first_seen_et": "20:40 ET", "acked": False})
    (state / "alerts.json").write_text(json.dumps(data))
    srv, c = start(state, hm)
    try:
        html = c.get("/")
        red = c.get("/?alerts=red")
        warn = c.get("/partial?alerts=warn")
    finally:
        srv.shutdown()
        srv.server_close()
    assert '<div class="alert red"><span class="tag">Red</span>' in html
    assert "Red 1" in html
    assert red.count('class="alert red"') == 1 and 'class="alert warn"' not in red
    assert 'class="alert red"' not in warn and 'class="alert warn"' in warn


def test_github_dark_and_theme_toggle(client: Client) -> None:
    html = client.get("/?theme=github-dark")  # 0.14.0: the switch says Slate; an old github-dark link opens Slate
    assert '<html lang="en" data-theme="slate"' in html
    assert 'data-theme-set="slate" aria-current="true"' in html and "GitHub Dark" not in html
    assert '<html lang="en" data-theme="huddy"' in client.get("/?theme=nope")


def test_tiles_without_data_are_calm(client: Client) -> None:
    html = client.get("/")
    for t in ("library", "backups", "minecraft", "dirlume"):
        assert f'id="tile-{t}"' in html
    assert html.count("no data yet") == 4


def test_tiles_minecraft_count_only(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    names = ["Plyr" + "Alpha", "Plyr" + "Bravo", "Plyr" + "Charlie"]
    (state / "tiles.json").write_text(json.dumps({
        "library": {"primary": {"host": "airhub", "age_s": 1800, "checksum": "9f2c1ab0e4d1"},
                    "replicas": [{"host": "alphapro", "age_s": 7300, "checksum": "9f2c1ab0e4d1", "match": True}]},
        "backups": {"last_snapshot_age_s": 5400, "check": "ok", "tool": "restic"},
        "minecraft": {"state": "up", "version": "1.21.4", "players": names, "player_names": names},
        "dirlume": {"state": "paused", "index_age_s": 90000, "pending": 0, "plan_approved": False,
                    "undo_journals": 3, "work_ssd": "mounted"}}))
    srv, c = start(state, hm)
    try:
        html = c.get("/")
        api = c.get("/api/state")
    finally:
        srv.shutdown()
        srv.server_close()
    mc = re.search(r'id="tile-minecraft".*?</section>', html, re.S)
    assert mc and ">3<" in mc.group(0) and "1.21.4" in mc.group(0) and ">up<" in mc.group(0)
    for n in names:
        assert n not in html and n not in api
    assert "Primary" in html and "AirHub" in html and "Replica \u00b7 AlphaPro" in html and "30m ago" in html
    assert "restic" in html and "paused" in html and "Plan hash approved" in html
    assert "/Volumes" not in html


def test_offline_fallback(offline_client: Client) -> None:
    status, _, body = offline_client.req("GET", "/")
    html = body.decode()
    assert status == 200
    assert '<div class="banner offline" role="status"><span class="tag">Collector offline</span>' in html
    assert "Last known never" in html
    assert html.count('<article class="card') == 5 and html.count(">No data<") == 5
    assert "\u2014 of 5 online" in html
    assert offline_client.req("GET", "/partial")[0] == 200
    api = json.loads(offline_client.get("/api/state"))
    assert api["status"] == "offline" and api["read_only"] is True


def test_offline_shows_last_known_time_in_et(tmp_path: Path) -> None:
    state = tmp_path / "s"
    state.mkdir()
    (state / "last-seen.json").write_text(json.dumps({"updated_at": "2026-11-26T01:43:00Z"}))
    srv, c = start(state)
    try:
        html = c.get("/")
    finally:
        srv.shutdown()
        srv.server_close()
    assert "Last known Nov 25, 8:43 PM ET" in html


def test_offline_after_cache_disappears_remembers_last_good(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    srv, c = start(state, hm)
    try:
        assert "Collector offline" not in c.get("/")
        (state / "fleet.json").write_text("{not json")
        html = c.get("/")
    finally:
        srv.shutdown()
        srv.server_close()
    assert "Collector offline" in html and "collector cache unreadable" in html
    assert "Last known Nov 25, 8:43 PM ET" in html


def test_stale_banner(fleet: tuple[Path, Path]) -> None:
    srv, c = start(*fleet, now=FIXED + timedelta(minutes=30))
    try:
        html = c.get("/")
    finally:
        srv.shutdown()
        srv.server_close()
    assert '<div class="banner stale"' in html and "Collector stale" in html
    assert 'class="chip ok">Healthy<' in card(html, "airhub")  # last-known values stay visible


def test_api_state_shape(client: Client) -> None:
    v = json.loads(client.get("/api/state"))
    assert v["schema"] == "ops-web-view/1" and v["version"] == "0.14.3" and v["read_only"] is True
    assert [c["id"] for c in v["cards"]] == IDS
    assert v["status"] == "live" and v["banner"] is None


def test_partial_etag(client: Client) -> None:
    s1, h1, b1 = client.req("GET", "/partial")
    assert s1 == 200 and h1["etag"]
    s2, _, b2 = client.req("GET", "/partial", headers={"If-None-Match": h1["etag"]})
    assert s2 == 304 and b2 == b""


def test_layout_validation(tmp_path: Path) -> None:
    lay = load_layout(None)
    assert [m.id for m in lay.machines] == IDS and lay.lan == ("botmachine", "mediaserver")
    assert [m.id for m in lay.machines if m.observe_only] == ["mediaserver"]
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"schema": "nope"}))
    try:
        load_layout(bad)
    except LayoutError:
        pass
    else:
        raise AssertionError("bad schema accepted")
    try:
        parse({"schema": "ops-web-layout/1", "machines": [{"id": "a", "name": "A", "glyph": "A", "link": "x"}]})
    except LayoutError:
        pass
    else:
        raise AssertionError("bad link accepted")


def test_view_is_deterministic(fleet: tuple[Path, Path]) -> None:
    app = app_for(fleet[0], fleet[1], clock=lambda: LIVE_NOW)
    assert app.view() == app.view()
