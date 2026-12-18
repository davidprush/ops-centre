"""S25 fake fleet for the collector ssh fix (tests only, BotMachine loopback, throwaway keys; never a real Mac).

Scratch sshd members on 127.0.0.1, ports taken from 18991 upward after checking each is free:

  good      host key A, ops-read -> forced ``ops-agent read-only`` for the named Mac          -> ok
  sample    host key A, ops-read with NO forced command (the shell runs ``sample --json``,
            i.e. /usr/bin/sample, which exits 255)                                            -> no-forced-command
  refuse    host key A, only the agent / other key authorized (ops-read is not)               -> key-refused
  badkey    host key B (the pins say A)                                                       -> hostkey-untrusted
  dead      a checked-free port with nothing listening                                        -> unreachable
  nodns     the name ``s25-nohost.invalid``                                                   -> no-dns

The agent key is authorized on ``refuse`` with a forced command that answers a marker sample, so if the collector
ever used the ssh agent, ``refuse`` would answer instead of refusing.
"""

from __future__ import annotations

import getpass
import json
import os
import shlex
import shutil
import signal
import socket
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

SSHD = "/usr/sbin/sshd"
KEYGEN = "/usr/bin/ssh-keygen"
FIRST_PORT = 18991
NODNS = "s25-nohost.invalid"
MARKER_HOST = "agent-key-was-used"


def port_free(port: int) -> bool:
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", port)) == 0:
            return False
    try:
        with socket.socket() as s:
            s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False


def free_ports(n: int, start: int = FIRST_PORT) -> list[int]:
    out: list[int] = []
    p = start
    while len(out) < n and p < start + 200:
        if port_free(p):
            out.append(p)
        p += 1
    if len(out) < n:
        raise RuntimeError("not enough free ports from 18991")
    return out


