"""S12 fake model inventory (``ops-models-fleet/1``) for the ops-web tests and the Models card demo.

Four Macs, invented numbers, placeholder names only; no real machine is read or contacted. LM Studio is absent on
three Macs (the normal case) and up on AlphaPro (sizes filled in by the agent from
the same model in Ollama, or given). ``llama3.3:70b`` is in the pull catalogue but fits nowhere, which is
the oversize-refusal case.
"""

from __future__ import annotations

import copy
from typing import Any

NOW = "2026-11-26T01:43:00Z"


def _host(host: str, ollama: str, models: list[tuple[str, float, bool]], lmstudio: str, free: float, total: float,
          swap: float = 0.0, lm_models: tuple[tuple[str, float], ...] = ()) -> dict[str, Any]:
    return {"schema": "ops-models/1", "host": host, "generated_at": NOW,
            "ollama": {"state": ollama, "models": [{"name": n, "size_gb": s, "loaded": ld} for n, s, ld in models]},
            "lmstudio": {"state": lmstudio, "models": [{"name": n, "size_gb": s} for n, s in lm_models]},
            "ram": {"free_gb": free, "total_gb": total}, "swap_used_mb": swap}


DEMO: dict[str, Any] = {
    "schema": "ops-models-fleet/1", "updated_at": NOW, "this_mac": "airhub", "lmstudio_fallback": True,
    "swap_guard_mb": 0,
    "hosts": [
        _host("airhub", "up", [("qwen3:8b", 5.2, True), ("llama3.2:3b", 2.0, False)], "absent", 14.5, 24.0),
        _host("alphapro", "up", [("qwen3:8b", 5.2, False), ("qwen3:30b", 18.6, True), ("gemma3:12b", 8.1, False)],
              "up", 23.0, 24.0, lm_models=(("qwen3:8b", 5.2), ("phi-4", 9.1))),
        _host("airclient", "up", [("llama3.2:3b", 2.0, False)], "absent", 9.5, 24.0),
        _host("botmachine", "down", [], "absent", 10.2, 16.0),
    ],
    "catalog": [{"name": "llama3.3:70b", "size_gb": 42.5}, {"name": "gemma3:12b", "size_gb": 8.1}],
    "routes": [
        {"app": "nuzehub", "model": "qwen3:8b", "from": "airhub"},
        {"app": "second-brain", "model": "qwen3:30b", "from": "airhub"},
        {"app": "nuzehub-tui", "model": "phi-4", "from": "airclient"},
        {"app": "batch-summaries", "model": "llama3.3:70b", "from": "airhub"},
    ],
}


def fleet_models(variant: str = "demo") -> dict[str, Any]:
    """``demo`` (above); ``busy`` (eight models on every Mac, the payload worst case); ``swap`` (AirClient swapping)."""
    d = copy.deepcopy(DEMO)
    if variant == "busy":
        names = [f"model-{i}:{s}b" for i, s in enumerate((3, 7, 8, 12, 14, 27, 30, 32))]
        for h in d["hosts"]:
            h["ollama"]["state"] = "up"
            h["ollama"]["models"] = [{"name": n, "size_gb": 2.0 + i, "loaded": i % 3 == 0} for i, n in enumerate(names)]
        d["routes"] = [{"app": f"sample-app-{i}", "model": names[i], "from": "airhub"} for i in range(6)]
    elif variant == "swap":
        d["hosts"][2]["swap_used_mb"] = 300.0
    return d
