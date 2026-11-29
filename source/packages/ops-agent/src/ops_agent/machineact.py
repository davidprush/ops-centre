"""Machine actions on the fake / scratch fleet (S15, Spec 2.1 §5.9): rename, change-IP, merge, remove and add.

Every action is **Plan -> Approve -> execute** through the relocation engine's own journal (``relocate.jsonl``, mode
``0600``, scrubbed, ``ops-reloc-event/1`` kind ``action``) and fleet-wide lock (one move or action at a time). Nothing
here writes ``fleet.json``, the host map, the SSHush fleet file, the ssh aliases or ``known_hosts`` before a typed
approval; the GUI (ops-web) only asks for a plan, records the typed phrase and asks this module to execute.

* **Rename:** display name in the host map + fleet entry, the SSHush fleet entry and ssh alias, a ``known_hosts``
  refresh for ``<new>.local``; the old ``.local`` name stays an alias for 7 days. The macOS ComputerName /
  LocalHostName change is a one-line ``scutil`` paste block (admin password typed by David on that Mac; never stored
  or asked for here).
* **Change IP:** the new address is tested (ping + an ssh banner) **before** anything switches; then the host map and
  SSHush fleet move to it and the old address stays a fallback until the new one has answered for 24 h. LAN changes
  stay on the router (DHCP reservation: a documented step, never an automated write); Thunderbolt Bridge changes are a
  ``networksetup -setmanual`` paste block.
* **Merge roles into...:** a batch of relocation plans for every movable role on the machine, a combined RAM / disk
  check on the target, pinned roles listed (never moved); sequential, and on a failure the failed role rolls back and
  the batch pauses (Decision 10).
* **Remove computer:** refused while the machine still holds a service or pinned role; then ``removed``, polling off,
  history kept; ``authorized_keys`` clean-up on the other Macs goes through SSHush (``authkeys`` approval paste block).
* **Add computer:** SSHush onboarding paste block (key, fleet entry, SSHush approval), the ``ops-agent`` install paste
  block (with its pre-check), then the first sample; a new machine stays ``observe-only`` until its first good sample.
  A machine standing in for MediaServer stays observe-only (Decision 17).

Real fleet ids are refused unless ``real_fleet=True`` (the explicit opt-in, not exercised in S15).
"""

from __future__ import annotations

import ipaddress
import json
import os
import shlex
import socket
import subprocess
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from ops_core.actions import (
    ACTIONS,
    ALIAS_DAYS,
    FALLBACK_ANSWER_S,
    IFACES,
    NAME_RE,
    ActionApproval,
    ActionExpired,
    ActionRefused,
    approve_action,
    build_action_plan,
    check_approval,
    machine_refusal,
)
from ops_core.relocate import (
    LIVE_LOCKED_ROLES,
    Approval,
    FleetLock,
    Journal,
    LockHeld,
    RelocationRefused,
    Relocator,
    approval_phrase,
    host_refusal,
)

from .relocfleet import FakeFleet, _atomic_json

Probe = Callable[[str, int], dict[str, bool]]
MEDIA_IDS: tuple[str, ...] = ("mediaserver",)


def _iso(when: datetime) -> str:
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def real_probe(address: str, ssh_port: int) -> dict[str, bool]:
    """Ping once and read an ssh banner on ``address:ssh_port`` (loopback addresses only on the fake fleet)."""
    ping = subprocess.run(["/sbin/ping", "-c", "1", "-t", "2", address], capture_output=True,
                          check=False).returncode == 0
    ok = False
    try:
        with socket.create_connection((address, ssh_port), timeout=3) as s:
            s.settimeout(3)
            ok = s.recv(64).startswith(b"SSH-")
    except OSError:
        ok = False
    return {"ping": ping, "ssh": ok}