def _w(path: Path, text: str, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    os.chmod(path, mode)


def blob(pub: Path) -> tuple[str, str]:
    p = pub.read_text().split()
    return p[0], p[1]


@dataclass
class S25Fleet:
    root: Path
    agent: str
    ports: dict[str, int] = field(default_factory=dict)
    keys: dict[str, Path] = field(default_factory=dict)
    homes: dict[str, Path] = field(default_factory=dict)
    me: str = ""

    def wrapper(self, mac: str) -> Path:
        return self.root / "bin" / f"agent-{mac}"


def start(root: Path, agent: str) -> S25Fleet:
    root.mkdir(parents=True, mode=0o700, exist_ok=False)
    f = S25Fleet(root, agent, me=getpass.getuser())
    kd = root / "keys"
    kd.mkdir(mode=0o700)
    for k in ("host_a", "host_b", "ops-read", "ops-act", "agentkey", "general"):
        subprocess.run([KEYGEN, "-q", "-t", "ed25519", "-N", "", "-C", f"s25-{k}", "-f", str(kd / k)], check=True)
        f.keys[k] = kd / k
    names = ["good", "sample", "refuse", "badkey", "dead", "good2"]
    ports = free_ports(len(names))
    f.ports = dict(zip(names, ports, strict=True))
    for mac in ("airhub", "alphapro", "airclient", "botmachine", "mediaserver", "macdns", "macdead", "macnopin",
                MARKER_HOST):
        home = root / "homes" / mac
        conf = home / ".config" / "ops-centre"
        conf.mkdir(parents=True)
        _w(conf / "agent.toml", f'host = "{mac}"\nlink = "docked"\ndisks = ["/"]\n')
        f.homes[mac] = home
        _w(f.wrapper(mac), "#!/bin/sh\n" f"HOME={shlex.quote(str(home))}; export HOME\n"
           f"OPS_AGENT_CONFIG=\"$HOME/.config/ops-centre/agent.toml\"; export OPS_AGENT_CONFIG\n"
           f"exec {shlex.quote(agent)} \"$@\"\n", 0o700)
    read = " ".join(blob(kd / "ops-read.pub"))
    agentk = " ".join(blob(kd / "agentkey.pub"))
    # good / good2 serve whichever Mac logs in: the forced command picks the agent by the key comment's Mac
    auth = {
        "good": f'restrict,command="{root}/bin/route read-only" {read} s25:ops-read\n',
        "good2": f'restrict,command="{root}/bin/route read-only" {read} s25:ops-read\n',
        "sample": f"{read} s25:ops-read-without-forced-command\n",
        "refuse": f'restrict,command="{f.wrapper(MARKER_HOST)} read-only" {agentk} s25:agent-key\n',
        "badkey": f'restrict,command="{root}/bin/route read-only" {read} s25:ops-read\n',
    }
    # route: the Mac is the HostKeyAlias-free part we can see server-side: the port -> Mac map is in route.map
    _w(root / "bin" / "route", "#!/bin/sh\n"
       f"mac=$(/usr/bin/awk -v p=\"${{SSH_CONNECTION##* }}\" '$1 == p {{print $2}}' {shlex.quote(str(root / 'route.map'))})\n"
       f"exec {shlex.quote(str(root / 'bin'))}/agent-\"${{mac:-unknown}}\" \"$@\"\n", 0o700)
    _w(root / "route.map", "")
    for name in ("good", "sample", "refuse", "badkey", "good2"):
        sd = root / "sshd" / name
        sd.mkdir(parents=True, mode=0o700)
        _w(sd / "authorized", auth[name])
        hk = f.keys["host_b" if name == "badkey" else "host_a"]
        _w(sd / "sshd.conf", "\n".join([
            "ListenAddress 127.0.0.1", f"Port {f.ports[name]}", f"HostKey {hk}", f"AuthorizedKeysFile {sd / 'authorized'}",
            f"PidFile {sd / 'sshd.pid'}", "UsePAM no", "StrictModes no", "PasswordAuthentication no",
            "KbdInteractiveAuthentication no", "PubkeyAuthentication yes", f"AllowUsers {f.me}",
            "PermitUserEnvironment no", "AllowTcpForwarding no", "AllowAgentForwarding no", "X11Forwarding no",
            "PermitTTY no", "MaxStartups 50", "PerSourcePenalties no", ""]))
        subprocess.run([SSHD, "-f", str(sd / "sshd.conf"), "-E", str(sd / "sshd.log")], check=True)
    deadline = time.time() + 10
    for name in ("good", "sample", "refuse", "badkey", "good2"):
        while time.time() < deadline:
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", f.ports[name])) == 0:
                    break
            time.sleep(0.05)
    return f


def route(f: S25Fleet, port_to_mac: dict[int, str]) -> None:
    _w(f.root / "route.map", "".join(f"{p} {m}\n" for p, m in port_to_mac.items()))


def stop(f: S25Fleet) -> None:
    for pid in (f.root / "sshd").glob("*/sshd.pid"):
        try:
            os.kill(int(pid.read_text().strip()), signal.SIGTERM)
        except (OSError, ValueError):
            pass
    subprocess.run(["/usr/bin/pkill", "-f", f"{f.root}/sshd/"], capture_output=True, check=False)
    time.sleep(0.2)
    shutil.rmtree(f.root, ignore_errors=True)


def sshush_store(dirpath: Path, pins: dict[str, Path]) -> Path:
    """A scratch SSHush state: ``known_hosts`` (alias -> key) and ``ssh_config.d/sshush.conf`` (Mac -> alias)."""
    kh, conf = [], []
    for mac, pub in pins.items():
        t, b = blob(pub)
        kh.append(f"sshush-{mac} {t} {b}")
        conf += [f"Host {mac} {mac}-tb {mac}-ops-read", f"  HostKeyAlias sshush-{mac}", ""]
    _w(dirpath / "known_hosts", "\n".join(kh) + "\n")
    _w(dirpath / "ssh_config.d" / "sshush.conf", "\n".join(conf))
    return dirpath


def json_dump(obj: object) -> str:
    return json.dumps(obj)
