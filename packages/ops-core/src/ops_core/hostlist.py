"""Fleet host list: the single source of the host ids, display names, default statuses and link kinds (Stage F1).

Interface (stdlib only, so the ops-agent hot path can load it without importing jsonschema):

- Built-in defaults ship as ``ops_core/data/hosts.json`` (schema ``ops-hosts/1``).
- The host-map config may override them with ``~/.config/ops-centre/hosts.json`` (beside ``hostmap.json``), or the
  file named by ``OPS_CENTRE_HOSTS``. Same schema.
- A missing or empty config gives the built-in defaults. A malformed one is reported loudly on stderr (and by
  ``load_hosts(strict=True)``), and the built-in defaults are used so nothing that serves a page breaks.

``ops-hostmap/1`` (addresses, per-Mac ``machines``) is unchanged; this file only says which hosts exist.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA = "ops-hosts/1"
CONFIG_ENV = "OPS_CENTRE_HOSTS"
DEFAULT_CONFIG = "~/.config/ops-centre/hosts.json"
DEFAULTS_FILE = Path(__file__).resolve().parent / "data" / "hosts.json"
STATUSES = ("active", "observe-only", "removed")
LINKS = ("thunderbolt", "ethernet")
MAX_HOSTS = 16
_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")
_DISPLAY = re.compile(r"[A-Za-z0-9 ._-]{1,40}")
_KEYS = {"name", "display_name", "status", "link"}


class HostsConfigError(ValueError):
    """The host-map config is not a valid ``ops-hosts/1`` document."""


def parse_hosts(data: Any, where: str = "hosts") -> tuple[dict[str, str], ...]:
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise HostsConfigError(f"{where}: schema must be {SCHEMA}")
    if set(data) - {"schema", "hosts", "note"}:
        raise HostsConfigError(f"{where}: unknown top-level keys")
    raw = data.get("hosts")
    if not isinstance(raw, list) or not raw or len(raw) > MAX_HOSTS:
        raise HostsConfigError(f"{where}: hosts must be a list of 1 to {MAX_HOSTS} entries")
    out: list[dict[str, str]] = []
    for i, h in enumerate(raw):
        w = f"{where}.hosts[{i}]"
        if not isinstance(h, dict) or not set(h) <= _KEYS or "name" not in h:
            raise HostsConfigError(f"{w}: must be an object with name and only {', '.join(sorted(_KEYS))}")
        name = h["name"]
        if not isinstance(name, str) or not _NAME.fullmatch(name):
            raise HostsConfigError(f"{w}: name must be lower-case letters, digits or '-'")
        disp = h.get("display_name", name)
        if not isinstance(disp, str) or not _DISPLAY.fullmatch(disp):
            raise HostsConfigError(f"{w}: display_name is not valid")
        status = h.get("status", "active")
        if status not in STATUSES:
            raise HostsConfigError(f"{w}: status must be one of {', '.join(STATUSES)}")
        link = h.get("link", "thunderbolt")
        if link not in LINKS:
            raise HostsConfigError(f"{w}: link must be one of {', '.join(LINKS)}")
        out.append({"name": name, "display_name": disp, "status": status, "link": link})
    names = [h["name"] for h in out]
    if len(set(names)) != len(names):
        raise HostsConfigError(f"{where}: a host appears more than once")
    return tuple(out)


def default_hosts() -> tuple[dict[str, str], ...]:
    return parse_hosts(json.loads(DEFAULTS_FILE.read_text(encoding="utf-8")), "built-in hosts.json")


def config_path() -> Path:
    return Path(os.environ.get(CONFIG_ENV) or DEFAULT_CONFIG).expanduser()


def load_hosts(path: str | Path | None = None, strict: bool = False) -> tuple[tuple[dict[str, str], ...], str]:
    """(hosts, source). ``source`` is ``"built-in"`` or the config path. Missing or empty config: built-in defaults.
    Malformed: ``strict`` raises ``HostsConfigError``; otherwise one loud stderr line and the built-in defaults."""
    p = Path(path).expanduser() if path is not None else config_path()
    err = ""
    try:
        text = p.read_text(encoding="utf-8") if p.is_file() else ""
    except (OSError, UnicodeDecodeError) as exc:
        text, err = "", f"cannot read ({exc.__class__.__name__})"
    if not err and not text.strip():
        return default_hosts(), "built-in"
    try:
        if err:
            raise HostsConfigError(f"{p}: {err}")
        try:
            data = json.loads(text)
        except ValueError:
            raise HostsConfigError(f"{p}: not valid JSON") from None
        return parse_hosts(data, str(p)), str(p)
    except HostsConfigError as exc:
        if strict:
            raise
        sys.stderr.write(f"ops-centre: ERROR host-map config is malformed: {exc}; using the built-in hosts\n")
        return default_hosts(), "built-in"


_CACHE: tuple[dict[str, str], ...] | None = None


def hosts() -> tuple[dict[str, str], ...]:
    """The configured hosts, read once per process."""
    global _CACHE
    if _CACHE is None:
        _CACHE = load_hosts()[0]
    return _CACHE


def host_ids() -> tuple[str, ...]:
    return tuple(h["name"] for h in hosts())


def display_names() -> dict[str, str]:
    return {h["name"]: h["display_name"] for h in hosts()}


def default_statuses() -> dict[str, str]:
    """Hosts whose default status is not ``active`` (MediaServer: observe-only)."""
    return {h["name"]: h["status"] for h in hosts() if h["status"] != "active"}


def ethernet_ids() -> frozenset[str]:
    """Hosts on Ethernet with no Thunderbolt Bridge (never "undocked")."""
    return frozenset(h["name"] for h in hosts() if h["link"] == "ethernet")
