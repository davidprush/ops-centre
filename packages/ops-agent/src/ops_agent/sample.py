"""``ops-machine/1`` samples (Spec 2.1 §5.4) and the memory-only ring the agent keeps between collector visits.

Numbers and states only. Temperature is ``unknown`` (it cannot be read without root on these Macs and is never
invented). Work / Models are mount states from configured paths, never contents. Addresses come from config only.

0.1.1: the probes run in parallel threads, slow-changing readings (power, models, disks, theme hashes) are reused for
``fastpath.SLOW_TTL_S``, and the result is checked with ``fastpath.fast_errors`` (no jsonschema, no ``ops_core``
import unless a ``shared.json`` exists).
"""

from __future__ import annotations

import copy
import os
import threading
import time
from collections import deque
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import fastpath, probes
from .config import AgentConfig

RING_SECONDS = 600
SAMPLE_EVERY_S = 5
SHARED_PATH = "~/.config/ops-centre/shared.json"
# Same values as ops_core.shared.DEFAULTS["models"] (a test keeps them equal).
DEFAULT_MODELS: dict[str, Any] = {
    "policy": "ollama-first",
    "lmstudio_fallback": True,
    "ollama_url": "http://127.0.0.1:11434",
    "lmstudio_url": "http://127.0.0.1:1234",
}
_SLOW_MEMO: dict[str, Any] = {}


