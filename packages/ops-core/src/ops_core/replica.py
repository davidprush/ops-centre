"""Replica add / remove (S14, Spec 2.1 §14): a checksum-verified copy of a replica role's data on a second host, with a
typed approval for each action and the primary left 100% untouched.

* **Plan** (``ops-replica-plan/1``): action (``add`` / ``remove``), role, primary (the role's placement), target, data
  paths, file / byte counts, secret-pattern files excluded (count only), the primary tree SHA-256 and a SHA-256 over
  the plan. Refused at plan time: roles that are not replica roles (``*-replica``), ``pinned-*`` roles, observe-only
  targets, real Macs unless the live driver opted in, non-loopback fake hosts, and paths outside the target HOME.
* **Typed approval:** exactly ``APPROVE ADD REPLICA <role> <target> <sha256[:8]>`` or ``APPROVE REMOVE REPLICA ...``,
  bound to the plan hash and the primary tree hash (``Approval``, 15 minutes).
* **Add:** sync (secret patterns excluded) into the target's staging folder, refuse if a secret-pattern file reached
  staging, verify the staging tree against the primary, promote it to the replica path, verify again, record it.
  A failure discards the staging copy only. The primary is fingerprinted before and after (it must be identical).
* **Remove:** the replica folder is set aside in the target's ``.ops-relocate/discarded`` (never ``rm``), the record
  is dropped, and the primary is fingerprinted before and after.

Every step goes to the same mode-``0600`` scrubbed journal as moves, under the same fleet-wide lock.
"""

from __future__ import annotations

import hashlib
import re
import time
import uuid
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .relocate import (
    APPROVAL_TTL_S,
    FAKE_HOST,
    REAL_HOSTS,
    Approval,
    ApprovalExpired,
    FileEntry,
    FleetLock,
    Journal,
    RelocationRefused,
    StepFailed,
    _iso,
    _norm_patterns,
    _rel_home,
    _under,
    canonical,
    fs_of,
    host_refusal,
    is_live,
    is_secret_path,
    staging_dir,
    tree_sha256,
)
from .scrub import scrub_obj

REPLICA_SCHEMA = "ops-replica-plan/1"
REPLICA_ROLE = re.compile(r"^[a-z0-9-]{1,48}-replica$")
ACTIONS: tuple[str, ...] = ("add", "remove")


def replica_phrase(plan: Mapping[str, Any]) -> str:
    return f"APPROVE {str(plan['action']).upper()} REPLICA {plan['role']} {plan['target']} {str(plan['sha256'])[:8]}"


def replica_sha(plan: Mapping[str, Any]) -> str:
    body = {k: v for k, v in plan.items() if k not in ("sha256", "approval_phrase", "created_at")}
    return hashlib.sha256(canonical(body).encode()).hexdigest()


def _paths(role: Mapping[str, Any]) -> list[tuple[int, str]]:
    return [(i, _rel_home(str(p))) for i, p in enumerate((role.get("data") or {}).get("paths") or [])]


def _excludes(role: Mapping[str, Any]) -> list[str]:
    return [str(x) for x in (role.get("data") or {}).get("exclude") or []]


