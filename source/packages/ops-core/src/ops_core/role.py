"""``ops-role.toml`` loader, schema ``ops-role/1`` (Spec 2.1 §5.6(c)).

Commands are argv lists; ``$UID`` and ``~`` are the only expansion tokens (expanded later by ``ops-agent``).
``secrets_present`` and ``exclude`` are names and patterns only: this loader never opens a secret file.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

from .argv import argv_errors
from .validate import ValidationFailed, schema_errors, secret_errors


def role_errors(data: Any) -> list[str]:
    if not isinstance(data, dict):
        return ["(top): must be a table"]
    out = schema_errors("ops-role/1", data)
    service = data.get("service")
    if isinstance(service, dict):
        for key in ("stop", "start", "ready"):
            if key in service:
                out += argv_errors(service[key], f"service/{key}", allow_expansions=True)
    paths = (data.get("data") or {}).get("paths") if isinstance(data.get("data"), dict) else None
    if isinstance(paths, list):
        for i, p in enumerate(paths):
            if isinstance(p, str) and (p.startswith("/") or ".." in p.split("/")):
                out.append(f"data/paths[{i}]: must be relative to HOME (~/... or relative), without ..")
    out += secret_errors(data)
    return sorted(set(out))


def parse_role(data: Any) -> dict[str, Any]:
    errs = role_errors(data)
    if errs:
        raise ValidationFailed("ops-role/1", errs)
    result: dict[str, Any] = data
    return result


def loads_role(text: str) -> dict[str, Any]:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        raise ValidationFailed("ops-role/1", ["(top): not valid TOML"]) from None
    return parse_role(data)


def load_role(path: str | Path) -> dict[str, Any]:
    return loads_role(Path(path).read_text(encoding="utf-8"))
