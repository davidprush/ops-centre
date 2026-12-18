"""ops-agent 0.5.0 (S15): rename, change-IP, merge, remove and add on the dry-run fake fleet, each previewed, typed-
approved, executed and journalled (0600, scrubbed), plus the admin paste blocks they emit. Deterministic clocks only.
"""

from __future__ import annotations

import json
import shutil
import stat
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from ops_agent.machineact import LAN_NOTE, MachineActions, block
from ops_agent.relocfleet import FakeFleet, make_fleet
from ops_core.actions import ActionExpired, ActionRefused, action_plan_errors
from ops_core.relocate import FleetLock, LockHeld
from ops_core.scrub import scan

T0 = datetime(2026, 11, 28, 5, 0, tzinfo=UTC)
PLANTED = {".env": "API" + "_KEY=" + "Lv7Qe2" * 4 + "\n", "keys/server.key": "-----BEGIN " + "PRIVATE KEY-----\n"}


class Clock:
    def __init__(self) -> None:
        self.now = T0

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def env(tmp_path: Path):
    fleet = make_fleet(tmp_path / "fleet", files=3, planted=PLANTED)
    clock = Clock()
    answers = {"ping": True, "ssh": True}
    ma = MachineActions(fleet, clock=clock, probe=lambda a, p: dict(answers))
    return fleet, clock, ma, answers


def _run(ma: MachineActions, kind: str, machine: str, payload: dict | None = None):
    p = ma.plan(kind, machine, payload or {})
    assert action_plan_errors(p) == [], p
    a = ma.approve(p, p["approval_phrase"])
    return p, ma.execute(p, a)


def _journal(fleet: FakeFleet) -> list[dict]:
    path = fleet.journal_dir / "relocate.jsonl"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    text = path.read_text(encoding="utf-8")
    assert not scan(text) and "Lv7Qe2Lv7Qe2" not in text and "PRIVATE KEY" not in text
    return [json.loads(x) for x in text.splitlines()]


def _actions(fleet: FakeFleet, kind: str) -> list[str]:
    return [r["status"] for r in _journal(fleet) if r["kind"] == "action" and (r.get("extra") or {}).get("action") == kind]


def test_rename_preview_approve_execute_alias_7_days(env) -> None:
    fleet, clock, ma, _ = env
    p, r = _run(ma, "rename", "fake-airclient", {"new_name": "AirClient2"})
    assert any("7 days" in x for x in p["preview"]) and p["paste_blocks"][0]["id"] == "rename"
    assert r.status == "done"
    h = fleet._load()["hosts"]["fake-airclient"]
    assert h["display_name"] == "AirClient2"
    ss = json.loads((fleet.root / "sshush-fleet.json").read_text())["hosts"]["fake-airclient"]
    assert ss["hostname"] == "airclient2.local" and "fake-airclient.local" in ss["aliases"]
    assert "airclient2.local " in (fleet.root / "known_hosts").read_text()
    assert json.loads((fleet.root / "hostmap.json").read_text())["hosts"]["fake-airclient"]["display_name"] == "AirClient2"
    assert ma.alias_active("fake-airclient", "fake-airclient.local", T0 + timedelta(days=6, hours=23))
    assert not ma.alias_active("fake-airclient", "fake-airclient.local", T0 + timedelta(days=7, seconds=1))
    assert _actions(fleet, "rename") == ["planned", "done"]


