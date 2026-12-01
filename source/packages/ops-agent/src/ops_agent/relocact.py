"""The S16.1 act-gated relocation driver: every remote change is one ``ops-agent act`` session (Spec 2.1 §5.4).

``ActSshDriver`` is the real-fleet driver. Unlike the S14 ``LiveSshDriver`` it never sends a shell script or runs
rsync: the ``ops-act`` key's forced command only runs ``ops-agent act --plan <sha256> --step <n>``, so each remote
operation goes as an ``ops-act-envelope/1`` (the approved plan, its typed approval record, the operations) on stdin
of exactly that command. Data travels inside the envelope as a tar stream with secret-pattern files left out on both
ends. The Mac running the engine (``fleet.json`` ``this``, the role's current host: AirHub for the collector) does its
own part in-process with the same rules (``ops_agent.act.HostOps``).

Before approval nothing remote can change: target facts come from the ``ops-read`` key (``sample --json``), and
the target-folder-free check is repeated by the agent at step 1 under the approval.

Transport (Decision 4): each host lists endpoints ``thunderbolt`` then ``wifi``; a session tries them in that order
and falls back on a connection failure. ``no_thunderbolt`` pairs (AirClient and AirHub) skip the Thunderbolt
endpoint. Addresses live only in David's local fleet folder (written from the gitignored host map).

S25 (ops-agent 0.10.1): every session uses the collector's strict ssh policy (``ops_core.sshtrust``): ``-F /dev/null``
(``~/.ssh/config`` is never read), the one act identity only (``IdentitiesOnly=yes``, ``IdentityAgent=none``),
``StrictHostKeyChecking=yes`` against the fleet's own known_hosts under ``HostKeyAlias=ops-<mac>``. That file is
built from the collector-known_hosts the Ops health fix writes, then SSHush's pins, then the fleet's ``known_hosts``
(never one under ``~/.ssh``). A Mac with no pinned (or conflicting) host key is not contacted; a failed session says
which honest state it hit (host key not trusted, key not accepted, name does not resolve, unreachable).
"""

from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from ops_core.actgate import ROLLBACK_STEP, act_argv, approval_record, envelope
from ops_core.relocate import FileEntry, LinkDown, RelocationRefused, Selection, StepFailed
from ops_core.sshtrust import (
    FAILURE_LABEL,
    FAILURE_RANK,
    KnownHosts,
    Trust,
    build_trust,
    classify_failure,
    endpoint_names,
    host_key_alias,
    read_known_hosts,
    sshush_pins,
    sshush_root,
    strict_options,
)

from .act import EXIT_REFUSED, HostOps, load_roles
from .relocssh import SSH, LiveSshDriver

VIAS = ("thunderbolt", "wifi")


def endpoint_order(fleet: Mapping[str, Any], this: str, host: str) -> list[dict[str, Any]]:
    """The endpoints ``this`` tries for ``host``: Thunderbolt first, then Wi-Fi; Thunderbolt is skipped for a
    ``no_thunderbolt`` pair (either direction)."""
    h = fleet["hosts"][host]
    pairs = {frozenset(p) for p in fleet.get("no_thunderbolt") or [] if isinstance(p, list) and len(p) == 2}
    out = []
    for via in VIAS:
        for ep in h.get("endpoints") or []:
            if ep.get("via") != via:
                continue
            if via == "thunderbolt" and frozenset((this, host)) in pairs:
                continue
            out.append(dict(ep))
    return out


def facts_from_sample(sample: Mapping[str, Any]) -> dict[str, Any]:
    """Target facts for the plan preview from an ``ops-machine/1`` sample (read-only key)."""
    disks = [float(d.get("free_gb") or 0) for d in sample.get("disks") or [] if isinstance(d, Mapping)]
    ram = sample.get("ram") or {}
    try:
        ram_free = max(0.0, (float(ram.get("total_mb") or 0) - float(ram.get("used_mb") or 0)) / 1024)
    except (TypeError, ValueError):
        ram_free = 0.0
    oll = (sample.get("models") or {}).get("ollama")
    return {"apps": dict(sample.get("apps") or {}), "disk_free_gb": min(disks) if disks else 0.0,
            "ram_free_gb": round(ram_free, 2), "swap_used_mb": float(sample.get("swap_used_mb") or 0),
            "ollama": "up" if isinstance(oll, Mapping) or oll in ("up", "running") else "down",
            "lmstudio": "absent", "permissions": [], "secrets": [], "ports_in_use": []}


