"""The read-only fleet layout: which machines get a card, their model line, roles, drives and real cabling.

The shipped ``data/layout.json`` follows Spec 2.1 section 5.7 (today's placement). Thunderbolt pairs are the real
cabling: AlphaPro to AirHub and AlphaPro to AirClient; there is no direct AirHub to AirClient Thunderbolt link.
Addresses are never stored here; they come from the host map at run time.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCHEMA = "ops-web-layout/1"
ROLE_CLASSES = ("service", "pinned-hardware", "pinned-policy", "client", "capability", "label")
LINKS = ("thunderbolt", "ethernet", "wifi")
# Class glyphs (Spec 2.1 section 6.2): one shape per class, shown before the role name.
CLASS_GLYPHS = {
    "service": "\u25cf",  # filled circle
    "pinned-hardware": "\u25a0",  # filled square
    "pinned-policy": "\u25c6",  # filled diamond
    "client": "\u25b2",  # triangle
    "capability": "\u25c7",  # open diamond
    "label": "\u25cb",  # open circle
}


class LayoutError(ValueError):
    """The layout file is not a valid ``ops-web-layout/1`` document."""


@dataclass(frozen=True)
class Role:
    name: str
    cls: str

    @property
    def pinned(self) -> bool:
        return self.cls.startswith("pinned-")

    @property
    def glyph(self) -> str:
        return CLASS_GLYPHS[self.cls]


@dataclass(frozen=True)
class Drive:
    name: str
    volume: str
    kind: str = "SSD"


@dataclass(frozen=True)
class Machine:
    id: str
    name: str
    glyph: str
    model: str
    link: str
    observe_only: bool
    roles: tuple[Role, ...] = ()
    drives: tuple[Drive, ...] = ()


@dataclass(frozen=True)
class Layout:
    machines: tuple[Machine, ...]
    thunderbolt: tuple[tuple[str, str], ...] = ()
    lan: tuple[str, ...] = ()
    source: str = "built-in"
    ids: tuple[str, ...] = field(default=())

    def index(self, machine_id: str) -> int:
        return self.ids.index(machine_id)

    def tb_peers(self, machine_id: str) -> list[str]:
        return [b if a == machine_id else a for a, b in self.thunderbolt if machine_id in (a, b)]


def _str(obj: dict[str, Any], key: str, where: str) -> str:
    v = obj.get(key)
    if not isinstance(v, str) or not v.strip():
        raise LayoutError(f"{where}: {key} must be a non-empty string")
    return v


def parse(data: Any, source: str = "built-in") -> Layout:
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise LayoutError(f"layout: schema must be {SCHEMA}")
    raw = data.get("machines")
    if not isinstance(raw, list) or not raw:
        raise LayoutError("layout: machines must be a non-empty list")
    # F1: name, link, observe_only and the LAN row come from the host-map config when omitted in layout.json
    from ops_core.hostlist import hosts as fleet_hosts
    host_by = {h["name"]: h for h in fleet_hosts()}
    machines: list[Machine] = []
    for i, m in enumerate(raw):
        where = f"layout.machines[{i}]"
        if not isinstance(m, dict):
            raise LayoutError(f"{where}: must be an object")
        mid = _str(m, "id", where)
        hcfg = host_by.get(mid)
        if "link" in m:
            link = _str(m, "link", where)
        elif hcfg is not None:
            link = "ethernet" if hcfg["link"] == "ethernet" else "thunderbolt"
        else:
            raise LayoutError(f"{where}: link is required when the host is not in the host-map config")
        if link not in LINKS:
            raise LayoutError(f"{where}: link must be one of {', '.join(LINKS)}")
        if "name" in m:
            name = _str(m, "name", where)
        elif hcfg is not None:
            name = hcfg["display_name"]
        else:
            raise LayoutError(f"{where}: name is required when the host is not in the host-map config")
        if "observe_only" in m:
            observe = bool(m.get("observe_only"))
        elif hcfg is not None:
            observe = hcfg["status"] == "observe-only"
        else:
            observe = False
        roles = []
        for j, r in enumerate(m.get("roles") or []):
            if not isinstance(r, dict) or r.get("class") not in ROLE_CLASSES:
                raise LayoutError(f"{where}.roles[{j}]: class must be one of {', '.join(ROLE_CLASSES)}")
            roles.append(Role(_str(r, "name", f"{where}.roles[{j}]"), str(r["class"])))
        drives = []
        for j, d in enumerate(m.get("drives") or []):
            if not isinstance(d, dict):
                raise LayoutError(f"{where}.drives[{j}]: must be an object")
            drives.append(Drive(_str(d, "name", f"{where}.drives[{j}]"), _str(d, "volume", f"{where}.drives[{j}]"),
                                str(d.get("kind") or "SSD")[:6].upper()))
        machines.append(Machine(id=mid, name=name, glyph=_str(m, "glyph", where)[:2],
                                model=str(m.get("model") or ""), link=link, observe_only=observe,
                                roles=tuple(roles), drives=tuple(drives)))
    ids = tuple(m.id for m in machines)
    if len(set(ids)) != len(ids):
        raise LayoutError("layout: machine ids must be unique")
    pairs: list[tuple[str, str]] = []
    for p in data.get("thunderbolt") or []:
        if not (isinstance(p, list) and len(p) == 2 and all(x in ids for x in p) and p[0] != p[1]):
            raise LayoutError("layout: thunderbolt entries must be pairs of two different machine ids")
        pairs.append((str(p[0]), str(p[1])))
    if "lan" in data:
        lan = tuple(str(x) for x in data.get("lan") or [] if x in ids)
    else:
        lan = tuple(h["name"] for h in fleet_hosts() if h["link"] == "ethernet" and h["name"] in ids)
    return Layout(machines=tuple(machines), thunderbolt=tuple(pairs), lan=lan, source=source, ids=ids)


def default_layout() -> Layout:
    from importlib.resources import files

    text = (files(__package__) / "data" / "layout.json").read_text(encoding="utf-8")
    return parse(json.loads(text))


def load_layout(path: str | Path | None = None) -> Layout:
    """The layout at ``path`` (an ``ops-web-layout/1`` JSON file) or the shipped default."""
    if path is None:
        return default_layout()
    p = Path(path).expanduser()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise LayoutError(f"layout: cannot read {p.name}: {exc.__class__.__name__}") from exc
    return parse(data, source=p.name)
