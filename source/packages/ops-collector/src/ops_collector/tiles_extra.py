"""0.13.2 sources for the tiles and the Models-card routes. All read-only; nothing is invented.

* Minecraft: a Server List Ping (the status handshake every game client sends): version name and the player
  COUNT only; player names are never read. Down or unreachable is reported as ``down``.
* Dirlume: a status JSON file if one is configured and exists (``dirlume_status_file``).
* Routes: which model each app is set to use, from Dirlume's own settings file (``llm.model`` when the model was
  chosen) and an optional ``routes_file`` (a JSON list of app/model/from). The page decides the route label.
"""

from __future__ import annotations

import json
import re
import socket
from pathlib import Path
from typing import Any

SPEC = re.compile(r"^[A-Za-z0-9.-]{1,64}(:[0-9]{1,5})?$")
DEFAULT_DIRLUME_SETTINGS = "~/.config/dirlume/settings.json"


def _varint(n: int) -> bytes:
    n &= 0xFFFFFFFF
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def _take_varint(buf: bytes, i: int) -> tuple[int, int]:
    n = 0
    for shift in range(0, 35, 7):
        if i >= len(buf):
            raise ValueError("short")
        b = buf[i]
        i += 1
        n |= (b & 0x7F) << shift
        if not b & 0x80:
            return n, i
    raise ValueError("varint too long")


def minecraft_status(spec: str, timeout: float = 3.0) -> dict[str, Any]:
    """``{state, version, players}`` for ``host[:port]`` (default 25565); ``{state: down}`` when it does not answer."""
    if not SPEC.match(spec):
        return {"state": "unknown"}
    host, _, port = spec.partition(":")
    portn = int(port) if port else 25565
    if not 0 < portn < 65536:
        return {"state": "unknown"}
    hb = host.encode()
    hs = b"\x00" + _varint(-1) + _varint(len(hb)) + hb + portn.to_bytes(2, "big") + _varint(1)
    try:
        with socket.create_connection((host, portn), timeout) as s:
            s.settimeout(timeout)
            s.sendall(_varint(len(hs)) + hs + b"\x01\x00")
            buf = b""
            while len(buf) < 65536:
                try:
                    ln, i = _take_varint(buf, 0)
                    if len(buf) >= i + ln:
                        break
                except ValueError:
                    pass
                chunk = s.recv(4096)
                if not chunk:
                    break
                buf += chunk
        ln, i = _take_varint(buf, 0)
        pid, i = _take_varint(buf, i)
        sl, i = _take_varint(buf, i)
        doc = json.loads(buf[i:i + sl].decode("utf-8", "replace"))
        if pid != 0 or not isinstance(doc, dict):
            return {"state": "down"}
    except (OSError, ValueError):
        return {"state": "down"}
    ver = doc.get("version")
    pl = doc.get("players")
    out: dict[str, Any] = {"state": "up"}
    if isinstance(ver, dict) and isinstance(ver.get("name"), str):
        out["version"] = re.sub(r"[^A-Za-z0-9 ._-]", "", ver["name"])[:16]
    if isinstance(pl, dict) and isinstance(pl.get("online"), int) and not isinstance(pl.get("online"), bool):
        out["players"] = max(0, pl["online"])
    return out


def _json(path: str) -> Any:
    try:
        p = Path(path).expanduser()
        if p.is_file() and p.stat().st_size < 262144:
            return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    return None


def dirlume_status(path: str) -> dict[str, Any] | None:
    """The Dirlume tile from a status file; only known keys of the right type are kept."""
    d = _json(path) if path else None
    if not isinstance(d, dict):
        return None
    out: dict[str, Any] = {}
    for k in ("state", "work_ssd"):
        if isinstance(d.get(k), str):
            out[k] = d[k][:16]
    for k in ("index_age_s", "pending", "undo_journals"):
        if isinstance(d.get(k), int) and not isinstance(d.get(k), bool):
            out[k] = max(0, d[k])
    if isinstance(d.get("plan_approved"), bool):
        out["plan_approved"] = d["plan_approved"]
    return out or None


def collect_routes(routes_file: str, dirlume_settings: str, this: str) -> list[dict[str, str]]:
    """Apps and the model each is set to use (no route is decided here)."""
    out: list[dict[str, str]] = []
    if dirlume_settings != "off":
        d = _json(dirlume_settings or DEFAULT_DIRLUME_SETTINGS)
        llm = d.get("llm") if isinstance(d, dict) else None
        chosen = isinstance(d, dict) and d.get("model_chosen") is True
        if chosen and isinstance(llm, dict) and isinstance(llm.get("model"), str) \
                and llm["model"].strip() and not llm.get("rules_only"):
            out.append({"app": "Dirlume", "model": llm["model"].strip()[:60], "from": this})
    extra = _json(routes_file) if routes_file else None
    rows = extra.get("routes") if isinstance(extra, dict) else extra
    for r in rows if isinstance(rows, list) else []:
        if isinstance(r, dict) and isinstance(r.get("model"), str) and r["model"].strip() and len(out) < 6:
            out.append({"app": str(r.get("app") or "app")[:40], "model": r["model"].strip()[:60],
                        "from": str(r.get("from") or this)[:40]})
    return out
