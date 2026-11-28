"""ops-agent 0.3.0 + ops-core 0.3.0 relocation engine (S13) on the dry-run fake fleet: every Spec 2.1 §13 item 5 case.

Each test builds an isolated fake fleet (fake HOMEs under tmp_path, loopback only) with planted secret files in every
service role's data folder. No real Mac is ever contacted.
"""

from __future__ import annotations

import json
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

import ops_core.relocate as relocate_mod
from ops_agent import cli
from ops_agent.relocate_cli import build_view
from ops_agent.relocfleet import FakeFleet, make_fleet
from ops_core.relocate import (
    INJECTABLE_STEPS,
    SECRET_PATTERNS,
    ApprovalExpired,
    FleetLock,
    LockHeld,
    RelocationRefused,
    Relocator,
    is_secret_path,
    plan_errors,
)
from ops_core.scrub import scan

SRC, TGT = "fake-airhub", "fake-alphapro"
PLANTED_NAMES = (".env", "server.key", "tls.PEM", "api_token.txt", "my-secret.json", ".ssh/id_ed25519",
                 "data/sub/.env.local", "creds/credentials.json", "id_rsa.pub")


def planted_values() -> list[str]:
    """Secret-shaped values built at run time (no source file holds one)."""
    return ["sk-" + "Rk4vT9" * 4, "gh" + "p_" + "Zx8Qw2Lm" * 3,
            "-----BEGIN " + "PRIVATE KEY-----\nTUlJRXZRSUJBREFOQmdrcWhr\n-----END " + "PRIVATE KEY-----",
            "https://feeds.example.test/v1?" + "key=" + "Pq5Ws8" * 3]


FRAGMENTS = ("Rk4vT9Rk4vT9", "Zx8Qw2LmZx8Qw2Lm", "TUlJRXZRSUJBREFOQmdrcWhr", "Pq5Ws8Pq5Ws8")


@pytest.fixture
def fleet(tmp_path: Path) -> FakeFleet:
    vals = planted_values()
    planted = {name: f"value = {vals[i % len(vals)]}\n" for i, name in enumerate(PLANTED_NAMES)}
    return make_fleet(tmp_path / "fleet", ready_timeout_s=2.0, planted=planted)


def go(r: Relocator, role: str = "notes-server", target: str = TGT):
    p = r.plan(role, target)
    return p, r.execute(p, r.approve(p, p["approval_phrase"]))


def data_dir(fl: FakeFleet, role: str, host: str) -> Path:
    return fl.data_path(role, host, f"Sites/{role}")


def assert_rolled_back(fl: FakeFleet, r: Relocator, role: str, tree: str, target: str = TGT) -> None:
    """Rollback invariants: source running and unchanged, target clean and stopped, placement reverted."""
    assert fl.service_state(SRC, role) == "up"
    assert data_dir(fl, role, SRC).is_dir() and r.current_tree(role, SRC) == tree
    assert fl.placement(role) == SRC and fl.serve_owner(int(fl.port(role) or 0)) == SRC
    assert fl.service_state(target, role) == "down"
    home = fl.hosts()[target].home
    assert not (home / ".ops-relocate" / "staging" / role).exists()
    assert not data_dir(fl, role, target).exists()
    assert not (fl.hosts()[SRC].home / ".ops-relocate" / "frozen" / f"{role}.json").exists()
    assert FleetLock(fl.journal_dir).holder() is None


