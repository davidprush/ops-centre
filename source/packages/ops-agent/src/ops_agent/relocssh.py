"""The S14 live relocation driver: real ``ssh`` + ``rsync`` between hosts (Spec 2.1 §5.8, §14).

``LiveSshDriver`` implements ``ops_core.relocate.Driver`` (and ``RelocFs``) with ``live = True`` and
``dry_run = False``. Every host operation is a real ``ssh`` session and every data copy is a real ``rsync`` over ssh:

* ``ssh -o BatchMode=yes -o ConnectTimeout=3 -o IdentitiesOnly=yes -i <ops-act key>`` plus a pinned
  ``UserKnownHostsFile`` with ``StrictHostKeyChecking=yes``; remote commands are POSIX ``sh`` scripts sent on stdin
  (``/bin/sh -s``), never a remote login shell parsing user-supplied text.
* ``rsync -az --itemize-changes --files-from=<secret-filtered list>`` with every secret pattern as ``--exclude``.
  Host to host copies relay through a private ``0700`` folder on this Mac (pull, then push), which never holds a
  secret-pattern file and is removed after each copy.
* Services are driven by the host's ``opsvc`` helper (``ops_agent/data/opsvc.sh``): a ``process`` backend (pid files,
  for the loopback drills) and a ``launchd`` backend (real Macs).
* Destructive remote operations are limited to the host's ``~/.ops-relocate`` folder (staging, frozen records,
  backups, the discarded folder); data folders are only ever moved (``mv``), never removed.

Fleet folder: ``fleet.json`` (``ops-reloc-fleet/1`` with ``"live": true``, ``"dry_run": false``), ``roles/*.toml`` and
``journal/``. Hosts must be ``fake-*`` on 127.0.0.1 (loopback scratch ``sshd``) unless the driver is built with
``real_fleet=True`` (the explicit opt-in for real fleet ids reached by ssh host name).
"""

from __future__ import annotations

import base64
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import tempfile
import uuid
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import Any

from ops_core.relocate import (
    REAL_HOSTS,
    FileEntry,
    HostView,
    LinkDown,
    RelocationRefused,
    Selection,
    StepFailed,
    is_secret_path,
)

from .relocfleet import FLEET_SCHEMA, FakeFleet

SSH = "/usr/bin/ssh"
RSYNC = "/usr/bin/rsync"
SSH_OPTS: tuple[str, ...] = ("-o", "BatchMode=yes", "-o", "ConnectTimeout=3", "-o", "IdentitiesOnly=yes")
CMD_TIMEOUT_S = 60.0
LIVE_FAULTS: tuple[str, ...] = ("fail", "link-drop")


_RSYNC_NOTE = re.compile(r"^rsync(\(\d+\))?: warning: .*: skipping excluded file$")


def _q(p: Any) -> str:
    return shlex.quote(str(p))