class ActFs:
    """``ops_core.relocate.RelocFs`` as act operations (remote) or in-process ``HostOps`` (this Mac)."""

    def __init__(self, drv: ActSshDriver) -> None:
        self.drv = drv

    def _one(self, host: str, op: dict[str, Any]) -> Any:
        return self.drv.call(host, [op])[0]

    def select(self, host: str, path: Path, excludes: Iterable[str]) -> Selection:
        r = self._one(host, {"op": "select", "path": str(path), "excludes": list(excludes)})
        files = tuple(FileEntry(str(a), int(b), str(c)) for a, b, c in r["files"])
        return Selection(files, int(r["excluded"]), int(r["links"]))

    def exists(self, host: str, path: Path) -> bool:
        if not self.drv.is_local(host) and self.drv.bound is None:
            return False  # preview only: the agent repeats this check at step 1, under the approval
        return bool(self._one(host, {"op": "exists", "path": str(path)}))

    def is_dir(self, host: str, path: Path) -> bool:
        return bool(self._one(host, {"op": "is_dir", "path": str(path)}))

    def mkdirs(self, host: str, path: Path) -> None:
        self._one(host, {"op": "mkdirs", "path": str(path)})

    def replace(self, host: str, src: Path, dst: Path) -> None:
        self._one(host, {"op": "replace", "src": str(src), "dst": str(dst)})

    def rmtree(self, host: str, path: Path) -> None:
        self._one(host, {"op": "rmtree", "path": str(path)})

    def files(self, host: str, path: Path) -> list[str]:
        return [str(x) for x in self._one(host, {"op": "files", "path": str(path)})]

    def unlink(self, host: str, path: Path) -> None:
        self._one(host, {"op": "unlink", "path": str(path)})

    def rmdir_if_empty(self, host: str, path: Path) -> None:
        self._one(host, {"op": "rmdir_if_empty", "path": str(path)})

    def write_private(self, host: str, path: Path, text: str) -> None:
        self._one(host, {"op": "write_private", "path": str(path), "text": text})

    def read_text(self, host: str, path: Path) -> str | None:
        if not self.drv.is_local(host) and self.drv.bound is None:
            return None  # frozen records live on the engine Mac; other Macs are read only under an approval
        r = self._one(host, {"op": "read_text", "path": str(path)})
        return None if r is None else str(r)


