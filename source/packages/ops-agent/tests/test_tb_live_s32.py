"""ops-agent 0.11.4 (Ops Centre 0.14.1, item 13): the Thunderbolt Bridge link comes from live evidence only.

The base fixture is BotMachine's real ``/sbin/ifconfig`` (addresses and MACs replaced by documentation values):
bridge0 is UP and RUNNING with members en1 and en2, both ``status: inactive`` - exactly a Mac whose cable is out.
0.11.3 read that as link up, because an interface named bridge* existed.
"""

from __future__ import annotations

import socket
from pathlib import Path
from typing import Any

import pytest

from ops_agent import probes, sample
from ops_agent.config import AgentConfig

REAL = (Path(__file__).parent / "fixtures" / "ifconfig-botmachine-cable-out.txt").read_text()


def with_member_active(text: str, member: str = "en1") -> str:
    """The same capture with one bridge member's cable in (its own status line flips to active)."""
    out, cur = [], ""
    for line in text.splitlines():
        if line and not line[0].isspace():
            cur = line.split(":", 1)[0]
        if cur == member and line.strip() == "status: inactive":
            line = line.replace("inactive", "active")
        out.append(line)
    return "\n".join(out) + "\n"


def with_bridge_address(text: str) -> str:
    """bridge0 keeps its self-assigned address after the cable is out."""
    return text.replace("\tmember: en1 ", "\tinet 169.254.77.1 netmask 0xffff0000 broadcast 169.254.255.255\n\tmember: en1 ", 1)


ARP_PEER = "? (169.254.77.2) at 2:0:0:0:0:2 on bridge0 ifscope [bridge]\n"
ARP_SELF = "? (169.254.77.1) at 2:0:0:0:0:1 on bridge0 ifscope permanent [bridge]\n"
ARP_INCOMPLETE = "? (169.254.77.3) at (incomplete) on bridge0 ifscope [bridge]\n"


def test_the_real_capture_parses() -> None:
    ifs = probes.parse_ifconfig(REAL)
    assert ifs["bridge0"]["members"] == ["en1", "en2"]
    assert ifs["en1"]["status"] == ifs["en2"]["status"] == "inactive"


def test_cable_pull_reads_down() -> None:
    """The real BotMachine capture: bridge0 exists, no member active -> down (0.11.3 said up)."""
    assert probes.bridge_link_from(REAL, "", lambda a: True) == "down"


def test_bridge_address_surviving_with_the_link_down_reads_down() -> None:
    text = with_bridge_address(REAL)
    assert "inet 169.254.77.1" in text
    assert probes.bridge_link_from(text, ARP_PEER, lambda a: True) == "down"


def test_cable_in_and_the_peer_answering_reads_up() -> None:
    seen: list[list[str]] = []
    assert probes.bridge_link_from(with_member_active(REAL), ARP_PEER + ARP_SELF,
                                   lambda a: seen.append(a) or True, own="169.254.77.1") == "up"
    assert seen == [["169.254.77.2"]]  # own and incomplete entries are never probed


def test_peer_timing_out_reads_down() -> None:
    assert probes.bridge_link_from(with_member_active(REAL), ARP_PEER, lambda a: False) == "down"


def test_fresh_cable_with_no_neighbour_yet_reads_up_and_cable_back_in_returns_up() -> None:
    assert probes.bridge_link_from(with_member_active(REAL, "en2"), ARP_INCOMPLETE, lambda a: False) == "up"


def test_no_bridge_reads_down_and_a_failed_ifconfig_reads_unknown() -> None:
    assert probes.bridge_link_from("en0: flags=8863<UP> mtu 1500\n\tstatus: active\n", "", lambda a: True) == "down"
    assert probes.bridge_link_from(None, None) == "unknown"


def test_peer_answers_counts_a_refusal_and_not_a_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    def refused(addr: Any, timeout: float = 0) -> Any:
        raise ConnectionRefusedError

    def silent(addr: Any, timeout: float = 0) -> Any:
        raise TimeoutError

    monkeypatch.setattr(socket, "create_connection", refused)
    assert probes.peer_answers(["169.254.77.2"]) is True
    monkeypatch.setattr(socket, "create_connection", silent)
    assert probes.peer_answers(["169.254.77.2", "169.254.77.3"]) is False


def test_live_probe_on_the_real_commands(monkeypatch: pytest.MonkeyPatch) -> None:
    """bridge_link() reads /sbin/ifconfig, and arp only when a member is active."""
    calls: list[list[str]] = []

    def run(argv: list[str], timeout: float = 1.0) -> str | None:
        calls.append(argv)
        return REAL if argv[0] == "/sbin/ifconfig" else ""

    monkeypatch.setattr(probes, "run", run)
    assert probes.bridge_link() == "down" and calls == [["/sbin/ifconfig"]]


def test_sample_reports_no_address_and_link_down_with_the_cable_out(monkeypatch: pytest.MonkeyPatch) -> None:
    """The sample's network.thunderbolt in ``auto`` (every install): neither the configured address nor bridge0's
    survives a dead link. The explicit ``docked`` override still forces up, as accepted in 0.14.0."""
    monkeypatch.setattr(probes, "bridge_link", lambda: "down")
    monkeypatch.setattr(probes, "bridge_address", lambda: "169.254.77.1")
    cfg = AgentConfig()
    cfg.thunderbolt_address = "198.51.100.10"
    assert cfg.link == "auto"
    assert sample.thunderbolt_link(cfg, {"bridge0", "en0"}) == "down"
    assert sample.tb_address(cfg, {"bridge0", "en0"}) is None
    cfg.link = "docked"
    assert sample.thunderbolt_link(cfg, {"bridge0", "en0"}) == "up"
    assert sample.tb_address(cfg, {"bridge0", "en0"}) == "198.51.100.10"
    monkeypatch.setattr(probes, "bridge_link", lambda: "up")
    cfg = AgentConfig()
    assert sample.thunderbolt_link(cfg, {"bridge0"}) == "up" and sample.tb_address(cfg, {"bridge0"}) == "169.254.77.1"
    cfg.link = "undocked"
    assert sample.thunderbolt_link(cfg, {"bridge0"}) == "down"
    assert sample.thunderbolt_link(AgentConfig(), {"en0"}) == "down"


def test_fixture_has_no_real_addresses() -> None:
    import re

    for ip in re.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", REAL):
        assert ip.startswith("192.0.2.") or ip == "127.0.0.1", "fixture must carry documentation addresses only"
    assert set(re.findall(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}", REAL)) <= {"02:00:00:00:00:00"}