def build_replica_plan(drv: Any, role_id: str, target: str, action: str,
                       now: datetime | None = None) -> dict[str, Any]:
    """A deterministic, scrubbed ``ops-replica-plan/1`` (raises ``RelocationRefused`` on a plan-time rule)."""
    if action not in ACTIONS:
        raise RelocationRefused(f"replica action must be one of {', '.join(ACTIONS)}")
    live = is_live(drv)
    if not drv.dry_run and not live:
        raise RelocationRefused("replicas need a dry-run fake fleet or a live ssh driver")
    if not REPLICA_ROLE.match(role_id):
        raise RelocationRefused(f"role {role_id} is not a replica role (*-replica)")
    role = drv.role(role_id)
    cls = str(role.get("class"))
    if cls.startswith("pinned-"):
        raise RelocationRefused(f"role {role_id} is {cls}: pinned roles never get replicas")
    real_fleet = live and bool(getattr(drv, "real_fleet", False))
    hosts = drv.hosts()
    primary = drv.placement(role_id)
    if primary is None:
        raise RelocationRefused(f"role {role_id} has no primary placement")
    for name in (primary, target):
        hv = hosts.get(name)
        if real_fleet and name in REAL_HOSTS:
            why = None if hv is not None else f"{name} is not in this live fleet"
        elif name in REAL_HOSTS or not FAKE_HOST.match(name) or hv is None:
            why = host_refusal(name, None) or f"{name} is not in the fleet"
        else:
            why = host_refusal(name, hv.address)
        if why:
            raise RelocationRefused(why)
    if primary == target:
        raise RelocationRefused(f"{target} already holds the primary of {role_id}")
    t = hosts[target]
    if t.status == "observe-only":
        raise RelocationRefused(f"{target} is observe-only: nothing is ever placed there")
    if t.status != "active":
        raise RelocationRefused(f"{target} is {t.status}")
    have = {str(r.get("host")) for r in getattr(drv, "replicas", lambda _r: [])(role_id)}
    if action == "add" and target in have:
        raise RelocationRefused(f"{target} already holds a replica of {role_id}")
    if action == "remove" and target not in have:
        raise RelocationRefused(f"{target} holds no recorded replica of {role_id}")
    fs = fs_of(drv)
    excl = _excludes(role)
    paths, files = [], []
    excluded = 0
    for i, rel in _paths(role):
        rp = drv.data_path(role_id, target, rel)
        if not _under(rp, t.home):
            raise RelocationRefused(f"replica path {i} on {target} is outside that host's HOME")
        sel = fs.select(primary, drv.data_path(role_id, primary, rel), excl)
        excluded += sel.excluded
        files += [FileEntry(f"{i}/{f.rel}", f.size, f.sha256) for f in sel.files]
        present = fs.exists(target, rp)
        if action == "add" and present:
            raise RelocationRefused(f"replica path {i} already exists on {target}")
        paths.append({"index": i, "path": rel, "files": len(sel.files), "bytes": sel.bytes, "present": present})
    body: dict[str, Any] = {
        "schema": REPLICA_SCHEMA, "action": action, "live": live, "role": role_id, "primary": primary,
        "target": target, "data": {"paths": paths, "files": len(files), "bytes": sum(f.size for f in files),
                                   "excluded_secret_files": excluded},
        "primary_tree_sha256": tree_sha256(files),
    }
    body, _ = scrub_obj(body)
    body["sha256"] = hashlib.sha256(canonical(body).encode()).hexdigest()
    body["approval_phrase"] = replica_phrase(body)
    body["created_at"] = _iso(now)
    return body


def approve_replica(plan: Mapping[str, Any], typed: str, now: datetime | None = None,
                    ttl_s: float = APPROVAL_TTL_S) -> Approval:
    if replica_sha(plan) != plan.get("sha256"):
        raise RelocationRefused("replica plan hash does not match its body")
    if typed != replica_phrase(plan):
        raise RelocationRefused("approval phrase does not match: type exactly " + replica_phrase(plan))
    return Approval(str(plan["sha256"]), str(plan["primary_tree_sha256"]), str(plan["role"]), str(plan["target"]),
                    now or datetime.now(UTC), ttl_s)


