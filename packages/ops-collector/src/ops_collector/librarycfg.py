"""Library tile folder from config (Stage F3, schema ops-library-tile/1).

The built-in default is ops_collector/data/library.json (library_dir "~/SecondBrain", as before F3). An override file,
$OPS_CENTRE_LIBRARY or ~/.config/ops-centre/library.json, same schema, may set library_dir. collector.toml library_dir
still wins over both when set. A missing or empty override uses the built-in default. A malformed override is reported
once on stderr and the built-in default is used.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

SCHEMA = "ops-library-tile/1"
CONFIG_ENV = "OPS_CENTRE_LIBRARY"
DEFAULT_CONFIG = "~/.config/ops-centre/library.json"
DEFAULTS_FILE = Path(__file__).resolve().parent / "data" / "library.json"
_WARNED: set[str] = set()


class LibraryConfigError(ValueError):
    """The Library tile config is not a valid ops-library-tile/1 document."""


def _parse(text: str, where: str) -> str:
    try:
        data: Any = json.loads(text)
    except ValueError:
        raise LibraryConfigError(f"{where}: not valid JSON") from None
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise LibraryConfigError(f"{where}: schema must be {SCHEMA}")
    if set(data) - {"schema", "note", "library_dir"}:
        raise LibraryConfigError(f"{where}: unknown keys")
    v = data.get("library_dir")
    if not isinstance(v, str) or not v.strip():
        raise LibraryConfigError(f"{where}: library_dir must be a non-empty string")
    return v


def builtin_default() -> str:
    return _parse(DEFAULTS_FILE.read_text(encoding="utf-8"), "built-in library.json")


def default_library_dir(strict: bool = False) -> str:
    base = builtin_default()
    p = Path(os.environ.get(CONFIG_ENV) or DEFAULT_CONFIG).expanduser()
    try:
        text = p.read_text(encoding="utf-8") if p.is_file() else ""
    except (OSError, UnicodeDecodeError) as exc:
        text, err = "", f"{p}: cannot read ({exc.__class__.__name__})"
    else:
        err = ""
    if not err and not text.strip():
        return base
    try:
        if err:
            raise LibraryConfigError(err)
        return _parse(text, str(p))
    except LibraryConfigError as exc:
        if strict:
            raise
        msg = str(exc)
        if msg not in _WARNED:
            _WARNED.add(msg)
            sys.stderr.write(f"ops-centre: ERROR Library tile config is malformed: {msg}; using the built-in folder\n")
        return base
