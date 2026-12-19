"""Unified Ops Centre Stage 1: optional app probes (NuzeHub health) inside ops-agent health --json.

An app table in agent.toml with optional = true is an optional integration:

    [apps.nuzehub]
    command = ["/Users/USER/.local/bin/nuzehub", "health", "--json"]
    optional = true                  # never an error when absent, stopped, slow or broken
    hosts = ["airhub", "alphapro", "airclient"]   # optional: only probed on these host ids (BotMachine excluded)
    service = ["com.nuzehub.server", "net.secondbrain.nuzehub"]   # optional: LaunchAgent labels meaning "loaded"
    timeout_s = 1.5                  # optional: strict limit (default and maximum 1.5 s)

States (Stage 1 decisions, Dec 19, 2026):
- not installed, or none of its LaunchAgents loaded (intentionally stopped): a valid ops-health/1 payload with
  status "ok" and summary "n/a". "ok" keeps the untouched collector's per-host counts, badge and alerts exactly
  as before; ops-web shows the row as a muted n/a.
- loaded and healthy / warn / down: the app's own ops-health/1 reply, unchanged (down alerts as usual).
- loaded but slow (over the limit), failing, or an invalid reply: the last good reply if it is at most
  LAST_GOOD_MAX_AGE_S old, otherwise status "warn" with summary "health check timed out" / "health check failed"
  (a warning, never invalid-health).
- host not in hosts: the app is left out of the reply entirely.

The probe never raises and never blocks longer than its limit plus the short launchctl checks.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from ops_core.health import build_health, ensure_health

OPTIONAL_TIMEOUT_S = 1.5
LAUNCHCTL_TIMEOUT_S = 0.3
LAST_GOOD_MAX_AGE_S = 900.0
NA_SUMMARY = "na"   # ops-health/1 summary forbids "/"; ops-web displays it as n/a
CACHE_NAME = "optional-health.json"
NUZEHUB_LABELS = ("com.nuzehub.server", "net.secondbrain.nuzehub")


def _cache_path() -> Path:
    from . import fastpath

    base = os.environ.get(fastpath.CACHE_ENV) or fastpath.DEFAULT_CACHE_DIR
    return Path(base).expanduser() / CACHE_NAME


def _read_cache() -> dict[str, Any]:
    try:
        data = json.loads(_cache_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_cache(data: dict[str, Any]) -> None:
    p = _cache_path()
    try:
        p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        tmp = p.with_name(p.name + f".{os.getpid()}.tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, separators=(",", ":"))
        os.replace(tmp, p)
    except OSError:
        pass  # a cache that cannot be written is never an error


def launchctl_loaded(labels: list[str] | tuple[str, ...]) -> bool:
    """True when any label is loaded in this user's GUI domain or user domain. Never raises."""
    forced = os.environ.get("OPS_AGENT_TEST_LOADED")  # tests / fixture Macs only: "1" loaded, "0" not loaded
    if forced in ("0", "1"):
        return forced == "1"
    uid = os.getuid()
    for label in labels:
        for domain in (f"gui/{uid}", f"user/{uid}"):
            try:
                out = subprocess.run(["/bin/launchctl", "print", f"{domain}/{label}"], capture_output=True,
                                     timeout=LAUNCHCTL_TIMEOUT_S, check=False)
            except (OSError, subprocess.TimeoutExpired):
                continue
            if out.returncode == 0:
                return True
    return False


def _payload(app_id: str, version: str, host: str, status: str, summary: str) -> dict[str, Any]:
    return build_health(app=app_id, version=version, host=host, summary=summary, theme_id="unknown",
                        theme_source="unknown", swap_used_mb=None, rss_mb=None, status=status)


def na_payload(app_id: str, version: str, host: str) -> dict[str, Any]:
    return _payload(app_id, version, host, "ok", NA_SUMMARY)


def _labels(app_id: str, spec: dict[str, Any]) -> list[str]:
    svc = spec.get("service")
    if isinstance(svc, list) and svc and all(isinstance(s, str) for s in svc):
        return list(svc)
    if isinstance(svc, str) and svc:
        return [svc]
    return list(NUZEHUB_LABELS) if app_id == "nuzehub" else []


def _installed(exe: str) -> bool:
    if "/" in exe:
        return os.path.isfile(exe) and os.access(exe, os.X_OK)
    return shutil.which(exe) is not None


def optional_health(app_id: str, spec: dict[str, Any], host: str, now: float | None = None) -> dict[str, Any] | None:
    """One optional app's ops-health/1 payload, or None when this host is excluded."""
    t = time.time() if now is None else now
    hosts = spec.get("hosts")
    if isinstance(hosts, list) and hosts and host not in hosts:
        return None
    version = str(spec.get("version") or "0")
    argv = list(spec.get("command") or [])
    try:
        limit = float(spec.get("timeout_s") or OPTIONAL_TIMEOUT_S)
    except (TypeError, ValueError):
        limit = OPTIONAL_TIMEOUT_S
    limit = max(0.1, min(limit, OPTIONAL_TIMEOUT_S))
    key = f"{host}:{app_id}"

    if not argv or not _installed(argv[0]):
        return na_payload(app_id, version, host)
    labels = _labels(app_id, spec)
    if labels and not launchctl_loaded(labels):
        return na_payload(app_id, version, host)

    reason = "health check failed"
    try:
        out = subprocess.run(argv, capture_output=True, timeout=limit, check=False)
        if out.returncode == 0:
            got = ensure_health(out.stdout, app=app_id, version=version, host=host)
            if got.get("summary") != "invalid-health" and got.get("app") == app_id:
                cache = _read_cache()
                cache[key] = {"at": t, "payload": got}
                _write_cache(cache)
                return got
    except subprocess.TimeoutExpired:
        reason = "health check timed out"
    except OSError:
        return na_payload(app_id, version, host)

    last = _read_cache().get(key)
    if isinstance(last, dict) and isinstance(last.get("payload"), dict):
        try:
            fresh = 0 <= t - float(last.get("at", 0)) <= LAST_GOOD_MAX_AGE_S
        except (TypeError, ValueError):
            fresh = False
        if fresh:
            kept = ensure_health(last["payload"], app=app_id, version=version, host=host)
            if kept.get("summary") != "invalid-health":
                return kept
    return _payload(app_id, version, host, "warn", reason)
