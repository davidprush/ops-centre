"""The GUI actions backend (S15): Plan -> Approve -> execute, through the relocation engine only.

ops-web never changes a machine itself. A drop (or the keyboard "move to...") and every computer action only **create
a plan** here; a typed approval is **recorded** against that plan; only then can the engine be asked to execute (or the
plan be cancelled, a move be moved back, or a move be finalised with its own typed phrase). All of it runs on the fake /
scratch fleet folder given to ``ops-web serve --actions-fleet DIR`` (``ops-reloc-fleet/1``, dry-run), through
``ops_agent``'s relocation engine and machine-action executor, journalled in the engine's ``0600`` scrubbed journal.

Card ids from the collector view (``airhub``, ``alphapro``...) map to the fake host that stands in for them; a real
fleet id never reaches the engine without the explicit ``real_fleet`` opt-in. ``pinned-*`` roles refuse drags,
observe-only machines accept no drops, ``nuzehub-server`` stays locked until S23.
"""

from __future__ import annotations

import re
import threading
import uuid
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ops_core.relocate import LIVE_LOCKED_ROLES, REAL_HOSTS, RelocationRefused

KINDS: tuple[str, ...] = ("move", "rename", "change-ip", "merge", "remove", "add")
VIAS: tuple[str, ...] = ("drag-mouse", "drag-touch", "keyboard", "toolbar")
MAX_PENDING = 32


class ActionError(ValueError):
    """A request the backend refuses (HTTP 409 with the reason)."""


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:48]


