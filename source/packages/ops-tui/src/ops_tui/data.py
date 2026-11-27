"""What the TUI shows: the collector cache when it exists, otherwise a local-agent-only view marked OFFLINE."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from ops_core.timefmt import et_label, parse_iso_z

DEFAULT_STATE = "~/Library/Application Support/ops-centre"


@dataclass
class FleetData:
    hosts: list[dict[str, Any]] = field(default_factory=list)
    health: dict[str, Any] = field(default_factory=dict)
    alerts: list[dict[str, Any]] = field(default_factory=list)
    offline: bool = False
    updated_at: str | None = None
    cadence_s: float | None = None
    grokbot: dict[str, Any] = field(default_factory=dict)
    source: str = ""

    def last_seen_et(self) -> str:
        return et_label(parse_iso_z(self.updated_at)) if self.updated_at else "never"


def state_dir(explicit: str | None = None) -> Path:
    return Path(explicit or os.environ.get("OPS_STATE_DIR") or DEFAULT_STATE).expanduser()


def _read(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def local_host(sample: dict[str, Any] | None) -> dict[str, Any]:
    if sample is None:
        return {"id": "local", "display_name": "this Mac", "status": "active", "state": "unknown",
                "reason": "no local agent", "sample": None, "apps": {}, "last_seen": None}
    tb = sample["network"]["thunderbolt"]["link"]
    return {"id": sample["host"], "display_name": sample["host"], "status": "active",
            "state": "undocked" if tb == "down" else "ok", "reason": "local agent only", "sample": sample,
            "apps": {}, "last_seen": sample["sampled_at"]}


def load(state: Path, local_sample: Any = None) -> FleetData:
    """The cache in ``state``. Without ``fleet.json``: OFFLINE plus this Mac's own agent sample (``local_sample`` is
    a callable returning one, or ``None``)."""
    fleet = _read(state / "fleet.json")
    if not isinstance(fleet, dict) or not isinstance(fleet.get("hosts"), list):
        sample = None
        if callable(local_sample):
            try:
                sample = local_sample()
            except Exception:  # noqa: BLE001 - a local probe must never crash the view
                sample = None
        prev = _read(state / "last-seen.json")
        return FleetData(hosts=[local_host(sample)], offline=True,
                         updated_at=prev.get("updated_at") if isinstance(prev, dict) else None, source="local agent")
    health = _read(state / "health.json") or {}
    alerts = _read(state / "alerts.json") or {}
    return FleetData(hosts=fleet["hosts"], health=health.get("hosts", {}) if isinstance(health, dict) else {},
                     alerts=alerts.get("alerts", []) if isinstance(alerts, dict) else [],
                     updated_at=fleet.get("updated_at"), cadence_s=fleet.get("cadence_s"),
                     grokbot=fleet.get("grokbot") or {}, source=str(state))


def agent_sample() -> dict[str, Any] | None:
    from ops_agent.config import load_config
    from ops_agent.sample import collect

    return collect(load_config())


def write_ack(state: Path, keys: set[str]) -> None:
    """Acknowledgements for the collector (``acks.json``, atomic, 0600). The collector merges them."""
    old = _read(state / "acks.json")
    write_json(state / "acks.json", sorted(set(old if isinstance(old, list) else []) | keys))


def write_json(path: Path, data: Any) -> None:
    """Atomic, mode 0600 (same rule as the collector's state files)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def remember(state: Path, data: FleetData) -> None:
    """Keep the last cache time so a later OFFLINE view can say when the fleet was last seen."""
    if not data.offline and data.updated_at and state.is_dir():
        write_json(state / "last-seen.json", {"updated_at": data.updated_at})


def touch_heartbeat(state: Path, now: datetime | None = None) -> None:
    """Tell the collector an Ops window is open (it samples every 10 s while this is fresh)."""
    if state.is_dir():
        p = state / "ui-open"
        p.touch(mode=0o600, exist_ok=True)
        os.utime(p, None if now is None else (now.timestamp(), now.timestamp()))
