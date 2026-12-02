"""0.13.2: Thunderbolt Bridge addresses from bridge0 (verified with the collector's strict ssh) and BotMachine's name."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ops_collector.bridge import neighbours, run, toml_set
from ops_collector.config import CollectorConfig
from ops_collector.transport import Reply


def machines(**tb: str | None) -> dict[str, Any]:
    names = ("airhub", "alphapro", "airclient", "botmachine")
    return {"schema": "ops-hostmap/1", "machines": [
        {"name": n, "display_name": n, "lan_address": f"{n}.local" if n != "botmachine" else "192.0.2.9",
         "thunderbolt_address": tb.get(n), "ssh_alias": None, "status": "active"} for n in names]}


class Probe:
    """A transport: the Mac named ``who`` answers on ``addr`` only (a pinned host key would do that)."""

    def __init__(self, who: str, addr: str, body_host: str | None = None) -> None:
        self.who, self.addr, self.body_host, self.calls = who, addr, body_host, []

    def call(self, machine: Any, command: str) -> Reply:
        self.calls.append((machine["name"], machine["thunderbolt_address"], machine.get("lan_address")))
        if machine["name"] == self.who and machine["thunderbolt_address"] == self.addr:
            return Reply("ok", json.dumps({"host": self.body_host or self.who}).encode(), "thunderbolt")
        return Reply("hostkey", b"", "thunderbolt", "host key not trusted")


def cfg_for(tmp: Path, hm: dict[str, Any]) -> CollectorConfig:
    p = tmp / "hostmap.json"
    p.write_text(json.dumps(hm))
    return CollectorConfig(hostmap=str(p), state_dir=str(tmp / "state"))


def test_airclient_gets_its_bridge_address_only_from_its_own_host_key(tmp_path: Path) -> None:
    cfg = cfg_for(tmp_path, machines(airhub="169.254.77.1", alphapro="169.254.77.2"))
    probe = Probe("airclient", "169.254.77.3")
    lines = run(cfg, probe, found=lambda: ["169.254.77.2", "169.254.77.3"])
    hm = json.loads(Path(cfg.hostmap).read_text())
    by = {m["name"]: m for m in hm["machines"]}
    assert by["airclient"]["thunderbolt_address"] == "169.254.77.3" and by["alphapro"]["thunderbolt_address"] == "169.254.77.2"
    assert not any("169.254" in x for x in lines) and any("airclient: Thunderbolt Bridge address found" in x for x in lines)
    assert all(c[2] is None for c in probe.calls)  # only the Thunderbolt endpoint was tried, with its strict trust
    assert ("airclient", "169.254.77.2", None) not in probe.calls  # a claimed address is never probed


def test_an_address_that_answers_as_another_mac_is_never_written(tmp_path: Path) -> None:
    cfg = cfg_for(tmp_path, machines(airhub="169.254.77.1", alphapro="169.254.77.2"))
    lines = run(cfg, Probe("airclient", "169.254.77.3", body_host="alphapro"), found=lambda: ["169.254.77.3"])
    by = {m["name"]: m for m in json.loads(Path(cfg.hostmap).read_text())["machines"]}
    assert by["airclient"]["thunderbolt_address"] is None
    assert any("no Thunderbolt Bridge address verified" in x for x in lines)


def test_no_neighbours_changes_nothing_and_says_so(tmp_path: Path) -> None:
    cfg = cfg_for(tmp_path, machines(airhub="169.254.77.1", alphapro="169.254.77.2"))
    before = Path(cfg.hostmap).read_text()
    lines = run(cfg, Probe("x", "y"), dry=True, found=lambda: [])
    assert Path(cfg.hostmap).read_text() == before and any("no unclaimed neighbour" in x for x in lines)


def test_botmachine_is_named_by_botmachine_local_without_printing_the_ip(tmp_path: Path) -> None:
    cfg = cfg_for(tmp_path, machines(airhub="169.254.77.1", alphapro="169.254.77.2", airclient="169.254.77.3"))
    lines = run(cfg, Probe("x", "y"), found=lambda: [])
    by = {m["name"]: m for m in json.loads(Path(cfg.hostmap).read_text())["machines"]}
    assert by["botmachine"]["lan_address"] == "botmachine.local"
    assert not any("192.0.2" in x for x in lines) and any("botmachine.local" in x for x in lines)
    again = run(cfg, Probe("x", "y"), found=lambda: [])
    assert again == ["nothing to change"]  # a name stays a name


def test_toml_set_edits_only_the_named_table() -> None:
    text = '[hosts.airclient]\nuser = "u"\n\n[hosts.botmachine]\nwifi = "192.0.2.9"\n'
    out, did = toml_set(text, "airclient", "thunderbolt", "169.254.77.3", lambda cur: cur is None)
    assert did and out.splitlines()[:3] == ['[hosts.airclient]', 'thunderbolt = "169.254.77.3"', 'user = "u"']
    again, did2 = toml_set(out, "airclient", "thunderbolt", "169.254.9.9", lambda cur: cur is None)
    assert not did2 and again == out  # an existing line is never overwritten
    out3, did3 = toml_set(text, "botmachine", "wifi", "botmachine.local", lambda cur: cur is None or cur[0].isdigit())
    assert did3 and 'wifi = "botmachine.local"' in out3 and "192.0.2.9" not in out3
    same, did4 = toml_set(text, "nobody", "wifi", "x", lambda cur: True)
    assert not did4 and same == text


def test_neighbours_reads_only_link_local_on_bridge0() -> None:
    class R:
        stdout = "? (169.254.77.2) at aa on bridge0\n? (10.0.0.4) at bb on bridge0\n? (169.254.77.2) at aa on bridge0\n"

    assert neighbours(lambda *a, **k: R()) == ["169.254.77.2"]
    assert neighbours(lambda *a, **k: (_ for _ in ()).throw(OSError())) == []


def test_the_originals_are_kept_for_undo_before_anything_is_written(tmp_path: Path) -> None:
    cfg = cfg_for(tmp_path, machines(airhub="169.254.77.1", alphapro="169.254.77.2"))
    before = Path(cfg.hostmap).read_bytes()
    run(cfg, Probe("airclient", "169.254.77.3"), found=lambda: ["169.254.77.3"], backup=tmp_path / "bk")
    assert (tmp_path / "bk" / "hostmap.json.orig").read_bytes() == before
    assert (tmp_path / "bk" / "hostmap.path").read_text().strip() == cfg.hostmap
    assert Path(cfg.hostmap).read_bytes() != before
