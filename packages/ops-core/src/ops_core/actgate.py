"""The ``ops-act`` contract (S16.1, Spec 2.1 §5.4, §10.2): what ``ops-agent act`` accepts and checks.

The ``ops-act`` key's forced command (written by SSHush 1.1.2) is ``<HOME>/.local/bin/ops-agent act``. The only
accepted ``SSH_ORIGINAL_COMMAND`` is the exact argv ``ops-agent act --plan <sha256> --step <n>``. The request body on
stdin is an ``ops-act-envelope/1``: the approved plan, its approval record and a list of operations. The agent
recomputes the plan hash, checks the typed phrase and the approval age with its own clock, checks the step against
the operations it allows, and only then runs anything. Everything here is pure (no I/O) so both ends share it.

Two plan kinds:

* ``move``: an ``ops-reloc-plan/1`` (its ``sha256`` is the argv hash; phrase ``APPROVE MOVE <role> <target> <sha8>``);
* ``move-back``: an ``ops-act-moveback/1`` body (hash of its canonical JSON; phrase
  ``APPROVE MOVE BACK <role> <to> <sha8>``), which has its own typed approval.

Steps 1-8 are the engine steps; 9 is rollback (and the move-back session). Read operations are allowed in every
step; each mutating operation only in the steps that need it.
"""

from __future__ import annotations

import hashlib
import re
import shlex
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from .relocate import APPROVAL_TTL_S, LIVE_LOCKED_ROLES, approval_phrase, canonical, live_role_refusal, plan_sha

ENVELOPE_SCHEMA = "ops-act-envelope/1"
MOVEBACK_SCHEMA = "ops-act-moveback/1"
RESULT_SCHEMA = "ops-act-result/1"
MAX_ENVELOPE_BYTES = 64 * 1024 * 1024
EXECUTION_WINDOW_S = 1800.0  # an approved move may still be running (or rolling back) this long after its TTL
ROLLBACK_STEP = 9
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
OBSERVE_ONLY = frozenset({"mediaserver"})
PINNED_TO_BOTMACHINE = frozenset({"botmachine"})

READ_OPS = frozenset({"ping", "exists", "is_dir", "files", "select", "read_text", "svc_state"})
STEP_OPS: dict[int, frozenset[str]] = {
    1: READ_OPS | {"facts"},
    2: READ_OPS | {"mkdirs", "receive", "send", "unlink", "backup_copy", "write_private"},
    3: READ_OPS | {"svc_stop"},
    4: READ_OPS | {"mkdirs", "receive", "send", "unlink"},
    5: READ_OPS | {"replace", "rmdir_if_empty", "svc_start"},
    6: READ_OPS | {"svc_ready", "svc_smoke"},
    7: READ_OPS,
    8: READ_OPS | {"write_private"},
    ROLLBACK_STEP: READ_OPS | {"svc_stop", "svc_start", "replace", "rmtree", "unlink", "rmdir_if_empty"},
}
ALL_OPS = frozenset().union(*STEP_OPS.values())
MOVEBACK_STEPS = frozenset({ROLLBACK_STEP})


class ActRefused(ValueError):
    """``ops-agent act`` refuses: exit 3, journal the refusal, change nothing."""


def parse_act_argv(original: str | None) -> tuple[str, int]:
    """``(plan_sha256, step)`` from ``SSH_ORIGINAL_COMMAND``; anything but the exact act argv is refused."""
    if not original:
        raise ActRefused("no command: this key runs only 'ops-agent act --plan <sha256> --step <n>'")
    try:
        words = shlex.split(original)
    except ValueError:
        raise ActRefused("unparseable command") from None
    if len(words) != 6 or words[:3] != ["ops-agent", "act", "--plan"] or words[4] != "--step":
        raise ActRefused("refused: this key runs only 'ops-agent act --plan <sha256> --step <n>'")
    sha, step = words[3], words[5]
    if not SHA_RE.match(sha):
        raise ActRefused("refused: --plan must be a 64-character lowercase sha256")
    if not step.isdigit() or int(step) not in STEP_OPS:
        raise ActRefused("refused: --step must be 1-9")
    return sha, int(step)


def act_argv(sha: str, step: int) -> str:
    """The exact remote command the driver sends."""
    return f"ops-agent act --plan {sha} --step {int(step)}"


def moveback_plan(role: str, from_host: str, to_host: str, move_plan_sha256: str, frozen_until: str) -> dict[str, Any]:
    """The body a Move back is approved against (its own hash and phrase)."""
    return {"schema": MOVEBACK_SCHEMA, "role": role, "source": from_host, "target": to_host,
            "move_plan_sha256": move_plan_sha256, "frozen_until": frozen_until}


def moveback_sha(body: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical(dict(body)).encode()).hexdigest()