class ActSshDriver(LiveSshDriver):
    """The real-fleet driver (``transport = "ops-act"``). Built with ``real_fleet=True`` for David's Macs; scratch
    fixtures use the same real names on loopback with the explicit opt-in too."""

    transport = "ops-act"

    def __init__(self, root: str | Path, real_fleet: bool = False, ssh: str = SSH, timeout_s: float = 120.0) -> None:
        super().__init__(root, real_fleet=real_fleet, ssh=ssh, timeout_s=timeout_s)
        data = self._load()
        if data.get("transport") != "ops-act":
            raise ValueError("not an ops-act fleet folder")
        self.this = str(data.get("this") or "")
        if self.this not in data["hosts"]:
            raise ValueError("fleet.json 'this' must name the engine Mac")
        self.fs = ActFs(self)  # type: ignore[assignment]
        self.bound: tuple[dict[str, Any], dict[str, Any]] | None = None
        self.step = 0
        self.last_via: dict[str, str] = {}
        self._trust: Trust | None = None

    # ---- binding to an approved plan ----
    def bind(self, plan: Mapping[str, Any], kind: str, approved_at: datetime, ttl_s: float) -> None:
        self.bound = (dict(plan), approval_record(kind, plan, approved_at, ttl_s))
        self.step = ROLLBACK_STEP if kind == "move-back" else 0

    def unbind(self) -> None:
        self.bound, self.step = None, 0

    def hook(self, event: str, step: int, role_id: str) -> None:
        if event == "before":
            self.step = step
            if step == 1 and self.bound is not None:
                plan = self.bound[0]
                tgt = str(plan["target"])
                for p in (plan.get("data") or {}).get("paths") or []:
                    dest = self.data_path(role_id, tgt, str(p["path"]))
                    if self.fs.exists(tgt, dest):
                        raise StepFailed("target data path already exists (checked under the approval)")
        elif event == "rollback":
            self.step = ROLLBACK_STEP
        super().hook(event, step, role_id)

    # ---- sessions ----
    def is_local(self, host: str) -> bool:
        return host == self.this

    def _role_for_local(self, role_id: str | None) -> dict[str, Any]:
        home = Path(self._host(self.this)["home"])
        roles = load_roles(home)
        if role_id:
            if role_id not in roles:
                raise RelocationRefused(f"role {role_id} is not installed on {self.this}")
            return roles[role_id]
        paths = [p for r in roles.values() for p in (r.get("data") or {}).get("paths") or []]
        excl = sorted({e for r in roles.values() for e in (r.get("data") or {}).get("exclude") or []})
        return {"id": "", "data": {"paths": paths, "exclude": excl}}

    def trust(self) -> Trust:
        """The fleet's ``ops-<mac>`` known_hosts (built once per driver; see the module docstring)."""
        if self._trust is None:
            data = self._load()
            home = Path(self._host(self.this)["home"]).expanduser()
            macs = {name: [endpoint_names(str(ep.get("hostname") or name), ep.get("port"))
                           for ep in h.get("endpoints") or []]
                    for name, h in data["hosts"].items() if name != self.this and h.get("endpoints")}
            sources: list[tuple[str, KnownHosts]] = []
            f1 = home / ".config" / "ops-centre" / "collector-known_hosts"
            if f1.is_file():
                sources.append(("collector-known_hosts", read_known_hosts(f1)))
            sources.append(("SSHush pins", sshush_pins(sshush_root("", home), list(macs))))
            dot_ssh = (home / ".ssh").resolve()
            for kh in sorted({str((h.get("ssh") or {}).get("known_hosts") or "") for h in data["hosts"].values()}):
                p = Path(kh).expanduser() if kh else None
                if p is not None and p.is_file() and dot_ssh not in p.resolve().parents:
                    sources.append(("fleet known_hosts", read_known_hosts(p)))
            self._trust = build_trust(macs, Path(self.root) / "ops-known_hosts", sources)
        return self._trust

    def _ssh(self, host: str, ep: Mapping[str, Any], identity_key: str) -> list[str]:
        s = self._host(host)["ssh"]
        argv = [self.ssh_bin, "-F", "/dev/null",
                *strict_options(self.trust().path, host_key_alias(host), str(s[identity_key]) if s.get(identity_key)
                                else None),
                "-o", "ConnectTimeout=3", "-o", "LogLevel=ERROR", "-T"]
        if ep.get("port"):
            argv += ["-p", str(int(ep["port"]))]
        if s.get("user"):
            argv += ["-l", str(s["user"])]
        argv.append(str(ep.get("hostname") or host))
        return argv

    def _session(self, host: str, identity_key: str, command: str, body: str,
                 timeout: float | None = None) -> subprocess.CompletedProcess[str]:
        eps = endpoint_order(self._load(), self.this, host)
        if not eps:
            raise LinkDown(f"{host} has no endpoints")
        problem = self.trust().problem(host)
        if problem:
            raise LinkDown(f"{host}: host key not trusted ({problem}); nothing was sent")
        failed: list[tuple[str, str]] = []
        env = {k: v for k, v in os.environ.items() if k not in ("SSH_AUTH_SOCK", "SSH_AGENT_PID")}
        for ep in eps:
            self.sessions += 1
            try:
                r = subprocess.run([*self._ssh(host, ep, identity_key), command], input=body, capture_output=True,
                                   text=True, timeout=timeout or self.timeout_s, check=False, env=env)
            except subprocess.TimeoutExpired:
                failed.append((str(ep.get("via")), "unreachable"))
                continue
            if r.returncode == 255:
                failed.append((str(ep.get("via")), classify_failure(r.stderr)))
                continue
            self.last_via[host] = str(ep.get("via"))
            return r
        best = max(failed, key=lambda f: FAILURE_RANK[f[1]])[1] if failed else "unreachable"
        raise LinkDown(f"{host} cannot be reached over {' or '.join(str(e.get('via')) for e in eps)}: "
                       f"{FAILURE_LABEL[best]} ({'; '.join(f'{v}: {FAILURE_LABEL[k]}' for v, k in failed)})")

    def call(self, host: str, ops: list[dict[str, Any]], role_id: str | None = None) -> list[Any]:
        """Run ``ops`` on ``host``: in-process on this Mac, else one ``ops-agent act`` session under the binding."""
        if self.is_local(host):
            rid = role_id or (str(self.bound[0]["role"]) if self.bound else None)
            needs_role = any(str(o["op"]).startswith("svc_") for o in ops)
            hops = HostOps(Path(self._host(host)["home"]), self._role_for_local(rid if needs_role else None))
            try:
                return [hops.run(o) for o in ops]
            except (OSError, RuntimeError, ValueError) as exc:
                raise StepFailed(f"{host}: {type(exc).__name__}: {exc}"[:200]) from None
        if self.bound is None:
            raise RelocationRefused(f"changing or reading {host} needs an approved plan (ops-act key)")
        plan, appr = self.bound
        if self.step not in range(1, ROLLBACK_STEP + 1):
            raise RelocationRefused("no current step for the ops-act session")
        body = json.dumps(envelope(plan, appr, ops), separators=(",", ":"))
        r = self._session(host, "identity", act_argv(appr["plan_sha256"], self.step), body)
        if r.returncode == EXIT_REFUSED:
            raise StepFailed(f"{host} refused the act session: {r.stderr.strip()[-160:]}")
        try:
            doc = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}
        except ValueError:
            doc = {}
        if r.returncode != 0 or not doc.get("ok"):
            raise StepFailed(f"{host}: act step {self.step} failed: {str(doc.get('error') or r.returncode)[:160]}")
        res = doc.get("results")
        if not isinstance(res, list) or len(res) != len(ops):
            raise StepFailed(f"{host}: act reply incomplete")
        return res

    def read_only(self, host: str, what: str) -> subprocess.CompletedProcess[str]:
        """One ``ops-read`` session: ``sample --json`` or ``health --json`` (the only commands that key runs)."""
        if what not in ("sample", "health"):
            raise ValueError("ops-read runs only sample or health")
        return self._session(host, "read_identity", f"{what} --json", "", timeout=20)

    def reachable(self, host: str) -> bool:
        if self.is_local(host):
            return True
        try:
            if self.bound is not None and self.step:
                return self.call(host, [{"op": "ping"}]) == ["pong"]
            return self.read_only(host, "health").returncode == 0
        except (LinkDown, StepFailed, RelocationRefused):
            return False

    # ---- facts and services ----
    def facts(self, host: str) -> dict[str, Any]:
        if self.is_local(host) or self.bound is not None:
            r = self.call(host, [{"op": "facts"}])[0]
            return dict(r) if isinstance(r, dict) else {}
        try:
            res = self.read_only(host, "sample")
            return facts_from_sample(json.loads(res.stdout)) if res.returncode == 0 else {}
        except (LinkDown, ValueError):
            return {}

    def _act_svc(self, host: str, action: str, role_id: str) -> Any:
        return self.call(host, [{"op": f"svc_{action}"}], role_id=role_id)[0]

    def service_state(self, host: str, role_id: str) -> str:
        return "up" if self._act_svc(host, "state", role_id) == "up" else "down"

    def service_stop(self, host: str, role_id: str) -> None:
        self._act_svc(host, "stop", role_id)

    def service_start(self, host: str, role_id: str) -> None:
        self._act_svc(host, "start", role_id)

    def ready(self, host: str, role_id: str) -> str:
        last = str(self._act_svc(host, "ready", role_id))
        return last if last in ("ok", "starting", "down") else "down"

    def smoke(self, host: str, role_id: str) -> bool:
        try:
            return bool(self._act_svc(host, "smoke", role_id) == "ok")
        except StepFailed:
            return False

    # ---- data: tar streams inside act sessions ----
    def itemize_from(self, host: str, src: Path, files: Sequence[str], excludes: Sequence[str]) -> list[str]:
        if not self.is_local(host):
            raise RelocationRefused("the source must be the engine Mac (remote reads are a later stage)")
        return [f">f+++++++++ {f}" for f in sorted(files)]

    def sync_between(self, src_host: str, src: Path, files: Sequence[str], dst_host: str, dst: Path,
                     excludes: Sequence[str]) -> list[str]:
        if not files:
            return []
        if not (self.is_local(src_host) or self.is_local(dst_host)):
            raise RelocationRefused("one end of a copy must be the engine Mac")
        data = self.call(src_host, [{"op": "send", "path": str(src), "files": list(files),
                                     "excludes": list(excludes)}])[0]
        got = self.call(dst_host, [{"op": "receive", "path": str(dst), "data": data, "excludes": list(excludes)}])[0]
        return [f">f+++++++++ {f}" for f in got]

    def backup_copy(self, host: str, src: Path, files: Sequence[str], dst: Path, excludes: Sequence[str]) -> None:
        self.call(host, [{"op": "backup_copy", "src": str(src), "dst": str(dst), "files": list(files),
                          "excludes": list(excludes)}])

    def inject(self, step: int, mode: str, target: str = "", sleep_s: float = 0.5, role: str | None = None) -> None:
        if self.real_fleet and not self._load().get("scratch"):
            raise RelocationRefused("fault injection is for scratch fixtures only")
        if mode != "fail" or step not in range(1, 8):
            raise ValueError("act-driver faults: 'fail' at a step 1-7")
        self.live_fault = (step, mode, target)


