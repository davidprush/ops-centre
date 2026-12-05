"""0.13.11 (David's screenshots of the real Ops.app): drive states, card and strip agree on Thunderbolt, link labels
that never overlap, no Temp row without a reading, a visible launcher reason, the keys table fits, Models routes and the
300 MB swap guard, dry-run stand-ins hidden, Backups reasons, the key hint says what to do and the actions panel never
peeks 23 px over the fold."""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from ops_web import render
from ops_web.launch_actions import card_row
from ops_web.layout import default_layout
from ops_web.models_card import DEFAULT_SWAP_GUARD_MB, models_view, settings_of
from ops_web.models_card import render as render_models
from ops_web.view import KEY_HINT, TEMP_NOTE, addresses, backup_rows, drive_states, link_chip, metrics, tiles_view

STATIC = Path(render.__file__).parent / "static"
LAYOUT = default_layout()
M = {m.id: m for m in LAYOUT.machines}
LIVE = SimpleNamespace(status="live")


def _sample(**kw: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"cpu_pct": 10.0, "ram": {"used_mb": 4000, "total_mb": 16000}, "swap_used_mb": 1.56,
                            "temperature": {"state": "unknown"}, "volumes": {"work": "absent", "models": "absent"},
                            "network": {"thunderbolt": {"link": "up", "address": "tb-addr"}}}
    base.update(kw)
    return base


def test_drive_states_tell_not_mounted_from_no_data() -> None:
    airhub = M["airhub"]
    rows = drive_states(airhub, _sample())
    assert {r["state"] for r in rows} == {"not-mounted"} and all("mount table" in r["title"] for r in rows)
    assert {r["label"] for r in rows} == {"not mounted"}
    assert {r["state"] for r in drive_states(airhub, None)} == {"check-failed"}  # no sample: not checked
    assert {r["state"] for r in drive_states(airhub, _sample(volumes={}))} == {"check-failed"}
    assert {r["state"] for r in drive_states(airhub, _sample(volumes={"work": "odd", "models": "odd"}))} == {"check-failed"}
    # ops-agent 0.11.3 words: not-mounted (the table was read) and check-failed (it could not be read)
    rows = drive_states(airhub, _sample(volumes={"work": "not-mounted", "models": "check-failed"}))
    assert [r["state"] for r in rows] == ["not-mounted", "check-failed"] and "could not read" in rows[1]["title"]
    assert [r["label"] for r in rows] == ["not mounted", "check failed"]
    html = render.card({**_card(), "drives": rows})
    assert '<em class="muted">not mounted</em>' in html and '<em class="warn">check failed</em>' in html
    from ops_web.view import DRIVE_LABELS
    assert DRIVE_LABELS == {"mounted-writable": "mounted", "mounted-readonly": "read-only", "not-mounted": "not mounted",
                            "check-failed": "check failed"}
    rows = drive_states(airhub, _sample(volumes={"work": "mounted-writable", "models": "mounted-readonly"},
                                      disks=[{"volume": "Work", "free_gb": 812.4}]))
    assert [r["state"] for r in rows] == ["mounted-writable", "mounted-readonly"] and rows[0]["free"] == "812 GB free"
    assert [r["label"] for r in rows] == ["mounted", "read-only"]
    assert "absent" not in render.card({**_card(), "drives": drive_states(airhub, _sample())})


def _card(**kw: Any) -> dict[str, Any]:
    c: dict[str, Any] = {"id": "airclient", "name": "AirClient", "glyph": "A", "model": "MacBook Air", "badge": "Healthy",
                         "tone": "ok", "observe_only": False, "link": "Via TB", "link_tone": "tb",
                         "link_title": "Thunderbolt Bridge up", "state": "ok", "reason": "", "addresses": [],
                         "metrics": [], "uptime": "1d", "roles": [], "drives": [], "apps": [], "tb_peers": ["AlphaPro"]}
    c.update(kw)
    return c


