"""ops-agent 0.7.0 (S16.1): the ``--real-fleet`` success path over ``ops-act`` on the real-names loopback fixture
(airhub / alphapro / airclient as fake HOMEs, each with a Thunderbolt and a Wi-Fi scratch sshd on 127.0.0.1 and the
SSHush 1.1.2 forced-command form). Never a real Mac."""

from __future__ import annotations

import getpass
import json
import os
import shutil
import subprocess
import tempfile
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from ops_agent.relocact import ActSshDriver, endpoint_order, write_real_fleet
from ops_agent.relocactfix import DATA, start_act_fleet, stop_act_fleet, stop_sshd
from ops_core.actgate import act_argv, approval_record, envelope
from ops_core.relocate import RelocationRefused, Relocator

ROLE = "ops-collector"
pytestmark = pytest.mark.skipif(not Path("/usr/sbin/sshd").exists(), reason="needs the system sshd (macOS)")


@pytest.fixture
def fx() -> Iterator[tuple[Path, ActSshDriver]]:
    # short root: sshd and unix socket paths stay short
    base = Path(tempfile.mkdtemp(prefix="s161-", dir=os.environ.get("TMPDIR") or "/tmp"))
    root = base / "fx"
    drv = start_act_fleet(root)
    try:
        yield root, drv
    finally:
        stop_act_fleet(root)
        shutil.rmtree(base, ignore_errors=True)


def wrong_last_char(phrase: str) -> str:
    """The phrase with its last character changed, so never the real phrase (0.13.10 used ``phrase[:-1]`` plus a
    fixed digit, which equals the phrase whenever it already ends in that digit, about one run in 16; the digit
    comes from a hash of the wall clock, so it looked order-dependent). Same expression as the bad-phrase tuple."""
    return phrase[:-1] + ("1" if phrase[-1] == "0" else "0")


def test_wrong_last_char_differs_for_every_ending() -> None:
    for d in "0123456789abcdef":
        p = "APPROVE MOVE BACK ops-collector airhub 1234567" + d
        assert wrong_last_char(p) != p and wrong_last_char(p)[:-1] == p[:-1]


def ajournal(root: Path, host: str) -> list[dict[str, Any]]:
    j = root / "hosts" / host / ".ops-relocate" / "act-journal.jsonl"
    return [json.loads(x) for x in j.read_text().splitlines()] if j.exists() else []


def raw_ssh(root: Path, host: str, command: str, body: str = "", key: str = "ops-act",
            extra: list[str] | None = None) -> subprocess.CompletedProcess[str]:
    conf = (root / "sshd" / host / "sshd_tb.conf").read_text()
    port = conf.split("Port ", 1)[1].split()[0]
    argv = ["/usr/bin/ssh", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-o", "IdentityAgent=none",
            "-i", str(root / "keys" / key), "-o", f"UserKnownHostsFile={root / 'known_hosts'}",
            "-o", "StrictHostKeyChecking=yes", "-p", port, "-l", getpass.getuser(), *(extra or []), "127.0.0.1"]
    return subprocess.run([*argv, command] if command else argv, input=body, capture_output=True, text=True,
                          timeout=60, check=False)


def test_move_and_typed_move_back_over_thunderbolt(fx: tuple[Path, ActSshDriver]) -> None:
    root, drv = fx
    rel = Relocator(drv, drv.journal_dir)
    plan = rel.plan(ROLE, "alphapro")
    assert plan["ok"], [c for c in plan["checks"] if not c["ok"]]
    appr = rel.approve(plan, plan["approval_phrase"])
    time.sleep(2.5)  # the running collector keeps writing its routine files: the approval must not expire
    res = rel.execute(plan, appr).as_dict()
    assert res["status"] == "moved", res
    assert drv.last_via["alphapro"] == "thunderbolt"
    assert (root / "hosts" / "alphapro" / DATA / "history" / "day-00.json").is_file()
    assert not any((root / "hosts" / "alphapro" / DATA).rglob("*token*"))  # planted secrets never travel
    assert any((root / "hosts").glob("*/.ops-relocate/backups/*")), "pre-move backup"
    assert res["frozen_until"]
    frozen = datetime.fromisoformat(res["frozen_until"].replace("Z", "+00:00"))
    assert timedelta(days=6, hours=23) < frozen - datetime.now(UTC) <= timedelta(days=7, minutes=1)
    j = ajournal(root, "alphapro")
    assert j and {r["status"] for r in j} == {"ok"} and {r["kind"] for r in j} == {"move"}
    assert oct((root / "hosts" / "alphapro" / ".ops-relocate" / "act-journal.jsonl").stat().st_mode & 0o777) == "0o600"
    mb = rel.move_back_plan(ROLE)
    assert mb["approval_phrase"].startswith("APPROVE MOVE BACK ops-collector airhub ")
    assert wrong_last_char(mb["approval_phrase"]) != mb["approval_phrase"]
    for bad in (None, "", plan["approval_phrase"],
                mb["approval_phrase"][:-1] + ("1" if mb["approval_phrase"][-1] == "0" else "0")):
        with pytest.raises(RelocationRefused):
            rel.move_back(ROLE, bad)
    assert drv.placement(ROLE) == "alphapro"
    back = rel.move_back(ROLE, mb["approval_phrase"]).as_dict()
    assert back["status"] == "moved-back", back
    assert drv.placement(ROLE) == "airhub"
    assert "move-back" in {r.get("kind") for r in ajournal(root, "alphapro")}


