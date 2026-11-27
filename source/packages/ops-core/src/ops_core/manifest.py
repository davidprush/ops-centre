"""``ops-app.toml`` loader: schemas ``ops-app/2`` and (for this release) ``ops-app/1``.

``uses_work_ssd`` is a plain boolean: no app id is special-cased anywhere.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .argv import argv_errors
from .constants import APP_SCHEMAS
from .validate import ValidationFailed, schema_errors, secret_errors


@dataclass(frozen=True)
class AppManifest:
    schema: str
    id: str
    name: str
    version: str
    kind: str
    audience: str
    hosts: tuple[str, ...]
    uses_work_ssd: bool
    uses_models: bool
    launch: dict[str, str]
    health_command: tuple[str, ...]
    health_timeout_s: float
    provides: tuple[str, ...] = field(default_factory=tuple)


def manifest_errors(data: Any, app_version: str | None = None) -> list[str]:
    """Every problem with a parsed manifest (field + rule only). ``app_version`` is the app's ``--version``."""
    if not isinstance(data, dict):
        return ["(top): must be a table"]
    kind = data.get("schema")
    if kind not in APP_SCHEMAS:
        return [f"schema: must be one of {', '.join(APP_SCHEMAS)}"]
    out = schema_errors(str(kind), data)
    health = data.get("health")
    if isinstance(health, dict) and "command" in health:
        out += argv_errors(health["command"], "health/command")
    if app_version is not None and data.get("version") != app_version:
        out.append("version: does not equal the app's --version")
    out += secret_errors(data)
    return sorted(set(out))


def parse_manifest(data: Any, app_version: str | None = None) -> AppManifest:
    errs = manifest_errors(data, app_version)
    if errs:
        raise ValidationFailed("ops-app", errs)
    health = data["health"]
    return AppManifest(
        schema=data["schema"],
        id=data["id"],
        name=data["name"],
        version=data["version"],
        kind=data.get("kind", "app"),
        audience=data["audience"],
        hosts=tuple(data["hosts"]),
        uses_work_ssd=bool(data.get("uses_work_ssd", False)),
        uses_models=bool(data.get("uses_models", False)),
        launch=dict(data.get("launch", {})),
        health_command=tuple(health["command"]),
        health_timeout_s=float(health.get("timeout_s", 2)),
        provides=tuple(data.get("roles", {}).get("provides", ())),
    )


def loads_manifest(text: str, app_version: str | None = None) -> AppManifest:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ValidationFailed("ops-app", [f"(top): not valid TOML (line {getattr(exc, 'lineno', '?')})"]) from None
    return parse_manifest(data, app_version)


def load_manifest(path: str | Path, app_version: str | None = None) -> AppManifest:
    return loads_manifest(Path(path).read_text(encoding="utf-8"), app_version)
