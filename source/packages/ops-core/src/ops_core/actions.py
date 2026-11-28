"""Machine-action plans and typed approvals (S15, Spec 2.1 §5.9): rename, change-IP, merge, remove and add.

Every GUI computer action is **Plan -> Approve -> execute**. ``build_action_plan`` turns a request into a deterministic,
scrubbed ``ops-action-plan/1`` document: the machine, the action payload, a human preview, the checks, the admin paste
blocks (never run by the builder), and a ``binding_sha256`` over the slice of the fleet the action depends on (the
machine's own entry and the roles placed on it). ``approve_action`` accepts only the exact typed phrase
``APPROVE <VERB> <machine> <plan_sha256[:8]>`` (``RENAME``, ``CHANGE-IP``, ``MERGE``, ``REMOVE``, ``ADD``); the approval
expires when the plan or that fleet slice changes, or after ``APPROVAL_TTL_S``. Routine collector writes (status and
samples) are not part of the slice, so they never expire a pending approval.

Real fleet ids are refused unless the caller passes ``real_fleet=True`` (the explicit opt-in); the S15 build only ever
exercises the fake / scratch fleet. Importing this module starts nothing.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from .relocate import APPROVAL_TTL_S, FAKE_HOST, REAL_HOSTS, RelocationRefused, canonical
from .scrub import scan_obj, scrub_obj
from .validate import schema_errors

ACTION_SCHEMA = "ops-action-plan/1"
ACTIONS: tuple[str, ...] = ("rename", "change-ip", "merge", "remove", "add")
VERBS: dict[str, str] = {"move": "MOVE", "rename": "RENAME", "change-ip": "CHANGE-IP", "merge": "MERGE",
                         "remove": "REMOVE", "add": "ADD"}
ALIAS_DAYS = 7  # the old name stays an alias for 7 days after a rename
FALLBACK_ANSWER_S = 24 * 3600.0  # the old address stays a fallback until the new one has answered for 24 h
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,62}$")  # macOS LocalHostName rules
IFACES: tuple[str, ...] = ("lan", "thunderbolt")


class ActionRefused(RelocationRefused):
    """A machine action is refused before anything changes."""


class ActionExpired(ActionRefused):
    """The plan or the fleet slice it binds to changed (or the approval is too old): nothing ran."""


def machine_refusal(name: str, real_fleet: bool = False) -> str | None:
    """Real fleet ids are refused without the explicit opt-in; anything else must be a ``fake-*`` id."""
    if name in REAL_HOSTS:
        return None if real_fleet else (f"{name} is a real fleet machine: S15 GUI actions run on the fake / scratch "
                                        "fleet only (pass the explicit --real-fleet opt-in)")
    if not FAKE_HOST.match(name):
        return f"{name!r} is not a fake fleet id (fake-<name>)"
    return None


def fleet_slice(fleet: Mapping[str, Any], machine: str, extra: Sequence[str] = ()) -> dict[str, Any]:
    """The part of a fleet document an action on ``machine`` depends on: that host entry (and any ``extra`` hosts) and
    the roles placed on them. Collector status / sample files are never part of it."""
    hosts = fleet.get("hosts") or {}
    names = [machine, *extra]
    keep = ("address", "status", "display_name", "aliases", "address_fallback", "polling", "stands_in_for", "link")
    sl = {n: {k: (hosts.get(n) or {}).get(k) for k in keep} for n in names}
    placed = {r: h for r, h in sorted((fleet.get("placements") or {}).items()) if h in names}
    return {"hosts": sl, "placements": placed}


def binding_sha(fleet: Mapping[str, Any], machine: str, extra: Sequence[str] = ()) -> str:
    return hashlib.sha256(canonical(fleet_slice(fleet, machine, extra)).encode()).hexdigest()


def action_phrase(kind: str, machine: str, sha: str) -> str:
    return f"APPROVE {VERBS[kind]} {machine} {sha[:8]}"


def action_plan_sha(plan: Mapping[str, Any]) -> str:
    body = {k: v for k, v in plan.items() if k not in ("sha256", "approval_phrase", "created_at")}
    return hashlib.sha256(canonical(body).encode()).hexdigest()


def _iso(when: datetime) -> str:
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_action_plan(kind: str, machine: str, payload: Mapping[str, Any], fleet: Mapping[str, Any], *,
                      preview: Sequence[str], checks: Sequence[Mapping[str, Any]], paste_blocks: Sequence[Mapping[str,
                      Any]] = (), extra_hosts: Sequence[str] = (), now: datetime | None = None,
                      real_fleet: bool = False) -> dict[str, Any]:
    """A deterministic, scrubbed ``ops-action-plan/1`` (raises ``ActionRefused`` on a plan-time rule)."""
    if kind not in ACTIONS:
        raise ActionRefused(f"unknown machine action {kind!r}")
    for name in (machine, *extra_hosts):
        why = machine_refusal(name, real_fleet)
        if why:
            raise ActionRefused(why)
    body: dict[str, Any] = {
        "schema": ACTION_SCHEMA, "kind": kind, "machine": machine, "payload": dict(payload),
        "preview": [str(x)[:200] for x in preview],
        "checks": [{"id": str(c["id"]), "ok": bool(c["ok"]), "detail": str(c.get("detail", ""))[:160]} for c in checks],
        "paste_blocks": [{"id": str(b["id"]), "title": str(b["title"]), "text": str(b["text"])} for b in paste_blocks],
        "extra_hosts": list(extra_hosts), "real_fleet": bool(real_fleet),
        "binding_sha256": binding_sha(fleet, machine, extra_hosts),
    }
    body["ok"] = all(c["ok"] for c in body["checks"])
    body, _ = scrub_obj(body)
    body["sha256"] = hashlib.sha256(canonical(body).encode()).hexdigest()
    body["approval_phrase"] = action_phrase(kind, machine, body["sha256"])
    body["created_at"] = _iso(now or datetime.now(UTC))
    return body


def action_plan_errors(plan: Any) -> list[str]:
    out = schema_errors(ACTION_SCHEMA, plan)
    if isinstance(plan, dict) and not out and action_plan_sha(plan) != plan.get("sha256"):
        out.append("sha256: does not match the plan body")
    f = scan_obj(plan)
    return sorted(set(out + ([f"secret-like content: {f.summary()}"] if f else [])))


@dataclass(frozen=True)
class ActionApproval:
    plan_sha256: str
    binding_sha256: str
    kind: str
    machine: str
    approved_at: datetime
    ttl_s: float = APPROVAL_TTL_S

    def expired(self, now: datetime) -> bool:
        return (now - self.approved_at).total_seconds() > self.ttl_s


def approve_action(plan: Mapping[str, Any], typed: str, now: datetime | None = None,
                   ttl_s: float = APPROVAL_TTL_S) -> ActionApproval:
    """The typed approval, bound to the plan hash and the fleet slice. Anything but the exact phrase is refused."""
    if action_plan_sha(plan) != plan.get("sha256"):
        raise ActionRefused("plan hash does not match its body")
    if not plan.get("ok"):
        raise ActionRefused("plan has failing checks; nothing to approve")
    want = action_phrase(str(plan["kind"]), str(plan["machine"]), str(plan["sha256"]))
    if typed != want:
        raise ActionRefused("approval phrase does not match: type exactly " + want)
    return ActionApproval(str(plan["sha256"]), str(plan["binding_sha256"]), str(plan["kind"]), str(plan["machine"]),
                          now or datetime.now(UTC), ttl_s)


def check_approval(plan: Mapping[str, Any], approval: ActionApproval, fleet: Mapping[str, Any],
                   now: datetime) -> None:
    """Raise ``ActionExpired`` when the approval no longer holds for ``plan`` against the current ``fleet``."""
    if approval.plan_sha256 != plan.get("sha256") or action_plan_sha(plan) != plan.get("sha256"):
        raise ActionRefused("approval is bound to a different plan")
    if approval.expired(now):
        raise ActionExpired("approval expired (too old); plan again")
    if binding_sha(fleet, str(plan["machine"]), [str(x) for x in plan.get("extra_hosts") or []]) \
            != approval.binding_sha256:
        raise ActionExpired("approval expired: the machine's fleet entry or placements changed since the plan")
