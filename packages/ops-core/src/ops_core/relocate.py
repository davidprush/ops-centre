"""Relocation engine (S13, Spec 2.1 §5.8): plan, typed approval, fleet-wide lock, scrubbed journal and the 8-step
state machine with an exact rollback at every step. ops-core 0.3.0 ran it in dry-run / fake-fleet mode only; **ops-core
0.4.0 (S14) adds the live SSH/rsync transport contract**: a driver with ``live = True`` and ``dry_run = False`` (the
``ops_agent.relocssh.LiveSshDriver``) runs the same eight steps over real ``ssh`` / ``rsync``, with a pre-move backup
(§14.7) before step 3, and only for the live-movable roles (``LIVE_ROLES``). ``nuzehub-server`` is locked for live moves
until S23 (``LIVE_LOCKED_ROLES``). Every 0.3.0 caller and dry-run rule is unchanged.

**ops-core 0.5.0 (S15) approval-expiry fix:** a pending typed approval is no longer expired by routine collector
writes (the 60 s status cadence or the 10 s open-window cadence). Plans of a role whose app is a collector
(``COLLECTOR_APPS``) carry an unhashed ``binding`` block: the SHA-256 of the plan body without the fields those
writes move (file counts, bytes, itemize hash, full tree hash, estimated downtime) plus the source tree hash with the
collector's routine status / sample files (``ROUTINE_WRITE_PATTERNS``) left out. The approval binds to that block,
so a collector cycle keeps it valid while a real plan change (target, checks, role, paths, switches) or a change to any
other source file still expires it. Every other role keeps the exact 0.4.0 binding (plan hash + full tree hash).

* **Step 0, plan:** role, source, target, data size, an rsync dry-run itemize hash, requirement checks, client
  switches, estimated downtime and the plan SHA-256. Refused at plan time: ``pinned-*`` (and any non-``service``)
  roles, observe-only targets, every real fleet host id and every non-loopback address, data outside the host's HOME
  unless the role's app declares ``uses_work_ssd`` and the path is on that host's configured Work SSD mount.
* **Approval:** the exact typed phrase ``APPROVE MOVE <role> <target> <plan_sha256[:8]>``, bound to the plan hash and
  to the source tree hash; a changed plan, a changed source tree or an approval older than ``APPROVAL_TTL_S`` expires
  it before anything runs.
* **Steps 1-8:** check target, pre-sync (live), stop on source, final sync + checksum, start on target, health check
  + smoke, switch clients, freeze source for 7 days (Decision 8). A failure or timeout at step *k* undoes step *k*
  and then every earlier step in reverse, and the rollback invariants (source running and unchanged, target clean and
  stopped, placement reverted) are verified. When the target cannot be reached during rollback the source is still
  restarted and the result is a red ``needs-attention`` record with exact manual recovery steps.
* **Never deletes the source.** "Move back" restores the source and reverts placement (trial writes on the target
  are set aside in a ``discarded`` folder, not deleted); "Finalise" needs its own typed approval and never runs on its
  own.
* Secret-pattern files (``SECRET_PATTERNS``, case-insensitive, any path component) are never selected, never synced
  and are refused if they ever appear in staging. Every journal record goes through the ``ops_core`` scrubber and the
  journal file is mode ``0600``.

* **Filesystem access** goes through the driver's ``fs`` (``RelocFs``) when it has one, so a live driver reads and
  changes each host's HOME over ssh; the dry-run fake fleet keeps the local ``LocalFs``.

Importing this module starts nothing: no threads, sockets, subprocesses or writes.
"""

from __future__ import annotations

import fnmatch
import hashlib
import ipaddress
import json
import os
import re
import shutil
import time
import uuid
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

from .constants import HOSTS
from .rolelocks import LiveLockedRoles, LiveRoles
from .scrub import scan_obj, scrub, scrub_obj
from .validate import schema_errors

STEPS: tuple[tuple[int, str, str], ...] = (
    (1, "check-target", "Check target"),
    (2, "pre-sync", "Pre-sync (live)"),
    (3, "stop-source", "Stop on source"),
    (4, "final-sync", "Final sync + checksum"),
    (5, "start-target", "Start on target"),
    (6, "health-check", "Health check + smoke"),
    (7, "switch-clients", "Switch clients"),
    (8, "freeze-source", "Freeze source (7 days)"),
)
STEP_NAMES = {n: name for n, name, _ in STEPS}
INJECTABLE_STEPS: tuple[int, ...] = (1, 2, 3, 4, 5, 6, 7)
FREEZE_DAYS = 7
APPROVAL_TTL_S = 900.0
STEP_TIMEOUT_S = 120.0
MOVABLE_CLASSES: tuple[str, ...] = ("service",)
REAL_HOSTS: tuple[str, ...] = HOSTS  # every real fleet id is refused unless a live driver opts in (real_fleet)
# S14 (§14.4): roles that may move live, and roles whose live move stays locked (until the named stage).
LIVE_ROLES: tuple[str, ...] = LiveRoles()  # F2: from the role files (defaults: data/role-locks.json)
LIVE_LOCKED_ROLES: dict[str, str] = LiveLockedRoles()  # F2: from the role files
BACKUP_DIR = "backups"
FAKE_HOST = re.compile(r"^fake-[a-z0-9-]{1,40}$")
# Always excluded from every sync, matched case-insensitively against every path component.
SECRET_PATTERNS: tuple[str, ...] = (
    "*.key", "*.pem", "*.p12", "*.pfx", "*.crt.key", "*.keychain", "*.keychain-db", "*.kdbx", "*.gpg", "*.asc",
    ".env", ".env.*", "*.env", "*secret*", "*token*", "*credential*", "*passw*", "id_rsa*", "id_ed25519*",
    "id_ecdsa*", "id_dsa*", "*.ppk", ".netrc", ".npmrc", ".pypirc", ".ssh", ".gnupg", ".aws", "authorized_keys",
    "known_hosts",
)
JOURNAL_NAME = "relocate.jsonl"
LOCK_NAME = "move.lock"
EVENT_KINDS: tuple[str, ...] = ("plan", "approve", "refused", "expired", "step", "rollback", "downtime", "outcome",
                                "move-back", "finalise", "batch", "backup", "replica", "action")
# S15: the collector's routine writes (status and samples) never expire a pending approval of a collector role.
COLLECTOR_APPS: tuple[str, ...] = ("ops-collector",)
ROUTINE_WRITE_PATTERNS: tuple[str, ...] = (
    "fleet.json", "health.json", "alerts.json", "keys.json", "history.jsonl", "events.jsonl", "ui-open", "samples",
    "*.sample.json", ".tmp-*", "*.tmp",
)
# Plan fields that a routine collector write moves (dropped from the binding hash of a collector role's plan).
VOLATILE_PLAN_FIELDS: tuple[str, ...] = ("itemize_sha256", "itemize_lines", "source_tree_sha256",
                                         "estimated_downtime_s")
OUTCOMES: tuple[str, ...] = ("moved", "rolled-back", "needs-attention", "refused", "expired", "moved-back",
                             "finalised", "paused", "replica-added", "replica-removed", "done")


# ---- errors --------------------------------------------------------------------------------------------------------
class RelocationRefused(ValueError):
    """The move is refused before anything changes (plan-time rule, approval, lock or dry-run lock)."""


class ApprovalExpired(RelocationRefused):
    """The plan or the source tree changed (or the approval is too old): nothing ran."""


class LockHeld(RelocationRefused):
    """Another move holds the fleet-wide lock."""


class StepFailed(RuntimeError):
    """A step failed; rollback follows."""


class StepTimeout(StepFailed):
    """A step ran past its limit; treated exactly like a failure."""


class LinkDown(StepFailed):
    """The target cannot be reached (link dropped / undocked)."""


# ---- secret-pattern selection and tree hashes ----------------------------------------------------------------------
def _norm_patterns(extra: Iterable[str] = ()) -> tuple[str, ...]:
    out = []
    for p in (*SECRET_PATTERNS, *extra):
        p = p.strip().strip("/").lower()
        if p and p not in out:
            out.append(p)
    return tuple(out)


