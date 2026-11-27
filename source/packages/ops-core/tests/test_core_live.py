"""ops-core 0.4.0 (S14): the live-relocation gates and the replica plan / approval rules, without any host."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from ops_core.relocate import (
    EVENT_KINDS,
    LIVE_LOCKED_ROLES,
    LIVE_ROLES,
    OUTCOMES,
    RelocationRefused,
    host_refusal,
    is_live,
    live_role_refusal,
    plan_sha,
)
from ops_core.replica import REPLICA_ROLE, approve_replica, replica_phrase, replica_sha
from ops_core.validate import schema_errors


class _Drv:
    def __init__(self, live: bool, dry_run: bool) -> None:
        self.live, self.dry_run = live, dry_run


def test_live_roles_and_the_nuzehub_lock() -> None:
    assert LIVE_ROLES == ("ops-collector",)
    assert LIVE_LOCKED_ROLES == {"nuzehub-server": "S23"}
    assert live_role_refusal("ops-collector") is None
    why = live_role_refusal("nuzehub-server") or ""
    assert "locked until S23" in why and "dry-run plans on the fake fleet stay available" in why
    assert "not enabled for live relocation" in (live_role_refusal("wiki-library") or "")


def test_is_live_needs_both_flags() -> None:
    assert is_live(_Drv(True, False))
    assert not is_live(_Drv(True, True)) and not is_live(_Drv(False, False)) and not is_live(object())


def test_real_hosts_only_with_explicit_opt_in() -> None:
    assert "real fleet Mac" in (host_refusal("alphapro", "127.0.0.1") or "")
    assert host_refusal("alphapro", None, real_fleet=True) is None
    assert host_refusal("fake-a", "127.0.0.1") is None
    assert host_refusal("fake-a", "127.0.0.1", real_fleet=True) is None
    assert "non-loopback" in (host_refusal("fake-a", "192.0.2.7") or "")


def test_new_journal_kinds_and_outcomes() -> None:
    assert {"backup", "replica"} <= set(EVENT_KINDS)
    assert {"replica-added", "replica-removed", "moved-back"} <= set(OUTCOMES)


def _replica_plan(action: str = "add") -> dict[str, Any]:
    body: dict[str, Any] = {
        "schema": "ops-replica-plan/1", "action": action, "live": True, "role": "wikipedia-replica",
        "primary": "fake-airhub", "target": "fake-alphapro",
        "data": {"paths": [{"index": 0, "path": "ops-data/wikipedia-replica", "files": 2, "bytes": 10,
                            "present": action == "remove"}],
                 "files": 2, "bytes": 10, "excluded_secret_files": 4},
        "primary_tree_sha256": "a" * 64,
    }
    body["sha256"] = replica_sha(body)
    body["approval_phrase"] = replica_phrase(body)
    body["created_at"] = "2026-11-27T22:00:00Z"
    return body


@pytest.mark.parametrize("action", ["add", "remove"])
def test_replica_plan_schema_and_typed_phrase(action: str) -> None:
    p = _replica_plan(action)
    assert schema_errors("ops-replica-plan/1", p) == []
    assert p["approval_phrase"] == f"APPROVE {action.upper()} REPLICA wikipedia-replica fake-alphapro {p['sha256'][:8]}"
    a = approve_replica(p, p["approval_phrase"], now=datetime(2026, 11, 27, tzinfo=UTC))
    assert a.plan_sha256 == p["sha256"] and a.source_tree_sha256 == "a" * 64
    with pytest.raises(RelocationRefused, match="does not match"):
        approve_replica(p, p["approval_phrase"].replace("REPLICA", "replica"))
    tampered = dict(p, target="fake-other")
    with pytest.raises(RelocationRefused, match="hash"):
        approve_replica(tampered, p["approval_phrase"])


def test_replica_role_names() -> None:
    assert REPLICA_ROLE.match("wikipedia-replica") and not REPLICA_ROLE.match("ops-collector")
    assert not REPLICA_ROLE.match("Wiki-replica") and not REPLICA_ROLE.match("-replica")


def test_observed_is_outside_the_plan_hash() -> None:
    body: dict[str, Any] = {"schema": "ops-reloc-plan/1", "role": "x"}
    base = plan_sha(body)
    assert plan_sha(dict(body, observed={"disk": "12 GB free"}, created_at="t", sha256="s")) == base
