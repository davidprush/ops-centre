"""S25 (0.12.0): build the collector's ssh plan once at start-up (see ``transport.SshPlan``).

Order: the collector-ssh_config named in collector.toml (``ssh_config``), else, with ``--real-fleet``,
``~/.config/ops-centre/collector-ssh_config`` (both written by the Ops health fix blocks F1 / S1). It is honoured only
if it runs no program, includes no other file and offers no key but ops-read (checked on its text and with
``ssh -F <it> -G``, which reads only that file and touches no network). Otherwise the collector generates its own
config from real-fleet.toml. Host keys: collector-known_hosts beside that config (and any known_hosts file the config
names outside ``~/.ssh``), then SSHush's pins, re-keyed to ``HostKeyAlias=ops-<mac>`` in
``<state>/ssh/known_hosts``. ``~/.ssh/config``, ``~/.ssh/known_hosts``, the agent and general keys are never read.
"""

from __future__ import annotations

import os
import shlex
import subprocess
from pathlib import Path

from ops_core.sshtrust import (
    KnownHosts,
    build_trust,
    config_problems,
    endpoint_names,
    generated_config,
    read_known_hosts,
    sshush_pins,
    sshush_root,
)

from .config import CollectorConfig
from .fleetsrc import FleetSource
from .transport import SSH, SshPlan, endpoint_port, endpoints

CONF_DIR = "~/.config/ops-centre"
DEFAULT_IDENTITIES = ("id_rsa", "id_ecdsa", "id_ecdsa_sk", "id_ed25519", "id_ed25519_sk", "id_xmss", "id_dsa")


def ssh_g(config: Path, endpoint: str) -> dict[str, list[str]]:
    """``ssh -F config -G endpoint`` as key -> values (config evaluation only: no DNS, no connection)."""
    try:
        out = subprocess.run([SSH, "-F", str(config), "-G", endpoint], capture_output=True, text=True, timeout=3,
                             check=False, env={k: v for k, v in os.environ.items() if k != "SSH_AUTH_SOCK"}).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    kv: dict[str, list[str]] = {}
    for line in out.splitlines():
        k, _, v = line.partition(" ")
        kv.setdefault(k.lower(), []).append(v.strip())
    return kv


def _under_dot_ssh(p: Path) -> bool:
    try:
        p.expanduser().resolve().relative_to((Path.home() / ".ssh").resolve())
        return True
    except ValueError:
        return False


def _named_known_hosts(text: str) -> list[Path]:
    out: list[Path] = []
    for line in text.splitlines():
        s = line.strip()
        k, _, v = s.replace("=", " ", 1).partition(" ")
        if k.lower() == "userknownhostsfile":
            try:
                out += [Path(t).expanduser() for t in shlex.split(v)]
            except ValueError:
                continue
    return out


def prepare_ssh(cfg: CollectorConfig, src: FleetSource, state: Path, real: bool) -> SshPlan:
    sshdir = state / "ssh"
    sshdir.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(sshdir, 0o700)
    kh, gen = sshdir / "known_hosts", sshdir / "ssh_config"
    notes: list[str] = []
    identity = src.read_identity
    cand: Path | None = None
    if cfg.ssh_config:
        cand = Path(cfg.ssh_config).expanduser()
    elif real:
        cand = Path(CONF_DIR).expanduser() / "collector-ssh_config"
    use: Path | None = None
    text = ""
    polled = [m for m in src.machines if m.get("status") != "removed" and m["name"] != src.this]
    if cand is not None and cand.is_file():
        text = cand.read_text(encoding="utf-8", errors="replace")
        probs = config_problems(text, identity or None)
        if not probs:
            seen: set[str] = set()
            for m in polled:
                for _, ep in endpoints(m):
                    seen |= {str(Path(x).expanduser()) for x in ssh_g(cand, ep).get("identityfile", [])}
            # ssh -G lists the default key names when a Host block names none; they are never offered because
            # every call passes IdentityFile=<ops-read> (ssh adds defaults only when no IdentityFile is given)
            seen -= {str(Path.home() / ".ssh" / n) for n in DEFAULT_IDENTITIES}
            if identity:
                if seen - {str(Path(identity).expanduser())}:
                    probs = ["offers a key other than ops-read"]
            elif len(seen) == 1:
                identity = next(iter(seen))
            else:
                probs = ["does not name exactly one ops-read key"]
        if probs:
            notes.append(f"{cand.name} not used ({'; '.join(probs)}): generated a strict config instead")
        else:
            use = cand
    elif cand is not None and cfg.ssh_config:
        notes.append(f"{cand.name} not found: generated a strict config instead")
    sources: list[tuple[str, KnownHosts]] = []
    if cand is not None and (cand.parent / "collector-known_hosts").is_file():
        sources.append(("collector-known_hosts", read_known_hosts(cand.parent / "collector-known_hosts")))
    if use is not None:
        for p in _named_known_hosts(text):
            if p.is_file() and not _under_dot_ssh(p) and p != cand.parent / "collector-known_hosts":  # type: ignore[union-attr]
                sources.append((p.name, read_known_hosts(p)))
    root = sshush_root(cfg.sshush_dir)
    sources.append(("SSHush pins", sshush_pins(root, [m["name"] for m in polled])))
    macs: dict[str, list[list[str]]] = {}
    for m in polled:
        groups: list[list[str]] = []
        for kind, ep in endpoints(m):
            g = ssh_g(use or gen, ep) if use is not None else {}
            port = endpoint_port(m, kind) or (int(g["port"][0]) if g.get("port", [""])[0].isdigit() else None)
            names = endpoint_names(ep, port)
            if g.get("hostname"):
                names += endpoint_names(g["hostname"][0], port)
            names += [a.lower() for a in g.get("hostkeyalias", []) if a and a.lower() != "none"]
            groups.append(names)
        if groups:
            macs[m["name"]] = groups
    trust = build_trust(macs, kh, sources)
    if use is None:
        if identity:
            fd = os.open(gen, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(generated_config(identity, kh, int(max(1, cfg.connect_timeout_s))))
        else:
            notes.append("no ops-read identity (real-fleet.toml read_identity): no Mac is polled over ssh")
            gen.write_text("# no ops-read identity configured\n", encoding="utf-8")
            os.chmod(gen, 0o600)
    pinned = sum(1 for s in trust.status.values() if s == "pinned")
    notes.append(f"ssh config: {'collector-ssh_config honoured' if use else 'generated'}; host keys pinned for "
                 f"{pinned} of {len(trust.status)} Mac(s) ({', '.join(sorted(set(trust.source.values()))) or 'none'})")
    return SshPlan(use or gen, kh, identity, trust, "collector-ssh_config" if use else "generated", notes)

