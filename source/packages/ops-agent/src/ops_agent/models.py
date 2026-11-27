"""Model inventory and model-server requests (S12), loopback only.

Ollama: ``GET /api/tags`` (models and sizes), ``GET /api/ps`` (loaded), ``POST /api/generate`` with
``keep_alive: 0`` (explicit unload) and ``POST /api/pull`` (only after a typed approval and the swap-safety check).
LM Studio: ``GET /v1/models``, quietly: when it is not there the state is ``absent``, which is never an error or a
warning. Every URL must be ``http://127.0.0.1`` / ``localhost`` / ``[::1]`` (a remote Mac is reached only through an
``ops-models`` SSH local-forward, which is also a loopback URL). Nothing here ever binds a socket, and no xAI or other
cloud API is ever called.
"""

from __future__ import annotations

import json
import shutil
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

LOOPBACK = ("127.0.0.1", "localhost", "::1")
TIMEOUT_S = 0.5
PULL_TIMEOUT_S = 3600.0
MAX_BODY = 1024 * 1024
GB = 1e9


class NotLoopback(ValueError):
    """Model servers are reached on loopback only (directly, or through an ``ops-models`` tunnel)."""


@dataclass(frozen=True)
class Reply:
    status: int
    data: Any


def check_url(url: str) -> tuple[str, int]:
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.hostname not in LOOPBACK or parts.query or parts.username or parts.password:
        raise NotLoopback("model server URL must be http on 127.0.0.1, localhost or ::1 (no query, no credentials)")
    return str(parts.hostname), int(parts.port or 80)


def request(url: str, method: str, path: str, body: Mapping[str, Any] | None = None,
            timeout: float = TIMEOUT_S) -> Reply | None:
    """One JSON request to a loopback model server; ``None`` when it does not answer."""
    host, port = check_url(url)
    import http.client

    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        payload = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if payload is not None else {}
        conn.request(method, path, body=payload, headers=headers)
        resp = conn.getresponse()
        raw = resp.read(MAX_BODY)
        try:
            data = json.loads(raw.decode("utf-8").strip().splitlines()[-1]) if raw.strip() else None
        except (ValueError, IndexError):
            data = None
        return Reply(resp.status, data)
    except (OSError, http.client.HTTPException):
        return None
    finally:
        conn.close()


def _gb(v: Any) -> float | None:
    return round(float(v) / GB, 2) if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 else None


def ollama_inventory(url: str) -> tuple[str, list[dict[str, Any]]]:
    """(``up`` | ``down``, models with size and loaded state) from ``/api/tags`` + ``/api/ps``."""
    tags = request(url, "GET", "/api/tags")
    if tags is None or tags.status != 200 or not isinstance(tags.data, dict):
        return "down", []
    ps = request(url, "GET", "/api/ps")
    loaded = set()
    if ps is not None and ps.status == 200 and isinstance(ps.data, dict):
        loaded = {str(m.get("name") or m.get("model")) for m in ps.data.get("models") or [] if isinstance(m, dict)}
    out = []
    for m in tags.data.get("models") or []:
        if isinstance(m, dict) and isinstance(m.get("name"), str):
            out.append({"name": m["name"], "size_gb": _gb(m.get("size")), "loaded": m["name"] in loaded})
    return "up", out


def lmstudio_inventory(url: str, enabled: bool = True) -> tuple[str, list[dict[str, Any]]]:
    """(``up`` | ``down`` | ``absent`` | ``disabled``, models). Absent is the quiet, normal answer."""
    if not enabled:
        return "disabled", []
    r = request(url, "GET", "/v1/models")
    if r is not None and r.status == 200 and isinstance(r.data, dict):
        models = [{"name": str(m["id"]), "size_gb": None} for m in r.data.get("data") or []
                  if isinstance(m, dict) and isinstance(m.get("id"), str)]
        return "up", models
    installed = shutil.which("lms") or Path("/Applications/LM Studio.app").exists()
    return ("down" if installed else "absent"), []


def unload(url: str, model: str) -> dict[str, Any]:
    """Explicit unload after a batch run: ``POST /api/generate {"model": m, "keep_alive": 0}`` on loopback."""
    body = {"model": model, "keep_alive": 0}
    r = request(url, "POST", "/api/generate", body, timeout=5.0)
    status = "unloaded" if r is not None and r.status == 200 else "not answering" if r is None else f"HTTP {r.status}"
    return {"action": "unload", "model": model, "request": body, "status": status}


def approval_phrase(model: str, host: str) -> str:
    return f"pull {model} on {host}"


def pull(url: str, model: str, host: str, approval: str, check: Mapping[str, Any],
         post: Callable[..., Reply | None] = request) -> dict[str, Any]:
    """Pull ``model`` only when ``approval`` is the exact typed phrase and the size / RAM / swap check passed."""
    want = approval_phrase(model, host)
    if approval != want:
        return {"action": "pull", "model": model, "status": "refused", "reason": f"type exactly: {want}"}
    if not check.get("ok"):
        return {"action": "pull", "model": model, "status": "refused", "reason": str(check.get("reason"))}
    t = time.monotonic()
    r = post(url, "POST", "/api/pull", {"model": model, "stream": False}, timeout=PULL_TIMEOUT_S)
    ok = r is not None and r.status == 200
    return {"action": "pull", "model": model, "status": "pulled" if ok else "failed",
            "seconds": round(time.monotonic() - t, 1)}
