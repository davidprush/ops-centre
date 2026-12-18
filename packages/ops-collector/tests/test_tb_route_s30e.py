"""0.13.6 (Ops Centre 0.13.7): the Thunderbolt route through a hub's bridge (AirHub -> AirClient through AlphaPro).

A ``no_thunderbolt`` pair keeps its Thunderbolt endpoint (tried first, Wi-Fi as the fallback), and the bridge step
tries the address each Mac's own agent reported (``network.thunderbolt.address``) before the bridge0 neighbours.
No output line ever holds an address."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ops_collector.bridge import reported, run
from ops_collector.config import CollectorConfig
from ops_collector.fleetsrc import load_fleet
from ops_collector.transport import Reply, endpoints

REAL = """schema = "ops-real-fleet/1"
this = "airhub"
read_identity = "~/.ssh/ops-read"
no_thunderbolt = [["airclient", "airhub"]]

[hosts.airclient]
user = "david"
thunderbolt = "169.254.40.7"
wifi = "airclient.local"
"""


def _hm(tmp: Path) -> Path:
    p = tmp / "hostmap.json"
    p.write_text(json.dumps({"schema": "ops-hostmap/1", "machines": [
        {"name": n, "display_name": n, "lan_address": f"{n}.local", "thunderbolt_address": None, "ssh_alias": None,
         "status": "active"} for n in ("airhub", "alphapro", "airclient")]}))
    return p


def test_no_thunderbolt_pair_tries_thunderbolt_first_then_wifi(tmp_path: Path) -> None:
    (tmp_path / "real-fleet.toml").write_text(REAL)
    src = load_fleet(str(_hm(tmp_path)), str(tmp_path / "real-fleet.toml"), True)
    ac = next(m for m in src.machines if m["name"] == "airclient")
    assert ac["tb_bridged"] is True
    assert [k for k, _ in endpoints(ac)] == ["thunderbolt", "wifi"]


def test_reported_reads_each_macs_own_bridge_address(tmp_path: Path) -> None:
    st = tmp_path / "state"
    st.mkdir()
    (st / "fleet.json").write_text(json.dumps({"hosts": [
        {"id": "airclient", "sample": {"network": {"thunderbolt": {"address": "169.254.40.7", "link": "up"}}}},
        {"id": "alphapro", "sample": {"network": {"thunderbolt": {"address": None, "link": "up"}}}},
        {"id": "x", "sample": {"network": {"thunderbolt": {"address": "not-an-ip"}}}}]}))
    assert reported(st) == {"airclient": "169.254.40.7"}
    assert reported(tmp_path / "nothing") == {}


class _Probe:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    def call(self, machine: Any, command: str) -> Reply:
        self.calls.append((machine["name"], machine["thunderbolt_address"]))
        if machine["name"] == "airclient" and machine["thunderbolt_address"] == "169.254.40.7":
            return Reply("ok", json.dumps({"host": "airclient"}).encode(), "thunderbolt")
        return Reply("hostkey", b"", "thunderbolt", "host key not trusted")


def test_bridge_uses_the_self_reported_address_without_an_arp_neighbour(tmp_path: Path) -> None:
    cfg = CollectorConfig(hostmap=str(_hm(tmp_path)), state_dir=str(tmp_path / "state"))
    probe = _Probe()
    lines = run(cfg, probe, found=lambda: [], self_reported=lambda: {"airclient": "169.254.40.7"})
    by = {m["name"]: m for m in json.loads(Path(cfg.hostmap).read_text())["machines"]}
    assert by["airclient"]["thunderbolt_address"] == "169.254.40.7"
    assert probe.calls[0] == ("airclient", "169.254.40.7")
    assert not any("169.254" in x for x in lines) and not any("no unclaimed neighbour" in x for x in lines)
