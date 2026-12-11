"""Reaching an agent: ``/usr/bin/ssh`` with BatchMode and a persistent ControlMaster per endpoint, or (S25) the
engine Mac itself with no ssh at all.

Endpoints come from the fleet source in order: Thunderbolt address, then the LAN / Wi-Fi address, then the ssh alias.
``loopback_only`` (on unless ``run --real-fleet``): an endpoint is used only if ``ssh -G`` (which reads the
collector's own config and never touches the network) resolves it to 127.0.0.1 / ::1 / localhost.

S25 (0.12.0): every call is ``ssh -F <the collector's own config>`` plus the strict options of
``ops_core.sshtrust`` (the ops-read key only, no agent, strict host keys from the collector's own known_hosts under
``HostKeyAlias=ops-<mac>``). ``~/.ssh/config``, the ssh agent and general keys are never used. A failed call says
why: ``hostkey`` (host key not trusted), ``auth`` (key not accepted), ``dns`` (name does not resolve),
``unreachable``, or ``forced`` (the login worked but something other than the forced ``ops-agent`` answered).
A ``forced`` reply ends the call: the next endpoint is never tried (the Mac answered, but not with ops-agent).

S25 (0.12.1): the ControlMaster sockets are ``{control_dir}/s25-%C``, so a master left by an older collector
(``cm-%C``, 0.10.0 to 0.12.0, possibly opened without the forced command) is never reused. The collector closes those
legacy ``cm-*`` masters with ``ssh -O exit`` when it starts, and its own ``s25-*`` masters when it stops.
"""

from __future__ import annotations

import os
import stat
import subprocess
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from ops_core.sshtrust import (
    CLOSED,
    DNS,
    FAILURE_LABEL,
    FAILURE_RANK,
    HOSTKEY,
    UNREACHABLE,
    Trust,
    connection_failure,
    host_key_alias,
    looks_like_json,
    quote,
    strict_options,
)

SSH = "/usr/bin/ssh"
LOOPBACK = {"127.0.0.1", "::1", "localhost"}
FAILURES = frozenset(FAILURE_RANK) | {"forced"}
FORCED_DETAIL = "the reply is not ops-agent's"


@dataclass
class Reply:
    status: str  # ok | timeout | refused | error | hostkey | auth | dns | unreachable | forced
    stdout: bytes = b""
    endpoint: str | None = None  # thunderbolt | wifi | alias | local
    detail: str = ""


class Transport(Protocol):
    def call(self, machine: Mapping[str, Any], command: str) -> Reply: ...


def endpoints(machine: Mapping[str, Any]) -> list[tuple[str, str]]:
    """(kind, name) in order thunderbolt, wifi, alias; the same name twice counts once unless the ports differ."""
    out: list[tuple[str, str]] = []
    seen: list[tuple[str, int | None]] = []
    for kind, key in (("thunderbolt", "thunderbolt_address"), ("wifi", "lan_address"), ("alias", "ssh_alias")):
        value = machine.get(key)
        if isinstance(value, str) and value and (value, endpoint_port(machine, kind)) not in seen:
            out.append((kind, value))
            seen.append((value, endpoint_port(machine, kind)))
    return out


def endpoint_port(machine: Mapping[str, Any], kind: str) -> int | None:
    ports = machine.get("ports")
    v = ports.get(kind) if isinstance(ports, Mapping) else None
    return int(v) if isinstance(v, int) else None


STOP_DRAIN_S = 4.0  # 0.13.10: on stop, how long the ssh calls still running may take to end (connect timeout is 3 s)
STOP_SWEEP_S = 1.5  # 0.13.10: on stop, how long the sweep repeats while a socket is still there
SOCKET_PATH_MAX = 80  # 0.13.12: macOS sun_path is 104 bytes; ssh adds "/s25-" and a 40-character %C hash, and
# OpenSSH muxserver_listen() appends a 17-byte ".<16-random>" temp suffix before renaming, so
# len(dir) + len("/s25-") + 40 must stay < 80 to fit inside the 104-byte sun_path
CONTROL_PREFIX = "s25-"  # 0.12.1: this collector's ControlMaster sockets, {control_dir}/s25-%C
LEGACY_PREFIX = "cm-"  # 0.10.0 to 0.12.0 used {control_dir}/cm-%C: closed at start, never reused


