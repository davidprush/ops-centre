"""``ops-models/1``: one host's model inventory (S12, Spec 2.1 §5.11 / §6.10), and its bridge to ``pick_backend()``.

Ollama is ``up`` / ``down`` / ``disabled`` with its models (name, size in GB, loaded or not) from the loopback
``/api/tags`` and ``/api/ps``. LM Studio is ``up`` / ``down`` / ``absent`` / ``disabled``; **absent is a normal,
non-error state** (the Models card shows a muted dash). Free RAM, total RAM and measured swap feed the swap-safety
rule. Pure data: nothing here opens a socket.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from .backend import Backend, HostInventory, ModelSettings, placement
from .validate import ValidationFailed, schema_errors, secret_errors

OLLAMA_STATES: tuple[str, ...] = ("up", "down", "disabled")
LMSTUDIO_STATES: tuple[str, ...] = ("up", "down", "absent", "disabled")
_TO_BACKEND = {"up": "answering", "down": "not-answering", "absent": "not-installed", "disabled": "disabled"}
MAX_MODELS = 64


def _num(v: Any) -> float | None:
    return round(float(v), 2) if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 else None


def build_models(host: str, generated_at: str, ollama_state: str, ollama_models: Iterable[Mapping[str, Any]] = (),
                 lmstudio_state: str = "absent", lmstudio_models: Iterable[Mapping[str, Any]] = (),
                 ram_free_gb: float | None = None, ram_total_gb: float | None = None,
                 swap_used_mb: float | None = None) -> dict[str, Any]:
    """A valid ``ops-models/1`` document (raises ``ValidationFailed`` otherwise)."""
    def rows(items: Iterable[Mapping[str, Any]], with_loaded: bool) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for m in list(items)[:MAX_MODELS]:
            row: dict[str, Any] = {"name": str(m.get("name", ""))[:96], "size_gb": _num(m.get("size_gb"))}
            if with_loaded:
                row["loaded"] = bool(m.get("loaded", False))
            out.append(row)
        return out

    doc: dict[str, Any] = {
        "schema": "ops-models/1", "host": host, "generated_at": generated_at,
        "ollama": {"state": ollama_state, "models": rows(ollama_models, True) if ollama_state == "up" else []},
        "lmstudio": {"state": lmstudio_state, "models": rows(lmstudio_models, False) if lmstudio_state == "up" else []},
        "ram": {"free_gb": _num(ram_free_gb), "total_gb": _num(ram_total_gb)},
        "swap_used_mb": _num(swap_used_mb),
    }
    errs = models_errors(doc)
    if errs:
        raise ValidationFailed("ops-models/1", errs)
    return doc


def models_errors(doc: Any) -> list[str]:
    return sorted(set(schema_errors("ops-models/1", doc) + secret_errors(doc)))


def host_inventory(doc: Mapping[str, Any]) -> HostInventory:
    """The ``pick_backend()`` view of one ``ops-models/1`` document."""
    def backend(part: Any) -> Backend:
        part = part if isinstance(part, Mapping) else {}
        state = _TO_BACKEND.get(str(part.get("state")), "not-installed")
        models = {str(m["name"]): float(m["size_gb"]) for m in part.get("models") or []
                  if isinstance(m, Mapping) and isinstance(m.get("size_gb"), (int, float))}
        loaded = tuple(str(m["name"]) for m in part.get("models") or [] if isinstance(m, Mapping) and m.get("loaded"))
        return Backend(state, models, loaded)

    ram = doc.get("ram") if isinstance(doc.get("ram"), Mapping) else {}
    free = ram.get("free_gb") if isinstance(ram, Mapping) else None
    swap = doc.get("swap_used_mb")
    return HostInventory(str(doc.get("host")), backend(doc.get("ollama")), backend(doc.get("lmstudio")),
                         float(free) if isinstance(free, (int, float)) else None, "ok",
                         float(swap) if isinstance(swap, (int, float)) else None)


def pull_check(doc: Mapping[str, Any], size_gb: float | None,
               settings: ModelSettings | Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The size / RAM / swap check a "Pull model" plan shows before any typed approval."""
    s = ModelSettings.from_any(settings)
    inv = host_inventory(doc)
    p = placement(size_gb, inv.ram_free_gb, inv.swap_used_mb, s.swap_guard_mb)
    return {"ok": p.ok, "reason": p.reason, "need_gb": p.need_gb, "free_gb": inv.ram_free_gb,
            "swap_used_mb": inv.swap_used_mb, "swap_guard_mb": s.swap_guard_mb, "size_gb": size_gb}
