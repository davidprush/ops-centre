"""S16.1 real-fleet-shaped scratch fixture: the real host names on loopback, each with a Thunderbolt and a Wi-Fi
scratch ``sshd`` (two ports on 127.0.0.1), isolated fake HOMEs, and the SSHush 1.1.2 forced-command form
``restrict,command="<HOME>/.local/bin/ops-agent act"`` / ``... read-only`` on the scratch keys. Never a real Mac.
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
import sys
import time
from importlib.metadata import version
from importlib.resources import files
from pathlib import Path
from typing import Any

from .relocact import ActSshDriver, write_real_fleet
from .relocdrill import KEYGEN, PLANTED, SSHD, _collector_exe, _w, free_ports, planted_value

HOSTS = ("airhub", "alphapro", "airclient")
DATA = "Library/Application Support/ops-centre/collector"


def _agent_exe() -> str:
    exe = Path(sys.executable).with_name("ops-agent")
    if not exe.exists():
        found = shutil.which("ops-agent")
        if not found:
            raise RuntimeError("ops-agent is not installed next to this Python")
        exe = Path(found)
    return str(exe)


def _wait(port: int) -> None:
    for _ in range(100):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.05)


def start_act_fleet(root: str | Path, ready_timeout_s: float = 30.0, files_n: int = 8,
                    start_collector: bool = True) -> ActSshDriver:
    """A fresh fixture under ``root`` (must not exist). The engine runs as ``airhub`` (collector placed there)."""
    root = Path(root)
    root.mkdir(parents=True, mode=0o700)
    os.chmod(root, 0o700)
    me = getpass.getuser()
    agent, collector = _agent_exe(), _collector_exe()
    cver = version("ops-collector")
    keys = root / "keys"
    keys.mkdir(mode=0o700)
    for kn in ("ops-act", "ops-read"):
        subprocess.run([KEYGEN, "-q", "-t", "ed25519", "-N", "", "-C", f"{kn}-s161-fixture", "-f", str(keys / kn)],
                       check=True)
    opsvc = files("ops_agent").joinpath("data", "opsvc.sh").read_text(encoding="utf-8")
    role = files("ops_agent").joinpath("data", "roles", "ops-collector.toml").read_text(encoding="utf-8")
    ports = free_ports(2 * len(HOSTS))
    known: list[str] = []
    cfg_hosts: list[str] = []
    for k, name in enumerate(HOSTS):
        home = root / "hosts" / name
        tb_port, wifi_port = ports[2 * k], ports[2 * k + 1]
        bin_dir = home / ".local" / "bin"
        _w(bin_dir / "ops-agent", "#!/bin/sh\n" f"HOME={shlex.quote(str(home))}; export HOME\n"
           f"OPS_AGENT_CONFIG=\"$HOME/.config/ops-centre/agent.toml\"; export OPS_AGENT_CONFIG\n"
           f"exec {shlex.quote(agent)} \"$@\"\n", 0o700)
        _w(home / ".config" / "ops-centre" / "agent.toml",
           f'host = "{name}"\nlink = "docked"\n\n[apps.ops-collector]\nversion = "{cver}"\n')
        _w(home / ".config" / "ops-centre" / "roles" / "ops-collector.toml", role, 0o644)
        _w(home / ".ops-relocate" / "bin" / "opsvc", opsvc, 0o700)
        cfg = "$HOME/.config/ops-centre/collector.toml"
        _w(home / ".ops-relocate" / "services" / "ops-collector.env", "\n".join([
            "KIND=process", "APP=ops-collector", f"VERSION_CMD={shlex.quote(collector + ' --version')}",
            f"START={shlex.quote(shlex.quote(collector) + ' --config ' + cfg + ' run')}",
            f'READY_FILE="$HOME/{DATA}/fleet.json"',
            f"SMOKE={shlex.quote(shlex.quote(collector) + ' --config ' + cfg + ' status')}", ""]))
        _w(home / ".ops-relocate" / "facts.json", json.dumps({"permissions": [], "secrets": []}))
        _w(home / ".config" / "ops-centre" / "collector.toml",
           f'hostmap = "~/.config/ops-centre/hostmap.json"\nstate_dir = "~/{DATA}"\nnotify = false\n')
        sd = root / "sshd" / name
        sd.mkdir(parents=True, mode=0o700)
        subprocess.run([KEYGEN, "-q", "-t", "ed25519", "-N", "", "-C", f"{name}-host", "-f", str(sd / "host")],
                       check=True)
        fc = str(bin_dir / "ops-agent")
        act_pub = " ".join((keys / "ops-act.pub").read_text().split()[:2])
        read_pub = " ".join((keys / "ops-read.pub").read_text().split()[:2])
        _w(sd / "authorized", f'restrict,command="{fc} act" {act_pub} ops-act\n'
                              f'restrict,command="{fc} read-only" {read_pub} ops-read\n')
        hk = " ".join((sd / "host.pub").read_text().split()[:2])
        for via, port in (("tb", tb_port), ("wifi", wifi_port)):
            _w(sd / f"sshd_{via}.conf", "\n".join([
                "ListenAddress 127.0.0.1", f"Port {port}", f"HostKey {sd / 'host'}",
                f"AuthorizedKeysFile {sd / 'authorized'}", f"PidFile {sd / f'sshd_{via}.pid'}", "UsePAM no",
                "StrictModes no", "PasswordAuthentication no", "KbdInteractiveAuthentication no",
                "PubkeyAuthentication yes", f"AllowUsers {me}", "PermitUserEnvironment no", "AllowTcpForwarding no",
                "X11Forwarding no", "PermitTTY no", "Subsystem sftp /usr/libexec/sftp-server", ""]))
            known.append(f"[127.0.0.1]:{port} {hk}")
        cfg_hosts.append(f'[hosts.{name}]\nuser = "{me}"\nhome = "{home}"\nthunderbolt = "127.0.0.1"\n'
                         f'thunderbolt_port = {tb_port}\nwifi = "127.0.0.1"\nwifi_port = {wifi_port}\n')
    _w(root / "known_hosts", "\n".join(known) + "\n")
    src = root / "hosts" / "airhub" / DATA
    _w(src / "history" / "README.md", "# collector history (S16.1 fixture)\n", 0o644)
    for i in range(files_n):
        _w(src / "history" / f"day-{i:02d}.json", json.dumps({"day": i, "note": "x" * (200 + i)}), 0o644)
    for i, nm in enumerate(PLANTED):
        _w(src / nm, f"value = {planted_value(i)}\n")
    _w(root / "real-fleet.toml", "\n".join([
        'schema = "ops-real-fleet/1"', 'this = "airhub"', "scratch = true",
        f'known_hosts = "{root / "known_hosts"}"', f'act_identity = "{keys / "ops-act"}"',
        f'read_identity = "{keys / "ops-read"}"', 'no_thunderbolt = [["airclient", "airhub"]]', "", *cfg_hosts]))
    write_real_fleet(root / "real-fleet.toml", root / "fleet")
    for name in HOSTS:
        for via in ("tb", "wifi"):
            sd = root / "sshd" / name
            subprocess.run([SSHD, "-f", str(sd / f"sshd_{via}.conf"), "-E", str(sd / f"sshd_{via}.log")], check=True)
    for p in ports:
        _wait(p)
    drv = ActSshDriver(root / "fleet", real_fleet=True)
    if start_collector:
        drv.service_start("airhub", "ops-collector")
        t0 = time.monotonic()
        while drv.ready("airhub", "ops-collector") != "ok":
            if time.monotonic() - t0 > ready_timeout_s:
                raise RuntimeError("the fixture collector did not become ready on airhub")
            time.sleep(0.2)
    return drv


def stop_sshd(root: str | Path, host: str, via: str) -> None:
    """Stop one scratch sshd (a dropped Thunderbolt or Wi-Fi link in the fixture)."""
    pidf = Path(root) / "sshd" / host / f"sshd_{via}.pid"
    try:
        os.kill(int(pidf.read_text().strip()), signal.SIGTERM)
    except (OSError, ValueError):
        pass
    time.sleep(0.2)


def start_sshd(root: str | Path, host: str, via: str) -> None:
    sd = Path(root) / "sshd" / host
    subprocess.run([SSHD, "-f", str(sd / f"sshd_{via}.conf"), "-E", str(sd / f"sshd_{via}.log")], check=True)
    port = int((sd / f"sshd_{via}.conf").read_text().split("Port ", 1)[1].split()[0])
    _wait(port)


def stop_act_fleet(root: str | Path) -> dict[str, Any]:
    root = Path(root)
    out: dict[str, Any] = {"services": [], "sshd": 0}
    if not root.is_dir():
        return out
    for pidf in sorted(root.glob("hosts/*/.ops-relocate/run/*.pid")):
        try:
            os.kill(int(pidf.read_text().strip()), signal.SIGTERM)
            out["services"].append(f"{pidf.parents[2].name}:{pidf.stem}")
        except (OSError, ValueError):
            pass
    for pidf in sorted(root.glob("sshd/*/sshd_*.pid")):
        try:
            os.kill(int(pidf.read_text().strip()), signal.SIGTERM)
            out["sshd"] += 1
        except (OSError, ValueError):
            pass
    time.sleep(0.4)
    shutil.rmtree(root, ignore_errors=True)
    return out