def iso_z(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def load_shared() -> dict[str, Any]:
    """Built-in defaults when there is no ``shared.json`` (the fast case); otherwise ops-core's validated loader."""
    if not Path(SHARED_PATH).expanduser().is_file():
        return {"models": copy.deepcopy(DEFAULT_MODELS)}
    from ops_core.shared import load_shared as core_load

    try:
        return core_load()
    except Exception:  # refused (secret-like) or invalid shared settings: never fatal, never echoed
        return {"models": copy.deepcopy(DEFAULT_MODELS)}


def thunderbolt_link(cfg: AgentConfig, names: set[str]) -> str:
    """0.11.4 (Ops Centre 0.14.1): live evidence decides (probes.bridge_link: an active bridge0 member port, and a
    bridge neighbour answering when one is known). Before, a bridge interface merely EXISTING read as up, and
    bridge0 exists with the cable out. This is the ``auto`` mode every install uses; the explicit ``docked`` /
    ``undocked`` overrides still force up / down, as in 0.14.0."""
    if cfg.link == "docked":
        return "up"
    if cfg.link == "undocked":
        return "down"
    if not any(n.startswith("bridge") for n in names):
        return "down"
    return probes.bridge_link()


def tb_address(cfg: AgentConfig, names: set[str], link: str | None = None) -> str | None:
    """The configured Thunderbolt address, else this Mac's own bridge0 address, and (0.11.4) only while the live
    link is up: a dead bridge reports no address."""
    if (link or thunderbolt_link(cfg, names)) != "up":
        return None
    return cfg.thunderbolt_address or probes.bridge_address()


def _parallel(jobs: dict[str, Callable[[], Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}

    def one(name: str, fn: Callable[[], Any]) -> None:
        try:
            out[name] = fn()
        except Exception:  # a probe never takes the sample down
            out[name] = None

    threads = [threading.Thread(target=one, args=(k, f), daemon=True) for k, f in jobs.items()]
    for th in threads:
        th.start()
    for th in threads:
        th.join(probes.CMD_TIMEOUT_S + 1.0)
    return out


def _slow_key(cfg: AgentConfig, models: Any) -> str:
    return repr((cfg.disks, cfg.theme_dir, sorted((models or {}).items())))


def _slow_cached(key: str, t: float) -> dict[str, Any] | None:
    memo = _SLOW_MEMO.get("v")
    if isinstance(memo, dict) and memo.get("key") == key and 0 <= t - float(memo.get("t", 0)) <= fastpath.SLOW_TTL_S:
        return memo
    d = fastpath.cache_dir()
    disk = fastpath.read_fresh(d / fastpath.SLOW_FILE, fastpath.SLOW_TTL_S, t) if d else None
    if disk is None or disk.get("key") != key:
        return None
    shapes = {"power": dict, "models": dict, "disks": list, "theme": dict}
    return disk if all(isinstance(disk.get(k), tp) for k, tp in shapes.items()) else None


def collect(cfg: AgentConfig, shared: dict[str, Any] | None = None, now: float | None = None,
            persist_slow: bool = False, sampler: bool = False) -> dict[str, Any]:
    """One sample. Never raises for an unreadable value; the result always validates as ``ops-machine/1``."""
    t = time.time() if now is None else now
    shared = shared if shared is not None else load_shared()
    models_cfg = shared.get("models", {})
    key = _slow_key(cfg, models_cfg)
    slow = _slow_cached(key, t)
    jobs: dict[str, Callable[[], Any]] = {
        "cpu": probes.cpu_pct_sampler if sampler else probes.cpu_pct, "ram": probes.ram_mb, "swap": probes.swap_used_mb,
        "uptime": lambda: probes.uptime_s(t),
    }
    if slow is None:
        jobs.update({"power": probes.power, "models": lambda: probes.model_states(models_cfg),
                     "disks": lambda: probes.disks(cfg.disks), "theme": lambda: probes.theme_hashes(cfg.theme_dir)})
    r = _parallel(jobs)
    if slow is None:
        slow = {"key": key, "t": t,
                "power": r.get("power") or {"source": "unknown", "battery_pct": None},
                "models": r.get("models") or {"ollama": "not-answering", "lmstudio": "not-answering"},
                "disks": r.get("disks") or [], "theme": r.get("theme") or {}}
        _SLOW_MEMO["v"] = slow
        if persist_slow:
            d = fastpath.cache_dir(create=True)
            if d is not None:
                fastpath.write_private(d / fastpath.SLOW_FILE, slow)
    names = probes.interfaces()
    tbl = thunderbolt_link(cfg, names)  # 0.11.4: one live probe per sample
    ram = r.get("ram")
    load = [0.0, 0.0, 0.0]
    try:
        load = [round(x, 2) for x in os.getloadavg()]
    except OSError:
        pass
    wpath = probes.volume_path("Work", cfg.work_volume)
    mpath = probes.volume_path("Models", cfg.models_volume)
    disks = copy.deepcopy(slow["disks"])
    have = {str(d.get("volume")) for d in disks if isinstance(d, dict)}
    for row in probes.volume_disks({"Work": wpath, "Models": mpath}):
        if row["volume"] not in have and len(disks) < 16:
            disks.append(row)
    sample: dict[str, Any] = {
        "schema": "ops-machine/1",
        "host": cfg.host,
        "sampled_at": iso_z(t),
        "cpu_pct": r.get("cpu") or 0.0,
        "load": load,
        "ram": {"used_mb": ram[0], "total_mb": ram[1]} if ram else {"used_mb": 0, "total_mb": 1},
        "swap_used_mb": r.get("swap") or 0.0,
        "temperature": {"state": "unknown"},
        "disks": disks,
        "volumes": {"work": probes.volume_state(wpath), "models": probes.volume_state(mpath)},
        "uptime_s": r.get("uptime") or 0,
        "power": dict(slow["power"]),
        "network": {
            "lan": {"address": cfg.lan_address, "link": "up" if any(n.startswith("en") for n in names) else "unknown"},
            "thunderbolt": {"address": tb_address(cfg, names, tbl), "link": tbl},
        },
        "models": dict(slow["models"]),
        "apps": {k: str(v["version"]) for k, v in cfg.apps.items() if v.get("version")},
        "theme_hashes": dict(slow["theme"]),
    }
    if fastpath.fast_errors(sample):  # a probe produced something odd: fall back to the safe, still-truthful minimum
        sample["apps"], sample["theme_hashes"], sample["disks"] = {}, {}, []
    return sample


class Ring:
    """The last ``RING_SECONDS`` of samples in memory (the only file is the private latest-sample cache)."""

    def __init__(self, seconds: int = RING_SECONDS, every: int = SAMPLE_EVERY_S) -> None:
        self.items: deque[dict[str, Any]] = deque(maxlen=max(1, seconds // every))

    def add(self, sample: dict[str, Any]) -> None:
        self.items.append(sample)

    def latest(self) -> dict[str, Any] | None:
        return self.items[-1] if self.items else None

    def __len__(self) -> int:
        return len(self.items)