def is_secret_path(rel: str, extra: Iterable[str] = ()) -> bool:
    """True when any component of ``rel`` matches a secret pattern (or a role ``data.exclude`` pattern)."""
    pats = _norm_patterns(extra)
    return any(fnmatch.fnmatchcase(part.lower(), pat) for part in Path(rel).parts for pat in pats)


@dataclass(frozen=True)
class FileEntry:
    rel: str
    size: int
    sha256: str


@dataclass(frozen=True)
class Selection:
    files: tuple[FileEntry, ...]
    excluded: int
    skipped_links: int

    @property
    def bytes(self) -> int:
        return sum(f.size for f in self.files)


def _sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def select_files(root: Path, extra_excludes: Iterable[str] = ()) -> Selection:
    """Every regular file under ``root`` that is not secret-patterned (symlinks are skipped, never followed)."""
    pats = tuple(extra_excludes)
    files: list[FileEntry] = []
    excluded = links = 0
    if not root.is_dir():
        return Selection((), 0, 0)
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        base = Path(dirpath)
        keep = []
        for d in sorted(dirnames):
            rel = (base / d).relative_to(root).as_posix()
            if (base / d).is_symlink():
                links += 1
            elif is_secret_path(rel, pats):
                excluded += 1
            else:
                keep.append(d)
        dirnames[:] = keep
        for f in sorted(filenames):
            p = base / f
            rel = p.relative_to(root).as_posix()
            if p.is_symlink():
                links += 1
            elif is_secret_path(rel, pats):
                excluded += 1
            elif p.is_file():
                files.append(FileEntry(rel, p.stat().st_size, _sha_file(p)))
    files.sort(key=lambda f: f.rel)
    return Selection(tuple(files), excluded, links)


def tree_sha256(files: Iterable[FileEntry]) -> str:
    h = hashlib.sha256()
    for f in sorted(files, key=lambda x: x.rel):
        h.update(f"{f.rel}\0{f.size}\0{f.sha256}\n".encode())
    return h.hexdigest()


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def routine_patterns(role: Mapping[str, Any]) -> tuple[str, ...]:
    """The routine-write patterns that never expire an approval for ``role`` (empty unless its app is a collector)."""
    return ROUTINE_WRITE_PATTERNS if str(role.get("app")) in COLLECTOR_APPS else ()


def is_routine_path(rel: str, patterns: Iterable[str]) -> bool:
    pats = tuple(p.lower() for p in patterns)
    return bool(pats) and any(fnmatch.fnmatchcase(part.lower(), pat) for part in Path(rel).parts for pat in pats)


def binding_sha(body: Mapping[str, Any], stable_tree: str) -> str:
    """S15: the approval binding of a collector role's plan: the body without the fields routine writes move."""
    b = {k: v for k, v in body.items() if k not in (*VOLATILE_PLAN_FIELDS, "sha256", "approval_phrase", "created_at",
                                                     "observed", "binding")}
    data = dict(b.get("data") or {})
    for k in ("files", "bytes"):
        data.pop(k, None)
    data["paths"] = [{k: v for k, v in p.items() if k not in ("files", "bytes")} for p in data.get("paths") or []]
    b["data"] = data
    b["stable_tree_sha256"] = stable_tree
    return hashlib.sha256(canonical(b).encode()).hexdigest()


# ---- host rules ----------------------------------------------------------------------------------------------------
def host_refusal(name: str, address: str | None, real_fleet: bool = False) -> str | None:
    """Why ``name`` / ``address`` may not take part in a move (``None`` when it may). ``real_fleet`` (a live driver
    that explicitly opted in) allows the real fleet ids by name; everything else must be ``fake-*`` on loopback."""
    if real_fleet and name in REAL_HOSTS:
        return None
    if name in REAL_HOSTS:
        return f"{name} is a real fleet Mac; S13 relocation is dry-run / fake-fleet only"
    if not FAKE_HOST.match(name):
        return f"{name} is not a fake-fleet host (fake-<name>); S13 relocation is dry-run / fake-fleet only"
    try:
        ip = ipaddress.ip_address(address or "")
    except ValueError:
        return f"{name} has no loopback address; S13 relocation runs on loopback only"
    if not ip.is_loopback:
        return f"{name} has a non-loopback address; S13 relocation runs on loopback only"
    return None


def _under(p: Path, root: Path | None) -> bool:
    if root is None:
        return False
    try:
        p.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


# ---- filesystem access (local for the dry-run fake fleet, over ssh for a live driver) -----------------------------
class RelocFs(Protocol):
    def select(self, host: str, path: Path, excludes: Iterable[str]) -> Selection: ...
    def exists(self, host: str, path: Path) -> bool: ...
    def is_dir(self, host: str, path: Path) -> bool: ...
    def mkdirs(self, host: str, path: Path) -> None: ...
    def replace(self, host: str, src: Path, dst: Path) -> None: ...
    def rmtree(self, host: str, path: Path) -> None: ...
    def files(self, host: str, path: Path) -> list[str]: ...
    def unlink(self, host: str, path: Path) -> None: ...
    def rmdir_if_empty(self, host: str, path: Path) -> None: ...
    def write_private(self, host: str, path: Path, text: str) -> None: ...
    def read_text(self, host: str, path: Path) -> str | None: ...


class LocalFs:
    """``RelocFs`` on this Mac's filesystem (the S13 dry-run fake fleet: every fake HOME is a local folder)."""

    def select(self, host: str, path: Path, excludes: Iterable[str]) -> Selection:
        return select_files(path, excludes)

    def exists(self, host: str, path: Path) -> bool:
        return path.exists()

    def is_dir(self, host: str, path: Path) -> bool:
        return path.is_dir()

    def mkdirs(self, host: str, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)

    def replace(self, host: str, src: Path, dst: Path) -> None:
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.replace(src, dst)

    def rmtree(self, host: str, path: Path) -> None:
        shutil.rmtree(path, ignore_errors=False)

    def files(self, host: str, path: Path) -> list[str]:
        return sorted(p.relative_to(path).as_posix() for p in path.rglob("*") if p.is_file()) if path.is_dir() else []

    def unlink(self, host: str, path: Path) -> None:
        path.unlink()

    def rmdir_if_empty(self, host: str, path: Path) -> None:
        if path.is_dir() and not any(path.iterdir()):
            path.rmdir()

    def write_private(self, host: str, path: Path, text: str) -> None:
        _private_dir(path.parent)
        path.write_text(text, encoding="utf-8")
        os.chmod(path, 0o600)

    def read_text(self, host: str, path: Path) -> str | None:
        return path.read_text(encoding="utf-8") if path.is_file() else None


LOCAL_FS = LocalFs()


def fs_of(drv: Any) -> RelocFs:
    fs = getattr(drv, "fs", None)
    return fs if fs is not None else LOCAL_FS


def is_live(drv: Any) -> bool:
    """A live driver: ``live = True`` and ``dry_run = False`` (``ops_agent.relocssh.LiveSshDriver``)."""
    return bool(getattr(drv, "live", False)) and not bool(getattr(drv, "dry_run", True))


def live_role_refusal(role_id: str) -> str | None:
    """S14 §14.4: why ``role_id`` may not move live (``None`` when it may)."""
    if role_id in LIVE_LOCKED_ROLES:
        return (f"live relocation of {role_id} is locked until {LIVE_LOCKED_ROLES[role_id]} "
                "(needs David's explicit go); dry-run plans on the fake fleet stay available")
    if role_id not in LIVE_ROLES:
        return f"role {role_id} is not enabled for live relocation in S14 (live roles: {', '.join(LIVE_ROLES)})"
    return None


# ---- driver protocol (the fake fleet in ops-agent implements it) ---------------------------------------------------
@dataclass(frozen=True)
class HostView:
    name: str
    address: str
    status: str  # active | observe-only | removed
    stands_in_for: str | None
    home: Path
    work_ssd: Path | None = None


