"""ops-agent 0.4.0 live relocation (S14): the real ssh / rsync ``LiveSshDriver`` against scratch ``sshd`` instances on
127.0.0.1 with isolated fake HOMEs under tmp_path. Nothing here contacts a real Mac: every host is ``fake-*`` on
loopback, every sshd is started (and stopped) by the fixture, and the planted secret values are built at run time.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
from collections.abc import Iterator
from pathlib import Path

import pytest

from ops_agent import cli
from ops_agent.relocate_cli import build_view
from ops_agent.relocdrill import (
    COLLECTOR_DATA,
    FRAGMENTS,
    PLANTED,
    REPLICA_DATA,
    drill_collector,
    drill_replica,
    restart_sshd,
    start_fleet,
    stop_fleet,
)
from ops_agent.relocssh import LiveSshDriver, open_fleet
from ops_core.relocate import (
    FleetLock,
    RelocationRefused,
    Relocator,
    host_refusal,
    is_live,
    plan_errors,
    plan_sha,
)
from ops_core.validate import schema_errors

SRC, TGT = "fake-airhub", "fake-alphapro"
ROLE = "ops-collector"

pytestmark = pytest.mark.skipif(not (Path("/usr/sbin/sshd").exists() and shutil.which("rsync")),
                                reason="needs the system sshd and rsync (macOS)")


class _VirtualClock:
    """A pure virtual step clock: ``monotonic()`` only advances through ``sleep()`` (no wall-clock race)."""

    def __init__(self) -> None:
        self.now = 5000.0
        self.naps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, s: float) -> None:
        self.naps.append(s)
        self.now += s


@pytest.fixture
def live(tmp_path: Path) -> Iterator[LiveSshDriver]:
    root = tmp_path / "fleet"
    drv = start_fleet(root)
    try:
        yield drv
    finally:
        stopped = stop_fleet(root)
        assert not root.exists()
        assert sorted(stopped["sshd"]) == [SRC, TGT] or stopped["sshd"] == [SRC]  # TGT may already be down


def _home(drv: LiveSshDriver, host: str) -> Path:
    return drv.hosts()[host].home


def _names(base: Path) -> set[str]:
    return {p.name for p in base.rglob("*") if p.is_file()} if base.exists() else set()


def _secret_hits(base: Path) -> int:
    hits = 0
    for p in base.rglob("*") if base.exists() else []:
        if p.is_file():
            t = p.read_text(errors="replace")
            hits += sum(t.count(f) for f in FRAGMENTS)
    return hits


def _go(rel: Relocator, role: str = ROLE, target: str = TGT):  # type: ignore[no-untyped-def]
    p = rel.plan(role, target)
    return p, rel.execute(p, rel.approve(p, p["approval_phrase"]))


# ---- transport ------------------------------------------------------------------------------------------------------
def test_live_driver_is_real_ssh_with_ops_act_semantics(live: LiveSshDriver) -> None:
    assert is_live(live) and live.transport == "ssh" and not live.real_fleet
    argv = live.ssh_argv(TGT)
    for opt in ("BatchMode=yes", "ConnectTimeout=3", "IdentitiesOnly=yes", "StrictHostKeyChecking=yes"):
        assert opt in argv
    assert "127.0.0.1" in " ".join(argv)
    assert live.reachable(SRC) and live.reachable(TGT)
    assert live.service_state(SRC, ROLE) == "up" and live.ready(SRC, ROLE) == "ok"
    assert live.service_state(TGT, ROLE) == "down"
    assert isinstance(open_fleet(live.root), LiveSshDriver)


def test_plan_binds_to_verdicts_and_keeps_measurements_unhashed(live: LiveSshDriver) -> None:
    rel = Relocator(live, live.journal_dir)
    p = rel.plan(ROLE, TGT)
    assert p["dry_run"] is False and p["live"] == {"transport": "ssh", "real_fleet": False, "pre_move_backup": True}
    assert plan_errors(p) == [] and p["ok"] is True
    assert set(p["observed"]) == {c["id"] for c in p["checks"]}
    noisy = dict(p, observed={k: "999 GB free" for k in p["observed"]})
    assert plan_sha(noisy) == p["sha256"]
    assert p["data"]["excluded_secret_files"] == 5  # the planted files plus known_hosts (S25 counts it as a secret file)
    assert p["approval_phrase"] == f"APPROVE MOVE {ROLE} {TGT} {p['sha256'][:8]}"


# ---- drill 1 / drill 2 ----------------------------------------------------------------------------------------------
def test_drill_collector_round_trip_over_real_sshd(live: LiveSshDriver) -> None:
    out = drill_collector(live)
    assert out["ok"] is True, out
    fwd = out["forward"]
    assert fwd["status"] == "moved" and fwd["checksum_match"] is True and fwd["downtime_ms"] > 0
    assert fwd["excluded_secret_files"] == 5 and fwd["frozen_until"]
    assert fwd["backup"]["matches_plan"] is True and fwd["backup"]["host"] == SRC
    bdir = _home(live, SRC) / fwd["backup"]["path"].removeprefix("~/")
    assert (bdir / "BACKUP.json").is_file() and _secret_hits(bdir) == 0
    assert not (_names(bdir) & {Path(x).name for x in PLANTED})
    af = out["after_forward"]
    assert af["placement"] == TGT and af["target_ready"] == "ok" and af["source_state"] == "down"
    assert af["secret_files_on_target"] == 0 and af["secret_fragments_on_target"] == 0
    assert out["back"]["status"] == "moved-back" and out["back"]["downtime_ms"] > 0
    ab = out["after_back"]
    assert ab["placement"] == SRC and ab["source_ready"] == "ok" and ab["source_smoke"] is True
    assert ab["target_state"] == "down"
    j = out["journal"]
    assert j["mode"] == "600" and j["has_all"] and j["all_schema"] and j["secret_fragments"] == 0
    assert FleetLock(live.journal_dir).holder() is None
    # the source data was never removed: the primary copy is still the collector's own
    assert (_home(live, SRC) / COLLECTOR_DATA / "fleet.json").is_file()


def test_drill_replica_add_verify_remove_primary_untouched(live: LiveSshDriver) -> None:
    out = drill_replica(live)
    assert out["ok"] is True, out
    assert out["add"]["status"] == "replica-added" and out["add"]["checksum_match"] is True
    assert out["add"]["excluded_secret_files"] == len(PLANTED) and out["add"]["primary_untouched"] is True
    assert out["after_add"]["secret_files_on_replica"] == 0 and out["after_add"]["secret_fragments_on_replica"] == 0
    assert out["remove"]["status"] == "replica-removed" and out["remove"]["primary_untouched"] is True
    assert out["after_remove"] == {"replicas": [], "replica_path_present": False}
    assert len(set(out["primary_fingerprints"])) == 1
    aside = _home(live, TGT) / out["remove"]["set_aside"][0].removeprefix("~/")
    assert aside.is_dir()  # set aside, never deleted
    assert out["journal"]["mode"] == "600" and out["journal"]["secret_fragments"] == 0
    hist = json.loads((live.root / "fleet.json").read_text())["replica_history"]
    assert [h["status"] for h in hist][-2:] == ["added", "removed"]


def test_replica_needs_the_exact_typed_phrase(live: LiveSshDriver) -> None:
    from ops_core.replica import ReplicaManager

    rm = ReplicaManager(live, live.journal_dir)
    p = rm.plan("wikipedia-replica", TGT, "add")
    assert schema_errors("ops-replica-plan/1", p) == [] and p["live"] is True
    with pytest.raises(RelocationRefused):
        rm.approve(p, p["approval_phrase"].lower())
    with pytest.raises(RelocationRefused):
        rm.plan(ROLE, TGT, "add")  # not a replica role
    with pytest.raises(RelocationRefused):
        rm.plan("wikipedia-replica", TGT, "remove")  # nothing recorded yet
    assert not (_home(live, TGT) / REPLICA_DATA).exists()


# ---- live failures --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("step", [5, 6])
def test_live_injected_failure_rolls_back_over_ssh(live: LiveSshDriver, step: int) -> None:
    rel = Relocator(live, live.journal_dir)
    live.inject(step, "fail")
    _, res = _go(rel)
    assert res.status == "rolled-back" and res.failed_step == step, res.reason
    assert res.backup and res.backup["matches_plan"] is True
    assert live.service_state(SRC, ROLE) == "up" and live.placement(ROLE) == SRC
    assert live.service_state(TGT, ROLE) == "down"
    assert not (_home(live, TGT) / COLLECTOR_DATA).exists()
    assert not (_home(live, TGT) / ".ops-relocate" / "staging" / ROLE).exists()
    assert all(a["status"] == "ok" for a in res.rollback)
    assert FleetLock(live.journal_dir).holder() is None
    assert [e["status"] for e in rel.journal.read() if e["kind"] == "outcome"][-1] == "rolled-back"


def test_live_link_drop_kills_sshd_and_protects_the_source(live: LiveSshDriver) -> None:
    rel = Relocator(live, live.journal_dir)
    live.inject(5, "link-drop", target=TGT)
    _, res = _go(rel)
    assert res.status == "needs-attention" and res.failed_step == 5 and res.steps[-1]["status"] == "link-down"
    assert not live.reachable(TGT)
    assert live.service_state(SRC, ROLE) == "up" and live.placement(ROLE) == SRC
    assert res.recovery and res.recovery[0].startswith(f"Source {SRC} is running {ROLE}")
    assert FleetLock(live.journal_dir).holder() is None
    restart_sshd(live.root, TGT)
    assert live.reachable(TGT)


def test_live_ready_timeout_on_a_virtual_clock(live: LiveSshDriver) -> None:
    """Deterministic: the target's ready marker is pointed at a file that never appears, and the ready loop runs on a
    virtual clock that only advances when the engine naps (25 s per poll, so a handful of polls, no real waiting)."""
    vc = _VirtualClock()
    rel = Relocator(live, live.journal_dir, monotonic=vc.monotonic, sleep=vc.sleep, ready_poll_s=25.0)
    env = _home(live, TGT) / ".ops-relocate" / "services" / f"{ROLE}.env"

    def never_ready(event: str, n: int, _role: str) -> None:
        if event == "before" and n == 6:
            env.write_text(env.read_text().replace("fleet.json", "never-written.json"))

    live.on_hook = never_ready
    _, res = _go(rel)
    live.on_hook = None
    assert res.status == "rolled-back" and res.failed_step == 6 and res.steps[-1]["status"] == "timeout"
    assert "ready_timeout_s" in res.reason
    assert vc.naps and set(vc.naps) == {25.0}
    assert live.service_state(SRC, ROLE) == "up" and live.service_state(TGT, ROLE) == "down"


def test_secret_exclusion_holds_at_the_rsync_layer(live: LiveSshDriver) -> None:
    """Even if a caller hands rsync the secret files by name, the --exclude list keeps them off the wire."""
    src = live.data_path(ROLE, SRC, COLLECTOR_DATA)
    dst = live.data_path(ROLE, TGT, ".ops-relocate/staging/rsync-check")
    files = sorted(p.relative_to(src).as_posix() for p in src.rglob("*") if p.is_file())
    assert {Path(x).name for x in PLANTED} <= {Path(f).name for f in files}
    from ops_core.relocate import _norm_patterns

    live.sync_between(SRC, src, files, TGT, dst, _norm_patterns())
    got = _names(dst)
    assert got and not (got & {Path(x).name for x in PLANTED}) and _secret_hits(dst) == 0
    lines = live.itemize_from(SRC, src, files, _norm_patterns())
    assert lines and not any(Path(x).name in ln for ln in lines for x in PLANTED)
    relay = live.root / ".relay"
    assert not relay.exists() or not any(relay.iterdir())


# ---- refusals -------------------------------------------------------------------------------------------------------
def test_nuzehub_server_live_move_is_locked_until_s23(live: LiveSshDriver) -> None:
    rel = Relocator(live, live.journal_dir)
    with pytest.raises(RelocationRefused, match="locked until S23"):
        rel.plan("nuzehub-server", TGT)
    with pytest.raises(RelocationRefused, match="not enabled for live relocation"):
        rel.plan("wikipedia-replica", TGT)
    assert live.service_state(SRC, ROLE) == "up"


def test_real_fleet_needs_explicit_opt_in() -> None:
    for name in ("airhub", "alphapro", "airclient", "mediaserver"):
        assert host_refusal(name, "127.0.0.1") is not None
    assert host_refusal("airhub", None, real_fleet=True) is None
    assert host_refusal("fake-x", "10.1.2.3") is not None


def test_live_faults_are_refused_on_a_real_fleet(live: LiveSshDriver) -> None:
    real = LiveSshDriver(live.root, real_fleet=True)
    with pytest.raises(RelocationRefused):
        real.inject(5, "fail")
    with pytest.raises(RelocationRefused):
        real.drop_link(TGT)
    assert live.reachable(TGT)


def test_journal_is_private_and_scrubbed(live: LiveSshDriver) -> None:
    rel = Relocator(live, live.journal_dir)
    _go(rel)
    st = os.stat(rel.journal.path)
    assert stat.S_IMODE(st.st_mode) == 0o600
    text = Path(rel.journal.path).read_text()
    assert not any(f in text for f in FRAGMENTS)
    kinds = {e["kind"] for e in rel.journal.read()}
    assert {"plan", "approve", "backup", "downtime", "outcome"} <= kinds


# ---- CLI + view -----------------------------------------------------------------------------------------------------
def test_cli_status_and_view_show_the_live_trace(live: LiveSshDriver) -> None:
    rel = Relocator(live, live.journal_dir)
    _go(rel)
    v = build_view(live.root)
    assert v["live"] is True and v["transport"] == "ssh"
    fz = [f for f in v.get("frozen") or [] if f.get("role") == ROLE]
    assert fz and fz[0]["backup"] is True
    code = cli.main(["relocate", "status", "--fleet", str(live.root)])
    assert code == 0


def test_cli_drill_rollback_kill_switch(tmp_path: Path) -> None:
    """The kill-switch drill end to end through the CLI: injected failure rolls back, a real sshd drop needs
    attention with the source protected, and every scratch sshd / fake HOME is removed afterwards."""
    root = tmp_path / "drill"
    assert cli.main(["relocate", "drill-rollback", "--workdir", str(root), "--yes-phrase"]) == 0
    assert not root.exists()
