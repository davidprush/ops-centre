"""Alert rules that can be exercised on the fake fleet (Spec 2.1 §5.10), de-duplicated, scrubbed, timed in ET.

Rules: swap above the guard (warn 512 MB / stop 1024 MB), RAM over 90 % for 2 minutes, a machine silent for 2 cycles,
a Thunderbolt link / dock change, app health ``warn`` or ``down``, invalid or timed-out health, and weekly usage at the
configured warn / hard thresholds (87 % / 90 % by default). Rules about Work SSD, replicas, backups or relocation are
not in 0.1.0. The clock is injected.

S25 (0.12.0): one honest connection alert per Mac (``conn:<host>``) instead of a generic invalid reply: host key not
trusted (red), ops-read key not accepted, name does not resolve, unreachable, or the login worked but the forced
command did not run. While it is active the generic "silent" alert is not raised for that Mac.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

from ops_core.scrub import scrub
from ops_core.timefmt import et_label, iso_z

RAM_PCT = 90.0
RAM_HOLD_S = 120.0
SILENT_CYCLES = 2
CONN_TEXT = {"hostkey-untrusted": "host key not trusted", "key-refused":
             "ops-read key not installed there (SSHush \u203a Install on host)",
             "no-dns": "name does not resolve", "unreachable": "unreachable",
             "no-forced-command": "login worked but the forced command did not run"}


@dataclass
class Alert:
    key: str
    level: str  # warn | red
    rule: str
    host: str
    text: str
    first_seen: str
    last_seen: str
    first_seen_et: str
    acked: bool = False


def _when(now: float) -> datetime:
    return datetime.fromtimestamp(now, UTC)


class AlertBook:
    """Active alerts by key. Raising an active key only refreshes ``last_seen`` (de-duplication)."""

    def __init__(self) -> None:
        self.active: dict[str, Alert] = {}
        self.ram_since: dict[str, float] = {}
        self.link_prev: dict[str, str] = {}
        self.new: list[Alert] = []

    # ---- bookkeeping -------------------------------------------------------------------------------------------
    def raise_(self, key: str, level: str, rule: str, host: str, text: str, now: float) -> None:
        clean, _ = scrub(text)
        stamp = iso_z(_when(now))
        if key in self.active:
            a = self.active[key]
            a.last_seen = stamp
            if level == "red" and a.level != "red":
                a.level, a.text, a.acked = "red", clean, False
                self.new.append(a)
            return
        a = Alert(key, level, rule, host, clean, stamp, stamp, et_label(_when(now)))
        self.active[key] = a
        self.new.append(a)

    def clear(self, key: str) -> None:
        self.active.pop(key, None)

    def clear_prefix(self, prefix: str, keep: set[str]) -> None:
        for k in [k for k in self.active if k.startswith(prefix) and k not in keep]:
            del self.active[k]

    def ack(self, keys: set[str]) -> None:
        for k in keys:
            if k in self.active:
                self.active[k].acked = True

    def to_json(self, now: float) -> dict[str, Any]:
        return {"updated_at": iso_z(_when(now)),
                "alerts": [asdict(a) for a in sorted(self.active.values(), key=lambda a: (a.level != "red", a.key))]}

    def load(self, data: Any) -> None:
        if not isinstance(data, dict):
            return
        for item in data.get("alerts", []):
            try:
                a = Alert(**item)
            except TypeError:
                continue
            self.active[a.key] = a

    # ---- rules -------------------------------------------------------------------------------------------------
    def connection(self, host: str, state: str, detail: str, now: float) -> None:
        key = f"conn:{host}"
        if state not in CONN_TEXT:
            self.clear(key)
            return
        prev = self.active.get(key)
        if prev is not None and prev.rule != state:
            self.clear(key)
        level = "red" if state == "hostkey-untrusted" else "warn"
        # S25: the per-endpoint detail is on the card and in collector.log; the alert stays one short line
        self.raise_(key, level, state, host, f"{host}: {CONN_TEXT[state]}", now)

    def machine(self, host: str, sample: dict[str, Any] | None, failures: int, now: float,
                swap_warn: int = 512, swap_stop: int = 1024) -> None:
        if f"conn:{host}" in self.active:
            self.clear(f"silent:{host}")
        elif failures >= SILENT_CYCLES:
            self.raise_(f"silent:{host}", "warn", "silent", host, f"{host} silent for {failures} cycles", now)
        elif failures == 0:
            self.clear(f"silent:{host}")
        if sample is None:
            return
        swap = float(sample.get("swap_used_mb") or 0)
        if swap > swap_stop:
            self.raise_(f"swap:{host}", "red", "swap", host, f"{host} swap {swap:.0f} MB (stop above {swap_stop})", now)
        elif swap > swap_warn:
            self.raise_(f"swap:{host}", "warn", "swap", host, f"{host} swap {swap:.0f} MB (warn above {swap_warn})",
                        now)
        else:
            self.clear(f"swap:{host}")
        ram = sample.get("ram") or {}
        pct = 100.0 * float(ram.get("used_mb", 0)) / max(1.0, float(ram.get("total_mb", 1)))
        if pct > RAM_PCT:
            since = self.ram_since.setdefault(host, now)
            if now - since >= RAM_HOLD_S:
                self.raise_(f"ram:{host}", "warn", "ram", host, f"{host} RAM {pct:.0f}% for 2 minutes", now)
        else:
            self.ram_since.pop(host, None)
            self.clear(f"ram:{host}")
        link = str(((sample.get("network") or {}).get("thunderbolt") or {}).get("link", "unknown"))
        prev = self.link_prev.get(host)
        self.link_prev[host] = link
        if prev is not None and prev != link:
            state = "undocked" if link == "down" else "docked" if link == "up" else link
            self.raise_(f"link:{host}", "warn", "link", host, f"{host} {state} (Thunderbolt link {prev} -> {link})",
                        now)

    def health(self, host: str, state: str, apps: list[dict[str, Any]], now: float) -> None:
        keep: set[str] = set()
        if state == "timeout":
            keep.add(f"health:{host}:timeout")
            self.raise_(f"health:{host}:timeout", "warn", "health-timeout", host, f"{host} health timed out", now)
            apps = []  # the placeholder report says the same thing; one alert, not two
        for p in apps:
            app = str(p.get("app", "unknown"))
            status = p.get("status")
            if p.get("summary") == "invalid-health":
                key = f"health:{host}:{app}:invalid"
                what = "health reply is not ops-health/1 JSON" if app == "unknown" else \
                    f"{app} health report fails ops-health/1"
                self.raise_(key, "warn", "health-invalid", host, f"{host} {what}", now)
            elif status in ("warn", "down"):
                key = f"health:{host}:{app}:{status}"
                level = "red" if status == "down" else "warn"
                self.raise_(key, level, f"app-{status}", host, f"{host} {app} {status}", now)
            else:
                continue
            keep.add(key)
        self.clear_prefix(f"health:{host}:", keep)

    def usage(self, pct: float | None, warn: float, hard: float, now: float) -> None:
        if pct is None:
            return
        if pct >= hard:
            self.raise_("usage", "red", "usage", "fleet", f"weekly usage {pct:.1f}% (hard stop {hard:g}%)", now)
        elif pct >= warn:
            self.raise_("usage", "warn", "usage", "fleet", f"weekly usage {pct:.1f}% (warn at {warn:g}%)", now)
        else:
            self.clear("usage")
