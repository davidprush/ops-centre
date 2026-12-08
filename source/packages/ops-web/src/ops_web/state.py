"""Reading the collector cache (read-only). ``ops-web`` never writes to the state folder.

``fleet.json``, ``health.json`` and ``alerts.json`` are the ``ops-collector`` 0.1.0 files. ``tiles.json`` (optional)
carries the Library / Backups / Minecraft / Dirlume summaries; a missing file shows calm "no data yet" tiles.
``models.json`` (optional, S12) is the ``ops-models-fleet/1`` model inventory behind the Models card.
``relocation.json`` (optional, S13) is the ``ops-relocation-view/1`` dry-run summary behind the Relocation Pipeline
card. ``keys.json`` (optional, S16) is the ``ops-keys/1`` record ``ops-agent keys`` writes from ``sshush keys --json``;
it is re-validated and scrubbed (``ops_core.keys.load_cached``) on every read and an ``invalid-keys`` record shows only
its reason.
The cache is **offline** when ``fleet.json`` is missing, unreadable or not a fleet document, and **stale** when its
``updated_at`` is older than ``stale_after_s`` (or three collector cadences, whichever is longer).

0.14.2 (item 16): a thin or partial ``fleet.json`` (an online Mac whose sample lost fields it had, its ``apps``
gone, or the Mac missing from ``hosts``) no longer blanks or drops its card. The last complete copy is kept for up to
``HOLD_S`` seconds, with whatever fresh fields did arrive laid over it; after that the file is shown as it is.

0.14.3 (independence): every Mac runs its own collector, so the cache is this Mac's own. The page is stale only when
``fleet.json`` itself is old or THIS Mac's own sample (``this_mac`` in ``fleet.json``) is old; a peer that does not
answer never makes the page stale (its card says why). The reason no longer carries the AirHub mirror note.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ops_core.keys import load_cached

DEFAULT_STATE = "~/Library/Application Support/ops-centre"
DEFAULT_HOSTMAP = "~/.config/ops-centre/hostmap.json"
STALE_AFTER_S = 180.0
# 0.13.3: the mirror error code for macOS Local Network privacy (a LaunchAgent that may not talk to the LAN)
LOCAL_NETWORK = "local-network-blocked"
LOCAL_NETWORK_TITLE = "Local Network is off for ops-web"
LOCAL_NETWORK_HELP = ("macOS is stopping the background ops-web from reaching AirHub. Open System Settings > Privacy & "
                      "Security > Local Network, turn on the entry for Ops Web (or Python, if that is what is listed), "
                      "then restart ops-web (or paste the Ops 0.13.4 block again; it checks and waits for the change).")
MAX_FILE_BYTES = 4 * 1024 * 1024
# 0.14.2 (item 16): how long a Mac's last complete entry covers a thin or missing one
HOLD_S = 90.0
ONLINE = ("ok", "undocked")


def state_dir(explicit: str | None = None) -> Path:
    return Path(explicit or os.environ.get("OPS_STATE_DIR") or DEFAULT_STATE).expanduser()


def read_json(path: Path) -> Any:
    """Parsed JSON at ``path``, or ``None`` when it is missing, too big, unreadable or not JSON."""
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def parse_time(text: Any) -> datetime | None:
    if not isinstance(text, str) or not text.endswith("Z"):
        return None
    try:
        return datetime.fromisoformat(text[:-1] + "+00:00").astimezone(UTC)
    except ValueError:
        return None


@dataclass
class Snapshot:
    status: str  # live | stale | offline
    reason: str = ""
    updated_at: datetime | None = None
    last_known: datetime | None = None
    cadence_s: float | None = None
    hosts: list[dict[str, Any]] = field(default_factory=list)
    health: dict[str, Any] = field(default_factory=dict)
    alerts: list[dict[str, Any]] = field(default_factory=list)
    tiles: dict[str, Any] = field(default_factory=dict)
    addresses: dict[str, dict[str, Any]] = field(default_factory=dict)
    models: dict[str, Any] = field(default_factory=dict)
    relocation: dict[str, Any] = field(default_factory=dict)
    keys: dict[str, Any] = field(default_factory=dict)
    mirror_blocked: bool = False  # 0.13.3: the mirror says macOS Local Network blocks ops-web


class StateReader:
    """Reads the cache on every request (the files are small). Remembers the last good ``updated_at`` in memory so
    an offline view can still say when the fleet was last seen."""

    def __init__(self, state: Path, hostmap: Path | None = None, stale_after_s: float = STALE_AFTER_S) -> None:
        self.state = state
        self.hostmap = hostmap
        self.stale_after_s = stale_after_s
        self._last_good: datetime | None = None
        self._lock = threading.Lock()
        self._good: dict[str, dict[str, Any]] = {}  # 0.14.2: each Mac's last complete online entry
        self._gap: dict[str, datetime] = {}  # 0.14.2: when a Mac's entry first came in thin or missing

    def addresses(self) -> dict[str, dict[str, Any]]:
        data = read_json(self.hostmap) if self.hostmap else None
        out: dict[str, dict[str, Any]] = {}
        if isinstance(data, dict) and isinstance(data.get("machines"), list):
            for m in data["machines"]:
                if isinstance(m, dict) and isinstance(m.get("name"), str):
                    out[m["name"]] = {k: m.get(k) for k in ("lan_address", "thunderbolt_address", "local_name", "link")}
        return out

    def _mirror_blocked(self) -> bool:
        m = read_json(self.state / "mirror.json")
        return (isinstance(m, dict) and m.get("schema") == "ops-mirror/1" and m.get("ok") is False
                and m.get("error") == LOCAL_NETWORK)

    def _mirror_note(self) -> str:
        """0.13.1: a short note when this cache is a mirror of AirHub's and the last fetch failed (never invented)."""
        m = read_json(self.state / "mirror.json")
        if not isinstance(m, dict) or m.get("schema") != "ops-mirror/1":
            return ""
        if m.get("ok") is False:
            if m.get("source") == "ssh":
                if m.get("error") == LOCAL_NETWORK:
                    return ("mirror: macOS Local Network is blocking ops-web "
                            "(System Settings > Privacy & Security > Local Network)")
                why = str(m.get("error") or "no answer")[:80]
                return f"mirror: AirHub did not answer over ssh ({why})"
            return "mirror: AirHub's ops-web did not answer the last fetch"
        return "mirror of AirHub's cache"

    def _remember(self, when: datetime | None) -> datetime | None:
        with self._lock:
            if when is not None and (self._last_good is None or when > self._last_good):
                self._last_good = when
            return self._last_good

    def _held(self, key: str, now: datetime) -> bool:
        since = self._gap.setdefault(key, now)
        return (now - since).total_seconds() < HOLD_S

    def _steady(self, hosts: list[dict[str, Any]], now: datetime) -> list[dict[str, Any]]:
        """0.14.2 (item 16): each Mac's last complete entry, kept through a thin or missing one for ``HOLD_S``."""
        with self._lock:
            out: list[dict[str, Any]] = []
            seen: set[str] = set()
            for h in hosts:
                hid = str(h.get("id"))
                seen.add(hid)
                good = self._good.get(hid)
                if str(h.get("state") or "") not in ONLINE:
                    self._gap.pop("s:" + hid, None)
                    out.append(h)
                    continue
                raw, old = h.get("sample"), good.get("sample") if good else None
                samp: dict[str, Any] = raw if isinstance(raw, dict) else {}
                gs: dict[str, Any] = old if isinstance(old, dict) else {}
                thin = good is not None and (any(k not in samp for k in gs)
                                             or any(k in good and k not in h for k in ("apps",)))
                if thin and good is not None and self._held("s:" + hid, now):
                    out.append({**good, **h, "apps": h.get("apps", good.get("apps")), "sample": {**gs, **samp}})
                    continue
                self._gap.pop("s:" + hid, None)
                self._good[hid] = h
                out.append(h)
            for hid, good in list(self._good.items()):
                if hid in seen:
                    self._gap.pop("h:" + hid, None)
                elif self._held("h:" + hid, now):
                    out.append(good)
                else:
                    self._good.pop(hid, None)
                    self._gap.pop("h:" + hid, None)
            return out

    @staticmethod
    def _own_stale(fleet: dict[str, Any], now: datetime, limit: float) -> bool:
        """0.14.3: True when ``fleet.json`` names this Mac and this Mac's own last good reading is older than
        ``limit`` (the collector runs but cannot read its own Mac). Peers never count."""
        this = fleet.get("this_mac")
        if not isinstance(this, str) or not this:
            return False
        own = next((h for h in fleet["hosts"] if isinstance(h, dict) and h.get("id") == this), None)
        if own is None:
            return False
        seen = parse_time(own.get("last_seen"))
        return seen is None or (now - seen).total_seconds() > limit

    def read(self, now: datetime) -> Snapshot:
        addresses = self.addresses()
        tiles = read_json(self.state / "tiles.json")
        tiles = tiles if isinstance(tiles, dict) else {}
        models = read_json(self.state / "models.json")
        models = models if isinstance(models, dict) and models.get("schema") == "ops-models-fleet/1" else {}
        reloc = read_json(self.state / "relocation.json")
        reloc = reloc if isinstance(reloc, dict) and reloc.get("schema") == "ops-relocation-view/1" else {}
        keys = load_cached(read_json(self.state / "keys.json"), now) if (self.state / "keys.json").exists() else {}
        fleet = read_json(self.state / "fleet.json")
        if not isinstance(fleet, dict) or not isinstance(fleet.get("hosts"), list):
            seen = read_json(self.state / "last-seen.json")
            prev = parse_time(seen.get("updated_at")) if isinstance(seen, dict) else None
            last = self._remember(prev)
            why = "no collector cache" if not (self.state / "fleet.json").exists() else "collector cache unreadable"
            return Snapshot(status="offline", reason=why, last_known=last, tiles=tiles, addresses=addresses,
                            models=models, relocation=reloc, keys=keys, mirror_blocked=self._mirror_blocked())
        updated = parse_time(fleet.get("updated_at"))
        last = self._remember(updated)
        cadence = fleet.get("cadence_s")
        cadence_s = float(cadence) if isinstance(cadence, (int, float)) else None
        limit = max(self.stale_after_s, 3 * (cadence_s or 0.0))
        status, reason = "live", ""
        if updated is None:
            status, reason = "stale", "collector cache has no update time"
        elif (now - updated).total_seconds() > limit or self._own_stale(fleet, now, limit):
            status, reason = "stale", "collector has not updated its cache"
        blocked = status != "live" and self._mirror_blocked()
        health = read_json(self.state / "health.json")
        alerts = read_json(self.state / "alerts.json")
        hosts = self._steady([h for h in fleet["hosts"] if isinstance(h, dict)], now)
        return Snapshot(
            status=status, reason=reason, updated_at=updated, last_known=last, cadence_s=cadence_s, hosts=hosts,
            health=health["hosts"] if isinstance(health, dict) and isinstance(health.get("hosts"), dict) else {},
            alerts=[a for a in alerts.get("alerts", []) if isinstance(a, dict)]
            if isinstance(alerts, dict) and isinstance(alerts.get("alerts"), list) else [],
            tiles=tiles, addresses=addresses, models=models, relocation=reloc, keys=keys, mirror_blocked=blocked)
