"""ops-agent 0.5.0 (S15) approval-expiry fix: a real ``ops-collector`` cycle written against a pending **live**
approval (scratch sshd on 127.0.0.1, fake HOMEs) does not expire it; a real source-tree or plan change still does.
The approval clock is injected (deterministic); nothing here contacts a real Mac."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from ops_agent.relocdrill import COLLECTOR_DATA, start_fleet, stop_fleet
from ops_agent.relocssh import LiveSshDriver
from ops_core.relocate import ApprovalExpired, Relocator, approval_phrase

SRC, TGT, ROLE = "fake-airhub", "fake-alphapro", "ops-collector"
T0 = datetime(2026, 11, 28, 5, 0, tzinfo=UTC)

pytestmark = pytest.mark.skipif(not (Path("/usr/sbin/sshd").exists() and shutil.which("rsync")),
                                reason="needs the system sshd and rsync (macOS)")


@pytest.fixture
def live(tmp_path: Path) -> Iterator[LiveSshDriver]:
    root = tmp_path / "fleet"
    drv = start_fleet(root)
    try:
        yield drv
    finally:
        stop_fleet(root)
        assert not root.exists()


def _collector_cycle(drv: LiveSshDriver) -> None:
    """One real ops-collector cycle on the source host, as its 60 s / 10 s cadence would write it."""
    home = drv.hosts()[SRC].home
    exe = Path(sys.executable).with_name("ops-collector")
    env = dict(os.environ, HOME=str(home))
    subprocess.run([str(exe), "--config", str(home / ".config/ops-centre/collector.toml"), "run", "--once"],
                   env=env, capture_output=True, timeout=60, check=False)


def _clock(t: list[datetime]):
    return lambda: t[0]


def test_collector_cycle_does_not_expire_a_pending_live_approval(live: LiveSshDriver) -> None:
    t = [T0]
    rel = Relocator(live, live.journal_dir, clock=_clock(t))
    plan = rel.plan(ROLE, TGT)
    assert plan["binding"]["ignores"] == "routine collector writes"
    appr = rel.approve(plan, approval_phrase(plan))
    data = live.hosts()[SRC].home / COLLECTOR_DATA
    before = {p.name: p.stat().st_mtime_ns for p in data.iterdir() if p.is_file()}
    _collector_cycle(live)
    (data / "health.json").write_text('{"cycle": "routine"}\n', encoding="utf-8")  # the 10 s open-window write
    after = {p.name: p.stat().st_mtime_ns for p in data.iterdir() if p.is_file()}
    assert after != before  # the collector really wrote between approval and run
    fresh = rel.plan(ROLE, TGT)
    assert fresh["source_tree_sha256"] != plan["source_tree_sha256"]  # the old (S14) binding would have expired
    assert fresh["binding"]["sha256"] == plan["binding"]["sha256"]
    t[0] = T0 + timedelta(seconds=70)  # one collector cadence later, still inside the approval TTL
    res = rel.execute(plan, appr)
    assert res.status == "moved", res.reason
    assert live.placement(ROLE) == TGT
    back = rel.move_back(ROLE)
    assert back.status == "moved-back", back.reason


def test_real_source_change_still_expires_the_approval(live: LiveSshDriver) -> None:
    rel = Relocator(live, live.journal_dir, clock=lambda: T0)
    plan = rel.plan(ROLE, TGT)
    appr = rel.approve(plan, approval_phrase(plan))
    hist = live.hosts()[SRC].home / COLLECTOR_DATA / "history" / "notes.md"
    hist.write_text("a real data change\n", encoding="utf-8")
    with pytest.raises(ApprovalExpired, match="source data tree changed"):
        rel.execute(plan, appr)
    assert live.placement(ROLE) == SRC


def test_plan_change_still_expires_the_approval(live: LiveSshDriver) -> None:
    rel = Relocator(live, live.journal_dir, clock=lambda: T0)
    plan = rel.plan(ROLE, TGT)
    appr = rel.approve(plan, approval_phrase(plan))
    role_file = live.root / "roles" / f"{ROLE}.toml"
    role_file.write_text(re.sub(r"ready_timeout_s = [0-9.]+", "ready_timeout_s = 45.5", role_file.read_text()),
                         encoding="utf-8")  # a real plan change: the role's readiness budget
    with pytest.raises(ApprovalExpired, match="plan changed"):
        rel.execute(plan, appr)
    assert live.placement(ROLE) == SRC


def test_old_age_still_expires_on_a_deterministic_clock(live: LiveSshDriver) -> None:
    t = [T0]
    rel = Relocator(live, live.journal_dir, clock=_clock(t))
    plan = rel.plan(ROLE, TGT)
    appr = rel.approve(plan, approval_phrase(plan))
    t[0] = T0 + timedelta(seconds=901)
    with pytest.raises(ApprovalExpired, match="too old"):
        rel.execute(plan, appr)


def test_keys_collection_write_does_not_expire_a_pending_live_approval(live: LiveSshDriver, tmp_path: Path) -> None:
    """S16: the read-only ``keys.json`` collection is a routine collector write (stub SSHush, scratch state)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
    import stubsshush

    from ops_agent.keys import SshushCli, collect

    t = [T0]
    rel = Relocator(live, live.journal_dir, clock=_clock(t))
    plan = rel.plan(ROLE, TGT)
    appr = rel.approve(plan, approval_phrase(plan))
    exe, state = stubsshush.install(tmp_path / "sshush")
    data = live.hosts()[SRC].home / COLLECTOR_DATA
    doc = collect(SshushCli(exe, state), data / "keys.json", T0)
    assert doc["state"] == "ok" and (data / "keys.json").exists()
    assert rel.plan(ROLE, TGT)["binding"]["sha256"] == plan["binding"]["sha256"]
    t[0] = T0 + timedelta(seconds=70)
    res = rel.execute(plan, appr)
    assert res.status == "moved", res.reason
    assert rel.move_back(ROLE).status == "moved-back"