# ---- paste blocks (admin steps David runs on the Mac itself; the builder never runs them on a real Mac) -------------
PRECHECK = """# pre-check: docked, Ollama answering (LM Studio only a silent fallback), swap 0.00M; stops if not
ops_precheck() {
  local swap; swap=$(/usr/sbin/sysctl -n vm.swapusage | /usr/bin/awk '{print $6}')
  [[ $swap == 0.00M ]] || { print -r -- "STOP: swap is $swap (needs 0.00M); nothing was changed."; return 1; }
  /usr/bin/pmset -g batt | /usr/bin/grep -q "AC Power" \\
    || { print -r -- "STOP: not docked (on battery); nothing was changed."; return 1; }
  /usr/bin/curl -fsS -m 3 http://127.0.0.1:11434/api/version >/dev/null 2>&1 \\
    || /usr/bin/curl -fsS -m 3 http://127.0.0.1:1234/v1/models >/dev/null 2>&1 \\
    || { print -r -- "STOP: no local model server answering (Ollama default); nothing was changed."; return 1; }
  print -r -- "pre-check ok: docked, model server answering, swap 0.00M ($(TZ=America/New_York /bin/date '+%H:%M ET'))"
}"""


def block(kind: str, **kw: str) -> dict[str, str]:
    """One admin paste block. ``OPS_DRY_RUN=1`` prints the admin command instead of running it (the tested mode)."""
    run = 'if [[ -n ${OPS_DRY_RUN:-} ]]; then print -r -- "DRY-RUN: $CMD"; else eval "$CMD"; fi'
    if kind == "rename":
        title = f"Rename this Mac to {kw['new']} (scutil; macOS asks for the admin password itself)"
        cmd = (f"sudo /usr/sbin/scutil --set ComputerName {kw['new']} && sudo /usr/sbin/scutil --set LocalHostName "
               f"{kw['new']} && sudo /usr/sbin/scutil --set HostName {kw['new']}.local")
    elif kind == "change-ip-thunderbolt":
        title = "Set the Thunderbolt Bridge address (networksetup; macOS asks for the admin password itself)"
        cmd = (f'sudo /usr/sbin/networksetup -setmanual "Thunderbolt Bridge" {kw["address"]} '
               f'{kw.get("mask", "255.255.255.0")}')
    elif kind == "add-agent":
        title = f"Install ops-agent {kw['version']} on the new Mac (pre-check first, staged in TMPDIR)"
        cmd = (f'STAGE=$(/usr/bin/mktemp -d "${{TMPDIR:-/tmp}}/ops-agent-install.XXXX") && /usr/bin/python3 -m venv '
               f'"$STAGE/venv" && "$STAGE/venv/bin/python" -m pip install -q {kw["wheels"]} && '
               '"$STAGE/venv/bin/ops-agent" '
               '--version')
    elif kind == "sshush-onboard":
        title = f"SSHush onboarding for {kw['machine']} (key, fleet entry, SSHush approval)"
        cmd = f"sshush onboard {kw['machine']} --approve"
    elif kind == "sshush-authkeys":
        title = f"Remove {kw['machine']}'s key from the other Macs' authorized_keys (SSHush authkeys approval)"
        cmd = f"sshush authkeys remove {kw['machine']} --approve"
    else:
        raise ValueError(kind)
    text = "\n".join([f"# Ops Centre S15 - {title}", PRECHECK, "ops_precheck || return 1 2>/dev/null || exit 1",
                      f"CMD={shlex.quote(cmd)}", run])
    return {"id": kind, "title": title, "text": text}


LAN_NOTE = ("LAN address: change the DHCP reservation on the router (documented router step; Ops Centre never writes "
            "the router).")


@dataclass
class ActionResult:
    action_id: str
    kind: str
    machine: str
    status: str
    detail: str = ""
    changes: list[str] = field(default_factory=list)
    batch: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


