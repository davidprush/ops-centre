"""Ops Centre 0.14.4 (ops-collector 0.13.10): this Mac's own reading is on disk before any peer is asked."""

from __future__ import annotations

import json

from ops_collector.transport import Reply

ALL = ("airhub", "alphapro", "airclient", "botmachine", "mediaserver")


def _own(fleet: dict, this: str) -> dict:
    return next(h for h in fleet["hosts"] if h["id"] == this)


def test_own_card_is_published_before_the_first_peer_is_asked(state, hostmap_path, clock, ff):
    seen: list[tuple[str, str, str]] = []
    fleet_path = state / "fleet.json"

    def probe(peer: str):
        def f(command: str) -> Reply:
            doc = json.loads(fleet_path.read_text()) if fleet_path.exists() else {}
            hosts = [h for h in doc.get("hosts", []) if h["id"] == "alphapro"]
            seen.append((peer, doc.get("this_mac", ""), hosts[0]["state"] if hosts else "missing"))
            return Reply("unreachable", endpoint="wifi", detail="wifi: unreachable")
        return f

    tr = ff.FakeTransport({h: "healthy" for h in ALL})
    tr.behaviour.update({p: probe(p) for p in ALL if p != "alphapro"})
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr)
    col.source.this = "alphapro"
    col.cycle()
    assert seen, "the peers were never asked"
    assert all(this == "alphapro" and own == "ok" for _, this, own in seen)
    assert {p for p, _, _ in seen} == set(ALL) - {"alphapro"}
    final = json.loads(fleet_path.read_text())
    assert _own(final, "alphapro")["state"] == "ok" and final["this_mac"] == "alphapro"


def test_peers_failing_raise_no_error_on_this_mac_and_are_read_in_order(state, hostmap_path, clock, ff):
    order: list[str] = []

    def boom(peer: str):
        def f(command: str) -> Reply:
            order.append(peer)
            raise RuntimeError("peer exploded")
        return f

    tr = ff.FakeTransport({h: "healthy" for h in ALL})
    tr.behaviour.update({p: boom(p) for p in ("airhub", "airclient")})
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr)
    col.source.this = "alphapro"
    col.cycle()
    fleet = json.loads((state / "fleet.json").read_text())
    assert _own(fleet, "alphapro")["state"] == "ok"
    assert order and set(order) == {"airhub", "airclient"}
    assert order.index("airhub") < order.index("airclient") or order.index("airclient") < order.index("airhub")


def test_without_this_mac_the_cycle_is_one_group_as_before(state, hostmap_path, clock, ff):
    tr = ff.FakeTransport({h: "healthy" for h in ALL})
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr)
    col.cycle()
    fleet = json.loads((state / "fleet.json").read_text())
    assert "this_mac" not in fleet and all(h["state"] == "ok" for h in fleet["hosts"] if h["id"] in ALL)


def test_peers_list_limits_the_macs_read_to_this_mac_and_the_desk_peers(state, hostmap_path, clock, ff):
    tr = ff.FakeTransport({h: "healthy" for h in ALL})
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr)
    col.source.this = "airclient"
    col.source.peers = ["airhub", "alphapro"]
    assert {m["name"] for m in col.polled()} == {"airclient", "airhub", "alphapro"}
    col.cycle()
    fleet = json.loads((state / "fleet.json").read_text())
    states = {h["id"]: (h["state"], h["reason"]) for h in fleet["hosts"]}
    assert states["airclient"][0] == "ok" and states["airhub"][0] == "ok" and states["alphapro"][0] == "ok"
    assert states["botmachine"] == ("unknown", "not polled yet") and states["mediaserver"] == ("unknown", "not polled yet")


def test_real_fleet_peers_key_is_read_and_optional(tmp_path):
    from ops_collector.fleetsrc import load_fleet

    hm = tmp_path / "hostmap.json"
    hm.write_text(json.dumps({"schema": "ops-hostmap/1", "machines": [
        {"name": n, "display_name": n, "status": "active"} for n in ALL]}), encoding="utf-8")
    rf = tmp_path / "rf.toml"
    rf.write_text('schema = "ops-real-fleet/1"\nthis = "alphapro"\npeers = ["airhub", "airclient"]\n', encoding="utf-8")
    assert load_fleet(str(hm), str(rf), True).peers == ["airhub", "airclient"]
    rf.write_text('schema = "ops-real-fleet/1"\nthis = "alphapro"\n', encoding="utf-8")
    assert load_fleet(str(hm), str(rf), True).peers is None


# ---- option B (David, Dec 8 7:09 PM ET): the own-first write waits up to MASTER_GRACE_S for the peers' ssh masters (a cold start
# only), and a stop closes masters that were still being created --------------------------------------------------------
# optionB
import socket
import tempfile
import threading
import time
from pathlib import Path

from ops_collector import collector as _collector
from ops_collector.transport import SshPlan, SshTransport
from ops_core.sshtrust import Trust


def _ssh_like(ff, masters: int):
    class T(ff.FakeTransport):
        def masters_up(self) -> int:
            return masters
    return T