class Driver(Protocol):
    dry_run: bool

    def hosts(self) -> Mapping[str, HostView]: ...
    def role(self, role_id: str) -> dict[str, Any]: ...
    def app(self, app_id: str) -> dict[str, Any]: ...
    def port(self, role_id: str) -> int | None: ...
    def placement(self, role_id: str) -> str | None: ...
    def set_placement(self, role_id: str, host: str) -> None: ...
    def data_path(self, role_id: str, host: str, rel: str) -> Path: ...
    def facts(self, host: str) -> dict[str, Any]: ...
    def reachable(self, host: str) -> bool: ...
    def itemize(self, src: Path, files: Sequence[str], dst: Path, excludes: Sequence[str]) -> list[str]: ...
    def sync(self, src: Path, files: Sequence[str], dst: Path, excludes: Sequence[str]) -> list[str]: ...
    def service_state(self, host: str, role_id: str) -> str: ...
    def service_stop(self, host: str, role_id: str) -> None: ...
    def service_start(self, host: str, role_id: str) -> None: ...
    def ready(self, host: str, role_id: str) -> str: ...
    def smoke(self, host: str, role_id: str) -> bool: ...
    def serve_owner(self, port: int) -> str | None: ...
    def serve_move(self, role_id: str, port: int, from_host: str, to_host: str) -> None: ...
    def hook(self, event: str, step: int, role_id: str) -> None: ...


# ---- plan ----------------------------------------------------------------------------------------------------------
def _gb(n: int) -> float:
    return round(n / 1e9, 6)


def _rel_home(p: str) -> str:
    return p[2:] if p.startswith("~/") else p


def requirement_checks(drv: Driver, role: dict[str, Any], target: str, data_bytes: int,
                       swap_guard_mb: float = 0.0) -> list[dict[str, Any]]:
    """Step 1 (and the plan preview): every requirement as ``{id, ok, detail}``; secrets are checked by name only."""
    f = drv.facts(target)
    req = role.get("requires") or {}
    app = drv.app(str(role["app"]))
    out: list[dict[str, Any]] = []

    def add(cid: str, ok: bool, detail: str) -> None:
        out.append({"id": cid, "ok": bool(ok), "detail": detail[:120]})

    want, have = str(app.get("version") or ""), str((f.get("apps") or {}).get(role["app"]) or "")
    add("app-version", bool(want) and want == have, f"{role['app']} {have or 'not installed'} (want {want or '?'})")
    if req.get("ollama"):
        add("ollama", f.get("ollama") == "up", f"ollama {f.get('ollama', 'unknown')}")
    else:
        add("ollama", True, "not required")
    lm = str(f.get("lmstudio") or "absent")
    add("lmstudio", True, "not required" if lm == "absent" else f"lm studio {lm} (not required)")
    need_disk = float(req.get("disk_free_gb") or 0) + _gb(data_bytes)
    disk = float(f.get("disk_free_gb") or 0)
    add("disk", disk >= need_disk, f"{disk:g} GB free, need {need_disk:.3f} GB")
    need_ram, ram = float(req.get("ram_free_gb") or 0), float(f.get("ram_free_gb") or 0)
    add("ram", ram >= need_ram, f"{ram:g} GB free, need {need_ram:g} GB")
    swap = float(f.get("swap_used_mb") or 0)
    add("swap", swap <= swap_guard_mb, f"swap {swap:.2f} MB, guard {swap_guard_mb:g} MB")
    perms = sorted(set(req.get("manual_permissions") or []) - set(f.get("permissions") or []))
    add("permissions", not perms, "granted" if not perms else f"missing {len(perms)}: {', '.join(perms)[:80]}")
    names = sorted(set(req.get("secrets_present") or []) - set(f.get("secrets") or []))
    add("secrets-present", not names, "present (names only)" if not names else f"missing {len(names)} by name")
    if app.get("uses_work_ssd"):
        ws = drv.hosts()[target].work_ssd
        add("work-ssd", ws is not None and ws.is_dir(), "mounted" if ws is not None and ws.is_dir() else "absent")
    else:
        add("work-ssd", True, "not required")
    port = drv.port(str(role["id"]))
    owner = drv.serve_owner(port) if port else None
    busy = port is not None and (port in (f.get("ports_in_use") or []) or owner == target)
    add("port", not busy, "no port" if port is None else f"{port} {'in use' if busy else 'free'} on target")
    return out


def build_plan(drv: Driver, role_id: str, target: str, now: datetime | None = None,
               swap_guard_mb: float = 0.0) -> dict[str, Any]:
    """Step 0: a deterministic, scrubbed ``ops-reloc-plan/1`` (raises ``RelocationRefused`` on a plan-time rule)."""
    live = is_live(drv)
    if not drv.dry_run and not live:
        raise RelocationRefused("S13 relocation is dry-run only; this driver is not a dry-run fake fleet")
    if live:
        why_role = live_role_refusal(role_id)
        if why_role:
            raise RelocationRefused(why_role)
    real_fleet = live and bool(getattr(drv, "real_fleet", False))
    fs = fs_of(drv)
    role = drv.role(role_id)
    cls = str(role.get("class"))
    if cls.startswith("pinned-"):
        raise RelocationRefused(f"role {role_id} is {cls}: pinned roles never move")
    if cls not in MOVABLE_CLASSES:
        raise RelocationRefused(f"role {role_id} is a {cls} role: only service roles move")
    hosts = drv.hosts()
    source = drv.placement(role_id)
    if source is None:
        raise RelocationRefused(f"role {role_id} has no current placement")
    for name in (source, target):
        hv = hosts.get(name)
        if real_fleet and name in REAL_HOSTS:
            why = None if hv is not None else f"{name} is not in this live fleet"
        elif name in REAL_HOSTS or not FAKE_HOST.match(name):
            why = host_refusal(name, None)
        elif hv is None:
            why = f"{name} is not in the fake fleet"
        else:
            why = host_refusal(name, hv.address)
        if why:
            raise RelocationRefused(why)
    if source == target:
        raise RelocationRefused(f"role {role_id} already runs on {target}")
    if real_fleet and "botmachine" in (source, target):
        raise RelocationRefused("BotMachine is never a source or target of a work role")
    t = hosts[target]
    if t.status == "observe-only":
        raise RelocationRefused(f"{target} is observe-only: nothing is ever placed there")
    if t.status != "active":
        raise RelocationRefused(f"{target} is {t.status}")
    stand_in = t.stands_in_for or ""
    if stand_in and stand_in not in (role.get("allowed_hosts") or []):
        raise RelocationRefused(f"role {role_id} is not allowed on {target}")
    app = drv.app(str(role["app"]))
    data = role.get("data") or {}
    excludes = [str(x) for x in data.get("exclude") or []]
    paths: list[dict[str, Any]] = []
    all_files: list[FileEntry] = []
    itemize: list[str] = []
    excluded = links = 0
    for i, rel in enumerate(data.get("paths") or []):
        rel = _rel_home(str(rel))
        for host in (source, target):
            p = drv.data_path(role_id, host, rel)
            hv = hosts[host]
            on_ssd = _under(p, hv.work_ssd)
            if on_ssd and not app.get("uses_work_ssd"):
                raise RelocationRefused(f"role {role_id} data would sit on the Work SSD of {host}; only roles whose "
                                        "app sets uses_work_ssd may use it")
            if not on_ssd and not _under(p, hv.home):
                raise RelocationRefused(f"role {role_id} data path {i} on {host} is outside that host's HOME")
        sp = drv.data_path(role_id, source, rel)
        sel = fs.select(source, sp, excludes)
        excluded += sel.excluded
        links += sel.skipped_links
        all_files += [FileEntry(f"{i}/{f.rel}", f.size, f.sha256) for f in sel.files]
        itemize_from = getattr(drv, "itemize_from", None)
        if itemize_from is not None:  # live: the driver needs the host names, not just the paths
            lines = itemize_from(source, sp, [f.rel for f in sel.files], _norm_patterns(excludes))
        else:
            lines = drv.itemize(sp, [f.rel for f in sel.files], staging_dir(hosts[target], role_id) / str(i),
                                _norm_patterns(excludes))
        itemize += [f"{i} {ln}" for ln in lines]
        paths.append({"index": i, "path": rel, "files": len(sel.files), "bytes": sel.bytes,
                      "target_free": not fs.exists(target, drv.data_path(role_id, target, rel))})
    total = sum(f.size for f in all_files)
    checks = requirement_checks(drv, role, target, total, swap_guard_mb)
    have_src = all(fs.is_dir(source, drv.data_path(role_id, source, _rel_home(str(r))))
                   for r in data.get("paths") or [])
    checks.append({"id": "source-data", "ok": have_src, "detail": "present" if have_src else "missing on source"})
    checks.append({"id": "target-path-free", "ok": all(p["target_free"] for p in paths),
                   "detail": "free" if all(p["target_free"] for p in paths) else "target data path already exists"})
    svc = role.get("service") or {}
    ready_timeout = float(svc.get("ready_timeout_s") or 60)
    switches = [str(s) for s in (role.get("clients") or {}).get("switch") or []]
    body: dict[str, Any] = {
        "schema": "ops-reloc-plan/1", "dry_run": not live, "role": role_id, "app": str(role["app"]), "class": cls,
        "source": source, "target": target,
        "data": {"paths": paths, "files": len(all_files), "bytes": total, "excluded_secret_files": excluded,
                 "skipped_links": links},
        "itemize_sha256": hashlib.sha256("\n".join(sorted(itemize)).encode()).hexdigest(),
        "itemize_lines": len(itemize),
        "source_tree_sha256": tree_sha256(all_files),
        "checks": checks, "ok": all(c["ok"] for c in checks),
        "client_switches": switches, "port": drv.port(role_id),
        "estimated_downtime_s": round(2.0 + total / 100e6 + min(ready_timeout, 10.0) / 2, 1),
        "ready_timeout_s": ready_timeout, "freeze_days": FREEZE_DAYS,
        "steps": [{"n": n, "name": name, "title": title} for n, name, title in STEPS],
    }
    observed: dict[str, str] | None = None
    if live:
        body["live"] = {"transport": str(getattr(drv, "transport", "ssh")), "real_fleet": real_fleet,
                        "pre_move_backup": True}
        # Live hosts report free disk/RAM that drift second to second: the approval binds to each check's verdict,
        # and the measured figures ride alongside (unhashed) so a typed approval does not expire on noise.
        observed = {str(c["id"]): str(c["detail"]) for c in checks}
        body["checks"] = [{"id": c["id"], "ok": c["ok"], "detail": "met" if c["ok"] else "not met"} for c in checks]
    body, _ = scrub_obj(body)
    body["sha256"] = hashlib.sha256(canonical(body).encode()).hexdigest()
    body["approval_phrase"] = approval_phrase(body)
    body["created_at"] = _iso(now)
    if observed is not None:
        body["observed"], _ = scrub_obj(observed)
    routine = routine_patterns(role)
    if routine:  # S15: routine collector writes never expire the approval of a collector role
        stable = tree_sha256([f for f in all_files if not is_routine_path(f.rel.split("/", 1)[-1], routine)])
        body["binding"] = {"stable_tree_sha256": stable, "sha256": binding_sha(body, stable),
                           "ignores": "routine collector writes"}
    return body