class SshFs:
    """``ops_core.relocate.RelocFs`` over ssh: every call is one ``/bin/sh -s`` session on the host."""

    def __init__(self, drv: LiveSshDriver) -> None:
        self.drv = drv

    # -- guards --
    def _home(self, host: str) -> PurePosixPath:
        return PurePosixPath(str(self.drv.hosts()[host].home))

    def _inside(self, host: str, path: Path, sub: str = "") -> str:
        p = PurePosixPath(str(path))
        base = self._home(host) / sub if sub else self._home(host)
        if ".." in p.parts or not p.is_absolute():
            raise StepFailed("refusing a relative or '..' path")
        try:
            p.relative_to(base)
        except ValueError:
            raise StepFailed(f"refusing a path outside {host}'s {'~/' + sub if sub else 'HOME'}") from None
        if any(c in str(p) for c in " \n\t'\"\\"):
            raise StepFailed("the live driver refuses paths with spaces or quotes")
        return str(p)

    def _sh(self, host: str, script: str) -> str:
        return self.drv.sh(host, script).stdout

    # -- RelocFs --
    def select(self, host: str, path: Path, excludes: Iterable[str]) -> Selection:
        p = self._inside(host, path)
        out = self._sh(host, f"cd {_q(p)} 2>/dev/null || {{ printf 'NODIR'; exit 0; }}\n"
                             "printf 'L\\0'; find . -mindepth 1 -type l -print0\n"
                             "printf 'D\\0'; find . -mindepth 1 -type d -print0\n"
                             "printf 'F\\0'; find . -mindepth 1 -type f -print0\n")
        if out.startswith("NODIR"):
            return Selection((), 0, 0)
        kinds: dict[str, str] = {}
        cur = ""
        for tok in out.split("\0"):
            if tok in ("L", "D", "F"):
                cur = tok
            elif tok.startswith("./") and cur:
                kinds[tok[2:]] = cur
        pats = tuple(excludes)
        links = {r for r, k in kinds.items() if k == "L"}
        excluded = skipped = 0
        keep: list[str] = []
        for rel in sorted(kinds):
            parts = PurePosixPath(rel).parts
            anc = ["/".join(parts[:j]) for j in range(1, len(parts))]
            if any(a in links or is_secret_path(a, pats) for a in anc):
                continue  # under a skipped link or an excluded secret folder (counted once, at the top)
            if rel in links:
                skipped += 1
            elif is_secret_path(parts[-1], pats):
                excluded += 1
            elif kinds[rel] == "F":
                keep.append(rel)
        if not keep:
            return Selection((), excluded, skipped)
        names = " ".join(_q(r) for r in keep)
        out = self._sh(host, f"cd {_q(p)} || exit 5\n/usr/bin/stat -f '%z' -- {names}\n"
                             f"/usr/bin/shasum -a 256 -- {names}\n")
        lines = out.splitlines()
        if len(lines) != 2 * len(keep):
            raise StepFailed("file listing changed while hashing; retry")
        files = [FileEntry(rel, int(lines[k]), lines[len(keep) + k].lstrip("\\")[:64])
                 for k, rel in enumerate(keep)]
        return Selection(tuple(files), excluded, skipped)

    def exists(self, host: str, path: Path) -> bool:
        p = self._inside(host, path)
        return self._sh(host, f"if [ -e {_q(p)} ] || [ -L {_q(p)} ]; then echo yes; else echo no; fi").strip() == "yes"

    def is_dir(self, host: str, path: Path) -> bool:
        p = self._inside(host, path)
        return self._sh(host, f"if [ -d {_q(p)} ]; then echo yes; else echo no; fi").strip() == "yes"

    def mkdirs(self, host: str, path: Path) -> None:
        self._sh(host, f"mkdir -p {_q(self._inside(host, path))}")

    def replace(self, host: str, src: Path, dst: Path) -> None:
        s, d = self._inside(host, src), self._inside(host, dst)
        self._sh(host, f"[ ! -e {_q(d)} ] || {{ echo 'destination exists' >&2; exit 6; }}\n"
                       f"mkdir -p {_q(str(PurePosixPath(d).parent))}\nmv {_q(s)} {_q(d)}")

    def rmtree(self, host: str, path: Path) -> None:
        self._sh(host, f"rm -rf -- {_q(self._inside(host, path, '.ops-relocate'))}")

    def files(self, host: str, path: Path) -> list[str]:
        p = self._inside(host, path)
        out = self._sh(host, f"cd {_q(p)} 2>/dev/null || exit 0\nfind . -type f -print0")
        return sorted(t[2:] for t in out.split("\0") if t.startswith("./"))

    def unlink(self, host: str, path: Path) -> None:
        self._sh(host, f"rm -f -- {_q(self._inside(host, path, '.ops-relocate'))}")

    def rmdir_if_empty(self, host: str, path: Path) -> None:
        self._sh(host, f"rmdir {_q(self._inside(host, path, '.ops-relocate'))} 2>/dev/null || true")

    def write_private(self, host: str, path: Path, text: str) -> None:
        p = self._inside(host, path, ".ops-relocate")
        parent = str(PurePosixPath(p).parent)
        b64 = base64.b64encode(text.encode("utf-8")).decode("ascii")
        self._sh(host, f"umask 077\nmkdir -p {_q(parent)}\nchmod 700 {_q(parent)}\n"
                       f"printf '%s' {_q(b64)} | /usr/bin/base64 -D > {_q(p + '.tmp')}\n"
                       f"chmod 600 {_q(p + '.tmp')}\nmv -f {_q(p + '.tmp')} {_q(p)}")

    def read_text(self, host: str, path: Path) -> str | None:
        p = self._inside(host, path)
        out = self._sh(host, f"if [ -f {_q(p)} ]; then printf Y; cat {_q(p)}; else printf N; fi")
        return out[1:] if out.startswith("Y") else None