class ActionsBackend:
    def __init__(self, fleet_dir: str | Path, clock: Callable[[], datetime] | None = None, probe: Any = None,
                 real_fleet: bool = False) -> None:
        from ops_agent.machineact import MachineActions
        from ops_agent.relocfleet import FakeFleet

        self.fleet = FakeFleet(fleet_dir)
        self.clock = clock or (lambda: datetime.now(UTC))
        self.real_fleet = real_fleet
        self.show_dry = False  # 0.13.11: list the fake-* stand-ins only in dry-run mode (cli.dry_run_mode)
        self.acts = MachineActions(self.fleet, clock=self.clock, probe=probe, real_fleet=real_fleet)
        self.rel = self.acts.rel
        self.pending: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    # ---- helpers ----
    def host_for(self, card_id: str) -> str:
        """Map a card id to its fake fleet host (real ids only map, never pass through, without the opt-in)."""
        hosts = self.fleet.hosts()
        if card_id in hosts:
            return card_id
        for name, hv in hosts.items():
            if hv.stands_in_for == card_id:
                return name
        if card_id in REAL_HOSTS and not self.real_fleet:
            raise ActionError(f"{card_id} is a real fleet machine with no fake stand-in: refused without --real-fleet")
        raise ActionError(f"{card_id!r} is not in the actions fleet")

    def _store(self, entry: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            while len(self.pending) >= MAX_PENDING:
                self.pending.pop(next(iter(self.pending)))
            self.pending[entry["id"]] = entry
        return entry

    def get(self, aid: str) -> dict[str, Any] | None:
        return self.pending.get(aid)

    def public(self, entry: Mapping[str, Any]) -> dict[str, Any]:
        """What the page and the JSON answer may show (no approval object, no secrets: plans are scrubbed)."""
        p = entry["plan"]
        return {"id": entry["id"], "kind": entry["kind"], "via": entry["via"], "state": entry["state"],
                "machine": entry.get("machine", ""), "role": entry.get("role", ""), "target": entry.get("target", ""),
                "phrase": p.get("approval_phrase", ""), "plan_sha256": p.get("sha256", ""), "ok": bool(p.get("ok")),
                "preview": entry.get("preview", []), "checks": p.get("checks", []),
                "paste_blocks": [{"id": b["id"], "title": b["title"]} for b in p.get("paste_blocks", [])],
                "result": entry.get("result"), "error": entry.get("error", ""),
                "approved": entry["approval"] is not None}

    # ---- plan ----
    def plan(self, req: Mapping[str, Any]) -> dict[str, Any]:
        kind, via = str(req.get("kind") or ""), str(req.get("via") or "toolbar")
        if kind not in KINDS:
            raise ActionError(f"unknown action {kind!r}")
        if via not in VIAS:
            raise ActionError(f"unknown input path {via!r}")
        aid = "ga-" + uuid.uuid4().hex[:10]
        if kind == "move":
            role = slug(str(req.get("role") or ""))
            if role in LIVE_LOCKED_ROLES:
                raise ActionError(f"{role} live moves stay locked until {LIVE_LOCKED_ROLES[role]}")
            if str(req.get("role_class") or "service").startswith("pinned-"):
                raise ActionError(f"{role} is pinned: pinned roles never move")
            target = self.host_for(str(req.get("target") or ""))
            if self.fleet.hosts()[target].status == "observe-only":
                raise ActionError(f"{target} is observe-only: it accepts no drops")
            try:
                plan = self.rel.plan(role, target)
            except RelocationRefused as exc:
                raise ActionError(str(exc)) from exc
            preview = [f"move {role}: {plan['source']} -> {target}",
                       f"{plan['data']['files']} files, {plan['data']['bytes']} bytes; "
                       f"{plan['data']['excluded_secret_files']} secret-pattern files excluded",
                       f"estimated downtime {plan['estimated_downtime_s']} s; source frozen {plan['freeze_days']} days",
                       "nothing moves until the typed approval is recorded and Execute is pressed"]
            entry = {"id": aid, "kind": kind, "via": via, "plan": plan, "approval": None, "state": "planned",
                     "role": role, "target": target, "machine": str(plan["source"]), "preview": preview}
        else:
            machine = str(req.get("machine") or "")
            machine = machine if kind == "add" else self.host_for(machine)
            payload = {k: v for k, v in (req.get("payload") or {}).items() if isinstance(v, str | int | float)}
            if kind == "merge" and "into" in payload:
                payload["into"] = self.host_for(str(payload["into"]))
            try:
                plan = self.acts.plan(kind, machine, payload)
            except RelocationRefused as exc:
                raise ActionError(str(exc)) from exc
            entry = {"id": aid, "kind": kind, "via": via, "plan": plan, "approval": None, "state": "planned",
                     "machine": machine, "preview": list(plan["preview"])}
        return self.public(self._store(entry))

    def _entry(self, aid: str) -> dict[str, Any]:
        e = self.pending.get(aid)
        if e is None:
            raise ActionError("no such pending action (plan again)")
        return e

    def approve(self, aid: str, typed: str) -> dict[str, Any]:
        e = self._entry(aid)
        if e["state"] != "planned":
            raise ActionError(f"action is {e['state']}")
        try:
            e["approval"] = (self.rel.approve(e["plan"], typed) if e["kind"] == "move"
                             else self.acts.approve(e["plan"], typed))
        except RelocationRefused as exc:
            raise ActionError(str(exc)) from exc
        e["state"] = "approved"
        return self.public(e)

    def execute(self, aid: str) -> dict[str, Any]:
        e = self._entry(aid)
        if e["approval"] is None or e["state"] != "approved":
            raise ActionError("approval card first: type the exact phrase before the engine runs")
        if self.real_fleet and self._touches_live(e):
            raise ActionError("live Mac: execute from here is not enabled (preview + paste block only; the "
                              "first live relocation waits for David's go). Run the plan's paste block.")  # OPS-POLISH-6
        e["state"] = "running"
        try:
            if e["kind"] == "move":
                res = self.rel.execute(e["plan"], e["approval"]).as_dict()
                e["result"] = {"status": res["status"], "failed_step": res["failed_step"], "reason": res["reason"],
                               "steps": res["steps"], "downtime_s": res["downtime_s"],
                               "frozen_until": res["frozen_until"], "move_id": res["move_id"]}
                e["state"] = str(res["status"])
            else:
                r = self.acts.execute(e["plan"], e["approval"]).as_dict()
                e["result"] = {"status": r["status"], "detail": r["detail"], "changes": r["changes"],
                               "batch": r["batch"]}
                e["state"] = str(r["status"])
        except RelocationRefused as exc:
            e["state"], e["error"] = "refused", str(exc)
            e["approval"] = None
        return self.public(e)

    def _touches_live(self, e: Mapping[str, Any]) -> bool:
        """True when a plan's machine, source or target is (or stands in for) one of the live Macs."""
        hosts = self.fleet.hosts()
        words = {str(v) for k, v in dict(e.get("plan") or {}).items() if k in ("machine", "source", "target", "host")
                 and isinstance(v, str)} | {str(e.get("machine") or ""), str(e.get("target") or "")}
        for w in words:
            if w in REAL_HOSTS:
                return True
            hv = hosts.get(w)
            if hv is not None and hv.stands_in_for in REAL_HOSTS:
                return True
        return False

    def cancel(self, aid: str) -> dict[str, Any]:
        e = self._entry(aid)
        if e["state"] not in ("planned", "approved"):
            raise ActionError(f"action is {e['state']}; nothing to cancel")
        e["state"], e["approval"] = "cancelled", None
        return self.public(e)

    def move_back(self, role: str, typed: str) -> dict[str, Any]:
        role = slug(role)
        want = f"APPROVE MOVE-BACK {role}"
        if typed != want:
            raise ActionError("move back phrase does not match: type exactly " + want)
        try:
            r = self.rel.move_back(role).as_dict()
        except RelocationRefused as exc:
            raise ActionError(str(exc)) from exc
        return {"status": r["status"], "downtime_s": r["downtime_s"], "move_id": r["move_id"]}

    def finalise(self, role: str, typed: str) -> dict[str, Any]:
        try:
            r = self.rel.finalise(slug(role), typed)
        except RelocationRefused as exc:
            raise ActionError(str(exc)) from exc
        return {"status": "finalised", "role": slug(role), "finalised_at": r.get("finalised_at")}

    def machines(self) -> list[dict[str, Any]]:
        doc = self.fleet._load()
        out = []
        for name, h in sorted((doc.get("hosts") or {}).items()):
            roles = sorted(r for r, p in (doc.get("placements") or {}).items() if p == name)
            out.append({"id": name, "name": str(h.get("display_name") or name), "status": str(h.get("status")),
                        "stands_in_for": h.get("stands_in_for") or "", "roles": roles})
        return out
