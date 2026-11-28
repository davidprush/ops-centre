"""ops-core 0.7.0 (S16.1): the ``ops-act`` contract. Exact argv only; the envelope's plan hash, typed phrase, TTL,
roles, hosts and per-step operations are all rechecked by the agent before anything runs."""

from __future__ import annotations

import copy
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from ops_core.actgate import (
    ALL_OPS,
    EXECUTION_WINDOW_S,
    READ_OPS,
    ROLLBACK_STEP,
    STEP_OPS,
    ActRefused,
    act_argv,
    approval_record,
    check_envelope,
    envelope,
    moveback_phrase,
    moveback_plan,
    moveback_sha,
    parse_act_argv,
)
from ops_core.relocate import APPROVAL_TTL_S, plan_sha

NOW = datetime(2026, 11, 28, 22, 0, tzinfo=UTC)


def mkplan(**over: Any) -> dict[str, Any]:
    p: dict[str, Any] = {"schema": "ops-reloc-plan/1", "role": "ops-collector", "source": "airhub",
                         "target": "alphapro", "class": "service", "ok": True, "steps": ["1", "2"]}
    p.update(over)
    p["sha256"] = plan_sha(p)
    return p


def env(plan: dict[str, Any], ops: list[str] | None = None, kind: str = "move", at: datetime = NOW,
        ttl: float = APPROVAL_TTL_S) -> dict[str, Any]:
    return envelope(plan, approval_record(kind, plan, at, ttl), [{"op": o} for o in (ops or ["ping"])])


# ---- argv ---------------------------------------------------------------------------------------------------------
def test_only_the_exact_act_argv_is_accepted() -> None:
    sha = "a" * 64
    assert parse_act_argv(act_argv(sha, 3)) == (sha, 3)
    assert act_argv(sha, 9) == f"ops-agent act --plan {sha} --step 9"


@pytest.mark.parametrize("cmd", [
    None, "", "id", "sh", "/bin/sh -c id", "rsync --server -vlogDtpre.iLsfxC . /tmp", "scp -t /tmp",
    "internal-sftp", "/usr/libexec/sftp-server", "ops-agent act", "ops-agent read-only",
    "ops-agent act --plan " + "a" * 64, "ops-agent act --plan " + "a" * 64 + " --step 3; id",
    "ops-agent act --plan " + "A" * 64 + " --step 3", "ops-agent act --plan " + "a" * 63 + " --step 3",
    "ops-agent act --plan " + "a" * 64 + " --step 0", "ops-agent act --plan " + "a" * 64 + " --step 10",
    "ops-agent act --step 3 --plan " + "a" * 64, "ops-agent act --plan " + "a" * 64 + " --step 3 --x",
    "ops-agent act --plan '" + "a" * 64,
])
def test_anything_else_is_refused(cmd: str | None) -> None:
    with pytest.raises(ActRefused):
        parse_act_argv(cmd)


# ---- envelope -----------------------------------------------------------------------------------------------------
def test_a_good_move_envelope_names_this_macs_side() -> None:
    p = mkplan()
    assert check_envelope(env(p), p["sha256"], 1, "airhub", NOW)[1:] == ("move", "source")
    assert check_envelope(env(p), p["sha256"], 1, "alphapro", NOW)[1:] == ("move", "target")
    with pytest.raises(ActRefused, match="not part of the plan"):
        check_envelope(env(p), p["sha256"], 1, "airclient", NOW)


def test_missing_wrong_or_expired_approval_is_refused() -> None:
    p = mkplan()
    e = env(p)
    for mutate, why in (
        (lambda d: d.pop("approval"), "approval record"),
        (lambda d: d["approval"].update(kind="yes"), "approval kind"),
        (lambda d: d["approval"].update(phrase="APPROVE MOVE ops-collector alphapro 00000000"), "phrase"),
        (lambda d: d["approval"].update(plan_sha256="b" * 64), "different plan hash"),
        (lambda d: d["approval"].update(ttl_s=APPROVAL_TTL_S + 1), "TTL"),
        (lambda d: d["approval"].update(ttl_s=0), "TTL"),
        (lambda d: d["approval"].update(approved_at="soon"), "timestamp"),
        (lambda d: d.update(schema="ops-act-envelope/2"), "envelope"),
        (lambda d: d.update(ops=[]), "operation"),
    ):
        d = copy.deepcopy(e)
        mutate(d)
        with pytest.raises(ActRefused, match=why):
            check_envelope(d, p["sha256"], 1, "airhub", NOW)
    late = NOW + timedelta(seconds=APPROVAL_TTL_S + EXECUTION_WINDOW_S + 1)
    with pytest.raises(ActRefused, match="expired"):
        check_envelope(e, p["sha256"], 1, "airhub", late)
    check_envelope(e, p["sha256"], 1, "airhub", late - timedelta(seconds=2))  # still inside the execution window
    with pytest.raises(ActRefused, match="future"):
        check_envelope(e, p["sha256"], 1, "airhub", NOW - timedelta(seconds=120))


