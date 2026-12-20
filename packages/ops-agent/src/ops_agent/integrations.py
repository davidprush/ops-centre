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

Stage 2 (SwarmHUD): an optional app table with a loopback url instead of a command is probed with an HTTP GET
(see optional_http_health). SwarmHUD is probed directly, with no LaunchAgent gate unless
service is set explicitly. Same states, same cache, same n/a rules; the SwarmHUD HMAC signature is not checked.
"""

from __future__ import annotations

import errno
import json
import os
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from ops_core.health import build_health, ensure_health

OPTIONAL_TIMEOUT_S = 1.5
LAUNCHCTL_TIMEOUT_S = 0.3
LAST_GOOD_MAX_AGE_S = 900.0
NA_SUMMARY = "na"   # ops-health/1 summary forbids "/"; ops-web displays it as n/a
CACHE_NAME = "optional-health.json"
NUZEHUB_LABELS = ("com.nuzehub.server", "net.secondbrain.nuzehub")
HTTP_MAX_BYTES = 65536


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
    if app_id == "nuzehub":
        return list(NUZEHUB_LABELS)
    return []  # Stage 2: SwarmHUD is probed on loopback directly (LaunchAgent- or manually started)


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
    if spec.get("url") is not None:  # Stage 2: loopback HTTP probe
        return optional_http_health(app_id, spec, host, now)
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

    return _last_good_or_warn(key, t, app_id, version, host, reason)


def _last_good_or_warn(key: str, t: float, app_id: str, version: str, host: str, reason: str) -> dict[str, Any]:
    """The cached last good reply when it is at most LAST_GOOD_MAX_AGE_S old, otherwise a warn payload."""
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


def _remember(key: str, t: float, payload: dict[str, Any]) -> None:
    cache = _read_cache()
    cache[key] = {"at": t, "payload": payload}
    _write_cache(cache)


# ---------------------------------------------------------------- Stage 2: loopback HTTP probes (SwarmHUD)

_LOOPBACK_HOSTS = ("127.0.0.1", "::1")


def loopback_url_ok(url: Any) -> bool:
    """True only for http://127.0.0.1[:port]/... or http://[::1][:port]/... (no userinfo, no host names)."""
    if not isinstance(url, str) or not url or len(url) > 200 or any(c.isspace() for c in url):
        return False
    try:
        u = urlsplit(url)
        port = u.port
    except ValueError:
        return False
    if u.scheme != "http" or u.username is not None or u.password is not None or "@" in u.netloc:
        return False
    if (u.hostname or "") not in _LOOPBACK_HOSTS:
        return False
    return port is None or 1 <= port <= 65535


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:  # never follow a redirect off loopback
        return None


def _http_get(url: str, limit: float) -> tuple[str, int, bytes]:
    """("ok" | "refused" | "timeout" | "failed", status code, body). Loopback only; no proxies, no redirects."""
    if not loopback_url_ok(url):
        return "failed", 0, b""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    req = urllib.request.Request(url, method="GET", headers={"Accept": "application/json", "Connection": "close"})
    try:
        with opener.open(req, timeout=limit) as resp:
            body = resp.read(HTTP_MAX_BYTES + 1)
            code = int(getattr(resp, "status", 200) or 200)
        return "ok", code, body[:HTTP_MAX_BYTES]
    except urllib.error.HTTPError as e:
        return "ok", int(e.code), b""
    except (socket.timeout, TimeoutError):
        return "timeout", 0, b""
    except urllib.error.URLError as e:
        why = e.reason
        if isinstance(why, (socket.timeout, TimeoutError)):
            return "timeout", 0, b""
        if isinstance(why, ConnectionRefusedError) or getattr(why, "errno", None) == errno.ECONNREFUSED:
            return "refused", 0, b""
        return "failed", 0, b""
    except ConnectionRefusedError:
        return "refused", 0, b""
    except OSError as e:
        return ("refused" if e.errno == errno.ECONNREFUSED else "failed"), 0, b""
    except Exception:  # never raise out of an optional probe
        return "failed", 0, b""