def _first_write_seconds(state, col) -> tuple[float, float]:
    """(seconds from the start of the cycle to the first fleet.json, seconds the whole cycle took)."""
    seen: list[float] = []
    t0 = time.monotonic()
    stop = threading.Event()

    def watch() -> None:
        while not stop.is_set() and not seen:
            if (state / "fleet.json").exists():
                seen.append(time.monotonic() - t0)
            time.sleep(0.01)

    w = threading.Thread(target=watch, daemon=True)
    w.start()
    col.cycle()
    total = time.monotonic() - t0
    stop.set()
    w.join(2)
    return (seen[0] if seen else -1.0), total


def test_hung_peers_delay_this_macs_card_by_the_grace_only(state, hostmap_path, clock, ff, monkeypatch):
    monkeypatch.setattr(_collector, "MASTER_GRACE_S", 0.6)
    monkeypatch.setattr(_collector, "PEER_BUDGET_S", 2.5)
    gate = threading.Event()

    def hung(command: str) -> Reply:
        gate.wait(10)
        return Reply("timeout", detail="no answer in time")

    tr = _ssh_like(ff, 0)({h: "healthy" for h in ALL})
    tr.behaviour.update({p: hung for p in ALL if p != "alphapro"})
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr)
    col.source.this = "alphapro"
    try:
        first, total = _first_write_seconds(state, col)
    finally:
        gate.set()
    assert 0.5 <= first <= 1.4, f"this Mac's card was written after {first:.2f} s (grace 0.6 s)"
    assert total > first + 1.0, "the peers were still being read after this Mac's card was written"
    assert _own(json.loads((state / "fleet.json").read_text()), "alphapro")["state"] == "ok"


def test_established_masters_end_the_wait_at_once(state, hostmap_path, clock, ff, monkeypatch):
    monkeypatch.setattr(_collector, "MASTER_GRACE_S", 3.0)
    gate = threading.Event()

    def slow(command: str) -> Reply:
        gate.wait(1.5)
        return Reply("unreachable", endpoint="wifi", detail="wifi: unreachable")

    tr = _ssh_like(ff, 99)({h: "healthy" for h in ALL})
    tr.behaviour.update({p: slow for p in ALL if p != "alphapro"})
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr)
    col.source.this = "alphapro"
    try:
        first, _ = _first_write_seconds(state, col)
    finally:
        gate.set()
    assert 0 <= first < 0.8, f"waited {first:.2f} s although every master was up"


def test_later_cycles_write_this_mac_first_without_waiting(state, hostmap_path, clock, ff, monkeypatch):
    monkeypatch.setattr(_collector, "MASTER_GRACE_S", 3.0)
    fleet_path = state / "fleet.json"
    order: list[bool] = []
    started = [0]

    def probe(command: str) -> Reply:
        order.append(fleet_path.exists() and fleet_path.stat().st_mtime_ns >= started[0])
        return Reply("unreachable", endpoint="wifi", detail="wifi: unreachable")

    tr = _ssh_like(ff, 0)({h: "healthy" for h in ALL})
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr)
    col.source.this = "alphapro"
    monkeypatch.setattr(_collector, "MASTER_GRACE_S", 0.05)
    col.cycle()  # the cold cycle (waits the short grace)
    monkeypatch.setattr(_collector, "MASTER_GRACE_S", 3.0)
    tr.behaviour.update({p: probe for p in ALL if p != "alphapro"})
    clock.tick(300)
    started[0] = time.time_ns()
    t0 = time.monotonic()
    col.cycle()
    assert time.monotonic() - t0 < 2.0, "a later cycle waited for the masters"
    assert order and all(order), "this Mac's reading was not written before the peers were asked in the later cycle"


def _sock(path: Path) -> socket.socket:
    s = socket.socket(socket.AF_UNIX)
    s.bind(str(path))
    return s


def test_masters_up_counts_final_sockets_and_not_ssh_temporary_names() -> None:
    d = Path(tempfile.mkdtemp(prefix="s36m-", dir="/tmp"))
    socks = []
    try:
        tr = SshTransport(SshPlan(d / "cfg", d / "kh", str(d / "k"), Trust(d / "kh", {"alphapro": "pinned"})), d)
        assert tr.masters_up() == 0
        h = "a" * 40
        socks.append(_sock(d / f"s25-{h}.Xy12AbCdEfGh3456"))  # being set up
        assert tr.masters_up() == 0
        socks.append(_sock(d / f"s25-{h}"))
        socks.append(_sock(d / f"cm-{'b' * 40}"))  # legacy: not ours
        (d / f"s25-{'c' * 40}").write_text("not a socket")
        assert tr.masters_up() == 1
    finally:
        for s in socks:
            s.close()
        import shutil
        shutil.rmtree(d, ignore_errors=True)


def test_a_stopping_transport_starts_no_new_ssh(tmp_path, monkeypatch) -> None:
    from ops_collector import transport as _t
    calls: list[list[str]] = []
    monkeypatch.setattr(_t.subprocess, "run", lambda argv, **kw: calls.append(list(argv)))
    tr = SshTransport(SshPlan(tmp_path / "cfg", tmp_path / "kh", str(tmp_path / "k"), Trust(tmp_path / "kh", {"alphapro": "pinned"})),
                      None, loopback_only=False)
    mac = {"name": "alphapro", "user": "u", "thunderbolt_address": "tb.invalid"}
    tr._closing = True
    r = tr.call(mac, "sample --json")
    assert r.status == "error" and r.detail == "stopping" and not calls
