"""ops-collector 0.1.0 with an in-process fake transport: cadence, state files, the fake-fleet matrix, alerts, acks,
observe-only refusals and the loopback guard."""

from __future__ import annotations

import json
import os
import stat
import subprocess
from importlib.metadata import version

import pytest

import fakefleet
import ops_collector
from ops_collector.alerts import AlertBook
from ops_collector.cadence import Cadence, machine_interval
from ops_collector.collector import Refused
from ops_collector.config import load_config
from ops_collector.notify import RecordingNotifier
from ops_collector.store import append_capped, write_json
from ops_collector.transport import SshTransport, endpoints


def files_text(state) -> str:
    return "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in state.rglob("*") if p.is_file())


def test_version():
    assert ops_collector.__version__ == "0.13.13" == version("ops-collector")


def test_cadence_10_60_and_5_minutes(clock):
    assert machine_interval(True) == 10 and machine_interval(False) == 60
    c = Cadence(status_enabled=True)
    t0 = clock()
    assert set(c.due(t0, ui_open=True)) == {"machine", "health", "status"}
    for task in ("machine", "health", "status"):
        c.mark(task, t0)
    assert c.due(t0 + 9, True) == [] and c.due(t0 + 10, True) == ["machine"]
    assert c.due(t0 + 59, False) == [] and c.due(t0 + 60, False) == ["machine"]
    assert set(c.due(t0 + 300, False)) == {"machine", "health", "status"}
    assert c.next_wake(t0 + 4, True) == pytest.approx(6)
    assert "status" not in Cadence(status_enabled=False).due(t0, True)


def test_collector_cadence_follows_the_ui_heartbeat(state, hostmap_path, clock, ff):
    tr = ff.FakeTransport()
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr)
    assert set(col.cycle()) == {"machine", "health"}
    clock.tick(10)
    assert col.cycle() == []  # no window open: next sample at 60 s
    (state / "ui-open").touch()
    os.utime(state / "ui-open", (clock(), clock()))
    assert col.cycle() == ["machine"]
    assert json.loads((state / "fleet.json").read_text())["cadence_s"] == 10
    clock.tick(300)
    assert set(col.cycle()) == {"machine", "health"}


def test_atomic_0600_writes_and_history_cap(tmp_path):
    p = tmp_path / "s" / "fleet.json"
    write_json(p, {"a": 1})
    assert stat.S_IMODE(p.stat().st_mode) == 0o600 and stat.S_IMODE(p.parent.stat().st_mode) == 0o700
    assert not [x for x in p.parent.iterdir() if x.name.startswith(".")]  # no temp files left behind
    h = tmp_path / "s" / "history.jsonl"
    for i in range(3000):
        append_capped(h, {"i": i, "pad": "x" * 100}, 64 * 1024)
    assert h.stat().st_size <= 64 * 1024 and stat.S_IMODE(h.stat().st_mode) == 0o600
    lines = h.read_text().splitlines()
    assert json.loads(lines[-1])["i"] == 2999 and all(json.loads(x) for x in lines)


def test_fake_fleet_matrix_and_scrubbing(state, hostmap_path, clock, ff):
    col = ff.make_collector(str(state), hostmap_path, clock)
    col.cycle()
    fleet = json.loads((state / "fleet.json").read_text())
    by = {h["id"]: h for h in fleet["hosts"]}
    assert by["airhub"]["state"] == "ok" and by["airhub"]["endpoint"] == "thunderbolt"
    assert by["alphapro"]["state"] == "timeout" and by["alphapro"]["sample"] is None
    assert by["airclient"]["state"] == "unknown" and by["airclient"]["reason"] == "invalid-health"
    assert by["airclient"]["sample"] is None
    assert by["botmachine"]["state"] == "undocked" and by["botmachine"]["endpoint"] == "wifi"
    assert by["mediaserver"]["state"] == "ok" and by["mediaserver"]["status"] == "observe-only"
    health = json.loads((state / "health.json").read_text())["hosts"]
    assert health["alphapro"]["state"] == "timeout"
    assert health["airclient"]["apps"][0]["summary"] == "invalid-health"
    assert by["botmachine"]["apps"]["warn"] == 1 and by["airhub"]["apps"]["ok"] == 2
    text = files_text(state)
    assert fakefleet.planted_secret() not in text and "<<" not in text
    for p in state.rglob("*"):
        if p.is_file():
            assert stat.S_IMODE(p.stat().st_mode) == 0o600, p.name


def test_missing_status_file_is_unknown(state, hostmap_path, clock, ff, tmp_path):
    col = ff.make_collector(str(state), hostmap_path, clock, status_file=str(tmp_path / "grokbot-status.json"))
    assert "status" in col.cycle()
    assert json.loads((state / "fleet.json").read_text())["grokbot"]["state"] == "unknown"


