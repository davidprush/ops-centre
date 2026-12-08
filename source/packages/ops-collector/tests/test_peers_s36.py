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