def plan_sha(plan: Mapping[str, Any]) -> str:
    body = {k: v for k, v in plan.items() if k not in ("sha256", "approval_phrase", "created_at", "observed",
                                                       "binding")}
    return hashlib.sha256(canonical(body).encode()).hexdigest()


def plan_errors(plan: Any) -> list[str]:
    out = schema_errors("ops-reloc-plan/1", plan)
    if isinstance(plan, dict) and not out and plan_sha(plan) != plan.get("sha256"):
        out.append("sha256: does not match the plan body")
    f = scan_obj(plan)
    return sorted(set(out + ([f"secret-like content: {f.summary()}"] if f else [])))


# ---- approval ------------------------------------------------------------------------------------------------------
def approval_phrase(plan: Mapping[str, Any], verb: str = "MOVE") -> str:
    return f"APPROVE {verb} {plan['role']} {plan['target']} {str(plan['sha256'])[:8]}"


@dataclass(frozen=True)
class Approval:
    plan_sha256: str
    source_tree_sha256: str
    role: str
    target: str
    approved_at: datetime
    ttl_s: float = APPROVAL_TTL_S
    binding_sha256: str = ""
    stable_tree_sha256: str = ""

    def expired(self, now: datetime) -> bool:
        return (now - self.approved_at).total_seconds() > self.ttl_s


def approve(
    plan: Mapping[str, Any], typed: str, now: datetime | None = None, ttl_s: float = APPROVAL_TTL_S
) -> Approval:
    """The typed approval, bound to the plan hash and the source tree hash. Anything but the exact phrase is refused."""
    if plan_sha(plan) != plan.get("sha256"):
        raise RelocationRefused("plan hash does not match its body")
    if not plan.get("ok"):
        raise RelocationRefused("plan has failing requirement checks; nothing to approve")
    if typed != approval_phrase(plan):
        raise RelocationRefused("approval phrase does not match: type exactly " + approval_phrase(plan))
    b = plan.get("binding") if isinstance(plan.get("binding"), Mapping) else None
    if b is not None and b.get("sha256") != binding_sha(plan, str(b.get("stable_tree_sha256"))):
        raise RelocationRefused("plan binding does not match its body")
    return Approval(str(plan["sha256"]), str(plan["source_tree_sha256"]), str(plan["role"]), str(plan["target"]),
                    now or datetime.now(UTC), ttl_s, str(b["sha256"]) if b else "",
                    str(b["stable_tree_sha256"]) if b else "")


# ---- journal and lock ----------------------------------------------------------------------------------------------
def _iso(when: datetime | None = None) -> str:
    return (when or datetime.now(UTC)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _private_dir(d: Path) -> Path:
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    return d


class Journal:
    """Append-only JSONL (mode ``0600``); every record is scrubbed and validated (``ops-reloc-event/1``)."""

    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)
        self.path = self.folder / JOURNAL_NAME

    def write(self, kind: str, move_id: str, role: str, status: str, step: int | None = None, ms: float | None = None,
              detail: str = "", **extra: Any) -> dict[str, Any]:
        rec: dict[str, Any] = {"schema": "ops-reloc-event/1", "ts": _iso(), "kind": kind, "move_id": move_id,
                               "role": role, "status": status, "step": step,
                               "name": STEP_NAMES.get(step or 0) if step else None,
                               "ms": round(ms, 1) if ms is not None else None, "detail": scrub(detail)[0][:240]}
        if extra:
            rec["extra"] = extra
        rec, _ = scrub_obj(rec)
        errs = schema_errors("ops-reloc-event/1", rec)
        if errs:
            raise ValueError("journal record invalid: " + "; ".join(errs))
        _private_dir(self.folder)
        fd = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.fchmod(fd, 0o600)
            os.write(fd, (json.dumps(rec, separators=(",", ":")) + "\n").encode("utf-8"))
        finally:
            os.close(fd)
        return rec

    def read(self) -> list[dict[str, Any]]:
        if not self.path.is_file():
            return []
        out = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict):
                out.append(rec)
        return out


class FleetLock:
    """One move at a time, fleet-wide: an exclusive-create lock file in the journal folder."""

    def __init__(self, folder: Path) -> None:
        self.path = Path(folder) / LOCK_NAME

    def holder(self) -> dict[str, Any] | None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None if not self.path.exists() else {"role": "unknown"}
        return data if isinstance(data, dict) else {"role": "unknown"}

    @contextmanager
    def hold(self, move_id: str, role: str) -> Iterator[None]:
        _private_dir(self.path.parent)
        try:
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            h = self.holder() or {}
            who = h.get("role", "unknown")
            raise LockHeld(f"another move is in progress (role {who}); one move at a time") from None
        try:
            os.write(fd, json.dumps({"move_id": move_id, "role": role, "pid": os.getpid(), "since": _iso()}).encode())
        finally:
            os.close(fd)
        try:
            yield
        finally:
            self.path.unlink(missing_ok=True)


# ---- the state machine ---------------------------------------------------------------------------------------------
def staging_dir(host: HostView, role_id: str) -> Path:
    return host.home / ".ops-relocate" / "staging" / role_id