REAL_FLEET_SCHEMA = "ops-real-fleet/1"
WORK_HOSTS = ("airhub", "alphapro", "airclient")


def write_real_fleet(config: Path, out: Path) -> Path:
    """Write the act-gated fleet folder (``fleet.json`` + ``roles/`` + ``journal/``, mode 0700) from David's local
    ``real-fleet.toml``. Addresses stay in that file and this folder only; MediaServer is added observe-only and
    BotMachine is refused as a fleet member."""
    import os
    import tomllib
    from importlib.metadata import PackageNotFoundError, version
    from importlib.resources import files

    from .relocfleet import FLEET_SCHEMA

    data = tomllib.loads(config.read_text(encoding="utf-8"))
    if data.get("schema") != REAL_FLEET_SCHEMA:
        raise ValueError(f"{config.name} is not {REAL_FLEET_SCHEMA}")
    hosts_in = data.get("hosts") or {}
    this = str(data.get("this") or "")
    if "botmachine" in hosts_in:
        raise RelocationRefused("BotMachine is never a member of the work fleet")
    bad = sorted(set(hosts_in) - set(WORK_HOSTS))
    if bad:
        raise ValueError(f"unknown hosts in {config.name}: {', '.join(bad)} (allowed: {', '.join(WORK_HOSTS)})")
    if this not in hosts_in:
        raise ValueError("'this' must be one of the configured hosts (the engine Mac)")
    if out.exists():
        raise ValueError(f"{out.name} already exists")
    out.mkdir(parents=True, mode=0o700)
    os.chmod(out, 0o700)
    for d in ("roles", "journal"):
        (out / d).mkdir(mode=0o700)

    def x(p: Any) -> str:
        return str(Path(str(p)).expanduser()) if p else ""

    hosts: dict[str, Any] = {}
    for name, h in hosts_in.items():
        eps = []
        if h.get("thunderbolt"):
            eps.append({"via": "thunderbolt", "hostname": str(h["thunderbolt"]),
                        "port": int(h.get("thunderbolt_port") or h.get("port") or 22)})
        if h.get("wifi"):
            eps.append({"via": "wifi", "hostname": str(h["wifi"]),
                        "port": int(h.get("wifi_port") or h.get("port") or 22)})
        if not eps and name != this:
            raise ValueError(f"{name} needs a thunderbolt or wifi endpoint")
        hosts[name] = {"address": "", "status": "active", "home": str(h["home"]), "endpoints": eps,
                       "ssh": {"user": str(h.get("user") or ""), "identity": x(data.get("act_identity")),
                               "read_identity": x(data.get("read_identity")),
                               "known_hosts": x(data.get("known_hosts"))}}
    hosts["mediaserver"] = {"address": "", "status": "observe-only", "home": "/nonexistent", "endpoints": [],
                            "ssh": {}}
    try:
        cver = version("ops-collector")
    except PackageNotFoundError:
        cver = str(data.get("collector_version") or "")
    role = files("ops_agent").joinpath("data", "roles", "ops-collector.toml").read_text(encoding="utf-8")
    (out / "roles" / "ops-collector.toml").write_text(role, encoding="utf-8")
    fleet = {"schema": FLEET_SCHEMA, "live": True, "dry_run": False, "transport": "ops-act", "this": this,
             "scratch": bool(data.get("scratch", False)),
             "note": "S16.1 act-gated fleet: every remote change is a typed-approved ops-agent act step",
             "no_thunderbolt": [list(p) for p in data.get("no_thunderbolt") or []],
             "hosts": hosts, "apps": {"ops-collector": {"version": cver, "uses_work_ssd": False}},
             "roles": {"ops-collector": {"file": "roles/ops-collector.toml", "port": None}},
             "placements": {"ops-collector": this}, "serve": {}, "handoffs": [], "replicas": {},
             "replica_history": []}
    fd = os.open(out / "fleet.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(fleet, fh, indent=1, sort_keys=True)
    return out


def open_act_fleet(root: str | Path, real_fleet: bool) -> ActSshDriver:
    return ActSshDriver(root, real_fleet=real_fleet)
