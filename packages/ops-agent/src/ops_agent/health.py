"""``ops-agent health --json``: every installed app's ``health --json`` with a 2-second limit, together.

Each payload goes through ``ops_core.ensure_health``: a slow, broken or secret-carrying reply becomes ``unknown`` /
``invalid-health`` (the raw text is dropped). Planted fixtures (``health_fixtures``) stand in for apps on the fake
fleet.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from ops_core.health import ensure_health, mark_invalid
from ops_core.timefmt import iso_z

from .config import AgentConfig

HEALTH_TIMEOUT_S = 2.0


def app_health(app_id: str, argv: list[str], host: str, version: str = "0",
               timeout: float = HEALTH_TIMEOUT_S) -> dict[str, Any]:
    try:
        out = subprocess.run(argv, capture_output=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return mark_invalid("timed out", app=app_id, version=version, host=host)
    except OSError:
        return mark_invalid("not runnable", app=app_id, version=version, host=host)
    return ensure_health(out.stdout, app=app_id, version=version, host=host)


def collect(cfg: AgentConfig, timeout: float = HEALTH_TIMEOUT_S) -> dict[str, Any]:
    apps: list[dict[str, Any]] = []
    for app_id, spec in sorted(cfg.apps.items()):
        if spec.get("optional") is True:  # Stage 1: optional integration, see integrations.py
            from .integrations import optional_health

            try:
                got = optional_health(app_id, spec, cfg.host)
            except Exception:  # an optional integration never breaks health --json
                got = None
            if got is not None:
                apps.append(got)
        elif spec.get("command"):
            apps.append(app_health(app_id, list(spec["command"]), cfg.host, str(spec.get("version") or "0"), timeout))
    if cfg.health_fixtures and Path(cfg.health_fixtures).expanduser().is_dir():
        for p in sorted(Path(cfg.health_fixtures).expanduser().glob("*.json"))[:32]:
            apps.append(ensure_health(p.read_bytes(), app=p.stem, host=cfg.host))
    return {"host": cfg.host, "checked_at": iso_z(), "apps": apps}


def collect_json(cfg: AgentConfig) -> str:
    return json.dumps(collect(cfg), separators=(",", ":"))
