"""Times: machine-readable ISO 8601 UTC with ``Z``; anything shown to a person is ET and labelled ET."""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

ET_ZONE = "America/New_York"


def utc_now() -> datetime:
    return datetime.now(UTC)


def iso_z(when: datetime | None = None) -> str:
    """``2026-11-26T01:43:00Z`` (seconds precision)."""
    w = (when or utc_now()).astimezone(UTC)
    return w.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso_z(text: str) -> datetime:
    if not text.endswith("Z"):
        raise ValueError("not an ISO 8601 UTC time ending in Z")
    return datetime.fromisoformat(text[:-1] + "+00:00")


def et_label(when: datetime | None = None, with_date: bool = False) -> str:
    """``20:43 ET`` (or ``2026-11-25 20:43 ET``) for display."""
    w = (when or utc_now()).astimezone(ZoneInfo(ET_ZONE))
    return w.strftime("%Y-%m-%d %H:%M ET" if with_date else "%H:%M ET")
