"""Fake fleet on loopback for Ops Centre S3 (tests and the BotMachine demo). Never contacts a real machine.

Five members, each a user-level ``sshd`` on 127.0.0.1 with its own port and an isolated HOME for its ``ops-agent``:

  airhub      active        healthy sample + health
  alphapro    active        timeout (the forced command does not answer in time)
  airclient   active        invalid reply (not JSON, carries a planted secret-like value) -> unknown / invalid-health
  botmachine  active        undocked (Thunderbolt endpoint closed, agent reports the link down; reached over "Wi-Fi")
  mediaserver observe-only  samples; actions refused

Names are placeholders (``host-a.example.test`` ...) that exist only as Host entries in a scratch ssh_config, which
maps them to 127.0.0.1, so nothing is ever looked up. Keys: ``ops-read`` (forced command ``ops-agent read-only``,
``restrict``) and ``ops-act`` (forced command ``ops-agent act-gate``, ``restrict``). Scratch keys live in a 0700
folder under the given root and are deleted by ``stop``.

Usage:  python fakefleet.py start <root> <venv-bin>   |   python fakefleet.py stop <root>
"""

from __future__ import annotations

import getpass
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

SSHD = "/usr/sbin/sshd"
KEYGEN = "/usr/bin/ssh-keygen"
MEMBERS = (  # host id, display name, placeholder, status, behaviour
    ("airhub", "AirHub", "host-a.example.test", "active", "healthy"),
    ("alphapro", "AlphaPro", "host-b.example.test", "active", "timeout"),
    ("airclient", "AirClient", "host-c.example.test", "active", "invalid"),
    ("botmachine", "BotMachine", "host-d.example.test", "active", "undocked"),
    ("mediaserver", "MediaServer", "host-e.example.test", "observe-only", "healthy"),
)
APPS = {  # planted app health per member: (app, version, status, summary)
    "airhub": [("sample-notes", "1.0.0", "ok", "index current"), ("sample-sync", "2.1.0", "ok", "in sync")],
    "botmachine": [("sample-index", "0.4.0", "warn", "1 job behind")],
    "mediaserver": [("sample-media", "3.0.0", "ok", "library readable")],
}


def planted_secret() -> str:
    """A secret-shaped value built at run time (so it is not in any source file); the scrubber must catch it."""
    return "s" + "k-" + "Zq7Lm2Vt" * 3


def free_ports(n: int) -> list[int]:
    socks, ports = [], []
    for _ in range(n):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        socks.append(s)
        ports.append(s.getsockname()[1])
    for s in socks:
        s.close()
    return ports


@dataclass
class Fleet:
    root: str
    ssh_config: str
    hostmap: str
    collector_home: str
    collector_config: str
    state_dir: str
    ports: dict[str, int]
    dead_port: int
    read_key: str
    act_key: str


