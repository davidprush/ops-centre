"""Schema loading and validation. Error messages name the field and the rule, never the offending value, so a
rejected secret is never echoed."""

from __future__ import annotations

import json
from functools import cache
from importlib.resources import files
from typing import Any

from .constants import SCHEMA_FILES
from .scrub import scan_obj


class ValidationFailed(ValueError):
    """A document failed its schema or a rule. ``errors`` are field + rule messages (no values)."""

    def __init__(self, kind: str, errors: list[str]) -> None:
        self.kind = kind
        self.errors = errors
        super().__init__(f"{kind}: {len(errors)} problem{'s' if len(errors) != 1 else ''}: " + "; ".join(errors[:5]))


@cache
def schema(kind: str) -> dict[str, Any]:
    """The JSON Schema for ``kind`` (for example ``"ops-health/1"``)."""
    if kind not in SCHEMA_FILES:
        raise KeyError(f"unknown schema {kind!r}; known: {', '.join(SCHEMA_FILES)}")
    text = (files("ops_core") / "schemas" / SCHEMA_FILES[kind]).read_text(encoding="utf-8")
    data: dict[str, Any] = json.loads(text)
    return data


@cache
def _validator(kind: str) -> Any:
    from jsonschema import Draft202012Validator, FormatChecker

    return Draft202012Validator(schema(kind), format_checker=FormatChecker())


def _where(path: Any) -> str:
    parts = [str(p) for p in path]
    return "/".join(parts) if parts else "(top)"


def schema_errors(kind: str, obj: Any) -> list[str]:
    """Field + rule for every schema violation, sorted; values are never included."""
    out = []
    for err in _validator(kind).iter_errors(obj):
        rule = err.validator
        if rule == "required":
            missing = [m for m in (err.validator_value or [])
                       if isinstance(err.instance, dict) and m not in err.instance]
            out.append(f"{_where(err.absolute_path)}: missing {', '.join(missing) or 'a required field'}")
        elif rule == "additionalProperties":
            out.append(f"{_where(err.absolute_path)}: unknown field")
        else:
            out.append(f"{_where(err.absolute_path)}: fails {rule}")
    return sorted(set(out))


def secret_errors(obj: Any) -> list[str]:
    f = scan_obj(obj)
    return [f"secret-like content: {f.summary()}"] if f else []


def errors(kind: str, obj: Any) -> list[str]:
    """Schema errors plus scrubber findings."""
    return schema_errors(kind, obj) + secret_errors(obj)


def check(kind: str, obj: Any) -> None:
    """Raise ``ValidationFailed`` when ``obj`` is not a valid ``kind`` document."""
    errs = errors(kind, obj)
    if errs:
        raise ValidationFailed(kind, errs)