class LiveSshDriver(FakeFleet):
    """``ops_core.relocate.Driver`` over real ssh / rsync. ``dry_run`` is ``False``, ``live`` is ``True``."""

    dry_run = False
    live = True
    transport = "ssh"

    def __init__(self, root: str | Path, real_fleet: bool = False, ssh: str = SSH, rsync: str = RSYNC,
                 timeout_s: float = CMD_TIMEOUT_S) -> None:
        self.root = Path(root).resolve()
        self.ssh_bin, self.rsync = ssh, rsync
        self.timeout_s = timeout_s
        self.real_fleet = bool(real_fleet)
        self.fault = None
        self.fault_target = ""
        self.live_fault: tuple[int, str, str] | None = None
        self.on_hook: Callable[[str, int, str], None] | None = None
        self.sessions = 0
        import threading

        self._lock = threading.Lock()
        data = json.loads((self.root / "fleet.json").read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("schema") != FLEET_SCHEMA or data.get("live") is not True \
                or data.get("dry_run") is not False:
            raise ValueError("not an ops-reloc-fleet/1 live fleet folder")
        for name, h in data["hosts"].items():
            if name in REAL_HOSTS and not self.real_fleet:
                raise RelocationRefused(f"{name} is a real fleet Mac; pass the explicit real-fleet opt-in")
            if not isinstance(h.get("ssh"), dict):
                raise ValueError(f"host {name} has no ssh settings")
        self.fs = SshFs(self)

    # ---- fleet.json views ----
    def hosts(self) -> Mapping[str, HostView]:
        out = {}
        for name, h in self._load()["hosts"].items():
            out[name] = HostView(name, str(h.get("address") or ""), str(h.get("status") or "active"),
                                 h.get("stands_in_for") or (name if name in REAL_HOSTS else None), Path(h["home"]),
                                 None)
        return out

    def data_path(self, role_id: str, host: str, rel: str) -> Path:
        return Path(self._load()["hosts"][host]["home"]) / rel

    # ---- ssh ----
    def _host(self, host: str) -> dict[str, Any]:
        h: dict[str, Any] = self._load()["hosts"][host]
        return h

    def ssh_argv(self, host: str) -> list[str]:
        s = self._host(host)["ssh"]
        argv = [self.ssh_bin, *SSH_OPTS]
        if s.get("identity"):
            argv += ["-i", str(s["identity"])]
        if s.get("known_hosts"):
            argv += ["-o", f"UserKnownHostsFile={s['known_hosts']}", "-o", "StrictHostKeyChecking=yes"]
        if s.get("port"):
            argv += ["-p", str(int(s["port"]))]
        if s.get("user"):
            argv += ["-l", str(s["user"])]
        argv.append(str(s.get("hostname") or s.get("alias") or host))
        return argv

    def _rsh(self, host: str) -> str:
        argv = self.ssh_argv(host)[:-1]
        if any(" " in a for a in argv):
            raise StepFailed("ssh settings with spaces are refused by the live driver")
        return " ".join(argv)

    def _dest(self, host: str) -> str:
        s = self._host(host)["ssh"]
        hn = str(s.get("hostname") or s.get("alias") or host)
        return f"{s['user']}@{hn}" if s.get("user") else hn

    def sh(self, host: str, script: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        """One ssh session running ``script`` with ``/bin/sh -s`` and HOME set to the host's HOME."""
        home = str(self._host(host)["home"])
        body = f"HOME={_q(home)}; export HOME; cd \"$HOME\" || exit 7\n{script}\n"
        self.sessions += 1
        try:
            r = subprocess.run([*self.ssh_argv(host), "/bin/sh -s"], input=body, capture_output=True, text=True,
                               timeout=self.timeout_s, check=False)
        except subprocess.TimeoutExpired:
            raise LinkDown(f"{host}: ssh session timed out") from None
        if r.returncode == 255:
            raise LinkDown(f"{host} cannot be reached over ssh")
        if check and r.returncode != 0:
            raise StepFailed(f"{host}: remote command exit {r.returncode}")
        return r

    def reachable(self, host: str) -> bool:
        try:
            r = subprocess.run([*self.ssh_argv(host), "true"], capture_output=True, text=True, timeout=15,
                               check=False)
        except subprocess.TimeoutExpired:
            return False
        self.sessions += 1
        return r.returncode == 0

    # ---- facts and services (the host's opsvc helper) ----
    def _opsvc(self, host: str, action: str, role_id: str = "") -> str:
        svc = str(self._host(host).get("svc") or "$HOME/.ops-relocate/bin/opsvc")
        return self.sh(host, f"/bin/sh {svc} {_q(action)} {_q(role_id)}").stdout.strip()

    def facts(self, host: str) -> dict[str, Any]:
        try:
            raw = json.loads(self._opsvc(host, "facts") or "{}")
        except ValueError:
            return {}
        if not isinstance(raw, dict):
            return {}
        static = raw.pop("static", None)
        out: dict[str, Any] = dict(static) if isinstance(static, dict) else {}
        out.update(raw)
        return out

    def service_state(self, host: str, role_id: str) -> str:
        return "up" if self._opsvc(host, "state", role_id).splitlines()[-1:] == ["up"] else "down"

    def service_stop(self, host: str, role_id: str) -> None:
        self._opsvc(host, "stop", role_id)

    def service_start(self, host: str, role_id: str) -> None:
        self._opsvc(host, "start", role_id)

    def ready(self, host: str, role_id: str) -> str:
        last = (self._opsvc(host, "ready", role_id).splitlines() or ["down"])[-1]
        return last if last in ("ok", "starting", "down") else "down"

    def smoke(self, host: str, role_id: str) -> bool:
        try:
            return self._opsvc(host, "smoke", role_id).splitlines()[-1:] == ["ok"]
        except StepFailed:
            return False

    # ---- data: real rsync over ssh ----
    def _list_file(self, files: Sequence[str]) -> str:
        tmp = self.root / ".tmp"
        tmp.mkdir(mode=0o700, exist_ok=True)
        fd, lst = tempfile.mkstemp(dir=tmp, prefix="files-", suffix=".txt")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("".join(f"{f}\n" for f in files))
        return lst

    def _rsync_live(self, argv_tail: list[str], lst: str, excludes: Sequence[str], host: str, dry: bool) -> list[str]:
        argv = [self.rsync, "-az", "--itemize-changes", f"--files-from={lst}"] + (["-n"] if dry else [])
        argv += [f"--exclude={p}" for p in excludes] + ["-e", self._rsh(host)] + argv_tail
        self.sessions += 1
        try:
            r = subprocess.run(argv, capture_output=True, text=True, timeout=self.timeout_s, check=False)
        except subprocess.TimeoutExpired:
            raise LinkDown(f"{host}: rsync timed out") from None
        if r.returncode == 255 or "Connection refused" in r.stderr or "Operation timed out" in r.stderr:
            raise LinkDown(f"{host} cannot be reached for rsync")
        if r.returncode != 0:
            raise StepFailed(f"rsync exit {r.returncode}")
        # openrsync reports each excluded name it was handed ("skipping excluded file"); those are not transfers
        return [ln for ln in r.stdout.splitlines() if ln.strip() and not _RSYNC_NOTE.match(ln)]

    def _remote(self, host: str, path: Path) -> str:
        p = self.fs._inside(host, path)
        return f"{self._dest(host)}:{p}/"

    def itemize_from(self, host: str, src: Path, files: Sequence[str], excludes: Sequence[str]) -> list[str]:
        if not files:
            return []
        empty = self.root / ".tmp" / "itemize-empty"
        empty.mkdir(parents=True, exist_ok=True)
        lst = self._list_file(files)
        try:
            return self._rsync_live([self._remote(host, src), f"{empty}/"], lst, excludes, host, dry=True)
        finally:
            Path(lst).unlink(missing_ok=True)

    def sync_between(self, src_host: str, src: Path, files: Sequence[str], dst_host: str, dst: Path,
                     excludes: Sequence[str]) -> list[str]:
        """Pull ``files`` from ``src_host`` into a private relay folder on this Mac, then push them to ``dst_host``."""
        if not files:
            return []
        relay = self.root / ".relay" / uuid.uuid4().hex[:12]
        relay.mkdir(parents=True, mode=0o700)
        os.chmod(relay.parent, 0o700)
        lst = self._list_file(files)
        try:
            self._rsync_live([self._remote(src_host, src), f"{relay}/"], lst, excludes, src_host, dry=False)
            if any(is_secret_path(p.relative_to(relay).as_posix(), excludes) for p in relay.rglob("*")):
                raise StepFailed("a secret-pattern file reached the relay folder; refusing")
            # the push leg sends exactly what arrived (rsync's --exclude already kept secret names off the pull)
            arrived = sorted(p.relative_to(relay).as_posix() for p in relay.rglob("*") if p.is_file())
            if not arrived:
                return []
            push = self._list_file(arrived)
            try:
                return self._rsync_live([f"{relay}/", self._remote(dst_host, dst)], push, excludes, dst_host, dry=False)
            finally:
                Path(push).unlink(missing_ok=True)
        finally:
            Path(lst).unlink(missing_ok=True)
            shutil.rmtree(relay, ignore_errors=True)

    def itemize(self, src: Path, files: Sequence[str], dst: Path, excludes: Sequence[str]) -> list[str]:
        raise StepFailed("the live driver needs host names: use itemize_from")

    def sync(self, src: Path, files: Sequence[str], dst: Path, excludes: Sequence[str]) -> list[str]:
        raise StepFailed("the live driver needs host names: use sync_between")

    def backup_copy(self, host: str, src: Path, files: Sequence[str], dst: Path, excludes: Sequence[str]) -> None:
        """§14.7: an on-host plain copy (``cp -p``) of the selected files into ``dst`` under ``~/.ops-relocate``."""
        s = self.fs._inside(host, src)
        d = self.fs._inside(host, dst, ".ops-relocate")
        lines = [f"umask 077\nmkdir -p {_q(d)}\ncd {_q(s)} || exit 5"]
        for rel in files:
            if is_secret_path(rel, excludes):
                raise StepFailed("refusing to back up a secret-pattern file")
            parent = str(PurePosixPath(d) / rel).rsplit("/", 1)[0]
            lines.append(f"mkdir -p {_q(parent)} && /bin/cp -p -- {_q(rel)} {_q(d + '/' + rel)}")
        self.sh(host, "\n".join(lines))

    # ---- replicas (fleet.json bookkeeping) ----
    def replicas(self, role_id: str) -> list[dict[str, Any]]:
        r = (self._load().get("replicas") or {}).get(role_id) or {}
        return [dict(v, host=k) for k, v in r.items()] if isinstance(r, dict) else []

    def set_replica(self, role_id: str, host: str, rec: dict[str, Any] | None) -> None:
        def fn(d: dict[str, Any]) -> None:
            reps = d.setdefault("replicas", {}).setdefault(role_id, {})
            hist = d.setdefault("replica_history", [])
            if rec is None:
                reps.pop(host, None)
                hist.append({"role": role_id, "host": host, "status": "removed"})
            else:
                reps[host] = {k: v for k, v in rec.items() if k != "host"}
                hist.append({"role": role_id, "host": host, "status": "added"})
            del hist[:-8]
        self._edit(fn)

    # ---- fault injection (loopback scratch fleets only) ----
    def inject(self, step: int, mode: str, target: str = "", sleep_s: float = 0.5, role: str | None = None) -> None:
        if self.real_fleet:
            raise RelocationRefused("fault injection is for loopback scratch fleets only")
        if mode not in LIVE_FAULTS or step not in range(1, 8):
            raise ValueError(f"live fault must be one of {LIVE_FAULTS} at a step 1-7")
        self.live_fault = (step, mode, target)

    def drop_link(self, host: str) -> None:
        """Stop the host's scratch sshd (loopback drills only): a real link drop for the engine."""
        pid_file = self._host(host).get("sshd_pid_file")
        if self.real_fleet or not pid_file:
            raise RelocationRefused("link drops are for loopback scratch fleets only")
        try:
            os.kill(int(Path(pid_file).read_text().strip()), signal.SIGTERM)
        except (OSError, ValueError):
            pass

    def hook(self, event: str, step: int, role_id: str) -> None:
        if self.on_hook:
            self.on_hook(event, step, role_id)
        if self.live_fault is None:
            return
        n, mode, target = self.live_fault
        if event == "before" and step == n and mode == "link-drop":
            self.drop_link(target)
        elif event == "after" and step == n and mode == "fail":
            raise StepFailed(f"injected failure at step {step} (live)")


def open_fleet(root: str | Path, real_fleet: bool = False) -> FakeFleet:
    """The driver for a fleet folder: ``LiveSshDriver`` for a live fleet, the dry-run ``FakeFleet`` otherwise."""
    data = json.loads((Path(root) / "fleet.json").read_text(encoding="utf-8"))
    if isinstance(data, dict) and data.get("live") is True and data.get("transport") == "ops-act":
        from .relocact import ActSshDriver  # S16.1: the act-gated real-fleet driver

        return ActSshDriver(root, real_fleet=real_fleet)
    if isinstance(data, dict) and data.get("live") is True:
        return LiveSshDriver(root, real_fleet=real_fleet)
    return FakeFleet(root)