def test_wifi_fallback_finalise_and_raw_commands_refused(fx: tuple[Path, ActSshDriver]) -> None:
    root, drv = fx
    order = [e["via"] for e in endpoint_order(drv._load(), "airhub", "alphapro")]
    assert order == ["thunderbolt", "wifi"]
    assert [e["via"] for e in endpoint_order(drv._load(), "airhub", "airclient")] == ["wifi"]  # no TB path
    # raw commands on the ops-act key: refused by ops-agent act (exit 3), journaled, nothing changed
    for cmd in ("rsync --server -logDtpre.iLsfxC . /tmp/x", "scp -t /tmp", "sh", "/bin/sh -c id", "id",
                "ops-agent act --plan " + "a" * 64 + " --step 1"):
        r = raw_ssh(root, "alphapro", cmd)
        assert r.returncode == 3, (cmd, r.returncode, r.stderr[-200:])
    r = raw_ssh(root, "alphapro", "sftp", extra=["-s"])  # the sftp subsystem
    assert r.returncode == 3
    r = raw_ssh(root, "alphapro", "id", extra=["-tt"])  # restrict + PermitTTY no: no pty is ever granted
    assert r.returncode != 0 and "PTY allocation request failed" in r.stderr
    r = raw_ssh(root, "alphapro", "id", extra=["-L", "9:127.0.0.1:22", "-o", "ExitOnForwardFailure=yes"])
    assert r.returncode != 0
    refused = [x for x in ajournal(root, "alphapro") if x["status"] == "refused"]
    assert len(refused) >= 7  # six raw commands + the sftp subsystem, each journaled
    # the read key cannot act
    rel = Relocator(drv, drv.journal_dir)
    plan = rel.plan(ROLE, "alphapro")
    env = json.dumps(envelope(plan, approval_record("move", plan, datetime.now(UTC)), [{"op": "ping"}]))
    r = raw_ssh(root, "alphapro", act_argv(plan["sha256"], 1), env, key="ops-read")
    assert r.returncode != 0 and "pong" not in r.stdout
    # an expired approval or a changed plan is refused on the far side
    old = json.dumps(envelope(plan, approval_record("move", plan, datetime.now(UTC) - timedelta(hours=2)),
                              [{"op": "ping"}]))
    assert raw_ssh(root, "alphapro", act_argv(plan["sha256"], 1), old).returncode == 3
    changed = dict(plan, target="airclient")
    ch = json.dumps(envelope(changed, approval_record("move", plan, datetime.now(UTC)), [{"op": "ping"}]))
    assert raw_ssh(root, "alphapro", act_argv(plan["sha256"], 1), ch).returncode == 3
    assert raw_ssh(root, "alphapro", act_argv(plan["sha256"], 1), env).returncode == 0  # the good one runs
    # Thunderbolt link down: the move runs over Wi-Fi
    stop_sshd(root, "alphapro", "tb")
    appr = rel.approve(plan, plan["approval_phrase"])
    res = rel.execute(plan, appr).as_dict()
    assert res["status"] == "moved", res
    assert drv.last_via["alphapro"] == "wifi"
    with pytest.raises(RelocationRefused):
        rel.finalise(ROLE, "APPROVE FINALISE ops-collector alphapro 00000000")
    want = f"APPROVE FINALISE ops-collector alphapro {plan['sha256'][:8]}"
    assert rel.finalise(ROLE, want)


def test_real_fleet_init_refuses_botmachine_and_unknown_hosts(tmp_path: Path) -> None:
    base = "\n".join(['schema = "ops-real-fleet/1"', 'this = "airhub"', 'known_hosts = "/k"',
                      'act_identity = "/a"', 'read_identity = "/r"', "",
                      '[hosts.airhub]\nuser = "deskuser"\nhome = "/Users/someone"\nwifi = "airhub-host"\n'])
    good = tmp_path / "good.toml"
    good.write_text(base)
    out = write_real_fleet(good, tmp_path / "fleet")
    doc = json.loads((out / "fleet.json").read_text())
    assert doc["transport"] == "ops-act" and doc["this"] == "airhub"
    for extra in ('[hosts.botmachine]\nuser = "x"\nhome = "/Users/x"\nwifi = "bm"\n',
                  '[hosts.mediaserver]\nuser = "x"\nhome = "/Users/x"\nwifi = "ms"\n',
                  '[hosts.fake-thing]\nuser = "x"\nhome = "/Users/x"\nwifi = "ft"\n'):
        bad = tmp_path / "bad.toml"
        bad.write_text(base + "\n" + extra)
        with pytest.raises((ValueError, RelocationRefused)):
            write_real_fleet(bad, tmp_path / "fleet2")
    with pytest.raises((ValueError, RelocationRefused)):
        write_real_fleet(_this(tmp_path, base, "botmachine"), tmp_path / "fleet3")
    assert doc["hosts"]["mediaserver"]["status"] == "observe-only" and doc["hosts"]["mediaserver"]["endpoints"] == []


def _this(tmp_path: Path, base: str, this: str) -> Path:
    p = tmp_path / f"this-{this}.toml"
    p.write_text(base.replace('this = "airhub"', f'this = "{this}"'))
    return p
