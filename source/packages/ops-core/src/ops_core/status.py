"""S18 (0.9.0): a minimal ``grokbot-status.json`` loader and the GrokExchange path helper (Spec 2.1 §5.12).

Brainstorm's usage-guard routine writes ``grokbot-status.json`` on BotMachine: weekly usage %, the reset time (ET), the
cap state (``OK`` / ``no new stages`` / ``hard stop``) and, optionally, the cap thresholds themselves, the bot roster
and the current stage. No secrets and no message contents. This module only reads it: a missing, unreadable, invalid
or secret-bearing file is ``unavailable`` and a file older than ``STALE_AFTER_S`` is ``stale``; usage is never
invented. The cap thresholds are data (the file, or the caller), never a hard-coded figure: today's values are 44%
(no new stages) and 45% (hard stop). S19 reuses this loader for the Grok Bot window; do not fork a second schema.

The exchange root (default ``/Users/Shared/GrokExchange``) is test-overridable (an explicit argument, then
``OPS_EXCHANGE_ROOT``). Importing this module starts nothing and writes nothing.

S19 (0.10.0), a compatible extension of the same ``grokbot-status/1`` document (no new schema, every key optional):
``top_bots`` (``[{name, pct}]``, this week's top bots by usage) and ``pages`` (``[{title, url}]``, recent Page links;
``https://`` only, anything else is dropped). ``when_et`` turns a roster time into ET words.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .scrub import scan_obj

STATUS_SCHEMA = "grokbot-status/1"
STATUS_NAME = "grokbot-status.json"
DEFAULT_EXCHANGE = "/Users/Shared/GrokExchange"
EXCHANGE_ENV = "OPS_EXCHANGE_ROOT"
CAP_STATES: tuple[str, ...] = ("OK", "no new stages", "hard stop")
NO_NEW_STAGES_PCT = 44.0  # today's defaults; the status file or the caller may set others (data, not code)
HARD_STOP_PCT = 45.0
STALE_AFTER_S = 3 * 3600.0  # the routine writes every 2 hours (8 AM-10 PM ET)
MAX_STATUS_BYTES = 256 * 1024
ET = ZoneInfo("America/New_York")
URL_BAD = frozenset(' "<>`\\')  # S19: characters a Page link may not carry


@dataclass(frozen=True)
class CapThresholds:
    """Usage thresholds in percent of the weekly quota."""

    no_new_stages: float = NO_NEW_STAGES_PCT
    hard_stop: float = HARD_STOP_PCT

    def __post_init__(self) -> None:
        for name in ("no_new_stages", "hard_stop"):
            v = getattr(self, name)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 100:
                raise ValueError(f"{name} must be a percentage 0-100")
        if self.no_new_stages > self.hard_stop:
            raise ValueError("no_new_stages must not be above hard_stop")

    @classmethod
    def from_any(cls, value: CapThresholds | Mapping[str, Any] | None) -> CapThresholds:
        if value is None:
            return cls()
        if isinstance(value, CapThresholds):
            return value
        nn = value.get("no_new_stages_pct", value.get("no_new_stages", NO_NEW_STAGES_PCT))
        hs = value.get("hard_stop_pct", value.get("hard_stop", HARD_STOP_PCT))
        return cls(nn, hs)


@dataclass(frozen=True)
class GrokbotStatus:
    """What the status file says (or why it says nothing)."""

    available: bool
    reason: str = ""
    usage_pct: float | None = None
    reset_et: str = ""
    cap_state: str = ""
    thresholds: CapThresholds = field(default_factory=CapThresholds)
    written_at: datetime | None = None
    age_s: float | None = None
    stale: bool = False
    stage: str = ""
    bots: tuple[dict[str, str], ...] = ()
    top_bots: tuple[dict[str, str], ...] = ()  # S19: [{name, pct}] (pct as text, e.g. "41%")
    pages: tuple[dict[str, str], ...] = ()  # S19: [{title, url}], https only

    def age_text(self) -> str:
        if self.age_s is None:
            return "age unknown"
        s = max(0, int(self.age_s))
        if s < 120:
            return f"{s} s old"
        if s < 7200:
            return f"{s // 60} min old"
        return f"{s // 3600} h old"


def _unsafe(path: Path) -> str:
    return "has .." if ".." in path.parts else ""


def exchange_root(root: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    """The drop box root: ``root``, else ``$OPS_EXCHANGE_ROOT``, else ``/Users/Shared/GrokExchange``."""
    env = os.environ if env is None else env
    p = Path(os.path.expanduser(str(root or env.get(EXCHANGE_ENV) or DEFAULT_EXCHANGE)))
    if not p.is_absolute():
        raise ValueError("exchange root must be an absolute path")
    why = _unsafe(p)
    if why:
        raise ValueError(f"exchange root {why}")
    return p


def exchange_dirs(root: str | Path | None = None, env: Mapping[str, str] | None = None) -> dict[str, Path]:
    """``to-bots/research`` (requests the Research card writes) and ``from-bots/research`` (results the bots leave)."""
    r = exchange_root(root, env)
    return {"root": r, "to": r / "to-bots" / "research", "from": r / "from-bots" / "research"}


def status_path(root: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    return exchange_root(root, env) / STATUS_NAME


def _time(v: Any) -> datetime | None:
    if not isinstance(v, str) or not v:
        return None
    try:
        when = datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def reset_text(v: Any) -> str:
    """The reset time as ET words (``Sat Dec 5, 12:52 AM ET``); an unparseable value is shown as given (trimmed)."""
    when = _time(v)
    if when is None:
        return str(v or "")[:40]
    return when.astimezone(ET).strftime("%a %b %-d, %-I:%M %p ET")


def when_et(v: Any) -> str:
    """An ISO time as short ET words (``Sun Nov 29, 3:34 PM ET``); anything else is shown as given (trimmed)."""
    when = _time(v)
    if when is None:
        return str(v or "")[:40]
    return when.astimezone(ET).strftime("%a %b %-d, %-I:%M %p ET")


def _pct(v: Any) -> str:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return str(v or "")[:8]
    return f"{float(v):g}%"


def _top(doc: Mapping[str, Any]) -> tuple[dict[str, str], ...]:
    rows = doc.get("top_bots") or []
    return tuple({"name": str(b.get("name") or "")[:40], "pct": _pct(b.get("pct", b.get("usage_pct")))}
                 for b in (rows if isinstance(rows, list) else [])[:6] if isinstance(b, dict))


def _pages(doc: Mapping[str, Any]) -> tuple[dict[str, str], ...]:
    rows = doc.get("pages") or []
    out = []
    for pg in (rows if isinstance(rows, list) else [])[:8]:
        if not isinstance(pg, dict):
            continue
        url = str(pg.get("url") or "")
        if not url.startswith("https://") or len(url) > 300 or any(c in url for c in URL_BAD):
            continue
        out.append({"title": str(pg.get("title") or url)[:80], "url": url})
    return tuple(out)


def parse_status(doc: Any, now: datetime | None = None, thresholds: CapThresholds | Mapping[str, Any] | None = None,
                 stale_after_s: float = STALE_AFTER_S) -> GrokbotStatus:
    """A ``GrokbotStatus`` from a decoded status document. ``thresholds`` (when given) wins over the file's."""
    now = now or datetime.now(UTC)
    if not isinstance(doc, dict):
        return GrokbotStatus(False, "unavailable: status file is not a JSON object")
    if scan_obj(doc):
        return GrokbotStatus(False, "unavailable: status file refused (secret-like content)")
    usage = doc.get("weekly_usage_pct", doc.get("usage_pct"))
    if isinstance(usage, bool) or not isinstance(usage, (int, float)) or not 0 <= usage <= 1000:
        return GrokbotStatus(False, "unavailable: weekly usage missing or not a number")
    cap = str(doc.get("cap_state") or "")
    if cap not in CAP_STATES:
        return GrokbotStatus(False, "unavailable: cap state missing or unknown")
    try:
        th = CapThresholds.from_any(thresholds if thresholds is not None else doc.get("thresholds"))
    except (ValueError, TypeError):
        return GrokbotStatus(False, "unavailable: thresholds are not valid percentages")
    written = _time(doc.get("written_at") or doc.get("updated_at"))
    age = (now - written).total_seconds() if written else None
    stale = age is None or age > stale_after_s
    bots = tuple({"name": str(b.get("name") or "")[:40], "task": str(b.get("task") or "")[:120],
                  "last_activity": str(b.get("last_activity") or "")[:40]}
                 for b in (doc.get("bots") or [])[:12] if isinstance(b, dict))
    return GrokbotStatus(True, "stale" if stale else "ok", round(float(usage), 1),
                         reset_text(doc.get("reset_et") or doc.get("reset_at")), cap, th, written, age, stale,
                         str(doc.get("stage") or "")[:60], bots, _top(doc), _pages(doc))


