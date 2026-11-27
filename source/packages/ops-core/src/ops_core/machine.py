"""``ops-machine/1``: the agent sample (Spec 2.1 §5.4). S2 ships the schema, loader and fixtures, not ``ops-agent``.

Numbers and states only. Temperature is ``{"state": "unknown"}`` unless it was really read (then it carries the
reading's ``source``); ``machine_errors(..., temperature_readable=False)`` rejects a reading that cannot exist.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .validate import ValidationFailed, schema_errors, secret_errors


def machine_errors(sample: Any, temperature_readable: bool | None = None) -> list[str]:
    out = schema_errors("ops-machine/1", sample)
    if isinstance(sample, dict):
        temp = sample.get("temperature")
        if temperature_readable is False and isinstance(temp, dict) and temp.get("state") == "read":
            out.append("temperature: reported as read on a host where it is not readable without root (invented)")
        ram = sample.get("ram")
        if isinstance(ram, dict) and isinstance(ram.get("used_mb"), (int, float)) and isinstance(
                ram.get("total_mb"), (int, float)) and ram["used_mb"] > ram["total_mb"]:
            out.append("ram: used is more than total")
    out += secret_errors(sample)
    return sorted(set(out))


def parse_machine(sample: Any, temperature_readable: bool | None = None) -> dict[str, Any]:
    errs = machine_errors(sample, temperature_readable)
    if errs:
        raise ValidationFailed("ops-machine/1", errs)
    result: dict[str, Any] = sample
    return result


def load_machine(path: str | Path, temperature_readable: bool | None = None) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except ValueError:
        raise ValidationFailed("ops-machine/1", ["(top): not valid JSON"]) from None
    return parse_machine(data, temperature_readable)
