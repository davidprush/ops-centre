"""S30 (0.13.0): Spec §6.1 machine-card launchers: open ``btop`` or ``ops`` (the TUI) on a Mac over ssh, in a new
Ghostty window with the HUDdy theme.

Only the three live Macs, only these two tools, and only an ssh alias from the host map (plain host-name characters,
no options, no shell words). The argv is built here and run without a shell; nothing listens and nothing is changed
on the target Mac (btop and ``ops`` are read-only viewers).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .hostmap import load_hostmap

MACS = ("airhub", "alphapro", "airclient")
TOOLS = {"btop": "btop", "ops": "~/.local/bin/ops"}
THEMES = {"huddy": "HUDdy", "slate": "HUDdy"}  # Ghostty ships one HUDdy theme; Slate sessions use it too
ALIAS_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,62}$")
OPEN = "/usr/bin/open"
SSH = "/usr/bin/ssh"
DEFAULT_HOSTMAP = "~/.config/ops-centre/hostmap.json"


class LaunchRefused(ValueError):
    pass


def alias_for(mac: str, hostmap: str | Path | None = DEFAULT_HOSTMAP) -> str:
    if mac not in MACS:
        raise LaunchRefused(f"{mac[:40]!r}: launchers are for AirHub, AlphaPro and AirClient only")
    data: dict[str, Any] = load_hostmap(hostmap)
    entry = next((m for m in data.get("machines", []) if m.get("name") == mac), None)
    alias = str((entry or {}).get("ssh_alias") or mac)
    if not ALIAS_RE.match(alias):
        raise LaunchRefused(f"{mac}: the host map's ssh alias is not a plain host name")
    return alias


def launch_argv(mac: str, tool: str, theme: str = "huddy", hostmap: str | Path | None = DEFAULT_HOSTMAP,
                local: str = "") -> list[str]:
    """``open -na Ghostty --args --theme=HUDdy -e ssh -t <alias> <tool>``; on this Mac (``local``) no ssh."""
    if tool not in TOOLS:
        raise LaunchRefused(f"{tool[:20]!r}: only btop or ops")
    alias = alias_for(mac, hostmap)
    words = [OPEN, "-na", "Ghostty", "--args", f"--theme={THEMES.get(theme, 'HUDdy')}", "-e"]
    if local and mac == local:
        return [*words, str(Path(TOOLS[tool]).expanduser()) if tool == "ops" else TOOLS[tool]]
    return [*words, SSH, "-t", "--", alias, TOOLS[tool]]
