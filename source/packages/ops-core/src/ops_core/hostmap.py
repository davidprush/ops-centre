"""Host map, schema ``ops-hostmap/1`` (the ``fleet.json`` ``machines`` list, Spec 2.1 §5.6(e)).

``load_hostmap(path)`` reads a file the user (or a later stage) provides. A missing file gives the built-in
names-only defaults: host ids, display names and statuses, with every address ``None``.
"""

from __future__ import annotations

import ipaddress
import json
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .constants import HOSTS
from .scrub import SecretFound, scan_obj
from .validate import ValidationFailed, schema_errors

SCHEMA = "ops-hostmap/1"
DISPLAY = {"airhub": "AirHub", "alphapro": "AlphaPro", "airclient": "AirClient", "botmachine": "BotMachine",
           "mediaserver": "MediaServer"}
DEFAULT_STATUS = {"mediaserver": "observe-only"}  # Spec 2.1 decision 17: MediaServer is observe-only


def default_hostmap() -> dict[str, Any]:
    """Names-only defaults: no addresses, no aliases beyond the host id."""
    return {
        "schema": SCHEMA,
        "machines": [
            {"name": h, "display_name": DISPLAY[h], "model": None, "lan_address": None, "local_name": None,
             "thunderbolt_address": None, "link": "unknown", "ssh_alias": h, "status": DEFAULT_STATUS.get(h, "active")}
            for h in HOSTS
        ],
    }


def hostmap_errors(data: Any) -> list[str]:
    out = schema_errors(SCHEMA, data)
    if isinstance(data, dict) and isinstance(data.get("machines"), list):
        names = [m.get("name") for m in data["machines"] if isinstance(m, dict)]
        if len(names) != len(set(names)):
            out.append("machines: a host appears more than once")
    return sorted(set(out))


def parse_hostmap(data: Any) -> dict[str, Any]:
    f = scan_obj(data)
    if f:
        raise SecretFound(f, "host map")
    errs = hostmap_errors(data)
    if errs:
        raise ValidationFailed(SCHEMA, errs)
    result: dict[str, Any] = data
    return result


def load_hostmap(path: str | Path | None, missing: str = "defaults") -> dict[str, Any]:
    """The host map at ``path``. When the file is missing: ``missing="defaults"`` (names-only) or ``"empty"``."""
    if path is None or not Path(path).expanduser().is_file():
        return default_hostmap() if missing == "defaults" else {"schema": SCHEMA, "machines": []}
    try:
        data = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    except ValueError:
        raise ValidationFailed(SCHEMA, ["(top): not valid JSON"]) from None
    if isinstance(data, dict) and "machines" in data and "schema" not in data:
        data = {"schema": SCHEMA, "machines": data["machines"]}  # a fleet.json: take its machines list
    return parse_hostmap(data)


# ---- private-address detection (for shipped samples, fixtures and package sources) --------------------------------
# Built from integers so this source holds no address literals (the shipped-source scan stays clean).
def _v4(a: int, b: int, c: int, bits: int) -> ipaddress.IPv4Network:
    return ipaddress.IPv4Network(((a << 24) | (b << 16) | (c << 8), bits))


def _v6(head: int, bits: int) -> ipaddress.IPv6Network:
    return ipaddress.IPv6Network((head << 112, bits))


DOC_NETS = (_v4(192, 0, 2, 24), _v4(198, 51, 100, 24), _v4(203, 0, 113, 24),
            ipaddress.IPv6Network((0x20010DB8 << 96, 32)))
PRIVATE_NETS = (_v4(10, 0, 0, 8), _v4(172, 16, 0, 12), _v4(192, 168, 0, 16), _v4(100, 64, 0, 10), _v4(169, 254, 0, 16),
                _v6(0xFC00, 7), _v6(0xFE80, 10))
_V4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
_V6 = re.compile(r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?![0-9A-Fa-f:])")


def private_addresses(texts: Iterable[str]) -> list[str]:
    """Private / LAN / tailnet addresses found in ``texts`` (documentation ranges and loopback are allowed)."""
    found = []
    for text in texts:
        for m in list(_V4.findall(text)) + list(_V6.findall(text)):
            try:
                ip = ipaddress.ip_address(m)
            except ValueError:
                continue
            if any(ip in n for n in DOC_NETS if n.version == ip.version):
                continue
            if any(ip in n for n in PRIVATE_NETS if n.version == ip.version):
                found.append(m)
    return sorted(set(found))
