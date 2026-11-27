"""Reaching an agent: ``/usr/bin/ssh`` with BatchMode and a persistent ControlMaster per endpoint.

Endpoints come from the host map in order: Thunderbolt address, then the LAN / Wi-Fi address, then the ssh alias.
In 0.1.0 ``loopback_only`` is on: an endpoint is used only if ``ssh -G`` (which reads ssh_config and never touches the
network) resolves it to 127.0.0.1 / ::1 / localhost; anything else is refused without a connection attempt.
"""

from __future__ import annotations

import os
import stat
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

SSH = "/usr/bin/ssh"
LOOPBACK = {"127.0.0.1", "::1", "localhost"}


@dataclass
class Reply:
    status: str  # ok | timeout | refused | error
    stdout: bytes = b""
    endpoint: str | None = None  # thunderbolt | wifi | alias
    detail: str = ""


class Transport(Protocol):
    def call(self, machine: Mapping[str, Any], command: str) -> Reply: ...


def endpoints(machine: Mapping[str, Any]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for kind, key in (("thunderbolt", "thunderbolt_address"), ("wifi", "lan_address"), ("alias", "ssh_alias")):
        value = machine.get(key)
        if isinstance(value, str) and value and value not in [v for _, v in out]:
            out.append((kind, value))
    return out


SOCKET_PATH_MAX = 100  # macOS sun_path is 104 bytes; ssh adds "/cm-" and a 40-character %C hash


def control_dir_for(state: Path) -> Path:
    """``<state>/cm`` when a ControlMaster socket path there fits, else ``/tmp/ops-centre-<uid>`` (0700, ours, not a
    symlink). The default cache folder under ``~/Library/Application Support`` is close to the limit."""
    cand = state / "cm"
    if len(str(cand)) + len("/cm-") + 40 < SOCKET_PATH_MAX:
        return cand
    short = Path(f"/tmp/ops-centre-{os.getuid()}")
    short.mkdir(mode=0o700, exist_ok=True)
    st = short.lstat()
    if stat.S_ISLNK(st.st_mode) or st.st_uid != os.getuid():
        raise RuntimeError(f"{short} is not a private folder of this user")
    short.chmod(0o700)
    return short


class SshTransport:
    def __init__(self, ssh_config: str = "", control_dir: Path | None = None, connect_timeout: float = 3.0,
                 command_timeout: float = 5.0, loopback_only: bool = True) -> None:
        self.ssh_config = str(Path(ssh_config).expanduser()) if ssh_config else ""
        self.control_dir = control_dir
        self.connect_timeout = connect_timeout
        self.command_timeout = command_timeout
        self.loopback_only = loopback_only

    def base(self) -> list[str]:
        argv = [SSH]
        if self.ssh_config:
            argv += ["-F", self.ssh_config]
        argv += ["-o", "BatchMode=yes", "-o", f"ConnectTimeout={int(max(1, self.connect_timeout))}",
                 "-o", "LogLevel=ERROR", "-o", "ClearAllForwardings=yes", "-T"]
        if self.control_dir is not None:
            argv += ["-o", "ControlMaster=auto", "-o", f"ControlPath={self.control_dir}/cm-%C",
                     "-o", "ControlPersist=120"]
        return argv

    def resolved_host(self, endpoint: str) -> str | None:
        """The HostName ssh would use for ``endpoint`` (from ``ssh -G``: config only, no DNS, no connection)."""
        argv = [SSH] + (["-F", self.ssh_config] if self.ssh_config else []) + ["-G", endpoint]
        try:
            out = subprocess.run(argv, capture_output=True, text=True, timeout=2, check=False).stdout
        except (OSError, subprocess.SubprocessError):
            return None
        for line in out.splitlines():
            if line.startswith("hostname "):
                return line.split(" ", 1)[1].strip()
        return None

    def call(self, machine: Mapping[str, Any], command: str) -> Reply:
        last = Reply("refused", detail="no endpoint")
        for kind, endpoint in endpoints(machine):
            if self.loopback_only and self.resolved_host(endpoint) not in LOOPBACK:
                last = Reply("refused", endpoint=kind, detail="not loopback")
                continue
            try:
                out = subprocess.run(self.base() + [endpoint, command], capture_output=True,
                                     timeout=self.command_timeout, check=False)
            except subprocess.TimeoutExpired:
                return Reply("timeout", endpoint=kind, detail="no answer in time")
            except OSError:
                last = Reply("error", endpoint=kind, detail="ssh not runnable")
                continue
            if out.returncode == 0:
                return Reply("ok", out.stdout[:262144], kind)
            if out.returncode == 255:  # connection-level failure: try the next endpoint
                last = Reply("error", endpoint=kind, detail="unreachable")
                continue
            return Reply("error", out.stdout[:4096], kind, detail=f"exit {out.returncode}")
        return last

    def close(self) -> None:
        """Stop the ControlMaster sockets this collector opened."""
        if self.control_dir is None or not self.control_dir.is_dir():
            return
        for sock in self.control_dir.glob("cm-*"):
            subprocess.run([SSH, "-o", f"ControlPath={sock}", "-O", "exit", "ops-cm"],
                           capture_output=True, timeout=3, check=False)
