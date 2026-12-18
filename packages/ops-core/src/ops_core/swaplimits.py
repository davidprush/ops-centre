"""Ops Centre 0.14.0 (ops-core 0.11.2): the one source of the swap thresholds and the one swap unit format.

Every swap figure on every surface (the collector's alerts, the machine cards' swap bar, the Models card, the Research
card and Pull plans) reads these numbers and formats swap with :func:`fmt_mb`, so the limits never disagree and the
units never vary (``300 MB``, ``1.08 GB``).

* ``WARN_MB`` (1 GB): amber from here (alert, bar, Models column).
* ``STOP_MB`` (4 GB): red from here; it is also the full width of the swap bar, so the bar has a real scale.
* ``MODEL_GUARD_MB`` (300 MB): a different thing, the model **load** guard. A Pull or a model placement waits while
  swap is above it, long before swap is a fleet problem. It is labelled "model load guard" wherever it shows.
"""

from __future__ import annotations

from typing import Any

WARN_MB = 1024.0
STOP_MB = 4096.0
MODEL_GUARD_MB = 300.0
SCALE_MB = STOP_MB


def as_mb(v: Any) -> float | None:
    """A swap figure in MB, or None when it is not a number."""
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def fmt_mb(mb: float) -> str:
    """The one swap format: ``0 MB``, ``1.6 MB``, ``300 MB``, ``1.08 GB`` (1 GB = 1024 MB)."""
    if mb >= 1024:
        return f"{mb / 1024:.2f} GB"
    if 0 < mb < 10:
        return f"{mb:.1f} MB"
    return f"{mb:.0f} MB"


def tone(mb: float) -> str:
    """``ok`` below 1 GB, ``warn`` from 1 GB, ``down`` from 4 GB."""
    return "down" if mb >= STOP_MB else "warn" if mb >= WARN_MB else "ok"


def bar_pct(mb: float) -> int:
    """The swap bar width in % of the 4 GB scale (1 GB of swap is a quarter bar, not a full one)."""
    return round(min(100.0, max(0.0, 100.0 * mb / SCALE_MB)))


def limits_text() -> str:
    """``swap alerts at 1.00 GB (amber) / 4.00 GB (red)``."""
    return f"swap alerts at {fmt_mb(WARN_MB)} (amber) / {fmt_mb(STOP_MB)} (red)"
