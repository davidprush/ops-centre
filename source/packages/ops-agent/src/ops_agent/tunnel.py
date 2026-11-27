"""On-demand, restricted SSH local-forward tunnels to another Mac's model server (S12, Spec 2.1 §5.11 / §10.2).

Ollama (``127.0.0.1:11434``) and LM Studio (``127.0.0.1:1234``) always stay bound to loopback on every Mac. To use a
model on another Mac, this opens ``/usr/bin/ssh -N -L 127.0.0.1:<local>:127.0.0.1:<11434|1234> <host>`` with the
SSHush ``ops-models`` key (``BatchMode=yes``, ``ConnectTimeout=3``, ``ExitOnForwardFailure=yes``). On the target,
that key's ``authorized_keys`` line is ``restrict,port-forwarding,permitopen=...`` for the two model ports only, with
a forced command that does nothing, so the key can never get a shell or reach any other port. Tunnels close by
themselves after 10 minutes without use (``idle_timeout_s``). Anything but ports 11434 / 1234, or a local bind that
is not loopback, is refused before ssh is started.
"""

from __future__ import annotations

import ipaddress
import re
import socket
import subprocess
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

SSH = "/usr/bin/ssh"
MODEL_PORTS: tuple[int, ...] = (11434, 1234)
IDLE_TIMEOUT_S = 600.0
OPEN_TIMEOUT_S = 6.0
KEY_NAME = "ops-models"
HOST_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{0,62}$")
FORCED = "/usr/bin/false"


class TunnelRefused(ValueError):
    """A tunnel request outside the ``ops-models`` rules (non-model port, non-loopback bind, odd host name)."""


def is_loopback(addr: str) -> bool:
    if addr == "localhost":
        return True
    try:
        return ipaddress.ip_address(addr).is_loopback
    except ValueError:
        return False


@dataclass(frozen=True)
class TunnelSpec:
    host: str  # ssh host alias of the target Mac (for example "alphapro"); never an address typed by a page
    target_port: int = 11434
    local_port: int = 0  # 0: pick a free loopback port
    bind: str = "127.0.0.1"

    def __post_init__(self) -> None:
        if self.target_port not in MODEL_PORTS:
            raise TunnelRefused(f"target port {self.target_port} refused: ops-models reaches only 11434 and 1234")
        if not is_loopback(self.bind) or self.bind in ("", "0.0.0.0", "::", "*"):
            raise TunnelRefused(f"local bind {self.bind!r} refused: tunnels listen on loopback only")
        if not HOST_RE.fullmatch(self.host):
            raise TunnelRefused("host must be a plain ssh host alias (lower-case letters, digits, dots, dashes)")
        if self.local_port and not 1024 <= self.local_port <= 65535:
            raise TunnelRefused("local port must be 1024-65535 (or 0 for a free one)")


def authorized_keys_line(public_key: str) -> str:
    """The target-side line for the ``ops-models`` key: forwarding to the two model ports only, nothing else."""
    key = public_key.strip()
    if not re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/=]+( [A-Za-z0-9@._-]+)?", key):
        raise TunnelRefused("expected one ssh-ed25519 public key")
    opens = ",".join(f'permitopen="127.0.0.1:{p}"' for p in MODEL_PORTS)
    return f'restrict,port-forwarding,{opens},command="{FORCED}" {key}'


def free_port(bind: str = "127.0.0.1") -> int:
    with socket.socket(socket.AF_INET6 if ":" in bind else socket.AF_INET) as s:
        s.bind((bind, 0))
        return int(s.getsockname()[1])


