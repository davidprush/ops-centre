"""The agent side of the S12 model broker: this Mac's ``ops-models/1`` inventory, ``pick_backend()`` over it (plus an
optional fleet file), and the plans behind the Models card actions. Works with no collector, no Ops Centre and no
tunnel present (modularity): with nothing answering, the route is simply ``rules-only``.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ops_core.backend import ModelSettings, pick_backend, route_label
from ops_core.models import build_models, host_inventory, pull_check
from ops_core.scrub import scan

from . import models, probes
from .config import AgentConfig
from .sample import iso_z, load_shared

NAME_RE = re.compile(r"[A-Za-z0-9._:/-]{1,96}")


def safe_rows(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Only plain model names reach the inventory: odd or secret-like names are dropped, never echoed."""
    return [dict(r) for r in rows if NAME_RE.fullmatch(str(r.get("name", ""))) and not scan(str(r.get("name")))]


def settings() -> ModelSettings:
    return ModelSettings.from_any(load_shared().get("models") or {})


def inventory(cfg: AgentConfig, s: ModelSettings | None = None, now: float | None = None) -> dict[str, Any]:
    """This Mac's ``ops-models/1`` document (loopback reads only)."""
    s = s or settings()
    o_models: list[dict[str, Any]] = []
    l_models: list[dict[str, Any]] = []
    if s.policy == "rules-only":
        o_state = l_state = "disabled"
    else:
        o_state, o_models = models.ollama_inventory(s.ollama_url)
        l_state, l_models = models.lmstudio_inventory(s.lmstudio_url, s.lmstudio_fallback)
        sizes = {m["name"]: m["size_gb"] for m in o_models}  # LM Studio reports no sizes; unknown size is never placed
        l_models = [{**m, "size_gb": m.get("size_gb") or sizes.get(m["name"])} for m in l_models]
    ram = probes.ram_mb()
    free = total = None
    if ram is not None:
        used_mb, total_mb = ram
        free, total = round((total_mb - used_mb) / 1024, 2), round(total_mb / 1024, 2)
    return build_models(cfg.host, iso_z(time.time() if now is None else now), o_state, safe_rows(o_models), l_state,
                        safe_rows(l_models),
                        free, total, probes.swap_used_mb())


def load_fleet(path: str | None) -> list[dict[str, Any]]:
    """``ops-models/1`` documents of other Macs from a file (a list, or ``{"hosts": [...]}``); missing is empty."""
    if not path or not Path(path).expanduser().is_file():
        return []
    data = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    hosts = data.get("hosts") if isinstance(data, dict) else data
    return [h for h in hosts or [] if isinstance(h, dict) and h.get("schema") == "ops-models/1"]


def route(model: str, local_doc: Mapping[str, Any] | None, fleet_docs: Sequence[Mapping[str, Any]] = (),
          s: ModelSettings | None = None) -> dict[str, Any]:
    d = pick_backend(model, s or settings(), host_inventory(local_doc) if local_doc else None,
                     [host_inventory(f) for f in fleet_docs])
    out = asdict(d)
    out["label"] = route_label(d)
    return out


def pull_plan(model: str, size_gb: float | None, doc: Mapping[str, Any], s: ModelSettings | None = None
              ) -> dict[str, Any]:
    check = pull_check(doc, size_gb, s or settings())
    host = str(doc.get("host"))
    return {"action": "pull", "model": model, "host": host, "check": check,
            "approval": models.approval_phrase(model, host) if check["ok"] else None,
            "status": "ready for typed approval" if check["ok"] else "refused"}