# ---- 1. success path ------------------------------------------------------------------------------------------------
def test_success_path_steps_0_to_8(fleet: FakeFleet) -> None:
    r = Relocator(fleet, fleet.journal_dir)
    tree = r.current_tree("notes-server", SRC)
    p, res = go(r)
    assert plan_errors(p) == [] and p["ok"] and p["dry_run"] is True
    assert p["approval_phrase"] == f"APPROVE MOVE notes-server {TGT} {p['sha256'][:8]}"
    assert p["source_tree_sha256"] == tree and len(p["itemize_sha256"]) == 64 and p["itemize_lines"] > 0
    assert {c["id"] for c in p["checks"]} >= {"app-version", "ollama", "lmstudio", "disk", "ram", "swap",
                                               "permissions", "secrets-present", "work-ssd", "port",
                                               "source-data", "target-path-free"}
    assert p["client_switches"] == ["launcher:notes-server", "tailscale-serve:18080", "tui-setting:server_host"]
    assert res.status == "moved" and res.failed_step is None
    assert [(s["n"], s["status"]) for s in res.steps] == [(n, "ok") for n in range(1, 9)]
    assert res.checksum_match is True and res.downtime_s is not None and res.downtime_s > 0
    until = datetime.fromisoformat(str(res.frozen_until)[:-1] + "+00:00")
    assert timedelta(days=6, hours=23) < until - datetime.now(UTC) <= timedelta(days=7)
    # source kept (frozen), target identical, placement and serve switched
    assert r.current_tree("notes-server", SRC) == tree == r.current_tree("notes-server", TGT)
    assert fleet.service_state(SRC, "notes-server") == "down" and fleet.service_state(TGT, "notes-server") == "up"
    assert fleet.placement("notes-server") == TGT and fleet.serve_owner(18080) == TGT
    assert fleet._load()["handoffs"][-1] == {"role": "notes-server", "port": 18080, "from": SRC, "to": TGT}
    frozen = json.loads((fleet.hosts()[SRC].home / ".ops-relocate/frozen/notes-server.json").read_text())
    assert frozen["frozen_until"] == res.frozen_until and frozen["finalised"] is False
    ev = r.journal.read()
    for n in range(1, 9):
        assert {"started", "ok"} <= {e["status"] for e in ev if e["kind"] == "step" and e["step"] == n}
    assert any(e["kind"] == "downtime" for e in ev) and ev[-1]["kind"] == "outcome" and ev[-1]["status"] == "moved"
    assert (r.journal.path.stat().st_mode & 0o777) == 0o600 and (fleet.journal_dir.stat().st_mode & 0o777) == 0o700
    assert FleetLock(fleet.journal_dir).holder() is None


# ---- 2. injected failure at each of steps 1-7 ------------------------------------------------------------------------
UNDO = {
    1: ["nothing changed"],
    2: ["discard target staging"],
    3: ["start source service", "discard target staging"],
    4: ["start source service", "discard target staging"],
    5: ["stop target service", "set target data aside", "start source service", "discard target staging"],
    6: ["stop target service", "set target data aside", "start source service", "discard target staging"],
    7: ["restore source serve config", "revert placement", "stop target service", "set target data aside",
        "start source service", "discard target staging"],
}


@pytest.mark.parametrize("step", INJECTABLE_STEPS)
def test_injected_failure_rolls_back_at_each_step(fleet: FakeFleet, step: int) -> None:
    r = Relocator(fleet, fleet.journal_dir)
    tree = r.current_tree("notes-server", SRC)
    fleet.inject(step, "fail")
    _, res = go(r)
    assert res.status == "rolled-back" and res.failed_step == step
    assert res.steps[-1] == {"n": step, "name": res.steps[-1]["name"], "status": "failed", "ms": res.steps[-1]["ms"]}
    assert [s["n"] for s in res.steps] == list(range(1, step + 1))
    assert [a["action"] for a in res.rollback] == UNDO[step]
    assert all(a["status"] == "ok" for a in res.rollback) and res.recovery == []
    assert_rolled_back(fleet, r, "notes-server", tree)
    ev = r.journal.read()
    assert [e["status"] for e in ev if e["kind"] == "outcome"] == ["rolled-back"]
    assert len([e for e in ev if e["kind"] == "rollback"]) == len(UNDO[step])


