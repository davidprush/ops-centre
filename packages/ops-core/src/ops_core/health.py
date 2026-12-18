"""``ops-health/1``: build, validate and (when needed) mark a payload ``unknown`` / ``invalid-health``.

A payload that fails the schema, the 8 KB limit or the scrubber is never passed on as raw text; ``ensure_health``
returns a small valid ``unknown`` payload instead.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from .constants import HEALTH_MAX_BYTES, HOSTS
from .timefmt import iso_z
from .validate import schema_errors, secret_errors

SCHEMA = "ops-health/1"
_ID = re.compile(r"^[a-z0-9-]{1,64}$")
_VER = re.compile(r"^[0-9][0-9A-Za-z.+-]{0,39}$")


def swap_guard(swap_used_mb: float | None, warn_mb: int = 512, stop_mb: int = 1024) -> str | None:
    """``ok`` / ``warn`` / ``stop`` for a swap reading (``None`` when the reading is unknown; never invented)."""
    if swap_used_mb is None:
        return None
    if swap_used_mb >= stop_mb:
        return "stop"
    if swap_used_mb >= warn_mb:
        return "warn"
    return "ok"


def overall_status(checks: Sequence[Mapping[str, Any]]) -> str:
    """Worst check status: down > warn > ok; ``unknown`` only when every check is unknown or there are none."""
    states = [str(c.get("status")) for c in checks]
    if "down" in states:
        return "down"
    if "warn" in states:
        return "warn"
    if "ok" in states:
        return "ok"
    return "unknown"


def build_health(
    *,
    app: str,
    version: str,
    host: str,
    summary: str,
    theme_id: str,
    theme_source: str,
    swap_used_mb: float | None,
    rss_mb: float | None,
    status: str | None = None,
    models: Mapping[str, str] | None = None,
    checks: Sequence[Mapping[str, Any]] | None = None,
    counters: Mapping[str, int | bool] | None = None,
    storage: Mapping[str, int | bool | str] | None = None,
    last_run: Mapping[str, str] | None = None,
    checked_at: datetime | None = None,
    warn_mb: int = 512,
    stop_mb: int = 1024,
) -> dict[str, Any]:
    """An ``ops-health/1`` payload. ``status`` defaults to the worst check. LM Studio's state never changes it."""
    chk = [dict(c) for c in (checks or [])]
    payload: dict[str, Any] = {
        "schema": SCHEMA,
        "app": app,
        "version": version,
        "host": host,
        "checked_at": iso_z(checked_at),
        "status": status or overall_status(chk),
        "summary": summary[:80],
        "theme": {"id": theme_id, "source": theme_source},
        "resources": {
            "swap_used_mb": None if swap_used_mb is None else round(float(swap_used_mb), 2),
            "swap_guard": swap_guard(swap_used_mb, warn_mb, stop_mb),
            "rss_mb": None if rss_mb is None else round(float(rss_mb), 1),
        },
    }
    if models is not None:
        payload["models"] = dict(models)
    if chk:
        payload["checks"] = chk[:10]
    if counters:
        payload["counters"] = dict(counters)
    if storage:
        payload["storage"] = dict(storage)
    if last_run:
        payload["last_run"] = dict(last_run)
    return payload


def encoded_size(payload: Any) -> int:
    return len(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def health_errors(payload: Any, uses_models: bool = False) -> list[str]:
    """Schema, size, models-required and scrubber problems (field + rule only)."""
    out = schema_errors(SCHEMA, payload)
    if encoded_size(payload) >= HEALTH_MAX_BYTES:
        out.append("(top): payload is 8 KB or more")
    if uses_models and isinstance(payload, dict) and "models" not in payload:
        out.append("(top): missing models (the manifest has uses_models)")
    out += secret_errors(payload)
    return sorted(set(out))


def mark_invalid(reason: str, *, app: str = "unknown", version: str = "0", host: str = "airhub",
                 checked_at: datetime | None = None) -> dict[str, Any]:
    """A valid ``unknown`` payload standing in for an invalid one. ``reason`` is a category, never raw text."""
    safe_reason = reason if re.fullmatch(r"[a-z0-9 -]{1,60}", reason or "") else "invalid"
    return {
        "schema": SCHEMA,
        "app": app if _ID.match(app or "") else "unknown",
        "version": version if _VER.match(version or "") else "0",
        "host": host if host in HOSTS else "airhub",
        "checked_at": iso_z(checked_at),
        "status": "unknown",
        "summary": "invalid-health",
        "theme": {"id": "unknown", "source": "unknown"},
        "resources": {"swap_used_mb": None, "swap_guard": None, "rss_mb": None},
        "checks": [{"id": "invalid-health", "status": "unknown", "detail": safe_reason}],
    }


def ensure_health(raw: str | bytes | Mapping[str, Any], *, app: str = "unknown", version: str = "0",
                  host: str = "airhub", uses_models: bool = False) -> dict[str, Any]:
    """The payload if it is a valid ``ops-health/1`` object, otherwise ``mark_invalid`` (raw text is dropped)."""
    if isinstance(raw, bytes):
        if len(raw) >= HEALTH_MAX_BYTES:
            return mark_invalid("oversized", app=app, version=version, host=host)
        try:
            raw = raw.decode("utf-8")
        except UnicodeDecodeError:
            return mark_invalid("not utf-8", app=app, version=version, host=host)
    if isinstance(raw, str):
        if len(raw.encode("utf-8")) >= HEALTH_MAX_BYTES:
            return mark_invalid("oversized", app=app, version=version, host=host)
        try:
            obj: Any = json.loads(raw)
        except ValueError:
            return mark_invalid("not json", app=app, version=version, host=host)
    else:
        obj = dict(raw)
    if not isinstance(obj, dict):
        return mark_invalid("not an object", app=app, version=version, host=host)
    errs = health_errors(obj, uses_models=uses_models)
    if errs:
        reason = "secret-like content" if any(e.startswith("secret-like") for e in errs) else (
            "oversized" if any("8 KB" in e for e in errs) else "schema")
        return mark_invalid(reason, app=app, version=version, host=host)
    return obj
