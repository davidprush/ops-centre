"""Rules for argv lists in manifests and role files: never shell strings; ``$UID`` and ``~`` are the only
expansions (done later by ``ops-agent``, never by a shell)."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

SHELL_META = re.compile(r"[;&|`\n\r]|\$\(|\$\{|>|<<|\|\|")
DOLLAR = re.compile(r"\$(?!UID\b)")
TILDE_BAD = re.compile(r"(?<!^)~|^~(?!/|$)")


def argv_errors(value: Any, where: str, allow_expansions: bool = False) -> list[str]:
    """Problems with an argv list (values are never echoed)."""
    if isinstance(value, str):
        return [f"{where}: is a shell string; use an argv list"]
    if not isinstance(value, Sequence) or not value:
        return [f"{where}: must be a non-empty list of strings"]
    out = []
    for i, item in enumerate(value):
        if not isinstance(item, str) or not item:
            out.append(f"{where}[{i}]: must be a non-empty string")
            continue
        if i == 0 and re.search(r"\s", item):
            out.append(f"{where}[0]: program name has whitespace (a shell string in a list)")
        if SHELL_META.search(item.replace("<label>", "")):
            out.append(f"{where}[{i}]: has shell metacharacters")
        if allow_expansions:
            if DOLLAR.search(item):
                out.append(f"{where}[{i}]: only $UID may be expanded")
            if TILDE_BAD.search(item):
                out.append(f"{where}[{i}]: ~ is allowed only as a leading ~/")
        elif "$" in item or item.startswith("~"):
            out.append(f"{where}[{i}]: no expansions allowed here")
    return out