def test_change_ip_tests_before_switching_and_keeps_fallback_24h(env) -> None:
    fleet, clock, ma, answers = env
    answers["ssh"] = False
    p, r = _run(ma, "change-ip", "fake-alphapro", {"address": "127.0.0.2", "iface": "thunderbolt"})
    assert r.status == "failed" and fleet._load()["hosts"]["fake-alphapro"]["address"] == "127.0.0.1"
    assert p["paste_blocks"][0]["id"] == "change-ip-thunderbolt"
    assert 'networksetup -setmanual "Thunderbolt Bridge" 127.0.0.2' in p["paste_blocks"][0]["text"]
    answers["ssh"] = True
    _, r = _run(ma, "change-ip", "fake-alphapro", {"address": "127.0.0.2", "iface": "thunderbolt"})
    assert r.status == "done"
    h = fleet._load()["hosts"]["fake-alphapro"]
    assert h["address"] == "127.0.0.2" and h["address_fallback"]["address"] == "127.0.0.1"
    clock.now = T0 + timedelta(hours=23)
    assert ma.record_answer("fake-alphapro", True) == "kept"
    clock.now = T0 + timedelta(hours=23, minutes=30)
    assert ma.record_answer("fake-alphapro", False) == "kept"  # a miss restarts the 24 h window
    clock.now = T0 + timedelta(hours=47)
    assert ma.record_answer("fake-alphapro", True) == "kept"
    clock.now = T0 + timedelta(hours=47, minutes=31)
    assert ma.record_answer("fake-alphapro", True) == "retired"
    assert "address_fallback" not in fleet._load()["hosts"]["fake-alphapro"]
    assert _actions(fleet, "change-ip") == ["planned", "failed", "planned", "done"]


def test_lan_change_is_a_documented_router_step_not_a_write(env) -> None:
    _, _, ma, _ = env
    p = ma.plan("change-ip", "fake-alphapro", {"address": "127.0.0.3", "iface": "lan"})
    assert LAN_NOTE in p["preview"] and p["paste_blocks"] == []


def test_change_ip_refuses_non_loopback_on_the_fake_fleet(env) -> None:
    _, _, ma, _ = env
    with pytest.raises(ActionRefused):
        ma.plan("change-ip", "fake-alphapro", {"address": "192.0.2.10", "iface": "lan"})


def test_merge_checks_resources_lists_pinned_and_pauses_on_failure(env) -> None:
    fleet, _, ma, _ = env
    p = ma.plan("merge", "fake-airhub", {"into": "fake-alphapro"})
    ids = {c["id"]: c for c in p["checks"]}
    assert ids["combined-disk"]["ok"] and ids["combined-ram"]["ok"]
    assert p["payload"]["pinned"] == ["wiki-library"] and "wiki-library" not in p["payload"]["roles"]
    assert p["payload"]["roles"] == ["chat-server", "feed-server", "notes-server"]
    fleet.inject(5, "fail", role="feed-server")
    a = ma.approve(p, p["approval_phrase"])
    r = ma.execute(p, a)
    assert r.status == "paused"
    by = {x["role"]: x["status"] for x in r.batch["results"]}
    assert by == {"chat-server": "moved", "feed-server": "rolled-back", "notes-server": "paused"}
    pl = fleet._load()["placements"]
    assert pl["feed-server"] == "fake-airhub" and pl["notes-server"] == "fake-airhub"
    assert pl["wiki-library"] == "fake-airhub" and pl["chat-server"] == "fake-alphapro"
    assert _actions(fleet, "merge")[-1] == "paused"


def test_merge_combined_ram_check_fails_when_target_is_small(env) -> None:
    fleet, _, ma, _ = env
    fleet.set_fact("fake-alphapro", "ram_free_gb", 3)
    p = ma.plan("merge", "fake-airhub", {"into": "fake-alphapro"})
    assert not {c["id"]: c for c in p["checks"]}["combined-ram"]["ok"] and not p["ok"]
    with pytest.raises(ActionRefused):
        ma.approve(p, p["approval_phrase"])


def test_remove_refuses_while_roles_remain_then_removes(env) -> None:
    fleet, _, ma, _ = env
    with pytest.raises(ActionRefused, match="move or stop them first"):
        ma.plan("remove", "fake-airhub")
    p, r = _run(ma, "remove", "fake-airclient")
    assert p["approval_phrase"].startswith("APPROVE REMOVE fake-airclient ")
    assert p["paste_blocks"][0]["id"] == "sshush-authkeys"
    h = fleet._load()["hosts"]["fake-airclient"]
    assert r.status == "done" and h["status"] == "removed" and h["polling"] is False and "facts" in h


