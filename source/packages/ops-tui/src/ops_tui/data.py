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
    tiles: dict[str, Any] = field(default_factory=dict)  # S30: the same tiles.json as the web tiles

    def last_seen_et(self) -> str:
        return et_label(parse_iso_z(self.updated_at)) if self.updated_at else "never"


def state_dir(explicit: str | None = None) -> Path:
    return Path(explicit or os.environ.get("OPS_STATE_DIR") or DEFAULT_STATE).expanduser()


def _read(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def library_text(tiles: dict[str, Any], names: dict[str, str] | None = None,
                 hosts: list[dict[str, Any]] | None = None) -> str:
    """S30: the Library tab from ``tiles.json`` (Library primary / replicas, Backups); nothing is invented.

    0.13.6: no age, no "ago" (``last snapshot \u2014 \u00b7 check not mounted``, the same for ``no access`` and
    ``no destination``); the Dirlume tile from the same ``tiles.json`` section the web tile reads; the Drives card from
    the same layout and the same rows as the web card (``hosts`` is ``fleet.json``'s host list)."""
    names = names or {}
    dash = "\u2014"

    def age(s: Any) -> str:
        if not isinstance(s, int | float):
            return dash
        s = int(s)
        return f"{s // 86400} d" if s >= 86400 else f"{s // 3600} h" if s >= 3600 else f"{s // 60} min"

    def ago(s: Any) -> str:
        return dash if not isinstance(s, int | float) else f"{age(s)} ago"

    lines: list[str] = []
    lib: dict[str, Any] = tiles["library"] if isinstance(tiles.get("library"), dict) else {}
    rows = ([("Primary", lib["primary"])] if isinstance(lib.get("primary"), dict) else []) + [
        ("Replica", r) for r in (lib.get("replicas") or []) if isinstance(r, dict)]
    for label, r in rows[:5]:
        host = str(r.get("host") or "?")
        mark = "  (does not match)" if r.get("match") is False else ""
        notes = f" \u00b7 {r['notes']} notes" if isinstance(r.get("notes"), int) else ""
        lines.append(f"{label} \u00b7 {names.get(host, host)}: {age(r.get('age_s'))} \u00b7 "
                     f"{str(r.get('checksum') or dash)[:12]}{notes}{mark}")
    bk: dict[str, Any] = tiles["backups"] if isinstance(tiles.get("backups"), dict) else {}
    if bk:
        lines.append(f"Backups \u00b7 {str(bk.get('tool') or 'restic')[:16]}: last snapshot "
                     f"{ago(bk.get('last_snapshot_age_s'))} \u00b7 check {str(bk.get('check') or dash)[:16]}")
    dl: dict[str, Any] = tiles["dirlume"] if isinstance(tiles.get("dirlume"), dict) else {}
    drives = drive_lines(hosts or [])
    if not lines and not dl and not drives:
        return ("Library: no data yet\n\nThe collector's tiles feed (library_dir, backup_status_file) fills this; "
                "nothing here is invented.")
    out = ["Library", "", *lines, ""] if lines else ["Library: no data yet", ""]
    out += dirlume_lines(dl, ago)
    if drives:
        out += ["", "Drives", *(f"  {d}" for d in drives)]
    return "\n".join(out)


def dirlume_lines(dl: dict[str, Any], ago: Any) -> list[str]:
    """0.13.6: the web's Dirlume tile rows (Version, State, Index, Pending plan items, Plan hash approved, Undo
    journals, Work SSD) from the same ``tiles.json`` ``dirlume`` section; ``no data yet`` like the web tile."""
    dash = "\u2014"
    if not dl:
        return ["Dirlume \u00b7 no data yet"]
    approved = dl.get("plan_approved")
    head = f"Dirlume \u00b7 {str(dl['version'])[:16]}" if dl.get("version") else "Dirlume"
    state = str(dl.get("state") or "unknown")[:16]
    one = [f"State {state}", f"Index {ago(dl.get('index_age_s'))}",
           f"Pending plan items {str(dl.get('pending', dash))[:8]}"]
    two = [f"Plan hash approved {'yes' if approved is True else 'no' if approved is False else dash}",
           f"Undo journals {str(dl.get('undo_journals', dash))[:8]}",
           f"Work SSD {str(dl.get('work_ssd') or dash)[:16]}"]
    return [head, "  " + " \u00b7 ".join(one), "  " + " \u00b7 ".join(two)]


def drive_lines(hosts: list[dict[str, Any]]) -> list[str]:
    """0.13.6: the Drives card the web draws, from the same source: ops-web's fleet layout (which Macs have which
    drives) and ``ops_web.view.drive_rows`` over each online Mac's agent sample in ``fleet.json``. No hosts (the
    OFFLINE view) or no ops-web installed: no Drives section (nothing is invented)."""
    if not hosts:
        return []
    try:
        from ops_web.layout import default_layout
        from ops_web.view import ONLINE_STATES, drive_rows
    except ImportError:  # pragma: no cover - ops-web is installed next to ops-tui on every Mac
        return []
    by_id = {str(h.get("id")): h for h in hosts if isinstance(h, dict)}
    out: list[str] = []
    for m in default_layout().machines:
        host = by_id.get(m.id)
        state = str(host.get("state") or "unknown") if host else "offline"
        raw = host.get("sample") if host and state in ONLINE_STATES else None
        for d in drive_rows(m, raw if isinstance(raw, dict) else None):
            free = f" \u00b7 {d['free']}" if d.get("free") else ""
            out.append(f"{m.name} \u00b7 {d['kind']} {d['name']}: {d['state']}{free}")
    return out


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
    tiles = _read(state / "tiles.json")
    health = _read(state / "health.json") or {}
    alerts = _read(state / "alerts.json") or {}
    return FleetData(hosts=fleet["hosts"], health=health.get("hosts", {}) if isinstance(health, dict) else {},
                     alerts=alerts.get("alerts", []) if isinstance(alerts, dict) else [],
                     updated_at=fleet.get("updated_at"), cadence_s=fleet.get("cadence_s"),
                     grokbot=fleet.get("grokbot") or {}, source=str(state),
                     tiles=tiles if isinstance(tiles, dict) else {})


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
