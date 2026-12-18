"""S17 scratch Deploy fleet: four scratch HOMEs standing in for AirHub, AlphaPro, AirClient and MediaServer
(observe-only), each with the offline stub ``brew`` / ``defaults`` / ``killall`` (``ops_agent.deploystub``), a seeded
stub cellar, seeded preferences, some current / stale / missing HUDdy theme files, plus the example profiles.
Nothing here touches the real HOME, the real Homebrew or the real preferences.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from ops_core.deploy import example_profiles, pack_files, theme_targets

SCHEMA = "ops-deploy-scratch-fleet/1"
HOSTS: dict[str, dict[str, Any]] = {
    "fake-airhub": {
        "for": "airhub",
        "name": "AirHub",
        "formulae": ["btop", "git", "jq", "node", "tmux", "wget"],
        "casks": ["ghostty", "visual-studio-code"],
        "defaults": {
            "com.apple.dock": {"tilesize": 48, "autohide": True, "orientation": "bottom"},
            "NSGlobalDomain": {"AppleShowAllExtensions": True, "KeyRepeat": 2, "InitialKeyRepeat": 25},
            "com.apple.finder": {"ShowPathbar": False, "FXPreferredViewStyle": "icnv"},
            "com.apple.screencapture": {"type": "png"},
        },
        "themes": {"ghostty": "current", "btop": "stale", "vscode": "absent", "obsidian": "current"},
    },
    "fake-alphapro": {
        "for": "alphapro",
        "name": "AlphaPro",
        "formulae": ["btop", "ffmpeg", "git", "jq", "ollama", "python@3.13", "ripgrep", "tmux", "wget"],
        "casks": ["ghostty", "lm-studio", "obsidian", "raycast", "visual-studio-code"],
        "defaults": {"com.apple.dock": {"tilesize": 36, "autohide": False, "orientation": "left"}},
        "themes": {"ghostty": "current", "btop": "current", "vscode": "current", "obsidian": "current"},
    },
    "fake-airclient": {
        "for": "airclient",
        "name": "AirClient",
        "formulae": ["fzf", "git", "htop"],
        "casks": ["ghostty"],
        "defaults": {
            "com.apple.dock": {"tilesize": 64, "orientation": "right"},
            "com.apple.screencapture": {"type": "jpg"},
        },
        "themes": {"ghostty": "stale", "btop": "absent", "vscode": "absent", "obsidian": "stale"},
    },
    "fake-mediaserver": {
        "for": "mediaserver",
        "name": "MediaServer",
        "formulae": ["ffmpeg", "git"],
        "casks": [],
        "defaults": {},
        "themes": {"ghostty": "absent", "btop": "absent", "vscode": "absent", "obsidian": "absent"},
        "observe_only": True,
    },
}
STUB_VERSIONS = {
    "btop": "1.4.5",
    "git": "2.52.0",
    "jq": "1.8.1",
    "ripgrep": "15.1.0",
    "tmux": "3.6",
    "wget": "1.25.0",
    "ollama": "0.13.0",
    "node": "24.11.0",
    "python@3.13": "3.13.9",
    "htop": "3.4.1",
    "ffmpeg": "8.0",
    "fzf": "0.66.1",
    "ghostty": "1.2.3",
    "visual-studio-code": "1.106.0",
    "obsidian": "1.10.3",
    "lm-studio": "0.3.31",
    "raycast": "1.104.0",
}


def _wrapper(path: Path, tool: str, python: str) -> str:
    from . import deploystub

    stub = Path(deploystub.__file__).resolve()  # stdlib only: run isolated, without site (fast start)
    path.write_text(f"#!/bin/sh\nexec '{python}' -I -S '{stub}' {tool} \"$@\"\n", encoding="utf-8")
    os.chmod(path, 0o755)
    return str(path)


def make_deploy_fleet(base: str | Path, python: str | None = None, sshush_python: str | None = None) -> Path:
    """Create the scratch fleet under ``base``; returns the ``deploy-fleet.json`` path."""
    base = Path(base).resolve()
    py = python or sys.executable
    bindir = base / "bin"
    bindir.mkdir(parents=True, exist_ok=True)
    tools = {t: _wrapper(bindir / t, t, py) for t in ("brew", "defaults", "killall")}
    profiles = base / "profiles"
    profiles.mkdir(exist_ok=True)
    for name, text in example_profiles().items():
        (profiles / name).write_text(text, encoding="utf-8")
    pack = pack_files()
    hosts = []
    for hid, h in HOSTS.items():
        home = base / "homes" / hid
        (home / ".stub-brew").mkdir(parents=True, exist_ok=True)
        cellar = {
            "formulae": {n: STUB_VERSIONS[n] for n in h["formulae"]},
            "casks": {n: STUB_VERSIONS[n] for n in h["casks"]},
        }
        (home / ".stub-brew" / "cellar.json").write_text(json.dumps(cellar, indent=1), encoding="utf-8")
        prefs = home / "Library" / "Preferences"
        prefs.mkdir(parents=True, exist_ok=True)
        (prefs / "ops-stub-defaults.json").write_text(json.dumps(h["defaults"], indent=1), encoding="utf-8")
        (home / ".config" / "ghostty").mkdir(parents=True, exist_ok=True)
        (home / ".config" / "ghostty" / "config").write_text("font-size = 14\ntheme = Builtin Dark\n", encoding="utf-8")
        (home / ".config" / "btop").mkdir(parents=True, exist_ok=True)
        (home / ".config" / "btop" / "btop.conf").write_text(
            'color_theme = "Default"\nupdate_ms = 2000\n', encoding="utf-8"
        )
        (home / "Obsidian" / ".obsidian").mkdir(parents=True, exist_ok=True)
        for app, pf, rel in theme_targets("Obsidian"):
            state = h["themes"][app]
            if state == "absent":
                continue
            p = home / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(pack[pf] if state == "current" else pack[pf][: len(pack[pf]) // 2] + b"\n/* older HUDdy */\n")
        hosts.append(
            {
                "id": hid,
                "name": f"{h['name']} (fake)",
                "stands_in_for": h["for"],
                "home": str(home),
                **tools,
                "vault": "Obsidian",
                "observe_only": bool(h.get("observe_only")),
            }
        )
    doc = {
        "schema": SCHEMA,
        "profiles": str(profiles),
        "journal": str(base / "journal"),
        "hosts": hosts,
        "sshush_python": sshush_python or "",
    }
    out = base / "deploy-fleet.json"
    out.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if not a:
        print("usage: python -m ops_agent.deployfix <scratch dir> [sshush python]", file=sys.stderr)
        return 2
    print(make_deploy_fleet(a[0], sshush_python=a[1] if len(a) > 1 else None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