def test_add_stays_observe_only_until_first_good_sample(env) -> None:
    fleet, _, ma, _ = env
    p, r = _run(ma, "add", "fake-newmac", {"address": "127.0.0.1"})
    assert [b["id"] for b in p["paste_blocks"]] == ["sshush-onboard", "add-agent"]
    assert fleet._load()["hosts"]["fake-newmac"]["status"] == "observe-only"
    assert ma.record_sample("fake-newmac", False) == "observe-only"
    assert ma.record_sample("fake-newmac", True) == "active"
    _run(ma, "add", "fake-media2", {"address": "127.0.0.1", "stands_in_for": "mediaserver"})
    assert ma.record_sample("fake-media2", True) == "observe-only"  # Decision 17


def test_approval_expires_when_the_machine_changes(env) -> None:
    fleet, clock, ma, _ = env
    p = ma.plan("rename", "fake-airclient", {"new_name": "Ac3"})
    a = ma.approve(p, p["approval_phrase"])
    fleet.set_host("fake-airclient", "status", "undocked")
    with pytest.raises(ActionExpired):
        ma.execute(p, a)
    p = ma.plan("rename", "fake-alphapro", {"new_name": "Ap3"})
    a = ma.approve(p, p["approval_phrase"])
    clock.now = T0 + timedelta(seconds=901)
    with pytest.raises(ActionExpired):
        ma.execute(p, a)
    assert "expired" in _actions(fleet, "rename")


def test_wrong_phrase_and_real_ids_are_refused(env) -> None:
    _, _, ma, _ = env
    p = ma.plan("rename", "fake-airclient", {"new_name": "X1"})
    with pytest.raises(ActionRefused):
        ma.approve(p, p["approval_phrase"].replace("RENAME", "MOVE"))
    with pytest.raises(ActionRefused, match="real fleet"):
        ma.plan("rename", "airclient", {"new_name": "X1"})


def test_one_action_at_a_time_fleet_wide(env) -> None:
    fleet, _, ma, _ = env
    p = ma.plan("remove", "fake-airclient")
    a = ma.approve(p, p["approval_phrase"])
    with FleetLock(fleet.journal_dir).hold("mv-other", "notes-server"), pytest.raises(LockHeld):
        ma.execute(p, a)


@pytest.mark.skipif(not shutil.which("zsh"), reason="needs zsh")
@pytest.mark.parametrize("kind,kw,cmd", [
    ("rename", {"new": "AirClient2"}, "scutil --set ComputerName AirClient2"),
    ("change-ip-thunderbolt", {"address": "127.0.0.2"}, 'networksetup -setmanual "Thunderbolt Bridge" 127.0.0.2'),
    ("add-agent", {"version": "0.5.0", "wheels": "ops_agent-0.5.0-py3-none-any.whl"}, "pip install -q"),
    ("sshush-authkeys", {"machine": "fake-airclient"}, "sshush authkeys remove fake-airclient --approve"),
    ("sshush-onboard", {"machine": "fake-newmac"}, "sshush onboard fake-newmac --approve"),
])
def test_paste_blocks_precheck_first_dry_run_and_clean(kind: str, kw: dict, cmd: str, tmp_path: Path) -> None:
    b = block(kind, **kw)
    text = b["text"]
    assert "/Volumes/" not in text and "Desktop" not in text and not scan(text)
    lines = [x for x in text.splitlines() if x and not x.startswith("#")]
    assert lines[0].startswith("ops_precheck()") and text.index("ops_precheck ||") < text.index("CMD=")
    assert "TZ=America/New_York" in text and "swap" in text and "11434" in text
    f = tmp_path / "block.zsh"
    f.write_text(text, encoding="utf-8")
    assert subprocess.run(["zsh", "-n", str(f)], check=False).returncode == 0
    out = subprocess.run(["zsh", "-f", str(f)], capture_output=True, text=True, check=False,
                         env={"OPS_DRY_RUN": "1", "PATH": "/usr/bin:/bin", "HOME": str(tmp_path)}).stdout
    assert ("DRY-RUN: " in out and cmd in out and "pre-check ok" in out) or out.startswith("STOP: "), out
