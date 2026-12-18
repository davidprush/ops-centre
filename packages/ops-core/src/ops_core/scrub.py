"""Secrets scrubber. Finds key-like strings, private-key blocks, URL query strings and tokens in any text this
library emits (health, samples, logs, cite output, loaded config, host maps).

Reports never contain the matched value; ``Findings`` holds counts per category only, and ``scrub()`` replaces each hit
with ``[redacted:<category>]``.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

# Order matters: a private-key block is removed before its body could match anything else.
PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private-key", re.compile(
        r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----.*?"
        r"(?:-----END (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----|\Z)",
        re.S)),
    ("url-query", re.compile(r"\b[a-zA-Z][a-zA-Z0-9+.-]*://[^\s?#\"'<>]*\?[^\s#\"'<>]*")),
    ("key-param", re.compile(
        r"[?&;](?:key|api[_-]?key|apikey|token|access[_-]?token|auth|secret|sig|signature|password|pwd)=[^\s&#\"'<>]+",
        re.I)),
    ("bearer-token", re.compile(
        r"\bbearer\s+[A-Za-z0-9._~+/=-]{12,}|\btoken\s+(?=[A-Za-z0-9._~+/=-]*\d)[A-Za-z0-9._~+/=-]{16,}", re.I)),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("api-key", re.compile(
        r"\b(?:sk-(?:proj-|ant-)?[A-Za-z0-9_-]{16,}|xai-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}"
        r"|github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}"
        r"|xox[abprs]-[A-Za-z0-9-]{10,}|hf_[A-Za-z0-9]{20,}|tskey-[A-Za-z0-9-]{16,})")),
    ("credential", re.compile(
        r"(?i)\b(?:api[_-]?key|secret|token|password|passwd|private[_-]?key|client[_-]?secret)\b[\"']?\s*[:=]\s*"
        r"[\"']?[^\s\"',;}{]{8,}")),
)
CATEGORIES: tuple[str, ...] = tuple(name for name, _ in PATTERNS)


@dataclass(frozen=True)
class Findings:
    """Counts per category. Never holds the matched text."""

    counts: dict[str, int] = field(default_factory=dict)

    @property
    def total(self) -> int:
        return sum(self.counts.values())

    def __bool__(self) -> bool:
        return self.total > 0

    def summary(self) -> str:
        """``"2 secret-like values (api-key 1, url-query 1)"`` or ``"clean"``."""
        if not self:
            return "clean"
        parts = ", ".join(f"{k} {v}" for k, v in sorted(self.counts.items()))
        return f"{self.total} secret-like value{'s' if self.total != 1 else ''} ({parts})"

    def __add__(self, other: Findings) -> Findings:
        c: Counter[str] = Counter(self.counts)
        c.update(other.counts)
        return Findings(dict(c))

    def __repr__(self) -> str:
        return f"Findings({self.summary()})"


class SecretFound(ValueError):
    """Raised when content is refused because of secrets. The message carries counts and categories only."""

    def __init__(self, findings: Findings, where: str = "content") -> None:
        self.findings = findings
        super().__init__(f"{where} refused: {findings.summary()}")


def scrub(text: str) -> tuple[str, Findings]:
    """``text`` with every secret-like value replaced by ``[redacted:<category>]``, and the findings."""
    counts: Counter[str] = Counter()
    for name, pattern in PATTERNS:
        def repl(_m: re.Match[str], name: str = name) -> str:
            counts[name] += 1
            return f"[redacted:{name}]"

        text = pattern.sub(repl, text)
    return text, Findings(dict(counts))


def scan(text: str) -> Findings:
    """Findings for ``text`` (nothing is returned that could reveal the value)."""
    return scrub(text)[1]


def _strings(obj: Any) -> Iterable[str]:
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k)
            yield from _strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _strings(v)


def scan_obj(obj: Any) -> Findings:
    """Findings over every string (keys included) in a JSON-like object."""
    total = Findings()
    for s in _strings(obj):
        total = total + scan(s)
    return total


def scrub_obj(obj: Any) -> tuple[Any, Findings]:
    """A copy of a JSON-like object with every string scrubbed, and the findings."""
    found = Findings()

    def walk(o: Any) -> Any:
        nonlocal found
        if isinstance(o, str):
            clean, f = scrub(o)
            found = found + f
            return clean
        if isinstance(o, dict):
            return {walk(str(k)): walk(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [walk(v) for v in o]
        return o

    return walk(obj), found


def ensure_clean(obj: Any, where: str = "content") -> None:
    """Raise ``SecretFound`` (counts only) if ``obj`` holds anything secret-like."""
    f = scan_obj(obj)
    if f:
        raise SecretFound(f, where)