def control_dir_for(state: Path) -> Path:
    """``<state>/cm`` when a ControlMaster socket path there fits, else ``/tmp/ops-centre-<uid>`` (0700, ours, not a
    symlink). The default cache folder under ``~/Library/Application Support`` is close to the limit."""
    cand = state / "cm"
    if len(str(cand)) + len(f"/{CONTROL_PREFIX}") + 40 < SOCKET_PATH_MAX:
        return cand
    short = Path(f"/tmp/ops-centre-{os.getuid()}")
    short.mkdir(mode=0o700, exist_ok=True)
    st = short.lstat()
    if stat.S_ISLNK(st.st_mode) or st.st_uid != os.getuid():
        raise RuntimeError(f"{short} is not a private folder of this user")
    short.chmod(0o700)
    return short


@dataclass
class SshPlan:
    """What every ssh call uses: the ``-F`` config, the effective known_hosts, the one identity and the trust."""

    config: Path
    known_hosts: Path
    identity: str
    trust: Trust
    mode: str = "generated"  # collector-ssh_config | generated
    notes: list[str] = field(default_factory=list)


class SshTransport:
    def __init__(self, plan: SshPlan, control_dir: Path | None = None, connect_timeout: float = 3.0,
                 command_timeout: float = 5.0, loopback_only: bool = True) -> None:
        self.plan = plan
        self.ssh_config = str(plan.config)
        self.control_dir = control_dir
        self.connect_timeout = connect_timeout
        self.command_timeout = command_timeout
        self.loopback_only = loopback_only
        self._lock = threading.Lock()
        self._inflight = 0  # 0.13.10: ssh calls running right now (a master may be being created by one of them)
        self._closing = False

    def base(self, mac: str) -> list[str]:
        argv = [SSH, "-F", self.ssh_config,
                *strict_options(self.plan.known_hosts, host_key_alias(mac), self.plan.identity or None),
                "-o", f"ConnectTimeout={int(max(1, self.connect_timeout))}", "-o", "LogLevel=ERROR", "-T"]
        if self.control_dir is not None:
            argv += ["-o", "ControlMaster=auto",
                     "-o", f"ControlPath={quote(f'{self.control_dir}/{CONTROL_PREFIX}%C')}",  # 0.13.11: quoted (a space)
                     "-o", "ControlPersist=120"]
        return argv

    def resolved_host(self, endpoint: str, mac: str = "") -> str | None:
        """The HostName ssh would use for ``endpoint`` (from ``ssh -G``: config only, no DNS, no connection)."""
        argv = [SSH, "-F", self.ssh_config, *strict_options(self.plan.known_hosts, host_key_alias(mac or "x"),
                                                            self.plan.identity or None), "-G", endpoint]
        try:
            out = subprocess.run(argv, capture_output=True, text=True, timeout=2, check=False).stdout
        except (OSError, subprocess.SubprocessError):
            return None
        for line in out.splitlines():
            if line.startswith("hostname "):
                return line.split(" ", 1)[1].strip()
        return None

    def call(self, machine: Mapping[str, Any], command: str) -> Reply:
        mac = str(machine.get("name") or "")
        eps = endpoints(machine)
        if not eps:
            return Reply("refused", detail="no endpoint")
        problem = self.plan.trust.problem(mac)
        if problem:  # nothing is trusted for this Mac: no connection is made
            return Reply(HOSTKEY, endpoint=eps[0][0], detail=problem)
        failed: list[tuple[str, str]] = []
        last = Reply("refused", detail="no endpoint")
        timed_out = False
        user = str(machine.get("user") or "")
        for kind, endpoint in eps:
            if self.loopback_only and self.resolved_host(endpoint, mac) not in LOOPBACK:
                last = Reply("refused", endpoint=kind, detail="not loopback")
                continue
            if self._closing:  # 0.13.10: stopping: no new ssh (it could create a master after the sweep)
                return Reply("error", endpoint=kind, detail="stopping")
            argv = self.base(mac)
            if user:
                argv += ["-l", user]
            port = endpoint_port(machine, kind)
            if port:
                argv += ["-p", str(port)]
            with self._lock:
                self._inflight += 1
            try:
                out = subprocess.run(argv + [endpoint, command], capture_output=True, timeout=self.command_timeout,
                                     check=False, env=_clean_env())
            except subprocess.TimeoutExpired:
                # 0.13.8: a timeout on one path (a Thunderbolt Bridge that stopped passing traffic) tries the next
                # one, like a refused connection does; the Mac is a timeout only when no path answered
                last = Reply("timeout", endpoint=kind, detail="no answer in time")
                timed_out = True
                continue
            except OSError:
                last = Reply("error", endpoint=kind, detail="ssh not runnable")
                continue
            finally:
                with self._lock:
                    self._inflight -= 1
            if out.returncode == 255:  # connection-level failure: say which, then try the next endpoint
                why = connection_failure(out.stderr)
                if why is None and (out.stdout.strip() or out.stderr.strip()):
                    return Reply("forced", endpoint=kind, detail=FORCED_DETAIL)  # the remote program exited 255
                failed.append((kind, why or UNREACHABLE))
                continue
            if not looks_like_json(out.stdout):
                if out.returncode == 3 and b"ops-agent" in out.stderr:
                    return Reply("error", endpoint=kind, detail="ops-agent refused the command")
                return Reply("forced", endpoint=kind, detail=FORCED_DETAIL)
            if out.returncode == 0:
                return Reply("ok", out.stdout[:262144], kind)
            return Reply("error", out.stdout[:4096], kind, detail=f"exit {out.returncode}")
        if timed_out and not failed:  # no path answered at all; a path that did answer (refused, ...) says more
            return last if last.status == "timeout" else Reply("timeout", endpoint=last.endpoint,
                                                                detail="no answer in time")
        if failed:
            kind, best = max(failed, key=lambda f: FAILURE_RANK[f[1]])
            detail = "; ".join(f"{k}: {FAILURE_LABEL[v]}" for k, v in failed)
            return Reply(UNREACHABLE if best == CLOSED else best, endpoint=kind, detail=detail)
        return last

    def masters_up(self) -> int:
        """0.13.10: how many of this collector's ControlMasters are established (the final ``s25-<hash>`` socket exists;
        ssh's temporary ``s25-<hash>.<random>`` name, used while a master is being set up, does not count)."""
        if self.control_dir is None or not self.control_dir.is_dir():
            return 0
        n = 0
        for sock in self.control_dir.glob(f"{CONTROL_PREFIX}*"):
            if "." in sock.name:
                continue
            try:
                n += stat.S_ISSOCK(sock.lstat().st_mode)
            except OSError:
                continue
        return n

    def _sweep(self, prefixes: tuple[str, ...]) -> tuple[int, int]:
        """``ssh -O exit`` on every socket with one of the prefixes (a temporary name included): (answered, still there)."""
        closed = left = 0
        assert self.control_dir is not None
        for prefix in prefixes:
            for sock in sorted(self.control_dir.glob(f"{prefix}*")):
                try:
                    if not stat.S_ISSOCK(sock.lstat().st_mode):
                        continue
                    left += 1
                    out = subprocess.run([SSH, "-F", "/dev/null", "-o", f"ControlPath={quote(str(sock))}", "-O", "exit", "ops-cm"],
                                         capture_output=True, timeout=3, check=False, env=_clean_env())
                except (OSError, subprocess.SubprocessError):
                    continue
                closed += out.returncode == 0
        return closed, left

    def close(self, prefixes: tuple[str, ...] = (CONTROL_PREFIX, LEGACY_PREFIX)) -> int:
        """Stop the ControlMaster sockets in the control folder (``ssh -O exit``): this collector's ``s25-*`` and any
        legacy ``cm-*``. Returns how many masters answered and were told to exit. Other files are left alone.

        0.13.10 (stop, not the start-up legacy close): no new ssh call is started, the calls still running get up to
        ``STOP_DRAIN_S`` to end (one of them may be setting a master up), then the folder is swept until nothing is left
        (at most ``STOP_SWEEP_S``), so a master created while the collector was being stopped is closed too."""
        if self.control_dir is None or not self.control_dir.is_dir():
            return 0
        stopping = prefixes == (CONTROL_PREFIX, LEGACY_PREFIX)
        if not stopping:
            return self._sweep(prefixes)[0]
        self._closing = True
        try:
            end = time.monotonic() + STOP_DRAIN_S
            while self._inflight > 0 and time.monotonic() < end:
                time.sleep(0.05)
            closed, left = self._sweep(prefixes)
            end = time.monotonic() + STOP_SWEEP_S
            while left and time.monotonic() < end:
                time.sleep(0.1)
                more, left = self._sweep(prefixes)
                closed += more
            return closed
        finally:
            self._closing = False

    def close_legacy(self) -> int:
        """Close the masters an older collector left (``cm-*``), so none of them is ever reused."""
        return self.close((LEGACY_PREFIX,))


