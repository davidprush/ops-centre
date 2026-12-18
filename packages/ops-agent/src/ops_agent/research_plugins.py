"""Research source plug-ins behind a published interface (Stage F3, schema ``ops-research-plugins/1``).

Interface
- A source plug-in is a callable ``plugin(question, k, **ctx) -> (rows, note)``. ``rows`` is a list of source dicts
  (keys ``source, title, url, id, rev, text``); ``note`` is the one status line shown for that source.
- The built-in plug-ins are ``second-brain-wiki`` (the offline Wikipedia Library through the Second Brain CLI) and
  ``nuzehub-feeds`` (a NuzeHub feed export). They are registered under the plan source names ``wikipedia`` and
  ``nuzehub``.
- The vault location is a plug-in too: ``vault_path(env, home) -> Path``. The built-in is the Second Brain vault
  (``$SB_VAULT``, else the Second Brain config, else ``~/SecondBrain``), the same rule as before F3.
- Plug-in selection comes from config: ``$OPS_CENTRE_RESEARCH_PLUGINS`` or
  ``~/.config/ops-centre/research-plugins.json``, e.g.
  ``{"schema": "ops-research-plugins/1", "sources": {"wikipedia": "second-brain-wiki"}, "vault": "second-brain"}``.
  A source set to ``"off"`` is not used: it returns no rows and the note ``<Source>: plug-in off``.
- With no config, the built-ins are used and output is exactly as before F3. A missing or empty config does the same.
  A malformed config, or one naming an unknown plug-in, is reported once on stderr and the built-ins are used.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

SCHEMA = "ops-research-plugins/1"
CONFIG_ENV = "OPS_CENTRE_RESEARCH_PLUGINS"
DEFAULT_CONFIG = "~/.config/ops-centre/research-plugins.json"

_SOURCES: dict[str, dict[str, Callable[..., tuple[list[dict[str, Any]], str]]]] = {}
_VAULTS: dict[str, Callable[..., Path]] = {}
_DEFAULT_SOURCE = {"wikipedia": "second-brain-wiki", "nuzehub": "nuzehub-feeds"}
_DEFAULT_VAULT = "second-brain"
_WARNED: set[str] = set()


class PluginConfigError(ValueError):
    """The research plug-in config is not a valid ``ops-research-plugins/1`` document."""


def register_source(slot: str, name: str, fn: Callable[..., tuple[list[dict[str, Any]], str]]) -> None:
    _SOURCES.setdefault(slot, {})[name] = fn


def register_vault(name: str, fn: Callable[..., Path]) -> None:
    _VAULTS[name] = fn


# ---- built-in plug-ins ----------
def second_brain_vault(env: Mapping[str, str] | None = None, home: str | Path | None = None) -> Path:
    """``$SB_VAULT``, else ``SB_VAULT=`` in the Second Brain config (``$SB_CONFIG`` or
    ``~/.config/second-brain/config.env``), else ``~/SecondBrain`` (Second Brain's own default)."""
    from ops_core import research as r

    env = os.environ if env is None else env
    h = Path(home) if home else Path.home()
    v = env.get("SB_VAULT")
    if not v:
        cfg = Path(env.get("SB_CONFIG") or h / ".config" / "second-brain" / "config.env")
        try:
            for line in cfg.read_text(encoding="utf-8").splitlines():
                m = re.match(r"^\s*(?:export\s+)?SB_VAULT\s*=\s*(.+?)\s*$", line)
                if m:
                    v = m.group(1).strip().strip('"').strip("'")
        except OSError:
            pass
    p = Path(os.path.expanduser(v)) if v else h / "SecondBrain"
    if v and v.startswith("~"):
        p = h / v[2:] if v.startswith("~/") else p
    if not p.is_absolute():
        raise r.ResearchRefused("Second Brain vault path must be absolute")
    return p


def _off(label: str) -> Callable[..., tuple[list[dict[str, Any]], str]]:
    def off(question: str, k: int = 0, **ctx: Any) -> tuple[list[dict[str, Any]], str]:
        return [], f"{label}: plug-in off"
    return off


register_vault("second-brain", second_brain_vault)


# ---- config ----------
def config_path() -> Path:
    return Path(os.environ.get(CONFIG_ENV) or DEFAULT_CONFIG).expanduser()


def load_config(path: str | Path | None = None, strict: bool = False) -> dict[str, Any]:
    p = Path(path).expanduser() if path is not None else config_path()
    try:
        text = p.read_text(encoding="utf-8") if p.is_file() else ""
    except (OSError, UnicodeDecodeError) as exc:
        _warn(f"{p}: cannot read ({exc.__class__.__name__})", strict)
        return {}
    if not text.strip():
        return {}
    try:
        data = json.loads(text)
        if not isinstance(data, dict) or data.get("schema") != SCHEMA:
            raise PluginConfigError(f"{p}: schema must be {SCHEMA}")
        if set(data) - {"schema", "note", "sources", "vault"}:
            raise PluginConfigError(f"{p}: unknown top-level keys")
        src = data.get("sources", {})
        if not isinstance(src, dict) or not all(isinstance(v, str) for v in src.values()):
            raise PluginConfigError(f"{p}: sources must map source names to plug-in names")
        if "vault" in data and not isinstance(data["vault"], str):
            raise PluginConfigError(f"{p}: vault must be a plug-in name")
        return data
    except ValueError as exc:
        _warn(str(exc) if isinstance(exc, PluginConfigError) else f"{p}: not valid JSON", strict)
        return {}


def _warn(msg: str, strict: bool) -> None:
    if strict:
        raise PluginConfigError(msg)
    if msg not in _WARNED:
        _WARNED.add(msg)
        sys.stderr.write(f"ops-centre: ERROR research plug-in config is malformed: {msg}; using built-in plug-ins\n")


def source_plugin(slot: str, label: str) -> Callable[..., tuple[list[dict[str, Any]], str]]:
    name = str((load_config().get("sources") or {}).get(slot) or _DEFAULT_SOURCE[slot])
    if name == "off":
        return _off(label)
    fn = _SOURCES.get(slot, {}).get(name)
    if fn is None:
        _warn(f"unknown plug-in {name!r} for {slot}", False)
        fn = _SOURCES[slot][_DEFAULT_SOURCE[slot]]
    return fn


def vault_plugin() -> Callable[..., Path]:
    name = str(load_config().get("vault") or _DEFAULT_VAULT)
    fn = _VAULTS.get(name)
    if fn is None:
        _warn(f"unknown vault plug-in {name!r}", False)
        fn = _VAULTS[_DEFAULT_VAULT]
    return fn