def test_card_tb_row_and_chip_follow_the_link_strip_source() -> None:
    ac = M["airclient"]
    rows = addresses(ac, {"lan_address": "lan"}, _sample())
    assert rows[1] == {"label": "TB", "value": "tb-addr"}
    no_addr = _sample(network={"thunderbolt": {"link": "up"}})
    assert addresses(ac, {}, no_addr) == [{"label": "TB", "value": "link up"}]  # 0.14.0: no empty LAN row
    assert addresses(ac, {}, None) == [{"label": "TB", "value": "link not confirmed"}]
    host = {"endpoint": "wifi", "state": "ok"}  # 0.14.0: a Mac that did not answer has no path
    assert link_chip(ac, host, LIVE, tb_up=True) == ("Via TB", "tb")  # type: ignore[arg-type]
    assert link_chip(ac, host, LIVE, tb_up=False) == ("Via Wi-Fi", "wifi")  # type: ignore[arg-type]
    html = render.card(_card())
    assert 'class="linkchip tb" title="Thunderbolt Bridge up"' in html


def test_link_labels_stay_in_their_segment_and_the_note_is_its_own_line() -> None:
    v = {"links": [{"kind": "tb", "from": "airhub", "to": "alphapro", "x1": 10, "x2": 30, "state": "up",
                    "label": "TB \u00b7 AirHub \u2014 AlphaPro"},
                   {"kind": "tb", "from": "alphapro", "to": "airclient", "x1": 30, "x2": 50, "state": "up",
                    "label": "TB \u00b7 AlphaPro \u2014 AirClient"}],
         "link_note": "AirHub \u2014 AirClient via AlphaPro (Thunderbolt Bridge)", "temp_note": TEMP_NOTE}
    html = render.link_strip(v)
    assert html.count("max-width:20%") == 2
    strip, _, notes = html.partition("</div>")
    assert "link-note" not in strip and notes.count('<p class="link-note">') == 2
    css = (STATIC / "ops.css").read_text()
    assert ".link-note, .lkn { position: static;" in css and "text-overflow: ellipsis; box-sizing" in css


def test_temp_row_is_hidden_with_a_reason() -> None:
    labels = [m["label"] for m in metrics(_sample())]
    assert labels == ["CPU", "RAM", "Swap"]
    assert [m["label"] for m in metrics(None)] == ["CPU", "RAM", "Swap"]
    assert [m["label"] for m in metrics(_sample(temperature={"celsius": 51}))][-1] == "Temp"
    assert "root" in TEMP_NOTE


def test_launchers_on_other_macs_say_why_they_are_off() -> None:
    mine = card_row("alphapro", "alphapro")
    other = card_row("airhub", "alphapro")
    assert "lwhy" not in mine and " disabled" not in mine
    assert other == ""  # 0.14.0: hidden instead of dim, disabled buttons that looked broken


def test_keys_table_last_column_wraps() -> None:
    css = (STATIC / "ops.css").read_text()
    assert ".keys .kx th, .keys .kx td, .keys .kx td:first-child { white-space: normal; word-break: normal;" in css


def _models(**kw: Any) -> dict[str, Any]:
    doc = {"schema": "ops-models/1", "host": "alphapro", "ollama": {"state": "up", "models": [
        {"name": "qwen3:8b", "size_gb": 5.2, "loaded": True}]}, "lmstudio": {"state": "absent"},
        "ram": {"free_gb": 40, "total_gb": 64}, "swap_used_mb": 1.56}
    d: dict[str, Any] = {"hosts": [doc], "this_mac": "alphapro", "catalog": [{"name": "qwen3:8b", "size_gb": 5.2}]}
    d.update(kw)
    return d


def test_swap_guard_is_300_mb_when_missing_or_zero() -> None:
    assert DEFAULT_SWAP_GUARD_MB == 300.0
    assert settings_of({}).swap_guard_mb == 300.0 and settings_of({"swap_guard_mb": 0}).swap_guard_mb == 300.0
    assert settings_of({"swap_guard_mb": 512}).swap_guard_mb == 512.0
    mv = models_view(_models(), {"alphapro": "AlphaPro"}, False, {"plan": "pull", "m": "qwen3:8b", "h": "alphapro"})
    assert mv["guard"] == "300 MB" and mv["plan"]["tone"] == "ok"  # 1.56 MB of swap no longer refuses a Pull


def test_routes_show_the_default_route_when_no_app_reports_one() -> None:
    mv = models_view(_models(), {"alphapro": "AlphaPro"}, False, {})
    assert mv["default_route"] is True and mv["routes"][0]["app"] == "Any app"
    html = render_models(mv, "huddy")
    assert "Any app" in html and "default route on AlphaPro" in html and "model load guard 300 MB" in html
    mv2 = models_view(_models(routes=[{"app": "Dirlume", "model": "qwen3:8b", "from": "alphapro"}]),
                      {"alphapro": "AlphaPro"}, False, {})
    assert mv2["default_route"] is False and mv2["routes"][0]["app"] == "Dirlume"


