"""When to poll (Spec 2.1 decision 16): machine samples every 10 s while any Ops window is open, 60 s otherwise; app
health and the Grok Bot status file every 5 minutes. The clock is injected so tests never sleep."""

from __future__ import annotations

from dataclasses import dataclass, field

FAST_S = 10.0
SLOW_S = 60.0
HEALTH_S = 300.0
STATUS_S = 300.0
UI_FRESH_S = 30.0  # an Ops window touches the ui-open heartbeat at least this often


def machine_interval(ui_open: bool) -> float:
    return FAST_S if ui_open else SLOW_S


@dataclass
class Cadence:
    status_enabled: bool = False
    last: dict[str, float] = field(default_factory=dict)

    def due(self, now: float, ui_open: bool) -> list[str]:
        """Tasks due at ``now`` (seconds); a task that has never run is due."""
        periods = {"machine": machine_interval(ui_open), "health": HEALTH_S}
        if self.status_enabled:
            periods["status"] = STATUS_S
        return [t for t, every in periods.items() if t not in self.last or now - self.last[t] >= every - 1e-6]

    def mark(self, task: str, now: float) -> None:
        self.last[task] = now

    def next_wake(self, now: float, ui_open: bool) -> float:
        periods = {"machine": machine_interval(ui_open), "health": HEALTH_S}
        if self.status_enabled:
            periods["status"] = STATUS_S
        waits = [max(0.0, self.last.get(t, now) + every - now) if t in self.last else 0.0
                 for t, every in periods.items()]
        return min(waits)