def _write(path: Path, text: str, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    os.chmod(path, mode)


def _health_files(home: Path, host: str) -> None:
    from ops_core.health import build_health

    folder = home / "health"
    folder.mkdir(parents=True, exist_ok=True)
    for app, version, status, summary in APPS.get(host, []):
        payload = build_health(app=app, version=version, host=host, summary=summary, theme_id="huddy",
                               theme_source="huddy-theme 0.1.0", swap_used_mb=0.0, rss_mb=20.0, status=status,
                               checks=[{"id": "fixture", "status": status, "detail": summary}])
        _write(folder / f"{app}.json", json.dumps(payload))


def start(root: Path, venv_bin: Path) -> Fleet:
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    os.chmod(root, 0o700)
    keys = root / "keys"
    keys.mkdir(mode=0o700, exist_ok=True)
    for name in ("host_ed25519", "ops-read", "ops-act"):
        if not (keys / name).exists():
            subprocess.run([KEYGEN, "-q", "-t", "ed25519", "-N", "", "-C", f"ops-s3-fake-{name}", "-f",
                            str(keys / name)], check=True)
    agent = venv_bin / "ops-agent"
    me = getpass.getuser()
    ports_list = free_ports(len(MEMBERS) + 1)
    ports = {m[0]: ports_list[i] for i, m in enumerate(MEMBERS)}
    dead = ports_list[-1]
    hostpub = (keys / "host_ed25519.pub").read_text().split()
    read_pub = (keys / "ops-read.pub").read_text().strip()
    act_pub = (keys / "ops-act.pub").read_text().strip()
    known, cfg, machines = [], [], []
    bad = json.dumps({"schema": "ops-machine/1", "host": "airclient"})[:-1] + f', "note": "token {planted_secret()}" <<'
    for host, display, name, status, behaviour in MEMBERS:
        home = root / "homes" / host
        conf = home / ".config" / "ops-centre"
        conf.mkdir(parents=True, exist_ok=True)
        _health_files(home, host)
        link = "undocked" if behaviour == "undocked" else "docked"
        apps = "".join(f'\n[apps.{a}]\nversion = "{v}"\n' for a, v, _, _ in APPS.get(host, []))
        _write(conf / "agent.toml", f'host = "{host}"\nlink = "{link}"\ndisks = ["/"]\n'
                                    f'health_fixtures = "{home / "health"}"\n{apps}')
        env = f"HOME='{home}' OPS_AGENT_CONFIG='{conf / 'agent.toml'}'"
        if behaviour == "invalid":
            body = f"printf '%s' '{bad}'\n"
        else:
            body = ("sleep 30\n" if behaviour == "timeout" else "") + f"{env} exec '{agent}' read-only\n"
        _write(root / "bin" / f"agent-{host}", "#!/bin/sh\n" + body, 0o700)
        _write(root / "bin" / f"actgate-{host}", f"#!/bin/sh\n{env} exec '{agent}' act-gate\n", 0o700)
        _write(root / "auth" / host,
               f'restrict,command="{root}/bin/agent-{host}" {read_pub}\n'
               f'restrict,command="{root}/bin/actgate-{host}" {act_pub}\n')
        port = ports[host]
        _write(root / "sshd" / f"{host}.conf", "\n".join([
            "ListenAddress 127.0.0.1", f"Port {port}", f"HostKey {keys / 'host_ed25519'}",
            f"AuthorizedKeysFile {root / 'auth' / host}", f"PidFile {root / 'sshd' / (host + '.pid')}",
            "UsePAM no", "StrictModes no", "PasswordAuthentication no", "KbdInteractiveAuthentication no",
            "PubkeyAuthentication yes", f"AllowUsers {me}", "PermitUserEnvironment no", "AllowTcpForwarding no",
            "AllowAgentForwarding no", "X11Forwarding no", "PermitTunnel no", "GatewayPorts no", ""]))
        known.append(f"[127.0.0.1]:{port} {hostpub[0]} {hostpub[1]}")
        tb_port = dead if behaviour == "undocked" else port
        cfg += [f"Host tb.{name}", "  HostName 127.0.0.1", f"  Port {tb_port}",
                f"Host {name}", "  HostName 127.0.0.1", f"  Port {port}",
                f"Host act.{name}", "  HostName 127.0.0.1", f"  Port {port}", f"  IdentityFile {keys / 'ops-act'}"]
        machines.append({"name": host, "display_name": display, "model": None, "lan_address": name,
                         "local_name": None, "thunderbolt_address": f"tb.{name}", "link": "thunderbolt",
                         "ssh_alias": None, "status": status})
    cfg += ["Host *.example.test", f"  User {me}", f"  IdentityFile {keys / 'ops-read'}", "  IdentitiesOnly yes",
            f"  UserKnownHostsFile {root / 'known_hosts'}", "  StrictHostKeyChecking yes", "  CheckHostIP no",
            "  ConnectTimeout 2", ""]
    _write(root / "known_hosts", "\n".join(known) + "\n")
    _write(root / "ssh_config", "\n".join(cfg))
    _write(root / "hostmap.json", json.dumps({"schema": "ops-hostmap/1", "machines": machines}, indent=1))
    chome = root / "homes" / "collector"
    state = chome / "Library" / "Application Support" / "ops-centre"
    _write(chome / ".config" / "ops-centre" / "collector.toml", "\n".join([
        f'hostmap = "{root / "hostmap.json"}"', f'ssh_config = "{root / "ssh_config"}"', f'state_dir = "{state}"',
        "connect_timeout_s = 2", "command_timeout_s = 4", f'status_file = "{root / "grokbot-status.json"}"',
        f'usage_file = "{root / "usage.json"}"', "notify = false", ""]))
    _write(root / "usage.json", json.dumps({"weekly_pct": 88.0}))
    for host, *_ in MEMBERS:
        subprocess.run([SSHD, "-f", str(root / "sshd" / f"{host}.conf"), "-E", str(root / "sshd" / f"{host}.log")],
                       check=True)
    deadline = time.time() + 5
    for port in ports.values():
        while time.time() < deadline:
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    break
            time.sleep(0.05)
    fleet = Fleet(str(root), str(root / "ssh_config"), str(root / "hostmap.json"), str(chome),
                  str(chome / ".config" / "ops-centre" / "collector.toml"), str(state), ports, dead,
                  str(keys / "ops-read"), str(keys / "ops-act"))
    _write(root / "fleet.json", json.dumps(asdict(fleet), indent=1))
    return fleet


def stop(root: Path) -> list[int]:
    """Stop every scratch sshd under ``root`` (and its sessions), then delete ``root``. Returns the ports closed."""
    root = root.resolve()
    ports: list[int] = []
    info = root / "fleet.json"
    if info.exists():
        ports = list(json.loads(info.read_text())["ports"].values())
    for pidfile in (root / "sshd").glob("*.pid") if (root / "sshd").is_dir() else []:
        try:
            os.kill(int(pidfile.read_text().strip()), signal.SIGTERM)
        except (OSError, ValueError):
            pass
    subprocess.run(["/usr/bin/pkill", "-f", f"{root}/bin/"], capture_output=True, check=False)
    time.sleep(0.3)
    shutil.rmtree(root, ignore_errors=True)
    return ports


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "start":
        print(json.dumps(asdict(start(Path(sys.argv[2]), Path(sys.argv[3]))), indent=1))
    elif len(sys.argv) >= 3 and sys.argv[1] == "stop":
        print(json.dumps({"closed_ports": stop(Path(sys.argv[2]))}))
    else:
        print(__doc__)
        sys.exit(2)