def test_dry_run_stand_ins_hidden_unless_dry_run_display_is_on() -> None:
    machines = [{"id": "fake-airhub", "name": "fake-airhub", "stands_in_for": "airhub", "status": "ok"}]
    a = {"enabled": True, "machines": machines, "pending": None, "selected": ""}
    html = render.actions_panel(a)
    assert "fake-airhub" not in html and "mlist" not in html and "fake-* names" not in html
    shown = render.actions_panel({**a, "show_dry": True})
    assert "fake-airhub" in shown and "The fake-* names are dry-run stand-ins for your Macs." in shown


def test_backups_say_why_there_is_no_snapshot_age() -> None:
    rows = backup_rows({"tool": "Time Machine", "check": "not mounted"})
    assert rows[0] == {"k": "Last snapshot", "v": "not readable", "tone": "muted"}
    assert rows[1]["v"] == "not mounted" and "never mounts" in rows[-1]["v"]
    failed = backup_rows({"tool": "Time Machine", "check": "check failed"})
    assert failed[1] == {"k": "Check", "v": "check failed", "tone": "warn"} and "mount table" in failed[-1]["v"]
    pref = backup_rows({"tool": "Time Machine", "check": "not mounted", "last_snapshot_age_s": 7200,
                        "last_snapshot_source": "prefs"})
    assert pref[0]["v"].endswith("(TM settings)")
    assert tiles_view({"backups": {"tool": "Time Machine", "check": "ok", "last_snapshot_age_s": 60}}, {})[
        "backups"][1]["tone"] == "ok"


def test_dirlume_work_ssd_says_not_reported() -> None:
    rows = tiles_view({"dirlume": {"state": "idle", "version": "0.4.2"}}, {})["dirlume"]
    assert {"k": "Work SSD", "v": "not reported", "tone": "muted"} in rows


def test_key_hint_says_what_to_do() -> None:
    hint = KEY_HINT.format(name="BotMachine")
    assert hint.startswith("ops-read key not installed on BotMachine. To fix:")
    assert "SSHush \u203a Install on host \u203a BotMachine" in hint and "paste the install block" in hint


def test_actions_panel_never_peeks_over_the_fold() -> None:
    js = (STATIC / "ops.js").read_text()
    assert "var PEEK = 120;" in js and "a.style.marginTop" in js
    assert re.search(r"shift = \(!pin && !placed && narrow\.matches && peek > 0 && peek < PEEK\)", js)
    assert "pos === 'fixed' || pos === 'absolute'" in js


def test_keys_fingerprint_is_short_in_the_table_and_whole_in_the_tooltip() -> None:
    from ops_web.keys_card import fp_short

    fp = "SHA256:" + "A" * 20 + "Zz09+/" + "q" * 17
    short = fp_short(fp)
    assert short.startswith("SHA256:<wbr>AAAAAAAA") and short.endswith("qqqqqq") and "\u2026" in short
    assert fp_short("SHA256:short") == "SHA256:short" and fp_short("plain") == "plain"


def test_dry_run_mode_is_the_actions_fleet_flag(tmp_path: Path) -> None:
    import json

    from ops_web import cli

    ns = cli.parser().parse_args(["serve", "--actions-fleet", str(tmp_path / "fleet")])
    cli.apply_live_config(ns)
    assert cli.dry_run_mode(ns)
    live = tmp_path / "live.json"
    live.write_text(json.dumps({"schema": "ops-web-live/1", "actions_fleet": str(tmp_path / "fleet")}))
    ns = cli.parser().parse_args(["serve", "--live-config", str(live)])
    cli.apply_live_config(ns)
    assert ns.actions_fleet and not cli.dry_run_mode(ns)  # the installed app's fleet: stand-ins hidden
    cli.apply_live_config(ns)
    assert not cli.dry_run_mode(ns)  # a second pass keeps it
    ns = cli.parser().parse_args(["serve", "--live-config", str(live), "--show-dry-run"])
    cli.apply_live_config(ns)
    assert cli.dry_run_mode(ns)