class ReplicaManager:
    """Plans, approves, adds and removes replicas, journalling every action under the fleet-wide move lock."""

    def __init__(self, drv: Any, journal_dir: Path, clock: Callable[[], datetime] | None = None) -> None:
        if not drv.dry_run and not is_live(drv):
            raise RelocationRefused("replicas need a dry-run fake fleet or a live ssh driver")
        self.drv = drv
        self.fs = fs_of(drv)
        self.journal = Journal(journal_dir)
        self.lock = FleetLock(journal_dir)
        self.clock = clock or (lambda: datetime.now(UTC))

    def plan(self, role_id: str, target: str, action: str) -> dict[str, Any]:
        mid = "rp-" + uuid.uuid4().hex[:8]
        try:
            p = build_replica_plan(self.drv, role_id, target, action, self.clock())
        except RelocationRefused as exc:
            self.journal.write("refused", mid, role_id, "refused", detail=str(exc))
            raise
        self.journal.write("plan", mid, role_id, "ok", detail=f"replica {action} {p['primary']} -> {target} plan "
                           f"{p['sha256'][:8]}", plan_sha256=p["sha256"], files=p["data"]["files"])
        return p

    def approve(self, plan: Mapping[str, Any], typed: str) -> Approval:
        try:
            a = approve_replica(plan, typed, self.clock())
        except RelocationRefused as exc:
            self.journal.write("refused", "approve", str(plan.get("role")), "refused", detail=str(exc))
            raise
        self.journal.write("approve", "approve", a.role, "ok", detail=f"replica plan {a.plan_sha256[:8]} approved",
                           plan_sha256=a.plan_sha256)
        return a

    def fingerprint(self, role_id: str, host: str) -> str:
        """Primary fingerprint: the secret-filtered tree hash plus the name of every file (secret ones included)."""
        role = self.drv.role(role_id)
        h = hashlib.sha256()
        for i, rel in _paths(role):
            p = self.drv.data_path(role_id, host, rel)
            sel = self.fs.select(host, p, _excludes(role))
            h.update(f"{i}\0{tree_sha256(sel.files)}\0".encode())
            for name in self.fs.files(host, p):
                h.update(f"{i}/{name}\n".encode())
        return h.hexdigest()

    def _check(self, plan: Mapping[str, Any], approval: Approval, mid: str) -> None:
        role_id = str(plan["role"])
        if approval.plan_sha256 != plan.get("sha256") or replica_sha(plan) != plan.get("sha256"):
            self.journal.write("refused", mid, role_id, "refused", detail="approval is for a different plan")
            raise RelocationRefused("approval is bound to a different plan")
        if approval.expired(self.clock()):
            self.journal.write("expired", mid, role_id, "expired", detail="approval too old")
            raise ApprovalExpired("approval expired (too old); plan again")
        fresh = build_replica_plan(self.drv, role_id, str(plan["target"]), str(plan["action"]), self.clock())
        if fresh["primary_tree_sha256"] != approval.source_tree_sha256 or fresh["sha256"] != approval.plan_sha256:
            self.journal.write("expired", mid, role_id, "expired", detail="primary data or plan changed")
            raise ApprovalExpired("approval expired: the primary data or the plan changed since it was approved")

    def add(self, plan: Mapping[str, Any], approval: Approval) -> dict[str, Any]:
        mid = "ra-" + uuid.uuid4().hex[:10]
        if plan.get("action") != "add":
            raise RelocationRefused("this is not an add plan")
        with self.lock.hold(mid, str(plan["role"])):
            self._check(plan, approval, mid)
            return self._add(plan, mid)

    def _add(self, plan: Mapping[str, Any], mid: str) -> dict[str, Any]:
        role_id, primary, target = str(plan["role"]), str(plan["primary"]), str(plan["target"])
        role = self.drv.role(role_id)
        excl = _excludes(role)
        t = self.drv.hosts()[target]
        t0 = time.monotonic()
        before = self.fingerprint(role_id, primary)
        res: dict[str, Any] = {"replica_id": mid, "action": "add", "role": role_id, "primary": primary,
                               "target": target,
                               "plan_sha256": plan["sha256"], "live": bool(plan.get("live")), "started_at": _iso(),
                               "excluded_secret_files": int(plan["data"]["excluded_secret_files"]),
                               "files": int(plan["data"]["files"]), "bytes": int(plan["data"]["bytes"])}
        stage = staging_dir(t, role_id)
        promoted: list[Path] = []
        try:
            if not self.drv.reachable(target):
                raise StepFailed(f"{target} cannot be reached")
            for i, rel in _paths(role):
                src = self.drv.data_path(role_id, primary, rel)
                sel = self.fs.select(primary, src, excl)
                dst = stage / str(i)
                self.fs.mkdirs(target, dst)
                sync_between = getattr(self.drv, "sync_between", None)
                if sync_between is not None:
                    sync_between(primary, src, [f.rel for f in sel.files], target, dst, _norm_patterns(excl))
                else:
                    self.drv.sync(src, [f.rel for f in sel.files], dst, _norm_patterns(excl))
                present = self.fs.files(target, dst)
                if any(is_secret_path(r, excl) for r in present):
                    raise StepFailed("a secret-pattern file reached the replica staging; refusing")
                got = self.fs.select(target, dst, excl)
                if tree_sha256(got.files) != tree_sha256(sel.files):
                    raise StepFailed(f"replica checksum mismatch on data path {i}")
                rp = self.drv.data_path(role_id, target, rel)
                self.fs.replace(target, dst, rp)
                promoted.append(rp)
                final = self.fs.select(target, rp, excl)
                if tree_sha256(final.files) != tree_sha256(sel.files):
                    raise StepFailed(f"replica checksum mismatch after promote on data path {i}")
            self.fs.rmdir_if_empty(target, stage)
            secrets_on_replica = sum(1 for _, rel in _paths(role)
                                     for r in self.fs.files(target, self.drv.data_path(role_id, target, rel))
                                     if is_secret_path(r, excl))
            if secrets_on_replica:
                raise StepFailed("secret-pattern files found on the replica; refusing")
            rec = {"host": target, "added_at": _iso(self.clock()), "tree_sha256": plan["primary_tree_sha256"],
                   "files": res["files"], "status": "added"}
            self.drv.set_replica(role_id, target, rec)
            res.update(status="replica-added", checksum_match=True, secret_files_on_replica=0)
        except (StepFailed, OSError) as exc:
            for rp in promoted:  # set aside, never delete
                aside = t.home / ".ops-relocate" / "discarded" / f"{role_id}-{uuid.uuid4().hex[:8]}"
                if self.fs.exists(target, rp):
                    self.fs.replace(target, rp, aside)
            if self.fs.exists(target, stage):
                self.fs.rmtree(target, stage)
            res.update(status="rolled-back", checksum_match=False, reason=str(exc)[:200])
        after = self.fingerprint(role_id, primary)
        res.update(primary_fingerprint_before=before, primary_fingerprint_after=after,
                   primary_untouched=before == after, ms=round((time.monotonic() - t0) * 1000, 1),
                   finished_at=_iso())
        self.journal.write("replica", mid, role_id, res["status"], ms=res["ms"],
                           detail=f"add replica {primary} -> {target}: {res['status']}; primary untouched "
                                  f"{res['primary_untouched']}", primary_untouched=res["primary_untouched"],
                           checksum_match=bool(res.get("checksum_match")))
        clean, _ = scrub_obj(res)
        out: dict[str, Any] = clean
        return out

    def remove(self, plan: Mapping[str, Any], approval: Approval) -> dict[str, Any]:
        mid = "rr-" + uuid.uuid4().hex[:10]
        if plan.get("action") != "remove":
            raise RelocationRefused("this is not a remove plan")
        role_id, primary, target = str(plan["role"]), str(plan["primary"]), str(plan["target"])
        with self.lock.hold(mid, role_id):
            self._check(plan, approval, mid)
            if not self.drv.reachable(target):
                raise RelocationRefused(f"{target} cannot be reached; reconnect it first")
            role = self.drv.role(role_id)
            t = self.drv.hosts()[target]
            t0 = time.monotonic()
            before = self.fingerprint(role_id, primary)
            aside_paths = []
            for _i, rel in _paths(role):
                rp = self.drv.data_path(role_id, target, rel)
                if self.fs.exists(target, rp):
                    aside = t.home / ".ops-relocate" / "discarded" / f"{role_id}-replica-{uuid.uuid4().hex[:8]}"
                    self.fs.replace(target, rp, aside)
                    aside_paths.append("~/" + aside.relative_to(t.home).as_posix())
            self.drv.set_replica(role_id, target, None)
            gone = not any(self.fs.exists(target, self.drv.data_path(role_id, target, rel)) for _, rel in _paths(role))
            after = self.fingerprint(role_id, primary)
            res: dict[str, Any] = {
                "replica_id": mid, "action": "remove", "role": role_id, "primary": primary, "target": target,
                "plan_sha256": plan["sha256"], "live": bool(plan.get("live")),
                "status": "replica-removed" if gone and before == after else "needs-attention",
                "set_aside": aside_paths, "primary_fingerprint_before": before, "primary_fingerprint_after": after,
                "primary_untouched": before == after, "ms": round((time.monotonic() - t0) * 1000, 1),
                "finished_at": _iso()}
            self.journal.write("replica", mid, role_id, res["status"], ms=res["ms"],
                               detail=f"remove replica on {target}: {res['status']}; set aside, not deleted",
                               primary_untouched=res["primary_untouched"])
            clean, _ = scrub_obj(res)
            out: dict[str, Any] = clean
            return out