def load_status(path: str | Path, now: datetime | None = None,
                thresholds: CapThresholds | Mapping[str, Any] | None = None,
                stale_after_s: float = STALE_AFTER_S) -> GrokbotStatus:
    """Read the status file. Missing / unreadable / too big / not JSON: ``unavailable`` (never a guess)."""
    p = Path(path)
    try:
        if p.stat().st_size > MAX_STATUS_BYTES:
            return GrokbotStatus(False, "unavailable: status file too large")
        doc = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return GrokbotStatus(False, "unavailable: no status file yet")
    except (OSError, ValueError):
        return GrokbotStatus(False, "unavailable: status file unreadable")
    return parse_status(doc, now, thresholds, stale_after_s)


def cap_verdict(status: GrokbotStatus, thresholds: CapThresholds | Mapping[str, Any] | None = None) -> tuple[bool, str]:
    """May an online research request (which spends weekly Grok Bot usage) go out? ``(ok, reason)``.

    Refused when the status is unavailable or stale (usage cannot be checked), when the cap state is ``no new stages``
    or ``hard stop``, or when usage is at or above the no-new-stages threshold."""
    if not status.available:
        return False, f"refused: weekly usage unknown ({status.reason})"
    if status.stale:
        return False, f"refused: status file is stale ({status.age_text()}); usage cannot be checked"
    th = CapThresholds.from_any(thresholds) if thresholds is not None else status.thresholds
    use = status.usage_pct if status.usage_pct is not None else 0.0
    if status.cap_state == "hard stop":
        return False, f"refused: cap state is hard stop (usage {use:g}%)"
    if status.cap_state == "no new stages":
        return False, f"refused: cap state is no new stages (usage {use:g}%)"
    if use >= th.hard_stop:
        return False, f"refused: usage {use:g}% is at or above the hard stop ({th.hard_stop:g}%)"
    if use >= th.no_new_stages:
        return False, f"refused: usage {use:g}% is at or above the no-new-stages threshold ({th.no_new_stages:g}%)"
    return True, f"ok: usage {use:g}% is below {th.no_new_stages:g}% (cap {status.cap_state})"
