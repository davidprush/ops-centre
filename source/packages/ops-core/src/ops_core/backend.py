"""``pick_backend()``: a pure decision over a settings object and a model inventory (Spec 2.1 §5.11, S2 Defaults 5-6,
S12 model broker).

No I/O: nothing here opens a socket, starts a tunnel or calls Ollama, LM Studio or any API. Grok Bot and the xAI
API are never inference backends. LM Studio being absent is never an error, a warning or an exception.

0.2.0 (S12): every decision names its ``route`` (``local-ollama``, ``alphapro-tunnel``, ``remote-tunnel``,
``lmstudio-local``, ``lmstudio-remote``, ``rules-only``) and, for a remote host, the loopback ``target_port`` an
SSH local-forward must reach (11434 or 1234). Swap safety: a host is refused when its free RAM is below the model
size plus 4 GB, when its swap guard is ``stop``, or when its measured swap exceeds ``swap_guard_mb`` (default 0 MB).
All 0.1.x calls keep their exact results.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from .swaplimits import MODEL_GUARD_MB

BACKENDS: tuple[str, ...] = ("ollama", "lmstudio", "rules-only")
POLICIES: tuple[str, ...] = ("ollama-first", "rules-only")
ROUTES: tuple[str, ...] = ("local-ollama", "alphapro-tunnel", "remote-tunnel", "lmstudio-local", "lmstudio-remote",
                           "rules-only")
HEADROOM_GB = 4.0
LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")
OLLAMA_PORT = 11434
LMSTUDIO_PORT = 1234
MODEL_PORTS: tuple[int, ...] = (OLLAMA_PORT, LMSTUDIO_PORT)
HEAVY_HOST = "alphapro"


@dataclass(frozen=True)
class ModelSettings:
    policy: str = "ollama-first"
    lmstudio_fallback: bool = True
    ollama_url: str = "http://127.0.0.1:11434"
    lmstudio_url: str = "http://127.0.0.1:1234"
    swap_guard_mb: float = MODEL_GUARD_MB  # the model load guard (0.11.2: from ops_core.swaplimits; 300 MB)

    def __post_init__(self) -> None:
        if self.policy not in POLICIES:
            raise ValueError(f"policy must be one of {', '.join(POLICIES)}")
        for name in ("ollama_url", "lmstudio_url"):
            url = getattr(self, name)
            parts = urlsplit(url)
            if parts.scheme != "http" or parts.hostname not in LOOPBACK_HOSTS or parts.query:
                raise ValueError(f"{name} must be a loopback http URL without a query string")
        if not isinstance(self.lmstudio_fallback, bool):
            raise ValueError("lmstudio_fallback must be true or false")
        g = self.swap_guard_mb
        if isinstance(g, bool) or not isinstance(g, (int, float)) or g < 0:
            raise ValueError("swap_guard_mb must be a number >= 0")

    @classmethod
    def from_any(cls, value: ModelSettings | Mapping[str, Any] | None) -> ModelSettings:
        if value is None:
            return cls()
        if isinstance(value, ModelSettings):
            return value
        models = value.get("models", value)
        keys = {"policy", "lmstudio_fallback", "ollama_url", "lmstudio_url", "swap_guard_mb"}
        return cls(**{k: v for k, v in dict(models).items() if k in keys})


@dataclass(frozen=True)
class Backend:
    """One model server on one host: its state and its models (name -> size in GB)."""

    state: str = "not-installed"
    models: Mapping[str, float] = field(default_factory=dict)
    loaded: tuple[str, ...] = ()


@dataclass(frozen=True)
class HostInventory:
    host: str
    ollama: Backend = field(default_factory=Backend)
    lmstudio: Backend = field(default_factory=Backend)
    ram_free_gb: float | None = None
    swap_guard: str = "ok"
    swap_used_mb: float | None = None  # measured swap; compared with ModelSettings.swap_guard_mb when known


@dataclass(frozen=True)
class Placement:
    """The swap-safety verdict for putting a model of ``size_gb`` on one host."""

    ok: bool
    reason: str
    need_gb: float | None = None


@dataclass(frozen=True)
class Decision:
    backend: str  # "ollama" | "lmstudio" | "rules-only"
    host: str | None = None
    model: str | None = None
    url: str | None = None  # loopback URL when the backend is local; None for a remote host (tunnel URL is runtime)
    local: bool = False
    reason: str = ""
    warnings: tuple[str, ...] = ()
    considered: tuple[str, ...] = ()
    route: str = "rules-only"
    target_port: int | None = None  # remote only: the 127.0.0.1 port on the target an ``ops-models`` tunnel reaches


def placement(size_gb: float | None, ram_free_gb: float | None, swap_used_mb: float | None = None,
              swap_guard_mb: float = 0.0, swap_guard: str = "ok") -> Placement:
    """Swap safety (§5.11): refuse when ``free_ram < size + 4 GB``, when the swap guard is ``stop`` or when measured
    swap is above ``swap_guard_mb``. Unknown size or free RAM is refused (never guessed)."""
    if swap_guard == "stop":
        return Placement(False, "refused, swap guard stop")
    if swap_used_mb is not None and swap_used_mb > swap_guard_mb:
        return Placement(False, f"refused, swap {swap_used_mb:g} MB over guard {swap_guard_mb:g} MB")
    if size_gb is None:
        return Placement(False, "refused, model size unknown")
    need = round(float(size_gb) + HEADROOM_GB, 2)
    if ram_free_gb is None:
        return Placement(False, "refused, free RAM unknown", need)
    if ram_free_gb < need:
        return Placement(False, f"refused, free RAM {ram_free_gb:g} GB < model {size_gb:g} GB + {HEADROOM_GB:g} GB",
                         need)
    return Placement(True, f"fits: free RAM {ram_free_gb:g} GB >= model {size_gb:g} GB + {HEADROOM_GB:g} GB", need)


def _model_size(backend: Backend, model: str) -> float | None:
    for name in (model, f"{model}:latest"):
        if name in backend.models:
            return float(backend.models[name])
    if model.endswith(":latest") and model[: -len(":latest")] in backend.models:
        return float(backend.models[model[: -len(":latest")]])
    return None


def _fits(h: HostInventory, kind: str, model: str, s: ModelSettings) -> tuple[bool, str]:
    backend = h.ollama if kind == "ollama" else h.lmstudio
    if backend.state != "answering":
        return False, f"{h.host} {kind}: {backend.state}"
    size = _model_size(backend, model)
    if size is None:
        return False, f"{h.host} {kind}: model not present"
    p = placement(size, h.ram_free_gb, h.swap_used_mb, s.swap_guard_mb, h.swap_guard)
    if not p.ok:
        return False, f"{h.host} {kind}: {p.reason}"
    return True, f"{h.host} {kind}: has the model with RAM headroom"


def _remote_order(local: HostInventory | None, fleet: Sequence[HostInventory]) -> list[HostInventory]:
    local_id = local.host if local else None
    others = [h for h in fleet if h.host != local_id]
    first = [h for h in others if h.host == HEAVY_HOST]
    rest = sorted((h for h in others if h.host != HEAVY_HOST), key=lambda h: h.host)
    return first + rest


def _route(kind: str, host: str, is_local: bool) -> str:
    if kind == "lmstudio":
        return "lmstudio-local" if is_local else "lmstudio-remote"
    if is_local:
        return "local-ollama"
    return "alphapro-tunnel" if host == HEAVY_HOST else "remote-tunnel"


def pick_backend(
    model: str,
    settings: ModelSettings | Mapping[str, Any] | None = None,
    local: HostInventory | None = None,
    fleet: Sequence[HostInventory] | None = None,
) -> Decision:
    """Where to run ``model``.

    Order: local Ollama -> Ollama on ``alphapro`` -> another host's Ollama -> LM Studio local, then remote (only when
    ``lmstudio_fallback`` is on, silently) -> ``rules-only``. A host is refused when its free RAM is below the model
    size plus 4 GB, its swap guard is ``stop`` or its measured swap is over ``swap_guard_mb``; a ``warn`` swap guard
    is allowed and named in the reason."""
    s = ModelSettings.from_any(settings)
    if s.policy == "rules-only":
        return Decision("rules-only", reason="policy is rules-only")
    remotes = _remote_order(local, fleet or ())
    considered: list[str] = []
    kinds = [("ollama", s.ollama_url, OLLAMA_PORT)]
    if s.lmstudio_fallback:
        kinds.append(("lmstudio", s.lmstudio_url, LMSTUDIO_PORT))
    for kind, url, port in kinds:
        for h in ([local] if local else []) + remotes:
            ok, why = _fits(h, kind, model, s)
            if ok:
                is_local = h is local
                warns = (f"{h.host} swap guard warn",) if h.swap_guard == "warn" else ()
                reason = f"{kind} on {h.host}" + (" (local)" if is_local else "") + (
                    "; swap guard warn" if warns else "")
                return Decision(kind, h.host, model, url if is_local else None, is_local, reason, warns,
                                tuple(considered), _route(kind, h.host, is_local), None if is_local else port)
            if kind == "ollama" or not why.endswith(("not-installed", "disabled", "absent")):
                considered.append(why)  # LM Studio absent is silent: not even listed
    return Decision("rules-only", reason="no backend has the model with headroom", considered=tuple(considered))


def route_label(d: Decision) -> str:
    """Short words for the Models card: ``Local Ollama``, ``AlphaPro via tunnel``, ``LM Studio fallback`` ..."""
    host = (d.host or "").replace("alphapro", "AlphaPro").replace("airhub", "AirHub").replace(
        "airclient", "AirClient").replace("botmachine", "BotMachine")
    return {"local-ollama": "Local Ollama", "alphapro-tunnel": "AlphaPro via tunnel",
            "remote-tunnel": f"{host} via tunnel", "lmstudio-local": "LM Studio fallback (local)",
            "lmstudio-remote": f"LM Studio fallback ({host})"}.get(d.route, "Rules-only")
