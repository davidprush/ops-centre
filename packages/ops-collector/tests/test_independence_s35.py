"""Ops Centre 0.14.3 (ops-collector 0.13.9): every Mac collects itself; peers are optional, one at a time, bounded."""

from __future__ import annotations

import json
import threading
import time

import pytest

from ops_collector import collector as colmod
from ops_collector.transport import Reply

PEERS = ("airhub", "alphapro", "airclient", "botmachine")


def _down(kind: str):
    def f(command: str) -> Reply:
        if kind == "slow":
            time.sleep(3.0)
            return Reply("timeout", endpoint="thunderbolt", detail="no answer in time")
        return Reply(kind, endpoint="wifi", detail=f"wifi: {kind}")
    return f


def _run(state, hostmap_path, clock, ff, this: str, behaviour: dict) -> tuple[dict, object, float]:
    tr = ff.FakeTransport({h: "healthy" for h in ("airhub", "alphapro", "airclient", "botmachine", "mediaserver")})
    tr.behaviour.update(behaviour)
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr)
    col.source.this = this
    t0 = time.monotonic()
    col.cycle()
    took = time.monotonic() - t0
    return json.loads((state / "fleet.json").read_text()), tr, took


def _host(fleet: dict, hid: str) -> dict:
    return next(h for h in fleet["hosts"] if h["id"] == hid)


@pytest.mark.parametrize("peer", ["airhub", "airclient", "botmachine", "mediaserver"])
def test_each_peer_down_leaves_this_mac_ok(state, hostmap_path, clock, ff, peer):
    fleet, _, _ = _run(state, hostmap_path, clock, ff, "alphapro", {peer: _down("unreachable")})
    assert fleet["this_mac"] == "alphapro" and _host(fleet, "alphapro")["state"] == "ok"
    assert _host(fleet, peer)["state"] == "unreachable"


def test_dns_failing_is_name_unresolved_per_peer(state, hostmap_path, clock, ff):
    fleet, _, _ = _run(state, hostmap_path, clock, ff, "airclient", {p: _down("dns") for p in ("airhub", "alphapro")})
    assert _host(fleet, "airhub")["state"] == "no-dns" and _host(fleet, "alphapro")["state"] == "no-dns"
    assert _host(fleet, "airclient")["state"] == "ok"


def test_all_peers_off_and_slow_never_hold_up_this_mac(state, hostmap_path, clock, ff, monkeypatch):
    monkeypatch.setattr(colmod, "PEER_BUDGET_S", 0.5)
    beh = {p: _down("slow") for p in ("airhub", "alphapro", "botmachine", "mediaserver")}
    fleet, tr, took = _run(state, hostmap_path, clock, ff, "airclient", beh)
    assert took < 4 * 0.5 + 1.5  # each peer bounded (unbounded would be 4 Macs x 3 s)
    assert _host(fleet, "airclient")["state"] == "ok"
    for p in beh:
        assert _host(fleet, p)["state"] == "timeout"


def test_a_failed_peer_is_asked_once_per_cycle(state, hostmap_path, clock, ff):
    _, tr, _ = _run(state, hostmap_path, clock, ff, "alphapro", {"airhub": _down("unreachable")})
    assert [c for h, c in tr.calls if h == "airhub"] == ["sample --json"]
    assert {c for h, c in tr.calls if h == "alphapro"} == {"sample --json", "health --json", "models --json"}


def test_macs_are_read_one_at_a_time_this_mac_first(state, hostmap_path, clock, ff):
    seen: set[str] = set()
    lock = threading.Lock()
    peak = [0]
    live = [0]

    def slow_ok(host):
        def f(command):
            with lock:
                live[0] += 1
                peak[0] = max(peak[0], live[0])
                seen.add(host)
            time.sleep(0.2)
            with lock:
                live[0] -= 1
            return Reply("unreachable", endpoint="wifi", detail="x")
        return f
    beh = {p: slow_ok(p) for p in ("airhub", "airclient", "botmachine")}
    _, tr, _ = _run(state, hostmap_path, clock, ff, "alphapro", beh)
    assert peak[0] == 1 and seen == {"airhub", "airclient", "botmachine"}  # ssh calls strictly ordered
    assert tr.calls[0][0] == "alphapro"


def test_real_fleet_without_a_read_key_reads_only_this_mac(state, hostmap_path, clock, ff, tmp_path):
    rf = tmp_path / "real-fleet.toml"
    rf.write_text('schema = "ops-real-fleet/1"\nthis = "alphapro"\n[hosts.alphapro]\nuser = "x"\n', encoding="utf-8")
    tr = ff.FakeTransport({h: "healthy" for h in ("airhub", "alphapro", "airclient", "botmachine", "mediaserver")})
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr, loopback_only=False, real_fleet=str(rf))
    assert col.local_only is True
    col.cycle()
    assert {h for h, _ in tr.calls} == {"alphapro"}
    fleet = json.loads((state / "fleet.json").read_text())
    assert _host(fleet, "alphapro")["state"] == "ok"
    assert all(_host(fleet, p)["reason"] == "not polled yet" for p in ("airhub", "airclient"))
    alerts = json.loads((state / "alerts.json").read_text())
    assert not [a for a in alerts.get("alerts", []) if a.get("host") in ("airhub", "airclient")]


def test_real_fleet_with_a_read_key_reads_peers(state, hostmap_path, clock, ff, tmp_path):
    rf = tmp_path / "real-fleet.toml"
    key = tmp_path / "k"
    key.write_text("x")
    rf.write_text(f'schema = "ops-real-fleet/1"\nthis = "airhub"\nread_identity = "{key}"\n', encoding="utf-8")
    tr = ff.FakeTransport()
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr, loopback_only=False, real_fleet=str(rf))
    assert col.local_only is False
    col.cycle()
    assert {"airhub", "alphapro", "airclient"} <= {h for h, _ in tr.calls}