def _clean_env() -> dict[str, str]:
    """The environment for ssh without the agent socket (belt and braces next to ``IdentityAgent=none``)."""
    return {k: v for k, v in os.environ.items() if k not in ("SSH_AUTH_SOCK", "SSH_AGENT_PID")}


class LocalTransport:
    """The engine Mac itself: ``ops-agent read-only`` run directly, exactly as the forced command would run it."""

    def __init__(self, agent: str, command_timeout: float = 5.0) -> None:
        self.agent = agent
        self.command_timeout = command_timeout

    def call(self, machine: Mapping[str, Any], command: str) -> Reply:
        env = _clean_env()
        env["SSH_ORIGINAL_COMMAND"] = command
        try:
            out = subprocess.run([self.agent, "read-only"], capture_output=True, timeout=self.command_timeout,
                                 check=False, env=env, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return Reply("timeout", endpoint="local", detail="no answer in time")
        except OSError:
            return Reply("error", endpoint="local", detail="ops-agent not runnable")
        if out.returncode == 0 and looks_like_json(out.stdout):
            return Reply("ok", out.stdout[:262144], "local")
        return Reply("error", out.stdout[:4096], "local", detail=f"ops-agent exit {out.returncode}")


class FleetTransport:
    """``this`` (the engine Mac) through :class:`LocalTransport`, every other Mac through :class:`SshTransport`."""

    def __init__(self, ssh: SshTransport, local: LocalTransport | None, this: str) -> None:
        self.ssh = ssh
        self.local = local
        self.this = this

    @property
    def control_dir(self) -> Path | None:
        return self.ssh.control_dir

    def call(self, machine: Mapping[str, Any], command: str) -> Reply:
        if self.local is not None and self.this and machine.get("name") == self.this:
            return self.local.call(machine, command)
        return self.ssh.call(machine, command)

    def masters_up(self) -> int:
        return self.ssh.masters_up()

    def close(self) -> int:
        return self.ssh.close()

    def close_legacy(self) -> int:
        return self.ssh.close_legacy()


__all__ = ["CONTROL_PREFIX", "DNS", "FAILURES", "LEGACY_PREFIX", "FleetTransport", "LocalTransport", "Reply",
           "SshPlan", "SshTransport", "Transport", "control_dir_for", "endpoint_port", "endpoints"]