# ---- 3. timeout = failure ----------------------------------------------------------------------------------------------
class _SteppedClock:
    """The engine's ``time`` with a virtual offset: ``monotonic()`` is the real clock plus ``offset`` (S13.1)."""

    def __init__(self) -> None:
        self.offset = 0.0

    def monotonic(self) -> float:
        return time.monotonic() + self.offset

    def sleep(self, s: float) -> None:
        time.sleep(s)


class _VirtualClock:
    """A pure virtual step clock (S14): ``monotonic()`` only advances through ``sleep()``; nothing waits."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.naps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, s: float) -> None:
        self.naps.append(s)
        self.now += s


@pytest.mark.parametrize("step", [2, 4, 7])
def test_step_timeout_is_a_failure_and_rolls_back(fleet: FakeFleet, step: int, monkeypatch: pytest.MonkeyPatch) -> None:
    """Deterministic (S13.1): a generous 60 s limit that real rsync never reaches, and an instant 1 h virtual clock
    advance at the end of the target step only, so no wall-clock race decides which step times out."""
    clock = _SteppedClock()
    monkeypatch.setattr(relocate_mod, "time", clock)
    r = Relocator(fleet, fleet.journal_dir, step_timeout_s=60.0)
    tree = r.current_tree("notes-server", SRC)

    def advance(event: str, n: int, _role: str) -> None:
        if event == "after" and n == step:
            clock.offset += 3600.0

    fleet.on_hook = advance
    _, res = go(r)
    assert res.status == "rolled-back" and res.failed_step == step and res.steps[-1]["status"] == "timeout"
    assert [s["status"] for s in res.steps[:-1]] == ["ok"] * (step - 1)
    assert "timeout" in res.reason and "limit 60000 ms" in res.reason
    fleet.on_hook = None
    assert_rolled_back(fleet, r, "notes-server", tree)


def test_health_check_ready_timeout_rolls_back(tmp_path: Path) -> None:
    """Deterministic (S14): the ready loop runs on a virtual clock that only moves when the engine naps."""
    fl = make_fleet(tmp_path / "f", ready_timeout_s=0.3)
    vc = _VirtualClock()
    r = Relocator(fl, fl.journal_dir, monotonic=vc.monotonic, sleep=vc.sleep)
    tree = r.current_tree("notes-server", SRC)
    fl.inject(6, "not-ready")
    _, res = go(r)
    assert res.status == "rolled-back" and res.failed_step == 6 and res.steps[-1]["status"] == "timeout"
    assert "ready_timeout_s" in res.reason
    assert vc.naps and set(vc.naps) == {r.ready_poll_s} and 0.3 < vc.now - 1000.0 < 0.5  # all virtual, no waits
    assert_rolled_back(fl, r, "notes-server", tree)


# ---- 4. link drop / undocked mid-move ----------------------------------------------------------------------------------
@pytest.mark.parametrize("step", [2, 4, 5])
def test_link_drop_mid_move_protects_source_and_needs_attention(fleet: FakeFleet, step: int) -> None:
    r = Relocator(fleet, fleet.journal_dir)
    tree = r.current_tree("notes-server", SRC)
    fleet.inject(step, "link-drop", target=TGT)
    _, res = go(r)
    assert res.status == "needs-attention" and res.failed_step == step and res.steps[-1]["status"] == "link-down"
    # the source is protected: running, unchanged, still placed and serving
    assert fleet.service_state(SRC, "notes-server") == "up" and r.current_tree("notes-server", SRC) == tree
    assert fleet.placement("notes-server") == SRC and fleet.serve_owner(18080) == SRC
    assert res.recovery[0].startswith(f"Source {SRC} is running notes-server")
    assert any(x.startswith(f"On {TGT}:") for x in res.recovery)
    assert all(a["status"] == "pending" for a in res.rollback if a["side"] == "target")
    assert all(a["status"] == "ok" for a in res.rollback if a["side"] == "source")
    assert FleetLock(fleet.journal_dir).holder() is None
    out = [e for e in r.journal.read() if e["kind"] == "outcome"]
    assert out[-1]["status"] == "needs-attention"


def test_link_blip_mid_move_rolls_back_cleanly(fleet: FakeFleet) -> None:
    r = Relocator(fleet, fleet.journal_dir)
    tree = r.current_tree("notes-server", SRC)
    fleet.inject(5, "link-blip", target=TGT)
    _, res = go(r)
    assert res.status == "rolled-back" and res.steps[-1]["status"] == "link-down"
    assert_rolled_back(fleet, r, "notes-server", tree)


# ---- 5. approval expiry -------------------------------------------------------------------------------------------------
def _untouched(fl: FakeFleet, r: Relocator, tree: str) -> None:
    assert fl.service_state(SRC, "notes-server") == "up" and fl.placement("notes-server") == SRC
    assert not (fl.hosts()[TGT].home / ".ops-relocate" / "staging" / "notes-server").exists()
    assert FleetLock(fl.journal_dir).holder() is None
    assert not [e for e in r.journal.read() if e["kind"] == "step"]


def test_approval_expires_when_source_tree_changes(fleet: FakeFleet) -> None:
    r = Relocator(fleet, fleet.journal_dir)
    p = r.plan("notes-server", TGT)
    a = r.approve(p, p["approval_phrase"])
    (data_dir(fleet, "notes-server", SRC) / "data" / "late-write.md").write_text("new\n")
    tree = r.current_tree("notes-server", SRC)
    with pytest.raises(ApprovalExpired, match="source data tree changed"):
        r.execute(p, a)
    _untouched(fleet, r, tree)
    assert [e["detail"] for e in r.journal.read() if e["kind"] == "expired"] == ["source data changed since the plan"]


def test_approval_expires_when_plan_changes(fleet: FakeFleet) -> None:
    r = Relocator(fleet, fleet.journal_dir)
    p = r.plan("notes-server", TGT)
    a = r.approve(p, p["approval_phrase"])
    fleet.set_fact(TGT, "disk_free_gb", 150)
    with pytest.raises(ApprovalExpired, match="plan changed"):
        r.execute(p, a)
    _untouched(fleet, r, r.current_tree("notes-server", SRC))


def test_approval_expires_with_age_and_phrase_must_be_exact(fleet: FakeFleet) -> None:
    now = [datetime(2026, 11, 27, 21, 0, tzinfo=UTC)]
    r = Relocator(fleet, fleet.journal_dir, clock=lambda: now[0])
    p = r.plan("notes-server", TGT)
    good = p["approval_phrase"]
    for bad in (good.lower(), good + " ", good.replace(TGT, "fake-airclient"), good[:-1] + "x", "APPROVE MOVE",
                f"APPROVE MOVE notes-server {TGT} {p['sha256'][:7]}"):
        with pytest.raises(RelocationRefused, match="approval phrase"):
            r.approve(p, bad)
    a = r.approve(p, good)
    other = r.plan("feed-server", TGT)
    with pytest.raises(RelocationRefused, match="different plan"):
        r.execute(other, a)
    now[0] += timedelta(minutes=16)
    with pytest.raises(ApprovalExpired, match="too old"):
        r.execute(p, a)
    _untouched(fleet, r, r.current_tree("notes-server", SRC))


# ---- 6. refusals: pinned, observe-only, real Mac, lock -----------------------------------------------------------------
def test_pinned_role_is_refused(fleet: FakeFleet) -> None:
    r = Relocator(fleet, fleet.journal_dir)
    with pytest.raises(RelocationRefused, match="pinned roles never move"):
        r.plan("wiki-library", TGT)
    assert r.journal.read()[-1]["kind"] == "refused"


def test_observe_only_target_is_refused(fleet: FakeFleet) -> None:
    with pytest.raises(RelocationRefused, match="observe-only"):
        Relocator(fleet, fleet.journal_dir).plan("notes-server", "fake-mediaserver")


@pytest.mark.parametrize("host", ["airhub", "alphapro", "airclient", "mediaserver", "botmachine"])
def test_real_mac_targets_are_refused(fleet: FakeFleet, host: str) -> None:
    with pytest.raises(RelocationRefused, match="real fleet Mac"):
        Relocator(fleet, fleet.journal_dir).plan("notes-server", host)


def test_real_mac_names_and_non_loopback_addresses_are_refused_even_inside_the_fleet(fleet: FakeFleet) -> None:
    r = Relocator(fleet, fleet.journal_dir)
    d = fleet._load()
    d["hosts"]["alphapro"] = dict(d["hosts"][TGT])  # a fleet entry named like a real Mac, even on loopback
    d["hosts"]["fake-airclient"]["address"] = "192.0.2.10"
    d["hosts"]["fake-lan"] = dict(d["hosts"][TGT], address="host-b.example.test")
    fleet._save(d)
    with pytest.raises(RelocationRefused, match="real fleet Mac"):
        r.plan("notes-server", "alphapro")
    with pytest.raises(RelocationRefused, match="non-loopback"):
        r.plan("notes-server", "fake-airclient")
    with pytest.raises(RelocationRefused, match="no loopback address"):
        r.plan("notes-server", "fake-lan")
    fleet.set_placement("feed-server", "airhub")
    with pytest.raises(RelocationRefused, match="real fleet Mac"):
        r.plan("feed-server", TGT)


def test_work_ssd_and_outside_home_paths_are_refused_for_roles_without_uses_work_ssd(fleet: FakeFleet) -> None:
    r = Relocator(fleet, fleet.journal_dir)
    (fleet.root / "volumes" / "fake-alphapro-work").mkdir(parents=True)
    fleet.set_host(TGT, "work_ssd", "volumes/fake-alphapro-work")
    d = fleet._load()
    d["roles"]["notes-server"]["data_roots"] = {TGT: "volumes/fake-alphapro-work"}
    fleet._save(d)
    with pytest.raises(RelocationRefused, match="Work SSD"):
        r.plan("notes-server", TGT)
    for root in ("elsewhere", "/Volumes/" + "Work"):
        d["roles"]["notes-server"]["data_roots"] = {TGT: root}
        fleet._save(d)
        with pytest.raises(RelocationRefused, match="outside that host's HOME"):
            r.plan("notes-server", TGT)
    # a role whose app declares uses_work_ssd may plan onto the configured Work SSD (no app id is special-cased)
    d["roles"]["notes-server"]["data_roots"] = {TGT: "volumes/fake-alphapro-work"}
    d["apps"]["sample-notes"]["uses_work_ssd"] = True
    fleet._save(d)
    p = r.plan("notes-server", TGT)
    assert {c["id"]: c["ok"] for c in p["checks"]}["work-ssd"] is True


def test_concurrent_move_is_refused_by_the_fleet_lock(fleet: FakeFleet) -> None:
    r = Relocator(fleet, fleet.journal_dir)
    p2 = r.plan("feed-server", TGT)
    a2 = r.approve(p2, p2["approval_phrase"])
    with FleetLock(fleet.journal_dir).hold("mv-test", "chat-server"):
        with pytest.raises(LockHeld, match="another move is in progress"):
            r.execute(p2, a2)
    seen: list[str] = []

    def during(event: str, step: int, role: str) -> None:
        if event == "before" and step == 3 and role == "notes-server":
            t = threading.Thread(target=lambda: _try(r, p2, a2, seen))
            t.start()
            t.join()

    fleet.on_hook = during
    _, res = go(r)
    assert res.status == "moved" and seen == ["LockHeld"]
    assert fleet.placement("feed-server") == SRC and fleet.service_state(SRC, "feed-server") == "up"


def _try(r: Relocator, p: dict, a, seen: list[str]) -> None:
    try:
        r.execute(p, a)
        seen.append("ran")
    except LockHeld:
        seen.append("LockHeld")


def test_non_dry_run_driver_is_refused(fleet: FakeFleet) -> None:
    class Real(FakeFleet):
        dry_run = False

    with pytest.raises(RelocationRefused, match="dry-run only"):
        Relocator(Real(fleet.root), fleet.journal_dir)


# ---- 7. secret-pattern exclusion ----------------------------------------------------------------------------------------
def test_planted_secret_files_never_reach_target_and_values_never_leak(fleet: FakeFleet, tmp_path: Path) -> None:
    assert all(is_secret_path(n, [".env", ".env.*", "*.key", "*.pem", ".ssh/"]) for n in PLANTED_NAMES)
    assert {"*.key", "*.pem", ".env", ".env.*", "*secret*", "*token*", "id_ed25519*"} <= set(SECRET_PATTERNS)
    r = Relocator(fleet, fleet.journal_dir)
    p, res = go(r)
    assert res.status == "moved" and p["data"]["excluded_secret_files"] == len(PLANTED_NAMES)  # .ssh/ counts once
    home = fleet.hosts()[TGT].home
    names = {q.name.lower() for q in home.rglob("*")}
    for n in PLANTED_NAMES:
        assert Path(n).name.lower() not in names, n
    assert not (data_dir(fleet, "notes-server", TGT) / ".ssh").exists()
    for n in PLANTED_NAMES:  # the source keeps its own files
        assert (data_dir(fleet, "notes-server", SRC) / n).is_file()
    out = tmp_path / "relocation.json"
    assert cli.main(["relocate", "export", "--fleet", str(fleet.root), "--out", str(out)]) == 0
    blobs = [r.journal.path.read_text(), json.dumps(p), json.dumps(res.as_dict()), out.read_text(),
             json.dumps(build_view(fleet.root))]
    for b in blobs:
        for frag in FRAGMENTS:
            assert frag not in b
        assert not scan(b)


def test_secret_file_reaching_staging_is_refused(fleet: FakeFleet) -> None:
    """Defence in depth: even if a sync tool ignored the list, a secret-pattern file in staging fails the step."""
    r = Relocator(fleet, fleet.journal_dir)
    tree = r.current_tree("notes-server", SRC)
    real_sync = fleet.sync

    def leaky(src, files, dst, excludes):
        out = real_sync(src, files, dst, excludes)
        (dst / "leaked.pem").write_text("x")
        return out

    fleet.sync = leaky  # type: ignore[method-assign]
    _, res = go(r)
    assert res.status == "rolled-back" and res.failed_step == 2 and "secret-pattern" in res.reason
    assert_rolled_back(fleet, r, "notes-server", tree)


# ---- 8. source never deleted, move back, finalise, batch ----------------------------------------------------------------
def test_move_back_restores_source_and_never_deletes(fleet: FakeFleet) -> None:
    r = Relocator(fleet, fleet.journal_dir)
    tree = r.current_tree("notes-server", SRC)
    _, res = go(r)
    assert res.status == "moved"
    (data_dir(fleet, "notes-server", TGT) / "data" / "trial-write.md").write_text("written on the target\n")
    mb = r.move_back("notes-server")
    assert mb.status == "moved-back" and mb.checksum_match is True and mb.recovery == []
    assert_rolled_back(fleet, r, "notes-server", tree)
    aside = list((fleet.hosts()[TGT].home / ".ops-relocate" / "discarded").glob("notes-server-*"))
    assert len(aside) == 1 and (aside[0] / "data" / "trial-write.md").is_file()  # set aside, not deleted
    with pytest.raises(RelocationRefused, match="no frozen source"):
        r.move_back("notes-server")


def test_finalise_needs_its_own_approval_and_keeps_the_source(fleet: FakeFleet) -> None:
    r = Relocator(fleet, fleet.journal_dir)
    tree = r.current_tree("notes-server", SRC)
    p, res = go(r)
    with pytest.raises(RelocationRefused, match="finalise phrase"):
        r.finalise("notes-server", p["approval_phrase"])
    rec = r.finalise("notes-server", f"APPROVE FINALISE notes-server {TGT} {p['sha256'][:8]}")
    assert rec["finalised"] is True
    assert data_dir(fleet, "notes-server", SRC).is_dir() and r.current_tree("notes-server", SRC) == tree
    with pytest.raises(RelocationRefused, match="finalised"):
        r.move_back("notes-server")
    assert [e["status"] for e in r.journal.read() if e["kind"] == "finalise"] == ["finalised"]


def test_batch_merge_rolls_back_failed_role_and_pauses_the_rest(fleet: FakeFleet) -> None:
    r = Relocator(fleet, fleet.journal_dir)
    trees = {k: r.current_tree(k, SRC) for k in ("notes-server", "feed-server", "chat-server")}
    items = []
    for role in ("notes-server", "feed-server", "chat-server"):
        p = r.plan(role, TGT)
        items.append((p, r.approve(p, p["approval_phrase"])))
    fleet.inject(4, "fail", role="feed-server")
    batch = r.merge(items)
    assert batch["status"] == "paused" and batch["paused_after"] == 1
    assert [x["status"] for x in batch["results"]] == ["moved", "rolled-back", "paused"]
    assert fleet.placement("notes-server") == TGT
    assert_rolled_back(fleet, r, "feed-server", trees["feed-server"])
    assert fleet.placement("chat-server") == SRC and fleet.service_state(SRC, "chat-server") == "up"
    assert not data_dir(fleet, "chat-server", TGT).exists() and r.current_tree("chat-server", SRC) == trees["chat-server"]
    for role, tree in trees.items():  # no source is ever deleted
        assert data_dir(fleet, role, SRC).is_dir() and r.current_tree(role, SRC) == tree
    assert [e["status"] for e in r.journal.read() if e["kind"] == "batch"] == ["paused"]


# ---- CLI (dry-run fake fleet only) --------------------------------------------------------------------------------------
def test_cli_relocate_dry_run_flow(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    f = str(tmp_path / "demo")
    assert cli.main(["relocate", "demo-fleet", "--fleet", f]) == 0
    capsys.readouterr()
    assert cli.main(["relocate", "plan", "--fleet", f, "--role", "wiki-library", "--target", TGT]) == 3
    assert cli.main(["relocate", "plan", "--fleet", f, "--role", "notes-server", "--target", "airhub"]) == 3
    capsys.readouterr()
    assert cli.main(["relocate", "plan", "--fleet", f, "--role", "notes-server", "--target", TGT]) == 0
    plan = json.loads(capsys.readouterr().out)
    sha = plan["sha256"][:8]
    assert cli.main(["relocate", "run", "--fleet", f, "--plan", sha, "--approve", "yes"]) == 3
    capsys.readouterr()
    assert cli.main(["relocate", "run", "--fleet", f, "--plan", sha, "--approve", plan["approval_phrase"],
                     "--inject", "3:fail"]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "rolled-back"
    assert cli.main(["relocate", "run", "--fleet", f, "--plan", sha, "--approve", plan["approval_phrase"]]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "moved"
    assert cli.main(["relocate", "status", "--fleet", f]) == 0
    assert "moved" in capsys.readouterr().out
    out = tmp_path / "state" / "relocation.json"
    assert cli.main(["relocate", "export", "--fleet", f, "--out", str(out)]) == 0
    v = json.loads(out.read_text())
    assert v["schema"] == "ops-relocation-view/1" and v["dry_run"] is True and v["journal"]["mode"] == "600"
    assert [m["status"] for m in v["moves"]] == ["moved", "rolled-back"] and v["frozen"][0]["role"] == "notes-server"
    assert cli.main(["act", "--plan", sha, "--step", "1"]) == 3  # no forced command / envelope: refused