def ssh_argv(spec: TunnelSpec, local_port: int, key: str, ssh_config: str | None = None,
             extra: Sequence[str] = ()) -> list[str]:
    bind = f"[{spec.bind}]" if ":" in spec.bind else spec.bind
    argv = [SSH, "-N", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=3", "-o", "ExitOnForwardFailure=yes",
            "-o", "IdentitiesOnly=yes", "-o", "ServerAliveInterval=30", "-o", "ClearAllForwardings=no",
            "-i", key]
    if ssh_config:
        argv += ["-F", ssh_config]
    argv += [*extra, "-L", f"{bind}:{local_port}:127.0.0.1:{spec.target_port}", spec.host]
    return argv


@dataclass
class Tunnel:
    spec: TunnelSpec
    local_port: int
    argv: list[str]
    proc: subprocess.Popen[bytes] | None = None
    last_used: float = 0.0
    closed_reason: str = ""

    @property
    def url(self) -> str:
        host = f"[{self.spec.bind}]" if ":" in self.spec.bind else self.spec.bind
        return f"http://{host}:{self.local_port}"

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None


@dataclass
class TunnelManager:
    """Opens tunnels on demand, re-uses an open one, and closes any that sit idle for ``idle_timeout_s``."""

    key: str
    ssh_config: str | None = None
    idle_timeout_s: float = IDLE_TIMEOUT_S
    clock: Callable[[], float] = time.monotonic
    extra_ssh: Sequence[str] = ()
    tunnels: dict[tuple[str, int], Tunnel] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def plan(self, spec: TunnelSpec) -> list[str]:
        """The exact ssh command (dry run): nothing is started."""
        return ssh_argv(spec, spec.local_port or 11501, self.key, self.ssh_config, self.extra_ssh)

    def open(self, spec: TunnelSpec) -> Tunnel:
        with self._lock:
            self._reap_locked()
            k = (spec.host, spec.target_port)
            t = self.tunnels.get(k)
            if t and t.alive():
                t.last_used = self.clock()
                return t
            port = spec.local_port or free_port(spec.bind)
            argv = ssh_argv(spec, port, self.key, self.ssh_config, self.extra_ssh)
            proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.PIPE, start_new_session=True)
            t = Tunnel(spec, port, argv, proc, self.clock())
            deadline = time.monotonic() + OPEN_TIMEOUT_S
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    err = (proc.stderr.read() if proc.stderr else b"").decode("utf-8", "replace")[-300:]
                    raise ConnectionError(f"ops-models tunnel to {spec.host} failed: {err.strip() or proc.returncode}")
                with socket.socket(socket.AF_INET6 if ":" in spec.bind else socket.AF_INET) as s:
                    s.settimeout(0.2)
                    if s.connect_ex((spec.bind, port)) == 0:
                        break
                time.sleep(0.05)
            else:
                self._stop(t, "open timed out")
                raise ConnectionError(f"ops-models tunnel to {spec.host} did not come up")
            self.tunnels[k] = t
            return t

    def touch(self, t: Tunnel) -> None:
        t.last_used = self.clock()

    def reap(self) -> list[Tunnel]:
        """Close tunnels idle for longer than ``idle_timeout_s`` (or whose ssh has exited)."""
        with self._lock:
            return self._reap_locked()

    def _reap_locked(self) -> list[Tunnel]:
        now, closed = self.clock(), []
        for k, t in list(self.tunnels.items()):
            if not t.alive():
                t.closed_reason = t.closed_reason or "ssh exited"
            elif now - t.last_used >= self.idle_timeout_s:
                self._stop(t, f"idle {now - t.last_used:.0f} s")
            else:
                continue
            closed.append(self.tunnels.pop(k))
        return closed

    def close_all(self) -> None:
        with self._lock:
            for t in self.tunnels.values():
                self._stop(t, "closed")
            self.tunnels.clear()

    @staticmethod
    def _stop(t: Tunnel, why: str) -> None:
        t.closed_reason = why
        if t.proc is not None and t.proc.poll() is None:
            t.proc.terminate()
            try:
                t.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                t.proc.kill()
                t.proc.wait(timeout=3)
        if t.proc is not None and t.proc.stderr is not None:
            t.proc.stderr.close()
