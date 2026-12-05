"""Ops Centre 0.14.0 (ops-collector 0.13.8): ``ops-collector check <mac>``.

One read-only ``health --json`` and ``sample --json`` call to one Mac, built exactly as the collector builds it
(``load_fleet``, ``prepare_ssh`` and ``SshTransport``: the same account, ops-read key, strict options and pinned host
key), but in a private scratch folder, so the running collector's cache, sockets and known_hosts are not touched. It
prints the state, the path kind, the host key status and the ops-read key's fingerprint, never an address or a key.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .collector import CONN_STATES
from .config import CollectorConfig
from .fleetsrc import load_fleet
from .transport import SshTransport


def key_fingerprint(identity: str) -> str:
    """``SHA256:...`` of the identity's public half (``<identity>.pub``), or ``unknown``."""
    pub = Path(identity).expanduser().with_name(Path(identity).name + ".pub")
    try:
        out = subprocess.run(["/usr/bin/ssh-keygen", "-lf", str(pub)], capture_output=True, text=True, timeout=5,
                             check=False).stdout.split()
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return out[1] if len(out) > 1 and out[1].startswith("SHA256:") else "unknown"


def check_one(cfg: CollectorConfig, mac: str, real: bool) -> tuple[int, list[str]]:
    try:
        src = load_fleet(cfg.hostmap, cfg.real_fleet, real)
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        return 2, [f"{mac}: the collector's fleet could not be read ({type(exc).__name__}); nothing was changed"]
    m = next((x for x in src.machines if x.get("name") == mac and x.get("status") != "removed"), None)
    if m is None:
        return 2, [f"{mac}: not in the collector's fleet"]
    name = str(m.get("display_name") or mac)
    if src.this == mac:
        return 0, [f"{name}: this Mac (read locally, no ssh)"]
    scratch = Path(tempfile.mkdtemp(prefix="ops-check-"))
    try:
        return _check(cfg, src, m, mac, name, scratch, real)
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        return 1, [f"{name}: the check could not run ({type(exc).__name__}); nothing was changed"]
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def _check(cfg: CollectorConfig, src: Any, m: dict[str, Any], mac: str, name: str, scratch: Path,
           real: bool) -> tuple[int, list[str]]:
    from .sshsetup import prepare_ssh

    plan = prepare_ssh(cfg, src, scratch, real)
    trust = plan.trust.status.get(mac, "missing")
    lines = [f"{name}: host key {trust}" + (f" ({plan.trust.source[mac]})" if mac in plan.trust.source else "")
             + f"; ops-read key {key_fingerprint(plan.identity) if plan.identity else 'none configured'}"
             + ("; account " + str(m.get("user")) if m.get("user") else "")]
    ssh = SshTransport(plan, None, cfg.connect_timeout_s, cfg.command_timeout_s, cfg.loopback_only)
    r = ssh.call(m, "health --json")
    if r.status != "ok":
        state = CONN_STATES.get(r.status, r.status)
        lines.append(f"{name}: {state} via {r.endpoint or '-'} ({r.detail[:120] or 'no detail'})")
        return 1, lines
    s = ssh.call(m, "sample --json")
    try:
        doc = json.loads(s.stdout.decode("utf-8")) if s.status == "ok" else None
    except (UnicodeDecodeError, ValueError):
        doc = None
    if not isinstance(doc, dict) or doc.get("host") != mac:
        lines.append(f"{name}: login worked via {r.endpoint}, but the sample reply is not this Mac's")
        return 1, lines
    have = [k for k, v in (("CPU", doc.get("cpu_pct")), ("RAM", doc.get("ram")), ("swap", doc.get("swap_used_mb")))
            if v is not None]
    lines.append(f"{name}: ok via {r.endpoint} (ops-agent answered health and sample; {', '.join(have)} present)")
    return 0, lines
