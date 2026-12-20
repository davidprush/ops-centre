"""Agent settings: ``~/.config/ops-centre/agent.toml`` (optional; every key has a default).

```toml
host = "botmachine"                 # allowed host id; default: this Mac's short name if it is one, else "airhub"
lan_address = "192.0.2.10"          # optional, reported as-is (the agent never discovers addresses itself)
thunderbolt_address = "198.51.100.10"
link = "auto"                       # auto | docked | undocked  (auto: docked when a bridge interface exists)
disks = ["/"]                       # mount points to report free space for
work_volume = ""                    # mount path from config only; empty means absent
models_volume = ""
theme_dir = ""                      # theme files to hash (names only, sha256)
health_fixtures = ""                # folder of planted ops-health/1 JSON files (fake fleet / tests)

[apps.sample-app]                   # one table per installed app
command = ["/usr/local/bin/sample-app", "health", "--json"]
version = "1.2.0"
```
"""

from __future__ import annotations

import os
import socket
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .fastpath import HOSTS  # same ids as ops_core.HOSTS; importing ops_core here would load jsonschema

DEFAULT_PATH = "~/.config/ops-centre/agent.toml"
LINK_MODES = ("auto", "docked", "undocked")


@dataclass
class AgentConfig:
    host: str = "airhub"
    lan_address: str | None = None
    thunderbolt_address: str | None = None
    link: str = "auto"
    disks: list[str] = field(default_factory=lambda: ["/"])
    work_volume: str | None = None
    models_volume: str | None = None
    theme_dir: str | None = None
    health_fixtures: str | None = None
    apps: dict[str, dict[str, Any]] = field(default_factory=dict)
    source: str = "defaults"


def _default_host() -> str:
    short = socket.gethostname().split(".")[0].lower()
    return short if short in HOSTS else "airhub"


def _opt(v: Any) -> str | None:
    return str(v) if isinstance(v, str) and v.strip() else None


def load_config(path: str | Path | None = None) -> AgentConfig:
    """Settings from ``path`` (default ``$OPS_AGENT_CONFIG`` or ``~/.config/ops-centre/agent.toml``)."""
    p = Path(path or os.environ.get("OPS_AGENT_CONFIG") or DEFAULT_PATH).expanduser()
    if not p.is_file():
        return AgentConfig(host=_default_host())
    data = tomllib.loads(p.read_text(encoding="utf-8"))
    host = data.get("host", _default_host())
    if host not in HOSTS:
        raise ValueError(f"agent.toml: host must be one of {', '.join(HOSTS)}")
    link = data.get("link", "auto")
    if link not in LINK_MODES:
        raise ValueError("agent.toml: link must be auto, docked or undocked")
    apps: dict[str, dict[str, Any]] = {}
    for app_id, spec in (data.get("apps") or {}).items():
        cmd = spec.get("command")
        if cmd is not None and not (isinstance(cmd, list) and all(isinstance(c, str) for c in cmd)):
            raise ValueError(f"agent.toml: apps.{app_id}.command must be an argv list, never a shell string")
        apps[str(app_id)] = {"command": cmd, "version": spec.get("version")}
        if spec.get("optional") is True:  # Stage 1: optional integration (absent/stopped/slow is never an error)
            apps[str(app_id)].update(optional=True, hosts=spec.get("hosts"), service=spec.get("service"),
                                     timeout_s=spec.get("timeout_s"))
            if "url" in spec:  # Stage 2: optional loopback HTTP probe (SwarmHUD), validated in integrations.py
                apps[str(app_id)]["url"] = spec.get("url")
    disks = data.get("disks", ["/"])
    return AgentConfig(host=host, lan_address=_opt(data.get("lan_address")),
                       thunderbolt_address=_opt(data.get("thunderbolt_address")), link=link,
                       disks=[str(d) for d in disks], work_volume=_opt(data.get("work_volume")),
                       models_volume=_opt(data.get("models_volume")), theme_dir=_opt(data.get("theme_dir")),
                       health_fixtures=_opt(data.get("health_fixtures")), apps=apps, source=str(p))
