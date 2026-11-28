"""ops-core 0.5.0 (S15): machine-action plans / typed approvals and the collector-role approval binding."""

from __future__ import annotations

import copy
from datetime import UTC, datetime, timedelta

import pytest

from ops_core.actions import (
    ActionExpired,
    ActionRefused,
    action_plan_errors,
    approve_action,
    build_action_plan,
    check_approval,
    machine_refusal,
)
from ops_core.relocate import (
    ROUTINE_WRITE_PATTERNS,
    binding_sha,
    is_routine_path,
    plan_sha,
    routine_patterns,
)

NOW = datetime(2026, 11, 28, 5, 0, tzinfo=UTC)
FLEET = {"hosts": {"fake-a": {"address": "127.0.0.1", "status": "active", "stands_in_for": "airhub"},
                   "fake-b": {"address": "127.0.0.1", "status": "active"}},
         "placements": {"notes-server": "fake-a", "feed-server": "fake-b"}}


def _plan(kind: str = "rename", machine: str = "fake-a", **kw):
    return build_action_plan(kind, machine, {"new_name": "Hub2"}, FLEET, preview=["x"],
                             checks=[{"id": "ok", "ok": True, "detail": ""}], now=NOW, **kw)


@pytest.mark.parametrize("kind,verb", [("rename", "RENAME"), ("change-ip", "CHANGE-IP"), ("merge", "MERGE"),
                                       ("remove", "REMOVE"), ("add", "ADD")])
def test_plan_is_valid_and_phrase_names_verb_and_machine(kind: str, verb: str) -> None:
    p = _plan(kind)
    assert action_plan_errors(p) == []
    assert p["approval_phrase"] == f"APPROVE {verb} fake-a {p['sha256'][:8]}"


def test_only_the_exact_phrase_approves() -> None:
    p = _plan()
    for bad in ("", p["approval_phrase"].lower(), p["approval_phrase"] + " ", "APPROVE MOVE fake-a " + p["sha256"][:8]):
        with pytest.raises(ActionRefused):
            approve_action(p, bad, NOW)
    a = approve_action(p, p["approval_phrase"], NOW)
    assert a.machine == "fake-a" and a.kind == "rename"


def test_approval_expires_on_fleet_slice_change_or_age_not_on_other_machines() -> None:
    p = _plan()
    a = approve_action(p, p["approval_phrase"], NOW)
    check_approval(p, a, FLEET, NOW + timedelta(seconds=60))
    other = copy.deepcopy(FLEET)
    other["hosts"]["fake-b"]["status"] = "undocked"  # another machine's status: not this action's slice
    check_approval(p, a, other, NOW + timedelta(seconds=60))
    changed = copy.deepcopy(FLEET)
    changed["hosts"]["fake-a"]["address"] = "127.0.0.9"
    with pytest.raises(ActionExpired):
        check_approval(p, a, changed, NOW)
    moved = copy.deepcopy(FLEET)
    moved["placements"]["feed-server"] = "fake-a"
    with pytest.raises(ActionExpired):
        check_approval(p, a, moved, NOW)
    with pytest.raises(ActionExpired):
        check_approval(p, a, FLEET, NOW + timedelta(seconds=901))  # deterministic clock, no wall-clock race


def test_tampered_plan_is_refused() -> None:
    p = _plan()
    a = approve_action(p, p["approval_phrase"], NOW)
    p2 = dict(p, payload={"new_name": "Other"})
    assert action_plan_errors(p2)
    with pytest.raises(ActionRefused):
        check_approval(p2, a, FLEET, NOW)


def test_real_fleet_ids_need_the_explicit_flag() -> None:
    for real in ("airhub", "alphapro", "airclient", "mediaserver", "botmachine"):
        assert machine_refusal(real) is not None
        assert machine_refusal(real, real_fleet=True) is None
        with pytest.raises(ActionRefused, match="real fleet"):
            _plan(machine=real)
    assert machine_refusal("not-fake") is not None


def test_failing_checks_cannot_be_approved() -> None:
    p = build_action_plan("remove", "fake-a", {}, FLEET, preview=[], checks=[{"id": "x", "ok": False, "detail": ""}],
                          now=NOW)
    with pytest.raises(ActionRefused, match="failing checks"):
        approve_action(p, p["approval_phrase"], NOW)


def test_collector_binding_ignores_routine_writes_but_not_real_changes() -> None:
    assert routine_patterns({"app": "ops-collector"}) == ROUTINE_WRITE_PATTERNS
    assert routine_patterns({"app": "sample-notes"}) == ()
    for rel in ("fleet.json", "health.json", "alerts.json", "history.jsonl", "journal/events.jsonl"):
        assert is_routine_path(rel, ROUTINE_WRITE_PATTERNS), rel
    assert not is_routine_path("history/README.md", ROUTINE_WRITE_PATTERNS)
    body = {"schema": "ops-reloc-plan/1", "role": "ops-collector", "target": "fake-b", "itemize_sha256": "a" * 64,
            "itemize_lines": 3, "source_tree_sha256": "b" * 64, "estimated_downtime_s": 2.1,
            "data": {"files": 3, "bytes": 10, "paths": [{"index": 0, "path": "x", "files": 3, "bytes": 10}]}}
    b0 = binding_sha(body, "c" * 64)
    noisy = dict(body, itemize_sha256="d" * 64, itemize_lines=5, source_tree_sha256="e" * 64,
                 estimated_downtime_s=2.4, data={"files": 5, "bytes": 99,
                                                 "paths": [{"index": 0, "path": "x", "files": 5, "bytes": 99}]})
    assert binding_sha(noisy, "c" * 64) == b0  # a collector cycle moved only routine-write fields
    assert binding_sha(dict(body, target="fake-c"), "c" * 64) != b0  # a real plan change
    assert binding_sha(body, "f" * 64) != b0  # a non-routine source file changed
    assert plan_sha(dict(body, sha256="0" * 64, binding={"sha256": b0})) == plan_sha(dict(body, sha256="0" * 64))