def moveback_phrase(body: Mapping[str, Any]) -> str:
    return f"APPROVE MOVE BACK {body['role']} {body['target']} {moveback_sha(body)[:8]}"


def _iso(when: datetime) -> str:
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def approval_record(kind: str, plan: Mapping[str, Any], approved_at: datetime,
                    ttl_s: float = APPROVAL_TTL_S) -> dict[str, Any]:
    """What travels with every act session: the hash, the phrase that was typed, and when."""
    if kind == "move":
        sha, phrase = str(plan["sha256"]), approval_phrase(plan)
    elif kind == "move-back":
        sha, phrase = moveback_sha(plan), moveback_phrase(plan)
    else:
        raise ValueError(f"unknown approval kind {kind}")
    return {"kind": kind, "plan_sha256": sha, "phrase": phrase, "approved_at": _iso(approved_at), "ttl_s": ttl_s}


def envelope(plan: Mapping[str, Any], approval: Mapping[str, Any], ops: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema": ENVELOPE_SCHEMA, "plan": dict(plan), "approval": dict(approval), "ops": ops}


def _parse_time(text: Any) -> datetime:
    try:
        when = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        raise ActRefused("approval time is not a timestamp") from None
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def check_envelope(env: Any, sha: str, step: int, me: str, now: datetime) -> tuple[dict[str, Any], str, str]:
    """Validate a request against the argv hash and step. Returns ``(plan, kind, side)`` where ``side`` is
    ``source`` or ``target`` (this Mac's part in the plan). Raises ``ActRefused`` on anything wrong."""
    if not isinstance(env, dict) or env.get("schema") != ENVELOPE_SCHEMA:
        raise ActRefused("not an ops-act-envelope/1 request")
    plan, appr, ops = env.get("plan"), env.get("approval"), env.get("ops")
    if not isinstance(plan, dict) or not isinstance(appr, dict) or not isinstance(ops, list) or not ops:
        raise ActRefused("request needs a plan, an approval record and at least one operation")
    kind = appr.get("kind")
    if kind == "move":
        if plan.get("schema") != "ops-reloc-plan/1" or plan_sha(plan) != plan.get("sha256"):
            raise ActRefused("plan hash does not match its body (the plan changed)")
        body_sha, phrase = str(plan["sha256"]), approval_phrase(plan)
        if not plan.get("ok"):
            raise ActRefused("plan has failing checks; it cannot have been approved")
    elif kind == "move-back":
        if plan.get("schema") != MOVEBACK_SCHEMA:
            raise ActRefused("not a move-back body")
        body_sha, phrase = moveback_sha(plan), moveback_phrase(plan)
        if step not in MOVEBACK_STEPS:
            raise ActRefused("a move-back approval runs only the move-back step")
    else:
        raise ActRefused("missing or unknown approval kind")
    if body_sha != sha or appr.get("plan_sha256") != sha:
        raise ActRefused("approval is bound to a different plan hash")
    if appr.get("phrase") != phrase:
        raise ActRefused("approval phrase does not match the plan")
    try:
        ttl = float(appr.get("ttl_s") or 0)
    except (TypeError, ValueError):
        ttl = 0.0
    if not 0 < ttl <= APPROVAL_TTL_S:
        raise ActRefused("approval TTL is missing or longer than allowed")
    age = (now - _parse_time(appr.get("approved_at"))).total_seconds()
    if age < -60:
        raise ActRefused("approval is dated in the future")
    if age > ttl + EXECUTION_WINDOW_S:
        raise ActRefused("approval expired")
    role, source, target = str(plan.get("role") or ""), str(plan.get("source") or ""), str(plan.get("target") or "")
    why = live_role_refusal(role)
    if why:
        raise ActRefused(why)
    if role in LIVE_LOCKED_ROLES:
        raise ActRefused(f"{role} is locked")
    if str(plan.get("class") or "service").startswith("pinned-"):
        raise ActRefused("pinned roles never move")
    for h in (source, target):
        if h in OBSERVE_ONLY:
            raise ActRefused(f"{h} is observe-only: nothing is ever moved to or from it")
    if target in PINNED_TO_BOTMACHINE or source in PINNED_TO_BOTMACHINE:
        raise ActRefused("BotMachine is never a source or target of a work role")
    if me == source:
        side = "source"
    elif me == target:
        side = "target"
    else:
        raise ActRefused(f"this Mac ({me or 'unknown'}) is not part of the plan")
    if not 1 <= step <= ROLLBACK_STEP:
        raise ActRefused("step out of range")
    for op in ops:
        name = op.get("op") if isinstance(op, dict) else None
        if name not in ALL_OPS:
            raise ActRefused(f"unknown operation {str(name)[:24]}")
        if name not in STEP_OPS[step]:
            raise ActRefused(f"operation {name} is not allowed in step {step}")
    return plan, str(kind), side
