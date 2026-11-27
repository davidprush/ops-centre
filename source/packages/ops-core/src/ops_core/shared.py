"""Shared settings, schema ``ops-shared/1``: optional ``~/.config/ops-centre/shared.json``.

Missing file -> built-in defaults. Apps read only the keys they do not set themselves (``effective``). No secrets are
ever stored here: a file with anything secret-like is refused (``SecretFound``, counts only) and never logged raw.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .scrub import SecretFound, scan, scan_obj
from .validate import ValidationFailed, schema_errors

SCHEMA = "ops-shared/1"
DEFAULT_PATH = "~/.config/ops-centre/shared.json"
DEFAULTS: dict[str, Any] = {
    "schema": SCHEMA,
    "theme": "huddy",
    "models": {
        "policy": "ollama-first",
        "lmstudio_fallback": True,
        "ollama_url": "http://127.0.0.1:11434",
        "lmstudio_url": "http://127.0.0.1:1234",
    },
    "swap_guard": {"warn_mb": 512, "stop_mb": 1024},
    "collector": {"interval_s": 300},
    "host": {"id": "airhub", "lan_address": None, "thunderbolt_address": None},
}


def defaults() -> dict[str, Any]:
    return copy.deepcopy(DEFAULTS)


def _merge(base: dict[str, Any], top: Mapping[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in top.items():
        if isinstance(v, Mapping) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def parse_shared(data: Any) -> dict[str, Any]:
    """Defaults overlaid with ``data`` (validated). Raises ``SecretFound`` or ``ValidationFailed``."""
    f = scan_obj(data)
    if f:
        raise SecretFound(f, "shared settings")
    errs = schema_errors(SCHEMA, data)
    if errs:
        raise ValidationFailed(SCHEMA, errs)
    return _merge(DEFAULTS, data)


def load_shared(path: str | Path | None = None) -> dict[str, Any]:
    """The effective shared settings. ``path`` defaults to ``~/.config/ops-centre/shared.json``; missing -> defaults."""
    p = Path(path if path is not None else DEFAULT_PATH).expanduser()
    if not p.is_file():
        return defaults()
    text = p.read_text(encoding="utf-8")
    f = scan(text)
    if f:
        raise SecretFound(f, "shared settings")
    try:
        data = json.loads(text)
    except ValueError:
        raise ValidationFailed(SCHEMA, ["(top): not valid JSON"]) from None
    return parse_shared(data)


def effective(app_settings: Mapping[str, Any], shared: Mapping[str, Any]) -> dict[str, Any]:
    """App settings win; shared values fill only the keys the app does not set."""
    return _merge(dict(shared), app_settings)