def test_alert_rules_dedupe_et_and_notifier(state, hostmap_path, clock, ff, tmp_path):
    tr = ff.FakeTransport()
    note = RecordingNotifier()
    usage = tmp_path / "usage.json"
    usage.write_text(json.dumps({"weekly_pct": 87.0}))
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr, notifier=note, usage_file=str(usage))
    tr.samples["airhub"] = ff.fake_sample("airhub", swap=1126.4, ram_used=15500)  # 0.13.8: amber from 1 GB
    col.cycle()
    keys = {a["key"]: a for a in json.loads((state / "alerts.json").read_text())["alerts"]}
    assert keys["swap:airhub"]["level"] == "warn" and "ram:airhub" not in keys  # RAM needs 2 minutes
    assert keys["usage"]["level"] == "warn" and "87.0%" in keys["usage"]["text"]
    assert keys["health:botmachine:sample-index:warn"]["level"] == "warn"
    assert keys["health:alphapro:timeout"]["rule"] == "health-timeout"
    assert keys["health:airclient:unknown:invalid"]["rule"] == "health-invalid"
    assert keys["swap:airhub"]["first_seen_et"].endswith(" ET")
    first = keys["swap:airhub"]["first_seen"]
    clock.tick(60)
    col.cycle()
    clock.tick(60)
    tr.samples["airhub"] = ff.fake_sample("airhub", swap=4300, ram_used=15500, tb="down")  # red from 4 GB
    tr.behaviour["mediaserver"] = "silent"
    usage.write_text(json.dumps({"weekly_pct": 90.0}))
    col.cycle()
    clock.tick(60)
    col.cycle()
    alerts = json.loads((state / "alerts.json").read_text())["alerts"]
    keys = {a["key"]: a for a in alerts}
    assert len(alerts) == len(keys)  # de-duplicated
    assert keys["swap:airhub"]["level"] == "red" and keys["swap:airhub"]["first_seen"] == first
    assert keys["ram:airhub"]["rule"] == "ram"
    assert "undocked" in keys["link:airhub"]["text"]
    assert keys["silent:mediaserver"]["rule"] == "silent"
    assert keys["usage"]["level"] == "red"
    assert {t for t, _ in note.sent} == {"Ops Centre"} and len(note.sent) == 2  # red only: swap stop + usage hard
    assert all(body.endswith(" ET") for _, body in note.sent)


def test_usage_thresholds_follow_config_not_70_72(clock):
    b = AlertBook()
    b.usage(72.0, 87, 90, clock())
    assert "usage" not in b.active
    b.usage(80.0, 75, 80, clock())
    assert b.active["usage"].level == "red"


def test_acknowledge_via_acks_file(state, hostmap_path, clock, ff):
    tr = ff.FakeTransport()
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr)
    col.cycle()
    write_json(state / "acks.json", ["health:alphapro:timeout"])
    clock.tick(60)
    col.cycle()
    keys = {a["key"]: a for a in json.loads((state / "alerts.json").read_text())["alerts"]}
    assert keys["health:alphapro:timeout"]["acked"] is True
    assert keys["health:botmachine:sample-index:warn"]["acked"] is False


def test_notifications_off(state, hostmap_path, clock, ff, tmp_path):
    usage = tmp_path / "u.json"
    usage.write_text(json.dumps({"weekly_pct": 95}))
    note = RecordingNotifier()
    col = ff.make_collector(str(state), hostmap_path, clock, notifier=note, usage_file=str(usage))
    col.cfg.notify = False
    col.cycle()
    assert note.sent == []


def test_observe_only_and_read_only_refusals(state, hostmap_path, clock, ff):
    col = ff.make_collector(str(state), hostmap_path, clock)
    with pytest.raises(Refused, match="observe-only"):
        col.request_action("mediaserver", "drop")
    with pytest.raises(Refused, match="read-only"):
        col.request_action("airhub", "move")


def test_endpoint_order_and_loopback_guard(tmp_path):
    m = {"name": "airhub", "thunderbolt_address": "tb.host-a.example.test", "lan_address": "host-a.example.test",
         "ssh_alias": None}
    assert endpoints(m) == [("thunderbolt", "tb.host-a.example.test"), ("wifi", "host-a.example.test")]
    cfg = tmp_path / "ssh_config"
    cfg.write_text("Host tb.host-a.example.test host-a.example.test\n  HostName 192.0.2.7\n  Port 9\n")
    from ops_collector.transport import SshPlan
    from ops_core.sshtrust import Trust

    trust = Trust(tmp_path / "kh", {"airhub": "pinned"})
    tr = SshTransport(SshPlan(cfg, tmp_path / "kh", str(tmp_path / "ops-read"), trust), tmp_path / "cm", 1, 2,
                      loopback_only=True)
    reply = tr.call(m, "sample --json")
    assert reply.status == "refused" and reply.detail == "not loopback"
    argv = tr.base("airhub")
    assert "ControlMaster=auto" in argv and "BatchMode=yes" in argv and "ClearAllForwardings=yes" in argv


def test_config_keys_and_sources(tmp_path):
    p = tmp_path / "collector.toml"
    p.write_text("usage_warn_pct = 85\nnotify = false\n")
    cfg = load_config(p)
    assert cfg.usage_warn_pct == 85 and cfg.notify is False and cfg.usage_hard_pct == 90
    assert cfg.sources["usage_warn_pct"] == "collector.toml" and cfg.sources["state_dir"] == "default"
    p.write_text("usage_warn_pct = 95\n")
    with pytest.raises(ValueError):
        load_config(p)
    p.write_text("listen_port = 8090\n")
    with pytest.raises(ValueError, match="unknown key"):
        load_config(p)


def test_cli_version_and_import_inert():
    import sys
    from pathlib import Path

    exe = Path(sys.executable).parent / "ops-collector"
    assert subprocess.run([str(exe), "--version"], capture_output=True, text=True, check=True).stdout.strip() == "0.13.13"
    code = ("import sys\nbad=[]\nsys.addaudithook(lambda e,a: bad.append(e) if e in ('socket.bind','socket.connect',"
            "'subprocess.Popen','_thread.start_new_thread') else None)\n"
            "import ops_collector, ops_collector.collector, ops_collector.cli\nprint(bad)")
    assert subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip() == "[]"
