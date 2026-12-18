"""In-process fake fleet for tests: fixed ``ops-machine/1`` samples and a transport that never opens a socket."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Any

from fakefleet import APPS, MEMBERS, planted_secret

FIXED_SAMPLED_AT = "2026-11-26T01:43:00Z"


def fake_sample(host: str, tb: str = "up", swap: float = 0.0, ram_used: float = 8200.0, total: float = 16384.0,
                cpu: float = 7.5) -> dict[str, Any]:
    return {
        "schema": "ops-machine/1", "host": host, "sampled_at": FIXED_SAMPLED_AT, "cpu_pct": cpu,
        "load": [1.2, 1.4, 1.5], "ram": {"used_mb": ram_used, "total_mb": total}, "swap_used_mb": swap,
        "temperature": {"state": "unknown"}, "disks": [{"volume": "root", "free_gb": 512.0}],
        "volumes": {"work": "absent", "models": "absent"}, "uptime_s": 360000,
        "power": {"source": "ac", "battery_pct": None},
        "network": {"lan": {"address": None, "link": "up"}, "thunderbolt": {"address": None, "link": tb}},
        "models": {"ollama": "answering", "lmstudio": "not-installed"},
        "apps": {a: v for a, v, _, _ in APPS.get(host, [])},
    }


def fake_health(host: str) -> dict[str, Any]:
    from ops_core.health import build_health

    apps = [build_health(app=a, version=v, host=host, summary=s, theme_id="huddy", theme_source="huddy-theme 0.1.0",
                         swap_used_mb=0.0, rss_mb=20.0, status=st, checks=[{"id": "fixture", "status": st, "detail": s}])
            for a, v, st, s in APPS.get(host, [])]
    for p in apps:
        p["checked_at"] = FIXED_SAMPLED_AT
    return {"host": host, "checked_at": FIXED_SAMPLED_AT, "apps": apps}


def hostmap() -> dict[str, Any]:
    return {"schema": "ops-hostmap/1", "machines": [
        {"name": h, "display_name": d, "model": None, "lan_address": n, "local_name": None,
         "thunderbolt_address": f"tb.{n}", "link": "thunderbolt", "ssh_alias": None, "status": st}
        for h, d, n, st, _ in MEMBERS]}


class FakeTransport:
    """``behaviour[host]`` is healthy / timeout / invalid / undocked / silent, or a callable(command) -> Reply."""

    def __init__(self, behaviour: Mapping[str, Any] | None = None) -> None:
        self.behaviour = dict(behaviour or {h: b for h, _, _, _, b in MEMBERS})
        self.samples: dict[str, dict[str, Any]] = {}
        self.calls: list[tuple[str, str]] = []
        self.models_feed = False  # S26: answer models --json with an ops-models/1 doc (off: older fixtures unchanged)

    def call(self, machine: Mapping[str, Any], command: str) -> Any:
        from ops_collector.transport import Reply

        host = str(machine["name"])
        self.calls.append((host, command))
        b = self.behaviour.get(host, "healthy")
        if callable(b):
            result: Any = b(command)
            return result
        if b == "timeout":
            return Reply("timeout", endpoint="thunderbolt", detail="no answer in time")
        if b == "silent":
            return Reply("error", endpoint="wifi", detail="unreachable")
        if b == "invalid":
            text = '{"schema": "ops-machine/1", "note": "token ' + planted_secret() + '" <<'
            return Reply("ok", text.encode(), "thunderbolt")
        endpoint = "wifi" if b == "undocked" else "thunderbolt"
        if command.startswith("health"):
            return Reply("ok", json.dumps(fake_health(host)).encode(), endpoint)
        if command.startswith("models") and self.models_feed:  # S26: the models --json feed
            return Reply("ok", json.dumps({"schema": "ops-models/1", "host": host, "ollama": {"state": "running",
                         "models": [{"name": "qwen3:8b", "loaded": False}]}, "lmstudio": {"state": "absent"}}).encode(),
                         endpoint)
        s = self.samples.get(host) or fake_sample(host, tb="down" if b == "undocked" else "up")
        return Reply("ok", json.dumps(s).encode(), endpoint)


def make_collector(state_dir: str, hostmap_path: str, clock: Callable[[], float], transport: Any = None,
                   notifier: Any = None, **cfg: Any) -> Any:
    import dataclasses

    from ops_collector.collector import Collector
    from ops_collector.config import CollectorConfig

    known = {f.name for f in dataclasses.fields(CollectorConfig)}  # an older installed collector has no such keys
    for key in ("timemachine", "dirlume_probe"):  # 0.13.3: tests never read this host's Time Machine or Dirlume
        if key in known:
            cfg.setdefault(key, "off")
    c = CollectorConfig(hostmap=hostmap_path, state_dir=state_dir, notify=True, **cfg)
    return Collector(c, transport=transport or FakeTransport(), clock=clock, notifier=notifier)


def fixed_now() -> Any:
    """20:43:30 ET on Wednesday 25 November 2026 (the TUI tests' clock)."""
    from datetime import UTC, datetime

    return datetime(2026, 11, 26, 1, 43, 30, tzinfo=UTC)
