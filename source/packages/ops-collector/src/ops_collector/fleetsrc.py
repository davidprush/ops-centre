"""S25 (0.12.0): the collector's fleet source.

With ``--real-fleet`` the collector reads David's local ``real-fleet.toml`` (schema ``ops-real-fleet/1``): ``this``
(the engine Mac, polled locally with no ssh), ``read_identity`` (the only key the collector offers) and, per Mac,
``user``, ``thunderbolt`` / ``wifi`` (and optional ``alias``) endpoint names with optional ports. The host map still
supplies display names and the observe-only / removed status, and Macs real-fleet.toml does not list (BotMachine,
MediaServer). Without ``--real-fleet`` the host map alone is the source (the loopback demo and tests).

0.13.6 (Ops Centre 0.13.7): a ``no_thunderbolt`` pair (AirClient and AirHub: no cable between them) no longer drops
the Thunderbolt endpoint. AlphaPro's Thunderbolt Bridge joins its two cables into one link, so AirHub reaches AirClient
over Thunderbolt through AlphaPro. The Thunderbolt address is tried first (``tb_bridged`` marks the pair) and Wi-Fi is
the fallback, used only when that path fails (the cables are disconnected).

Ops Centre 0.14.0 (ops-collector 0.13.8): BotMachine's ops-read lines live in the ``grokbot`` account (the ops-read
installer puts them there; the forced command runs ``/Users/grokbot/.local/bin/ops-agent read-only``). real-fleet.toml
never listed BotMachine, so the collector logged in as the local user, was refused, and kept the card on "Key not
installed". In real-fleet mode BotMachine is now always read as ``grokbot`` at ``botmachine.local`` (unless
real-fleet.toml names another endpoint for it); a different user there is overridden and noted in the log.


Ops Centre 0.14.4 (ops-collector 0.13.10): an optional ``peers = ["airhub", ...]`` list in real-fleet.toml limits the
Macs read to this Mac and those peers (the desk Macs); the others stay "not polled yet" and raise no alerts.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ops_core.hostmap import load_hostmap

REAL_FLEET_SCHEMA = "ops-real-fleet/1"
OPS_READ_ACCOUNT = {"botmachine": "grokbot"}  # the account whose authorized_keys holds the ops-read lines
DEFAULT_LAN = {"botmachine": "botmachine.local"}


@dataclass
class FleetSource:
    machines: list[dict[str, Any]]
    this: str = ""
    read_identity: str = ""
    origin: str = "hostmap"
    notes: list[str] = field(default_factory=list)
    peers: list[str] | None = None  # 0.13.10: when set, only this Mac and these Macs are read


def _port(h: dict[str, Any], kind: str) -> int | None:
    v = h.get(f"{kind}_port") or h.get("port")
    return int(v) if isinstance(v, int) and not isinstance(v, bool) and 0 < v < 65536 else None


def load_fleet(hostmap: str, real_fleet: str, use_real: bool) -> FleetSource:
    hm = load_hostmap(hostmap) if hostmap else {"machines": []}
    machines = [dict(m) for m in hm["machines"] if m.get("status") != "removed"]
    if not use_real:
        return FleetSource(machines)
    p = Path(real_fleet).expanduser() if real_fleet else None
    if p is None or not p.is_file():
        return FleetSource(machines, notes=["real-fleet.toml not found: host map only"])
    data = tomllib.loads(p.read_text(encoding="utf-8"))
    if data.get("schema") != REAL_FLEET_SCHEMA:
        raise ValueError(f"{p.name} is not {REAL_FLEET_SCHEMA}")
    hosts = data.get("hosts") or {}
    if not isinstance(hosts, dict):
        raise ValueError(f"{p.name}: [hosts] must be a table")
    this = str(data.get("this") or "")
    pr = data.get("peers")
    peers = [str(x) for x in pr] if isinstance(pr, list) else None
    rid = str(Path(str(data["read_identity"])).expanduser()) if data.get("read_identity") else ""
    pairs = {frozenset(x) for x in data.get("no_thunderbolt") or [] if isinstance(x, list) and len(x) == 2}
    by = {m["name"]: m for m in machines}
    for name, h in hosts.items():
        if not isinstance(h, dict):
            continue
        m = by.get(name)
        if m is None:
            m = {"name": name, "display_name": name, "status": "active", "link": "unknown"}
            machines.append(m)
            by[name] = m
        tb = h.get("thunderbolt")
        if tb:
            m["thunderbolt_address"] = str(tb)
        if frozenset((this, name)) in pairs:  # 0.13.6: through the hub's bridge, Wi-Fi only as the fallback
            m["tb_bridged"] = True
        if h.get("wifi"):
            m["lan_address"] = str(h["wifi"])
        if h.get("alias"):
            m["ssh_alias"] = str(h["alias"])
        m["user"] = str(h.get("user") or "")
        m["ports"] = {"thunderbolt": _port(h, "thunderbolt"), "wifi": _port(h, "wifi"), "alias": _port(h, "alias")}
        m["real_fleet"] = True
    notes: list[str] = []
    for m in machines:
        acct = OPS_READ_ACCOUNT.get(str(m.get("name")))
        if acct is None or m.get("status") == "removed":
            continue
        if m.get("user") and m["user"] != acct:
            notes.append(f"{m['name']}: read with its ops-read account (real-fleet.toml named another user)")
        m["user"] = acct
        if not m.get("lan_address") and not m.get("thunderbolt_address"):
            m["lan_address"] = DEFAULT_LAN[str(m["name"])]
        m.setdefault("ports", {"thunderbolt": None, "wifi": None, "alias": None})
        m["real_fleet"] = True
    return FleetSource(machines, this, rid, "real-fleet.toml", notes, peers)