def test_a_changed_plan_or_source_is_refused() -> None:
    p = mkplan()
    e = env(p)
    changed = copy.deepcopy(e)
    changed["plan"]["source"] = "airclient"  # the body no longer matches its own hash
    with pytest.raises(ActRefused, match="plan changed"):
        check_envelope(changed, p["sha256"], 1, "airclient", NOW)
    other = mkplan(source="airclient")  # a different, self-consistent plan under the old argv hash
    with pytest.raises(ActRefused, match="different plan hash"):
        check_envelope(env(other), p["sha256"], 1, "airclient", NOW)
    failing = mkplan(ok=False)
    with pytest.raises(ActRefused, match="failing checks"):
        check_envelope(env(failing), failing["sha256"], 1, "airhub", NOW)


@pytest.mark.parametrize("over,why", [
    ({"role": "nuzehub-server"}, "locked until S23"),
    ({"role": "ollama"}, "not enabled"),
    ({"class": "pinned-host"}, "pinned"),
    ({"source": "mediaserver"}, "observe-only"),
    ({"target": "mediaserver"}, "observe-only"),
    ({"target": "botmachine"}, "BotMachine"),
    ({"source": "botmachine"}, "BotMachine"),
])
def test_refused_roles_and_hosts(over: dict[str, Any], why: str) -> None:
    p = mkplan(**over)
    with pytest.raises(ActRefused, match=why):
        check_envelope(env(p), p["sha256"], 1, str(p["source"]), NOW)


def test_unknown_ops_and_ops_outside_their_step_are_refused() -> None:
    p = mkplan()
    with pytest.raises(ActRefused, match="unknown operation"):
        check_envelope(env(p, ["shell"]), p["sha256"], 1, "airhub", NOW)
    for op in ("exec", "rsync", "scp", "sftp", "id", "pty"):
        assert op not in ALL_OPS
    with pytest.raises(ActRefused, match="not allowed in step 1"):
        check_envelope(env(p, ["rmtree"]), p["sha256"], 1, "airhub", NOW)
    with pytest.raises(ActRefused, match="not allowed in step 2"):
        check_envelope(env(p, ["svc_stop"]), p["sha256"], 2, "airhub", NOW)
    for step, allowed in STEP_OPS.items():
        assert READ_OPS <= allowed
        check_envelope(env(p, sorted(allowed)), p["sha256"], step, "airhub", NOW)
    assert "rmtree" in STEP_OPS[ROLLBACK_STEP] and all("rmtree" not in STEP_OPS[s] for s in range(1, 9))


def test_move_back_has_its_own_hash_phrase_and_step() -> None:
    mv = mkplan()
    body = moveback_plan("ops-collector", "alphapro", "airhub", mv["sha256"], "2026-12-05T22:00:00Z")
    sha = moveback_sha(body)
    assert moveback_phrase(body) == f"APPROVE MOVE BACK ops-collector airhub {sha[:8]}"
    e = env(body, ["svc_stop", "replace"], kind="move-back")
    assert check_envelope(e, sha, ROLLBACK_STEP, "airhub", NOW)[1:] == ("move-back", "target")
    with pytest.raises(ActRefused, match="only the move-back step"):
        check_envelope(e, sha, 2, "airhub", NOW)
    forward = copy.deepcopy(e)
    forward["approval"] = approval_record("move", mv, NOW)  # a forward approval cannot authorise a move back
    with pytest.raises(ActRefused):
        check_envelope(forward, sha, ROLLBACK_STEP, "airhub", NOW)
    wrong = copy.deepcopy(e)
    wrong["approval"]["phrase"] = approval_record("move", mv, NOW)["phrase"]
    with pytest.raises(ActRefused, match="phrase"):
        check_envelope(wrong, sha, ROLLBACK_STEP, "airhub", NOW)
    with pytest.raises(ValueError):
        approval_record("finalise", mv, NOW)