class MachineActions:
    """Plan / approve / execute machine actions on one fake fleet folder (``FakeFleet``)."""

    def __init__(self, fleet: FakeFleet, clock: Callable[[], datetime] | None = None, probe: Probe | None = None,
                 real_fleet: bool = False, relocator: Relocator | None = None) -> None:
        self.fleet = fleet
        self.root = fleet.root
        self.clock = clock or (lambda: datetime.now(UTC))
        self.probe = probe or real_probe
        self.real_fleet = real_fleet
        self.journal = Journal(fleet.journal_dir)
        self.lock = FleetLock(fleet.journal_dir)
        self.rel = relocator or Relocator(fleet, fleet.journal_dir, clock=self.clock)

    # ---- fleet side files (written only by execute) ----
    def _doc(self) -> dict[str, Any]:
        return self.fleet._load()

    def _side(self, name: str) -> dict[str, Any]:
        p = self.root / name
        if not p.is_file():
            return {}
        data: dict[str, Any] = json.loads(p.read_text(encoding="utf-8"))
        return data

    def sshush(self) -> dict[str, Any]:
        return self._side("sshush-fleet.json") or {"schema": "sshush-fleet/1", "hosts": {}}

    def hostmap(self) -> dict[str, Any]:
        return self._side("hostmap.json") or {"schema": "ops-hostmap/1", "hosts": {}}

    def _host(self, machine: str) -> dict[str, Any]:
        h = (self._doc().get("hosts") or {}).get(machine)
        if not isinstance(h, dict):
            raise ActionRefused(f"{machine} is not in this fleet")
        return h

    def _jw(self, aid: str, machine: str, status: str, detail: str, **extra: Any) -> None:
        self.journal.write("action", aid, machine, status, detail=detail, **extra)

    # ---- plan ----
    def plan(self, kind: str, machine: str, payload: Mapping[str, Any] | None = None) -> dict[str, Any]:
        payload = dict(payload or {})
        aid = "act-" + uuid.uuid4().hex[:8]
        fn = getattr(self, "_plan_" + kind.replace("-", "_"), None) if kind in ACTIONS else None
        if fn is None:
            raise ActionRefused(f"unknown machine action {kind!r}")
        why = machine_refusal(machine, self.real_fleet)
        if why:
            self._jw(aid, "unknown", "refused", f"{kind}: real fleet id refused", action=kind)
            raise ActionRefused(why)
        try:
            p: dict[str, Any] = fn(machine, payload)
        except RelocationRefused as exc:
            self._jw(aid, machine if machine.islower() else "unknown", "refused", f"{kind}: {exc}", action=kind)
            raise
        self._jw(aid, machine, "planned" if p["ok"] else "checks-failed", f"{kind} plan {p['sha256'][:8]}",
                 action=kind, plan_sha256=p["sha256"])
        return p

    def _build(self, kind: str, machine: str, payload: dict[str, Any], preview: list[str],
               checks: list[dict[str, Any]], blocks: Sequence[dict[str, str]] = (),
               extra: Sequence[str] = ()) -> dict[str, Any]:
        return build_action_plan(kind, machine, payload, self._doc(), preview=preview, checks=checks,
                                 paste_blocks=blocks, extra_hosts=extra, now=self.clock(), real_fleet=self.real_fleet)

    def _plan_rename(self, machine: str, p: dict[str, Any]) -> dict[str, Any]:
        new = str(p.get("new_name") or "")
        if not NAME_RE.match(new):
            raise ActionRefused("new name must be 1-63 letters, digits or '-' (macOS LocalHostName rules)")
        h = self._host(machine)
        old = str(h.get("display_name") or machine)
        if new == old:
            raise ActionRefused(f"{machine} is already called {new}")
        until = _iso(self.clock() + timedelta(days=ALIAS_DAYS))
        preview = [f"display name {old} -> {new} (host map + fleet entry)",
                   f"SSHush fleet entry + ssh alias: {new.lower()}.local; {old.lower()}.local kept as an alias until "
                   f"{until} ({ALIAS_DAYS} days)",
                   f"known_hosts refreshed for {new.lower()}.local (same host key)",
                   "macOS ComputerName / LocalHostName: one-line scutil paste block (never stored, never asked for)"]
        return self._build("rename", machine, {"new_name": new, "old_name": old, "alias_until": until}, preview,
                           [{"id": "name-free", "ok": all(str(x.get("display_name") or n) != new for n, x in
                                                          (self._doc().get("hosts") or {}).items()),
                             "detail": "no other machine uses the name"}], [block("rename", new=new)])

    def _plan_change_ip(self, machine: str, p: dict[str, Any]) -> dict[str, Any]:
        new, iface = str(p.get("address") or ""), str(p.get("iface") or "lan")
        if iface not in IFACES:
            raise ActionRefused(f"interface must be one of {IFACES}")
        try:
            ipaddress.ip_address(new)
        except ValueError:
            raise ActionRefused("new address is not an IP address") from None
        why = host_refusal(machine, new, self.real_fleet)
        if why and not self.real_fleet:
            raise ActionRefused(why)
        h = self._host(machine)
        old = str(h.get("address") or "")
        if new == old:
            raise ActionRefused(f"{machine} already uses that address")
        preview = [f"{machine}: new {iface} address recorded; tested (ping + ssh) before anything switches",
                   "then the host map and SSHush fleet entry move to the new address",
                   "the old address stays a fallback until the new one has answered for 24 h"]
        blocks: list[dict[str, str]] = []
        if iface == "thunderbolt":
            blocks.append(block("change-ip-thunderbolt", address=new))
        else:
            preview.append(LAN_NOTE)
        return self._build("change-ip", machine, {"address": new, "old_address": old, "iface": iface}, preview,
                           [{"id": "status", "ok": h.get("status") != "removed", "detail": str(h.get("status"))}],
                           blocks)

    def _roles_on(self, machine: str) -> list[tuple[str, dict[str, Any]]]:
        out = []
        for rid, host in sorted((self._doc().get("placements") or {}).items()):
            if host == machine:
                out.append((rid, self.fleet.role(rid)))
        return out

    def _plan_merge(self, machine: str, p: dict[str, Any]) -> dict[str, Any]:
        into = str(p.get("into") or "")
        if into == machine:
            raise ActionRefused("merge target is the same machine")
        tgt = self._host(into)
        if tgt.get("status") == "observe-only":
            raise ActionRefused(f"{into} is observe-only: nothing is ever placed there")
        roles = self._roles_on(machine)
        pinned = [r for r, d in roles if str(d.get("class")).startswith("pinned-")]
        locked = [r for r, _ in roles if r in LIVE_LOCKED_ROLES]
        movable = [r for r, d in roles if d.get("class") == "service" and r not in locked]
        plans = []
        for r in movable:
            plans.append(self.rel.plan(r, into))
        need_disk = sum(float((d.get("requires") or {}).get("disk_free_gb") or 0) for r, d in roles if r in movable)
        need_ram = sum(float((d.get("requires") or {}).get("ram_free_gb") or 0) for r, d in roles if r in movable)
        facts = self.fleet.facts(into)
        disk, ram = float(facts.get("disk_free_gb") or 0), float(facts.get("ram_free_gb") or 0)
        checks = [{"id": "combined-disk", "ok": need_disk <= disk, "detail": f"needs {need_disk:g} GB, {disk:g} free"},
                  {"id": "combined-ram", "ok": need_ram <= ram, "detail": f"needs {need_ram:g} GB, {ram:g} free"},
                  {"id": "role-plans", "ok": all(x["ok"] for x in plans) and bool(plans),
                   "detail": f"{len(plans)} movable role plan(s)"}]
        preview = [f"move {r} -> {into} (plan {x['sha256'][:8]})" for r, x in zip(movable, plans, strict=True)]
        preview += [f"{r}: pinned, stays on {machine}" for r in pinned]
        preview += [f"{r}: live move locked until {LIVE_LOCKED_ROLES[r]}, stays" for r in locked]
        preview.append("sequential; on a failure that role rolls back and the batch pauses (Decision 10)")
        return self._build("merge", machine, {"into": into, "roles": movable, "pinned": pinned, "locked": locked,
                                              "plans": [x["sha256"] for x in plans]}, preview, checks, extra=[into])

    def _plan_remove(self, machine: str, p: dict[str, Any]) -> dict[str, Any]:
        h = self._host(machine)
        if h.get("status") == "removed":
            raise ActionRefused(f"{machine} is already removed")
        held = [(r, str(d.get("class"))) for r, d in self._roles_on(machine)
                if d.get("class") == "service" or str(d.get("class")).startswith("pinned-")]
        if held:
            names = ", ".join(f"{r} ({c})" for r, c in held)
            raise ActionRefused(f"{machine} still holds {names}: move or stop them first (Merge roles into... or "
                                "Relocate), then remove")
        preview = [f"{machine} marked removed; polling stops; its history is kept",
                   "authorized_keys clean-up on the other Macs goes through SSHush (authkeys approval paste block)"]
        return self._build("remove", machine, {}, preview, [{"id": "no-roles", "ok": True, "detail": "no roles"}],
                           [block("sshush-authkeys", machine=machine)])

    def _plan_add(self, machine: str, p: dict[str, Any]) -> dict[str, Any]:
        if machine in (self._doc().get("hosts") or {}):
            raise ActionRefused(f"{machine} is already in the fleet")
        address = str(p.get("address") or "127.0.0.1")
        why = host_refusal(machine, address, self.real_fleet)
        if why and not self.real_fleet:
            raise ActionRefused(why)
        stands = str(p.get("stands_in_for") or "")
        from ops_agent import __version__ as agent_version
        from ops_core import __version__ as core_version

        wheels = f"ops_core-{core_version}-py3-none-any.whl ops_agent-{agent_version}-py3-none-any.whl"
        preview = [f"1. SSHush onboarding for {machine}: key, fleet entry, SSHush approval (paste block)",
                   f"2. install ops-agent {agent_version} with the pre-check (paste block)",
                   "3. first sample; the machine stays observe-only until its first good sample"]
        if stands in MEDIA_IDS:
            preview.append("stands in for MediaServer: stays observe-only after the first sample (Decision 17)")
        return self._build("add", machine, {"address": address, "stands_in_for": stands}, preview,
                           [{"id": "name-free", "ok": True, "detail": "new fleet id"}],
                           [block("sshush-onboard", machine=machine),
                            block("add-agent", version=agent_version, wheels=wheels)])

    # ---- approve ----
    def approve(self, plan: Mapping[str, Any], typed: str) -> ActionApproval:
        try:
            a = approve_action(plan, typed, self.clock())
        except ActionRefused as exc:
            self._jw("approve", str(plan.get("machine") or "unknown"), "refused", str(exc))
            raise
        self._jw("approve", a.machine, "approved", f"{a.kind} plan {a.plan_sha256[:8]} approved",
                 plan_sha256=a.plan_sha256)
        return a

    # ---- execute ----
    def execute(self, plan: Mapping[str, Any], approval: ActionApproval) -> ActionResult:
        kind, machine = str(plan["kind"]), str(plan["machine"])
        aid = "act-" + uuid.uuid4().hex[:8]
        try:
            check_approval(plan, approval, self._doc(), self.clock())
        except ActionExpired as exc:
            self._jw(aid, machine, "expired", str(exc), action=kind)
            raise
        except ActionRefused as exc:
            self._jw(aid, machine, "refused", str(exc), action=kind)
            raise
        if kind == "merge":  # each role move takes the fleet lock itself, one at a time
            return self._exec_merge(aid, plan)
        try:
            with self.lock.hold(aid, machine):
                res: ActionResult = getattr(self, "_exec_" + kind.replace("-", "_"))(aid, plan)
        except LockHeld as exc:
            self._jw(aid, machine, "refused", str(exc), action=kind)
            raise
        self._jw(aid, machine, res.status, res.detail or "; ".join(res.changes)[:240], action=kind,
                 plan_sha256=str(plan["sha256"]))
        return res

    def _write_side(self, name: str, data: dict[str, Any]) -> None:
        _atomic_json(self.root / name, data, 0o600)

    def _exec_rename(self, aid: str, plan: Mapping[str, Any]) -> ActionResult:
        m, pl = str(plan["machine"]), plan["payload"]
        new, old, until = str(pl["new_name"]), str(pl["old_name"]), str(pl["alias_until"])

        def fn(d: dict[str, Any]) -> None:
            h = d["hosts"][m]
            h["display_name"] = new
            h["aliases"] = [a for a in h.get("aliases") or [] if a.get("name") != f"{new.lower()}.local"]
            h["aliases"].append({"name": f"{old.lower()}.local", "until": until})
        self.fleet._edit(fn)
        hm = self.hostmap()
        hm.setdefault("hosts", {}).setdefault(m, {})["display_name"] = new
        self._write_side("hostmap.json", hm)
        ss = self.sshush()
        e = ss.setdefault("hosts", {}).setdefault(m, {})
        e["hostname"] = f"{new.lower()}.local"
        e["aliases"] = sorted({*e.get("aliases", []), new.lower(), f"{old.lower()}.local"})
        e["alias_until"] = {f"{old.lower()}.local": until}
        self._write_side("sshush-fleet.json", ss)
        kh = self.root / "known_hosts"
        lines = kh.read_text(encoding="utf-8").splitlines() if kh.is_file() else []
        key = next((ln.split(" ", 1)[1] for ln in lines if ln.startswith(f"{old.lower()}.local ")),
                   "ssh-ed25519 fake-fleet-host-key")
        lines = [ln for ln in lines if not ln.startswith(f"{new.lower()}.local ")] + [f"{new.lower()}.local {key}"]
        kh.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.chmod(kh, 0o600)
        return ActionResult(aid, "rename", m, "done", f"{old} -> {new}; alias {old.lower()}.local until {until}",
                            [f"display name {new}", f"sshush hostname {new.lower()}.local",
                             f"known_hosts {new.lower()}.local", f"alias {old.lower()}.local until {until}"])

    def alias_active(self, machine: str, alias: str, now: datetime) -> bool:
        for a in self._host(machine).get("aliases") or []:
            if a.get("name") == alias:
                return now <= _parse(str(a["until"]))
        return False

    def _exec_change_ip(self, aid: str, plan: Mapping[str, Any]) -> ActionResult:
        m, pl = str(plan["machine"]), plan["payload"]
        new, old = str(pl["address"]), str(pl["old_address"])
        port = int(self._host(m).get("ssh_port") or 22)
        got = self.probe(new, port)
        if not (got.get("ping") and got.get("ssh")):
            return ActionResult(aid, "change-ip", m, "failed",
                                f"new address did not answer (ping {got.get('ping')}, ssh {got.get('ssh')}); "
                                "nothing switched")
        now = _iso(self.clock())

        def fn(d: dict[str, Any]) -> None:
            h = d["hosts"][m]
            h["address"] = new
            h["address_fallback"] = {"address": old, "new_first_answered": now, "retire_after_s": FALLBACK_ANSWER_S}
        self.fleet._edit(fn)
        hm = self.hostmap()
        hm.setdefault("hosts", {}).setdefault(m, {})[str(pl["iface"])] = new
        self._write_side("hostmap.json", hm)
        ss = self.sshush()
        e = ss.setdefault("hosts", {}).setdefault(m, {})
        e["address"], e["fallback_address"] = new, old
        self._write_side("sshush-fleet.json", ss)
        return ActionResult(aid, "change-ip", m, "done", "new address tested (ping + ssh) then switched; old address "
                            "kept as fallback until 24 h of answers", ["address switched", "fallback kept"])

    def record_answer(self, machine: str, answered: bool) -> str:
        """The collector reports whether the new address answered. A miss restarts the 24 h window; 24 h of answers
        retire the fallback. Returns ``kept`` or ``retired``."""
        now = self.clock()
        state = {"v": "kept"}

        def fn(d: dict[str, Any]) -> None:
            fb = d["hosts"][machine].get("address_fallback")
            if not fb:
                state["v"] = "none"
                return
            if not answered:
                fb["new_first_answered"] = _iso(now)
            elif (now - _parse(str(fb["new_first_answered"]))).total_seconds() >= float(fb["retire_after_s"]):
                d["hosts"][machine].pop("address_fallback")
                state["v"] = "retired"
        self.fleet._edit(fn)
        return state["v"]

    def _exec_merge(self, aid: str, plan: Mapping[str, Any]) -> ActionResult:
        m, pl = str(plan["machine"]), plan["payload"]
        items: list[tuple[Mapping[str, Any], Approval]] = []
        for r in pl["roles"]:
            p = self.rel.plan(str(r), str(pl["into"]))
            if p["sha256"] not in pl["plans"]:
                self._jw(aid, m, "expired", f"merge: plan for {r} changed since approval", action="merge")
                raise ActionExpired(f"approval expired: the plan for {r} changed since the merge was approved")
            items.append((p, self.rel.approve(p, approval_phrase(p))))
        batch = self.rel.merge(items)
        status = "done" if batch["status"] == "done" else "paused"
        res = ActionResult(aid, "merge", m, status, f"{len(items)} role(s) -> {pl['into']}: {batch['status']}",
                           [f"{r['role']}: {r['status']}" for r in batch["results"]], batch)
        self._jw(aid, m, status, res.detail, action="merge", plan_sha256=str(plan["sha256"]))
        return res

    def _exec_remove(self, aid: str, plan: Mapping[str, Any]) -> ActionResult:
        m = str(plan["machine"])
        now = _iso(self.clock())

        def fn(d: dict[str, Any]) -> None:
            h = d["hosts"][m]
            h["status"], h["polling"], h["removed_at"] = "removed", False, now
        self.fleet._edit(fn)
        return ActionResult(aid, "remove", m, "done", "marked removed; polling stopped; history kept; SSHush authkeys "
                            "clean-up is a paste block", ["status removed", "polling off"])

    def _exec_add(self, aid: str, plan: Mapping[str, Any]) -> ActionResult:
        m, pl = str(plan["machine"]), plan["payload"]

        def fn(d: dict[str, Any]) -> None:
            d["hosts"][m] = {"stands_in_for": pl["stands_in_for"] or None, "address": pl["address"],
                             "status": "observe-only", "link": "up", "polling": True, "onboarding": "awaiting-sample",
                             "facts": {}}
        self.fleet._edit(fn)
        (self.root / "hosts" / m).mkdir(parents=True, exist_ok=True)
        ss = self.sshush()
        ss.setdefault("hosts", {})[m] = {"hostname": pl["address"], "approval": "pending (SSHush onboarding block)"}
        self._write_side("sshush-fleet.json", ss)
        return ActionResult(aid, "add", m, "done", "added observe-only until its first good sample",
                            ["fleet entry (observe-only)", "SSHush entry pending its approval"])

    def record_sample(self, machine: str, good: bool) -> str:
        """First good sample of an added machine: ``observe-only`` -> ``active`` (MediaServer stand-ins stay)."""
        state = {"v": ""}

        def fn(d: dict[str, Any]) -> None:
            h = d["hosts"][machine]
            if h.get("onboarding") != "awaiting-sample" or not good:
                state["v"] = str(h.get("status"))
                return
            h.pop("onboarding")
            if h.get("stands_in_for") not in MEDIA_IDS:
                h["status"] = "active"
            state["v"] = str(h["status"])
        self.fleet._edit(fn)
        return state["v"]