def frozen_file(host: HostView, role_id: str) -> Path:
    return host.home / ".ops-relocate" / "frozen" / f"{role_id}.json"


@dataclass
class MoveResult:
    move_id: str
    role: str
    source: str
    target: str
    plan_sha256: str
    status: str
    failed_step: int | None = None
    reason: str = ""
    steps: list[dict[str, Any]] = field(default_factory=list)
    rollback: list[dict[str, Any]] = field(default_factory=list)
    recovery: list[str] = field(default_factory=list)
    downtime_s: float | None = None
    checksum_match: bool | None = None
    frozen_until: str | None = None
    excluded_secret_files: int = 0
    started_at: str = ""
    finished_at: str = ""
    live: bool = False
    downtime_ms: float | None = None
    backup: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        d = {k: getattr(self, k) for k in self.__dataclass_fields__}
        clean, _ = scrub_obj(d)
        out: dict[str, Any] = clean
        return out


class Relocator:
    """Runs one approved move through steps 1-8 on a dry-run driver, journalling every step and rollback."""

    def __init__(self, drv: Driver, journal_dir: Path, step_timeout_s: float = STEP_TIMEOUT_S,
                 swap_guard_mb: float = 0.0, clock: Callable[[], datetime] | None = None,
                 ready_poll_s: float = 0.05, monotonic: Callable[[], float] | None = None,
                 sleep: Callable[[float], None] | None = None) -> None:
        if not drv.dry_run and not is_live(drv):
            raise RelocationRefused("S13 relocation is dry-run only")
        self.drv = drv
        self.fs = fs_of(drv)
        self.live = is_live(drv)
        self._mono = monotonic
        self._sleep = sleep
        self.journal = Journal(journal_dir)
        self.lock = FleetLock(journal_dir)
        self.step_timeout_s = step_timeout_s
        self.swap_guard_mb = swap_guard_mb
        self.clock = clock or (lambda: datetime.now(UTC))
        self.ready_poll_s = ready_poll_s

    def _t(self) -> float:
        """The step clock: injected (deterministic tests) or ``time.monotonic``."""
        return self._mono() if self._mono is not None else time.monotonic()

    def _nap(self, s: float) -> None:
        if self._sleep is not None:
            self._sleep(s)
        else:
            time.sleep(s)

    # -- plan / approval wrappers that journal --
    def plan(self, role_id: str, target: str) -> dict[str, Any]:
        mid = "plan-" + uuid.uuid4().hex[:8]
        try:
            p = build_plan(self.drv, role_id, target, self.clock(), self.swap_guard_mb)
        except RelocationRefused as exc:
            self.journal.write("refused", mid, role_id, "refused", detail=str(exc))
            raise
        self.journal.write("plan", mid, role_id, "ok" if p["ok"] else "checks-failed",
                           detail=f"{p['source']} -> {p['target']} plan {p['sha256'][:8]}",
                           plan_sha256=p["sha256"], files=p["data"]["files"], bytes=p["data"]["bytes"],
                           excluded_secret_files=p["data"]["excluded_secret_files"])
        return p

    def approve(self, plan: Mapping[str, Any], typed: str) -> Approval:
        try:
            a = approve(plan, typed, self.clock())
        except RelocationRefused as exc:
            self.journal.write("refused", "approve", str(plan.get("role")), "refused", detail=str(exc))
            raise
        self.journal.write("approve", "approve", a.role, "ok", detail=f"plan {a.plan_sha256[:8]} approved",
                           plan_sha256=a.plan_sha256)
        return a

    # -- execute --
    def execute(self, plan: Mapping[str, Any], approval: Approval) -> MoveResult:
        role_id = str(plan["role"])
        mid = "mv-" + uuid.uuid4().hex[:10]
        if approval.plan_sha256 != plan.get("sha256") or plan_sha(plan) != plan.get("sha256"):
            self.journal.write("refused", mid, role_id, "refused", detail="approval is for a different plan")
            raise RelocationRefused("approval is bound to a different plan")
        if approval.expired(self.clock()):
            self.journal.write("expired", mid, role_id, "expired", detail="approval too old")
            raise ApprovalExpired("approval expired (too old); plan again")
        try:
            with self.lock.hold(mid, role_id):
                return self._checked_run(plan, approval, mid)
        except LockHeld as exc:
            self.journal.write("refused", mid, role_id, "refused", detail=str(exc))
            raise

    def _checked_run(self, plan: Mapping[str, Any], approval: Approval, mid: str) -> MoveResult:
        role_id, target = str(plan["role"]), str(plan["target"])
        try:
            fresh = build_plan(self.drv, role_id, target, self.clock(), self.swap_guard_mb)
        except RelocationRefused as exc:
            self.journal.write("refused", mid, role_id, "refused", detail=str(exc))
            raise
        fb = fresh.get("binding")
        if approval.binding_sha256 and isinstance(fb, Mapping):  # S15: routine collector writes are not a change
            if fb.get("stable_tree_sha256") != approval.stable_tree_sha256:
                self.journal.write("expired", mid, role_id, "expired", detail="source data changed since the plan")
                raise ApprovalExpired("approval expired: the source data tree changed since the plan")
            if fb.get("sha256") != approval.binding_sha256:
                self.journal.write("expired", mid, role_id, "expired", detail="plan changed since approval")
                raise ApprovalExpired("approval expired: the plan changed since it was approved")
            return self._run(plan, mid, approval)
        if fresh["source_tree_sha256"] != approval.source_tree_sha256:
            self.journal.write("expired", mid, role_id, "expired", detail="source data changed since the plan")
            raise ApprovalExpired("approval expired: the source data tree changed since the plan")
        if fresh["sha256"] != approval.plan_sha256:
            self.journal.write("expired", mid, role_id, "expired", detail="plan changed since approval")
            raise ApprovalExpired("approval expired: the plan changed since it was approved")
        return self._run(plan, mid, approval)

    def _run(self, plan: Mapping[str, Any], mid: str, approval: Approval | None = None) -> MoveResult:
        """Run steps 1-8. An act-gated driver (S16.1) is bound to the approved plan for the whole run, so every
        remote session carries the plan, its typed approval and the step."""
        bind = getattr(self.drv, "bind", None)
        if bind is None or approval is None:
            return self._run_steps(plan, mid)
        bind(plan, "move", approval.approved_at, approval.ttl_s)
        try:
            return self._run_steps(plan, mid)
        finally:
            act_drv: Any = self.drv
            act_drv.unbind()

    def _run_steps(self, plan: Mapping[str, Any], mid: str) -> MoveResult:
        role_id, source, target = str(plan["role"]), str(plan["source"]), str(plan["target"])
        hosts = self.drv.hosts()
        res = MoveResult(mid, role_id, source, target, str(plan["sha256"]), "running", started_at=_iso(self.clock()),
                         excluded_secret_files=int(plan["data"]["excluded_secret_files"]), live=self.live)
        ctx = _Ctx(plan, hosts[source], hosts[target], self.drv.role(role_id), move_id=mid)
        done: list[int] = []
        down_at: float | None = None
        for n, name, _title in STEPS:
            self.journal.write("step", mid, role_id, "started", step=n)
            t0 = self._t()
            try:
                self.drv.hook("before", n, role_id)
                if n == 3:
                    down_at = self._t()
                getattr(self, f"_step{n}")(ctx)
                self.drv.hook("after", n, role_id)
                ms = (self._t() - t0) * 1000
                if ms > self.step_timeout_s * 1000:
                    raise StepTimeout(f"step {n} {name} took {ms:.0f} ms (limit {self.step_timeout_s * 1000:.0f} ms)")
            except (StepFailed, OSError) as exc:
                ms = (self._t() - t0) * 1000
                status = "timeout" if isinstance(exc, StepTimeout) else "link-down" if isinstance(exc, LinkDown) \
                    else "failed"
                res.steps.append({"n": n, "name": name, "status": status, "ms": round(ms, 1)})
                self.journal.write("step", mid, role_id, status, step=n, ms=ms, detail=str(exc))
                res.failed_step, res.reason = n, f"step {n} {name}: {status}: {exc}"[:240]
                self._rollback(ctx, n, res)
                res.backup = ctx.backup
                res.finished_at = _iso(self.clock())
                self.journal.write("outcome", mid, role_id, res.status, step=n, detail=res.reason)
                return res
            res.steps.append({"n": n, "name": name, "status": "ok", "ms": round(ms, 1)})
            self.journal.write("step", mid, role_id, "ok", step=n, ms=ms)
            done.append(n)
            if n == 6 and down_at is not None:
                down_ms = (self._t() - down_at) * 1000
                res.downtime_s = round(down_ms / 1000, 3)
                res.downtime_ms = round(down_ms, 1)
                self.journal.write("downtime", mid, role_id, "ok", ms=res.downtime_s * 1000,
                                   detail=f"service down {res.downtime_s:.3f} s")
        res.status = "moved"
        res.backup = ctx.backup
        res.checksum_match = ctx.checksum_ok
        res.frozen_until = ctx.frozen_until
        res.finished_at = _iso(self.clock())
        self.journal.write("outcome", mid, role_id, "moved", detail=f"{source} -> {target}; source frozen until "
                           f"{ctx.frozen_until}", plan_sha256=res.plan_sha256)
        return res

    # -- steps --
    def _target_op(self, ctx: _Ctx) -> None:
        if not self.drv.reachable(ctx.target.name):
            raise LinkDown(f"{ctx.target.name} cannot be reached (link dropped / undocked)")

    def _step1(self, ctx: _Ctx) -> None:
        self._target_op(ctx)
        checks = requirement_checks(self.drv, ctx.role, ctx.target.name, int(ctx.plan["data"]["bytes"]),
                                    self.swap_guard_mb)
        bad = [c["id"] for c in checks if not c["ok"]]
        if bad:
            raise StepFailed("target checks failed: " + ", ".join(bad))

    def _sync_all(self, ctx: _Ctx) -> None:
        self._target_op(ctx)
        excl = _norm_patterns(ctx.excludes)
        fs, tname = self.fs, ctx.target.name
        for i, rel in ctx.paths():
            src = self.drv.data_path(ctx.role_id, ctx.source.name, rel)
            sel = fs.select(ctx.source.name, src, ctx.excludes)
            dst = staging_dir(ctx.target, ctx.role_id) / str(i)
            fs.mkdirs(tname, dst)
            sync_between = getattr(self.drv, "sync_between", None)
            if sync_between is not None:  # live: real rsync over ssh between the two hosts
                sync_between(ctx.source.name, src, [f.rel for f in sel.files], tname, dst, excl)
            else:
                self.drv.sync(src, [f.rel for f in sel.files], dst, excl)
            # defence in depth: checked before pruning, so a sync tool that ignored the list fails the step
            present = fs.files(tname, dst)
            leaked = [r for r in present if is_secret_path(r, ctx.excludes)]
            if leaked:
                raise StepFailed(f"{len(leaked)} secret-pattern file(s) reached staging; refusing")
            wanted = {f.rel for f in sel.files}
            for rel_p in sorted(present, reverse=True):  # changes only: drop what left the source
                if rel_p not in wanted:
                    fs.unlink(tname, dst / rel_p)

    def _step2(self, ctx: _Ctx) -> None:
        if self.drv.service_state(ctx.source.name, ctx.role_id) != "up":
            raise StepFailed("source service is not up before the move")
        self._sync_all(ctx)
        if self.live:
            self._backup(ctx)

    def _backup(self, ctx: _Ctx) -> None:
        """§14.7 pre-move backup (live only, before step 3): a timestamped plain copy of the role's data (secret-pattern
        files excluded) under the source's ``.ops-relocate/backups/<role>/<UTC stamp>``, outside staging, checked
        against the source tree; its SHA-256 goes into the scrubbed journal."""
        fs, sname = self.fs, ctx.source.name
        stamp = self.clock().astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
        base = ctx.source.home / ".ops-relocate" / BACKUP_DIR / ctx.role_id / f"{stamp}-{ctx.move_id[-6:]}"
        t0 = self._t()
        backup_copy = getattr(self.drv, "backup_copy", None)
        if backup_copy is None:
            raise StepFailed("this live driver has no backup_copy; refusing to stop the source without a backup")
        files: list[FileEntry] = []
        for i, rel in ctx.paths():
            src = self.drv.data_path(ctx.role_id, sname, rel)
            sel = fs.select(sname, src, ctx.excludes)
            dst = base / str(i)
            backup_copy(sname, src, [f.rel for f in sel.files], dst, _norm_patterns(ctx.excludes))
            got = fs.select(sname, dst, ctx.excludes)
            if tree_sha256(got.files) != tree_sha256(sel.files):
                raise StepFailed(f"pre-move backup checksum mismatch on data path {i}")
            files += [FileEntry(f"{i}/{f.rel}", f.size, f.sha256) for f in sel.files]
        sha = tree_sha256(files)
        rec: dict[str, Any] = {"role": ctx.role_id, "host": sname,
                               "path": "~/" + base.relative_to(ctx.source.home).as_posix(), "sha256": sha,
                               "files": len(files), "bytes": sum(f.size for f in files),
                               "created_at": _iso(self.clock()), "matches_plan": sha == ctx.plan["source_tree_sha256"]}
        fs.write_private(sname, base / "BACKUP.json", json.dumps(rec))
        ctx.backup = rec
        self.journal.write("backup", ctx.move_id, ctx.role_id, "ok", step=2, ms=(self._t() - t0) * 1000,
                           detail=f"pre-move backup on {sname}: {len(files)} files, sha256 {sha[:12]}",
                           backup_sha256=sha, files=len(files), matches_plan=bool(rec["matches_plan"]))

    def _step3(self, ctx: _Ctx) -> None:
        self.drv.service_stop(ctx.source.name, ctx.role_id)
        if self.drv.service_state(ctx.source.name, ctx.role_id) != "down":
            raise StepFailed("source service did not report down")

    def _step4(self, ctx: _Ctx) -> None:
        self._sync_all(ctx)
        for i, rel in ctx.paths():
            src = self.fs.select(ctx.source.name, self.drv.data_path(ctx.role_id, ctx.source.name, rel), ctx.excludes)
            dst = self.fs.select(ctx.target.name, staging_dir(ctx.target, ctx.role_id) / str(i), ctx.excludes)
            if tree_sha256(src.files) != tree_sha256(dst.files):
                raise StepFailed(f"checksum mismatch on data path {i}")
        ctx.checksum_ok = True

    def _step5(self, ctx: _Ctx) -> None:
        self._target_op(ctx)
        tname = ctx.target.name
        for i, rel in ctx.paths():
            dest = self.drv.data_path(ctx.role_id, tname, rel)
            if self.fs.exists(tname, dest):
                raise StepFailed(f"target data path {i} already exists")
            self.fs.replace(tname, staging_dir(ctx.target, ctx.role_id) / str(i), dest)
            ctx.promoted.append(dest)
        self.fs.rmdir_if_empty(tname, staging_dir(ctx.target, ctx.role_id))
        self.drv.service_start(ctx.target.name, ctx.role_id)

    def _step6(self, ctx: _Ctx) -> None:
        self._target_op(ctx)
        limit = float(ctx.plan.get("ready_timeout_s") or 60)
        t0 = self._t()
        while True:
            state = self.drv.ready(ctx.target.name, ctx.role_id)
            if state == "ok":
                break
            if self._t() - t0 > limit:
                raise StepTimeout(f"service.ready not ok within ready_timeout_s {limit:g} s (last {state})")
            self._nap(self.ready_poll_s)
        if not self.drv.smoke(ctx.target.name, ctx.role_id):
            raise StepFailed("role smoke check failed on the target")

    def _step7(self, ctx: _Ctx) -> None:
        self._target_op(ctx)
        ctx.placement_before = self.drv.placement(ctx.role_id)
        self.drv.set_placement(ctx.role_id, ctx.target.name)
        ctx.switched = True
        port = self.drv.port(ctx.role_id)
        if port:
            self.drv.serve_move(ctx.role_id, port, ctx.source.name, ctx.target.name)
            ctx.serve_moved = True

    def _step8(self, ctx: _Ctx) -> None:
        until = self.clock() + timedelta(days=FREEZE_DAYS)
        ctx.frozen_until = _iso(until)
        rec: dict[str, Any] = {"role": ctx.role_id, "target": ctx.target.name, "plan_sha256": ctx.plan["sha256"],
                               "source_tree_sha256": ctx.plan["source_tree_sha256"], "frozen_until": ctx.frozen_until,
                               "finalised": False}
        if ctx.backup:
            rec["backup"] = {"path": ctx.backup["path"], "sha256": ctx.backup["sha256"]}
        b = ctx.plan.get("binding")
        if isinstance(b, Mapping) and b.get("stable_tree_sha256"):  # S15: move back checks the bound stable tree
            rec["stable_tree_sha256"] = str(b["stable_tree_sha256"])
        self.fs.write_private(ctx.source.name, frozen_file(ctx.source, ctx.role_id), json.dumps(rec))

    # -- rollback --
    def _rollback(self, ctx: _Ctx, failed: int, res: MoveResult) -> None:
        """Undo step ``failed`` (its partial effects) and then every earlier step, newest first."""
        self.drv.hook("rollback", failed, ctx.role_id)
        pending: list[str] = []
        tname, sname = ctx.target.name, ctx.source.name

        def act(label: str, side: str, fn: Callable[[], None], manual: str) -> None:
            t0 = self._t()
            try:
                if side == "target" and not self.drv.reachable(tname):
                    raise LinkDown(f"{tname} unreachable")
                fn()
                status = "ok"
            except (StepFailed, OSError) as exc:
                status = "pending"
                pending.append(manual)
                label = f"{label} ({type(exc).__name__})"
            ms = (self._t() - t0) * 1000
            res.rollback.append({"action": label, "side": side, "status": status, "ms": round(ms, 1)})
            self.journal.write("rollback", res.move_id, ctx.role_id, status, step=failed, ms=ms, detail=label)

        if failed >= 7 or ctx.switched:
            if ctx.serve_moved:
                port = int(self.drv.port(ctx.role_id) or 0)
                act("restore source serve config", "target",
                    lambda: self.drv.serve_move(ctx.role_id, port, tname, sname),
                    f"On {tname}: hand port {port} for {ctx.role_id} back to {sname} (serve config)")
            act("revert placement", "source", lambda: self.drv.set_placement(ctx.role_id, sname),
                f"Set placement of {ctx.role_id} back to {sname} in fleet.json")
        if failed >= 5:
            act("stop target service", "target", lambda: self._stop_target(ctx),
                f"On {tname}: stop the {ctx.role_id} service and confirm it is down")
            act("set target data aside", "target", lambda: self._unpromote(ctx),
                f"On {tname}: move the promoted {ctx.role_id} data folder into .ops-relocate/discarded")
        if failed >= 3:
            act("start source service", "source", lambda: self._start_source(ctx),
                f"On {sname}: start the {ctx.role_id} service and confirm it is up")
        if failed >= 2:
            act("discard target staging", "target",
                lambda: self.fs.rmtree(tname, staging_dir(ctx.target, ctx.role_id))
                if self.fs.exists(tname, staging_dir(ctx.target, ctx.role_id)) else None,
                f"On {tname}: delete .ops-relocate/staging/{ctx.role_id} (staging copy only, never the source)")
        if failed == 1:
            res.rollback.append({"action": "nothing changed", "side": "-", "status": "ok", "ms": 0.0})
            self.journal.write("rollback", res.move_id, ctx.role_id, "ok", step=1, detail="nothing changed")
        problems = self.verify_rolled_back(ctx)
        source_safe = not any(p.startswith("source") for p in problems)
        if pending or problems:
            res.status = "needs-attention"
            res.recovery = pending + [f"Check: {p}" for p in problems if p not in pending]
            if source_safe:
                res.recovery.insert(0, f"Source {sname} is running {ctx.role_id} with its data unchanged; "
                                       "clients still point at it.")
        else:
            res.status = "rolled-back"

    def _stop_target(self, ctx: _Ctx) -> None:
        if self.drv.service_state(ctx.target.name, ctx.role_id) != "down":
            self.drv.service_stop(ctx.target.name, ctx.role_id)

    def _unpromote(self, ctx: _Ctx) -> None:
        for dest in list(ctx.promoted):
            if self.fs.exists(ctx.target.name, dest):
                aside = ctx.target.home / ".ops-relocate" / "discarded" / f"{ctx.role_id}-{uuid.uuid4().hex[:8]}"
                self.fs.replace(ctx.target.name, dest, aside)
            ctx.promoted.remove(dest)

    def _start_source(self, ctx: _Ctx) -> None:
        if self.drv.service_state(ctx.source.name, ctx.role_id) != "up":
            # the tree the engine left behind, taken before the restarted service may write to its own data
            ctx.source_tree_at_restart = self.current_tree(ctx.role_id, ctx.source.name, ctx)
            self.drv.service_start(ctx.source.name, ctx.role_id)
        if self.drv.service_state(ctx.source.name, ctx.role_id) != "up":
            raise StepFailed("source service did not come back up")

    def verify_rolled_back(self, ctx: _Ctx) -> list[str]:
        """Rollback invariants: source running and unchanged, target clean and stopped, placement reverted."""
        out: list[str] = []
        if self.drv.service_state(ctx.source.name, ctx.role_id) != "up":
            out.append(f"source {ctx.source.name} service is not up")
        b = ctx.plan.get("binding")
        routine = routine_patterns(ctx.role) if isinstance(b, Mapping) else ()
        if isinstance(b, Mapping) and routine:  # S15: the bound stable tree, without routine collector writes
            same = self.current_tree(ctx.role_id, ctx.source.name, ctx, routine) == b.get("stable_tree_sha256")
        else:
            tree = ctx.source_tree_at_restart or self.current_tree(ctx.role_id, ctx.source.name, ctx)
            same = tree == ctx.plan["source_tree_sha256"]
        if not same:
            out.append(f"source {ctx.source.name} data differs from the plan")
        if self.drv.placement(ctx.role_id) != ctx.source.name:
            out.append(f"placement of {ctx.role_id} is not {ctx.source.name}")
        if self.drv.reachable(ctx.target.name):
            if self.drv.service_state(ctx.target.name, ctx.role_id) == "up":
                out.append(f"target {ctx.target.name} service still up")
            if self.fs.exists(ctx.target.name, staging_dir(ctx.target, ctx.role_id)):
                out.append(f"target {ctx.target.name} staging still present")
            if any(self.fs.exists(ctx.target.name, self.drv.data_path(ctx.role_id, ctx.target.name, rel))
                   for _, rel in ctx.paths()):
                out.append(f"target {ctx.target.name} data path still present")
        else:
            out.append(f"target {ctx.target.name} unreachable: target state not verified")
        return out

    def current_tree(self, role_id: str, host: str, ctx: _Ctx | None = None, routine: Sequence[str] = ()) -> str:
        role = ctx.role if ctx else self.drv.role(role_id)
        data = role.get("data") or {}
        excl = [str(x) for x in data.get("exclude") or []]
        files: list[FileEntry] = []
        for i, rel in enumerate(data.get("paths") or []):
            sel = self.fs.select(host, self.drv.data_path(role_id, host, _rel_home(str(rel))), excl)
            files += [FileEntry(f"{i}/{f.rel}", f.size, f.sha256) for f in sel.files
                      if not (routine and is_routine_path(f.rel, routine))]
        return tree_sha256(files)

    # -- after a move: move back / finalise --
    def move_back_plan(self, role_id: str) -> dict[str, Any]:
        """S16.1: the body a real-fleet Move back is approved against, with its phrase
        (``APPROVE MOVE BACK <role> <to> <sha8>``)."""
        from .actgate import moveback_phrase, moveback_plan, moveback_sha

        hosts = self.drv.hosts()
        target = self.drv.placement(role_id)
        src, text = self._frozen(hosts, role_id, skip=target)
        if src is None or target is None or text is None:
            raise RelocationRefused(f"role {role_id} has no frozen source to move back to")
        rec: dict[str, Any] = json.loads(text)
        body = moveback_plan(role_id, target, src.name, str(rec["plan_sha256"]), str(rec.get("frozen_until") or ""))
        return dict(body, sha256=moveback_sha(body), approval_phrase=moveback_phrase(body))

    def move_back(self, role_id: str, typed: str | None = None) -> MoveResult:
        """Restore the frozen source and revert placement. The target copy is set aside, never deleted; the source is
        never touched except to start it. An act-gated driver (S16.1 real fleet) needs its own typed approval."""
        hosts = self.drv.hosts()
        target = self.drv.placement(role_id)
        mid = "mb-" + uuid.uuid4().hex[:10]
        src, text = self._frozen(hosts, role_id, skip=target)
        if src is None or target is None or text is None:
            raise RelocationRefused(f"role {role_id} has no frozen source to move back to")
        rec: dict[str, Any] = json.loads(text)
        if rec.get("finalised"):
            raise RelocationRefused(f"role {role_id} was finalised; move back is closed")
        bind = getattr(self.drv, "bind", None)
        if bind is None:
            return self._move_back(role_id, hosts, target, src, rec, mid)
        mb = self.move_back_plan(role_id)
        if typed != mb["approval_phrase"]:
            self.journal.write("refused", mid, role_id, "refused", detail="move back phrase does not match")
            raise RelocationRefused("move back phrase does not match: type exactly " + mb["approval_phrase"])
        self.journal.write("approve", mid, role_id, "ok", detail=f"move back {mb['sha256'][:8]} approved",
                           plan_sha256=mb["sha256"])
        body = {k: v for k, v in mb.items() if k not in ("sha256", "approval_phrase")}
        bind(body, "move-back", self.clock(), APPROVAL_TTL_S)
        try:
            return self._move_back(role_id, hosts, target, src, rec, mid)
        finally:
            act_drv: Any = self.drv
            act_drv.unbind()

    def _move_back(self, role_id: str, hosts: Mapping[str, HostView], target: str, src: HostView,
                   rec: dict[str, Any], mid: str) -> MoveResult:
        with self.lock.hold(mid, role_id):
            plan = {"role": role_id, "source": src.name, "target": target, "sha256": rec["plan_sha256"],
                    "source_tree_sha256": rec["source_tree_sha256"], "data": {"bytes": 0}, "ready_timeout_s": 60}
            if rec.get("stable_tree_sha256"):
                plan["binding"] = {"stable_tree_sha256": rec["stable_tree_sha256"]}
            ctx = _Ctx(plan, src, hosts[target], self.drv.role(role_id))
            ctx.promoted = [self.drv.data_path(role_id, target, rel) for _, rel in ctx.paths()]
            ctx.move_id = mid
            res = MoveResult(mid, role_id, target, src.name, rec["plan_sha256"], "running",
                             started_at=_iso(self.clock()), live=self.live, backup=rec.get("backup"))
            t0 = self._t()
            self.journal.write("move-back", mid, role_id, "started", detail=f"{target} -> {src.name}")
            port = self.drv.port(role_id)
            if not self.drv.reachable(target):
                raise RelocationRefused(f"{target} cannot be reached; reconnect it first (source stays frozen)")
            self._stop_target(ctx)
            self._unpromote(ctx)
            self._start_source(ctx)
            self.drv.set_placement(role_id, src.name)
            if port:
                self.drv.serve_move(role_id, port, target, src.name)
            self.fs.unlink(src.name, frozen_file(src, role_id))
            down_ms = (self._t() - t0) * 1000
            res.downtime_s = round(down_ms / 1000, 3)
            res.downtime_ms = round(down_ms, 1)
            problems = self.verify_rolled_back(ctx)
            res.status = "moved-back" if not problems else "needs-attention"
            res.recovery = problems
            if rec.get("stable_tree_sha256"):
                res.checksum_match = self.current_tree(role_id, src.name, ctx, routine_patterns(ctx.role)) \
                    == rec["stable_tree_sha256"]
            else:
                res.checksum_match = (ctx.source_tree_at_restart or self.current_tree(role_id, src.name, ctx)) \
                    == rec["source_tree_sha256"]
            res.finished_at = _iso(self.clock())
            self.journal.write("move-back", mid, role_id, res.status, ms=res.downtime_s * 1000,
                               detail="; ".join(problems) or f"{role_id} back on {src.name}; target copy set aside")
            return res

    def finalise(self, role_id: str, typed: str) -> dict[str, Any]:
        """Close the 7-day window with its own typed approval. S13 never deletes the source copy."""
        hosts = self.drv.hosts()
        src, text = self._frozen(hosts, role_id, skip=self.drv.placement(role_id))
        if src is None or text is None:
            raise RelocationRefused(f"role {role_id} has no frozen source")
        rec: dict[str, Any] = json.loads(text)
        want = f"APPROVE FINALISE {role_id} {rec['target']} {str(rec['plan_sha256'])[:8]}"
        if typed != want:
            self.journal.write("refused", "finalise", role_id, "refused", detail="finalise phrase does not match")
            raise RelocationRefused("finalise phrase does not match: type exactly " + want)
        rec["finalised"] = True
        rec["finalised_at"] = _iso(self.clock())
        self.fs.write_private(src.name, frozen_file(src, role_id), json.dumps(rec))
        self.journal.write("finalise", "finalise", role_id, "finalised",
                           detail=f"move to {rec['target']} finalised; source copy on {src.name} kept (S13 never "
                                  "deletes it)")
        return rec

    def _frozen(self, hosts: Mapping[str, HostView], role_id: str,
                skip: str | None = None) -> tuple[HostView | None, str | None]:
        """The host holding ``role_id``'s frozen-source record and its text (a live driver skips the current placement
        and hosts that are not active, so it never opens a session it does not need)."""
        for h in hosts.values():
            if self.live and (h.name == skip or h.status != "active"):
                continue
            text = self.fs.read_text(h.name, frozen_file(h, role_id))
            if text is not None:
                return h, text
        return None, None

    # -- batch (Decision 10, merge roles) --
    def merge(self, items: Sequence[tuple[Mapping[str, Any], Approval]]) -> dict[str, Any]:
        """Approved moves in order; when role *k* fails it is rolled back and the batch pauses before role *k+1*."""
        bid = "batch-" + uuid.uuid4().hex[:8]
        results: list[dict[str, Any]] = []
        paused_at: int | None = None
        for k, (plan, appr) in enumerate(items):
            if paused_at is not None:
                results.append({"role": plan["role"], "status": "paused", "reason": "batch paused"})
                continue
            try:
                r = self.execute(plan, appr).as_dict()
            except RelocationRefused as exc:
                r = {"role": plan["role"], "status": "refused", "reason": str(exc)}
            results.append(r)
            if r["status"] != "moved":
                paused_at = k
        status = "done" if paused_at is None else "paused"
        self.journal.write("batch", bid, ",".join(str(p["role"]) for p, _ in items)[:64] or "none", status,
                           detail=f"{len(items)} roles; paused after role {paused_at + 1}" if paused_at is not None
                           else f"{len(items)} roles moved")
        return {"batch_id": bid, "status": status, "paused_after": paused_at, "results": results}


@dataclass
class _Ctx:
    plan: Mapping[str, Any]
    source: HostView
    target: HostView
    role: dict[str, Any]
    promoted: list[Path] = field(default_factory=list)
    switched: bool = False
    serve_moved: bool = False
    placement_before: str | None = None
    checksum_ok: bool = False
    frozen_until: str | None = None
    move_id: str = ""
    backup: dict[str, Any] | None = None
    source_tree_at_restart: str | None = None

    @property
    def role_id(self) -> str:
        return str(self.role["id"])

    @property
    def excludes(self) -> list[str]:
        return [str(x) for x in (self.role.get("data") or {}).get("exclude") or []]

    def paths(self) -> list[tuple[int, str]]:
        return [(i, _rel_home(str(p))) for i, p in enumerate((self.role.get("data") or {}).get("paths") or [])]