def _swarm_inner(body: bytes) -> dict[str, Any] | None:
    """Inner status of the signed Pass 21.1 body {"swarm_status": INNER, "sig": ...}; sig is not checked."""
    try:
        doc = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    if not isinstance(doc, dict):
        return None
    inner = doc.get("swarm_status")
    return inner if isinstance(inner, dict) else None


def map_swarm_status(inner: dict[str, Any]) -> tuple[str, str]:
    """(status, summary) from the Pass 21.1 inner status: mode, peers, node.engine, live.* ."""
    node = inner.get("node") if isinstance(inner.get("node"), dict) else {}
    live = inner.get("live") if isinstance(inner.get("live"), dict) else {}
    mode = str(live.get("mode") or inner.get("mode") or "").lower()
    engine = str(node.get("engine") or "").lower()
    health = str(live.get("health") or "").upper()
    missing = live.get("missing_roles") if isinstance(live.get("missing_roles"), list) else []
    self_heal = str(live.get("self_heal") or "").lower()
    try:
        peers = int(inner.get("peers", 0))
    except (TypeError, ValueError):
        peers = 0
    alive = live.get("peers_alive") if isinstance(live.get("peers_alive"), list) else None

    if engine == "stopped" or health == "FAULT":
        status = "down"
    elif engine == "draining" or health == "PATCHING" or missing or self_heal == "held":
        status = "warn"
    elif engine == "running" or health in ("HEALTHY", "HEALED"):
        status = "ok"
    else:
        status = "warn"

    parts: list[str] = []
    if mode in ("swarm", "local"):
        parts.append(mode)
    if engine == "stopped":
        parts.append("engine stopped")
    elif engine == "draining":
        parts.append("engine draining")
    elif health == "FAULT":
        parts.append("engine fault")
    elif health == "PATCHING":
        parts.append("healing engine")
    elif health == "HEALED":
        parts.append("engine healed")
    elif engine == "running":
        parts.append("engine running")
    if missing:
        parts.append(f"{len(missing)} role{'s' if len(missing) != 1 else ''} missing")
    elif self_heal == "held" and status == "warn":
        parts.append("self-heal held")
    if mode == "swarm" or peers:
        if alive is not None and mode == "swarm":
            parts.append(f"{len(alive)} of {peers} peers alive")
        else:
            parts.append(f"{peers} peer{'s' if peers != 1 else ''}")
    summary = ", ".join(parts) or "status unreadable"
    return status, summary[:60]


def optional_http_health(app_id: str, spec: dict[str, Any], host: str, now: float | None = None) -> dict[str, Any]:
    """Stage 2 loopback HTTP probe for an optional app (SwarmHUD). Never raises."""
    t = time.time() if now is None else now
    version = str(spec.get("version") or "0")
    try:
        limit = float(spec.get("timeout_s") or OPTIONAL_TIMEOUT_S)
    except (TypeError, ValueError):
        limit = OPTIONAL_TIMEOUT_S
    limit = max(0.1, min(limit, OPTIONAL_TIMEOUT_S))
    key = f"{host}:{app_id}"
    url = spec.get("url")
    if not loopback_url_ok(url):  # never probe a non-loopback address
        return _payload(app_id, version, host, "warn", "health URL not loopback")
    labels = _labels(app_id, spec)
    if labels and not launchctl_loaded(labels):
        return na_payload(app_id, version, host)
    kind, code, body = _http_get(str(url), limit)
    if kind == "refused":
        return na_payload(app_id, version, host)
    reason = "health check timed out" if kind == "timeout" else "health check failed"
    if kind == "ok" and code == 200:
        inner = _swarm_inner(body)
        if inner is not None:
            status, summary = map_swarm_status(inner)
            got = _payload(app_id, version, host, status, summary)
            if got.get("summary") != "invalid-health":
                _remember(key, t, got)
                return got
    return _last_good_or_warn(key, t, app_id, version, host, reason)
