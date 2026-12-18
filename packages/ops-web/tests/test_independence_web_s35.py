"""Ops Centre 0.14.3 (independence): the page is stale only when THIS Mac's own collector or sample is old."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from ops_web.layout import default_layout
from ops_web.state import StateReader
from ops_web.view import build_view

NOW = datetime(2026, 12, 8, 3, 0, 0, tzinfo=UTC)


def z(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def sample(host: str, t: datetime) -> dict:
    return {"schema": "ops-machine/1", "host": host, "sampled_at": z(t), "cpu_pct": 5.0, "load": [1, 1, 1],
            "ram": {"used_mb": 8000, "total_mb": 16384}, "swap_used_mb": 0, "temperature": {"state": "unknown"},
            "disks": [], "volumes": {}, "uptime_s": 3600, "power": {"source": "ac", "battery_pct": None},
            "network": {"lan": {"address": None, "link": "up"}, "thunderbolt": {"address": None, "link": "up"}},
            "models": {}, "apps": {}}


def write(state: Path, this: str, updated: datetime, own_seen: datetime | None, peers: dict[str, str]) -> None:
    state.mkdir(parents=True, exist_ok=True)
    hosts = [{"id": this, "display_name": this, "status": "active", "state": "ok" if own_seen else "timeout",
              "endpoint": "local", "checked_at": z(updated), "last_seen": z(own_seen) if own_seen else None,
              "sample": sample(this, own_seen or updated) if own_seen else None, "failures": 0, "reason": None}]
    for p, st in peers.items():
        hosts.append({"id": p, "display_name": p, "status": "active", "state": st, "endpoint": "wifi",
                      "checked_at": z(updated), "last_seen": z(updated - timedelta(hours=3)), "sample": None,
                      "failures": 3, "reason": "wifi: name does not resolve"})
    (state / "fleet.json").write_text(json.dumps({"schema": "ops-fleet/0", "collector": "0.13.9", "updated_at": z(updated),
                                                  "cadence_s": 10, "ui_open": True, "hosts": hosts,
                                                  "this_mac": this}))


def view(state: Path):
    snap = StateReader(state, None).read(NOW)
    return snap, build_view(default_layout(), snap, NOW)


ALL_PEERS = ("airhub", "alphapro", "airclient", "botmachine", "mediaserver")


@pytest.mark.parametrize("this", ["airhub", "alphapro", "airclient"])
@pytest.mark.parametrize("down", ["unreachable", "no-dns", "timeout"])
def test_all_peers_off_no_banner(tmp_path, this, down):
    write(tmp_path, this, NOW, NOW, {p: down for p in ALL_PEERS if p != this})
    snap, v = view(tmp_path)
    assert snap.status == "live" and v["banner"] is None
    own = next(c for c in v["cards"] if c["id"] == this)
    assert own["badge"] == "Healthy" and own["metrics"]
    labels = {c["id"]: c["badge"] for c in v["cards"]}
    want = {"unreachable": "Unreachable", "no-dns": "Name unresolved", "timeout": "Timeout"}[down]
    assert all(labels[p] == want for p in ALL_PEERS if p != this and p in labels)


def test_this_macs_own_sample_old_shows_the_banner(tmp_path):
    write(tmp_path, "alphapro", NOW, NOW - timedelta(minutes=10), {"airhub": "ok"})
    snap, v = view(tmp_path)
    assert snap.status == "stale" and v["banner"]["title"] == "Collector stale"
    assert "mirror" not in v["banner"]["text"] and "collector has not updated its cache" in v["banner"]["text"]


def test_local_collector_stopped_shows_the_banner(tmp_path):
    old = NOW - timedelta(minutes=10)
    write(tmp_path, "airclient", old, old, {})
    (tmp_path / "mirror.json").write_text(json.dumps({"schema": "ops-mirror/1", "source": "ssh", "ok": False,
                                                       "error": "name does not resolve"}))
    snap, v = view(tmp_path)
    assert snap.status == "stale" and v["banner"]["title"] == "Collector stale"
    assert "mirror" not in snap.reason and "AirHub" not in v["banner"]["text"]


def test_no_this_mac_keeps_the_old_rule(tmp_path):
    write(tmp_path, "alphapro", NOW, NOW - timedelta(minutes=10), {})
    d = json.loads((tmp_path / "fleet.json").read_text())
    d.pop("this_mac")
    (tmp_path / "fleet.json").write_text(json.dumps(d))
    snap, v = view(tmp_path)
    assert snap.status == "live" and v["banner"] is None
