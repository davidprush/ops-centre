"""Collector settings: ``~/.config/ops-centre/collector.toml`` (optional; every key has a default).

```toml
hostmap = "~/.config/ops-centre/hostmap.json"   # ops-hostmap/1; missing -> names-only defaults (nothing to poll)
ssh_config = ""                                 # optional ssh_config passed with -F
state_dir = "~/Library/Application Support/ops-centre"
loopback_only = true          # 0.1.0: refuse any endpoint that does not resolve (via ssh -G) to 127.0.0.1 / ::1
connect_timeout_s = 3
command_timeout_s = 5
status_file = ""              # optional grokbot-status.json fixture path; missing file -> unknown
usage_file = ""               # optional {"weekly_pct": n} file for the usage alert
usage_warn_pct = 87
usage_hard_pct = 90
notify = true                 # macOS notification for red alerts
# S25 (0.12.0)
real_fleet = "~/.config/ops-centre/real-fleet.toml"  # ops-real-fleet/1; read with run --real-fleet (loopback_only off)
sshush_dir = ""               # SSHush state folder for host-key pins (default $SSHUSH_STATE_DIR, ~/.local/share/sshush)
agent = ""                    # ops-agent for the engine Mac's own reading (default ~/.local/bin/ops-agent)
log_file = ""                 # run defaults it to ~/Library/Logs/ops-centre/collector.log; "" here = no log file
log_max_bytes = 1048576
log_backups = 3
# S26 (0.13.0) feeds: models.json from each Mac (ops-read key, models --json); keys.json (AirHub, read-only)
keys_sshush = ""              # sshush executable; "" = no keys feed
keys_state = ""               # SSHush state folder (the real one is allowed for this read-only listing)
library_dir = ""              # tiles.json Library vault folder; "" = ~/SecondBrain if it exists, "off" = never
                              # (read-only: newest-note age, a name/size/mtime checksum and a note count; no content)
backup_status_file = ""       # tiles.json Backups: a restic status JSON if one exists (never invented)
# 0.13.2 tile and route sources
minecraft_server = ""         # tiles.json Minecraft: host[:port], read-only Server List Ping (version, count)
dirlume_status_file = ""      # tiles.json Dirlume: a status JSON if one exists (state, pending, ...)
dirlume_settings = ""         # Models routes: Dirlume settings.json (default ~/.config/dirlume/; off = never)
routes_file = ""              # Models routes: optional JSON list of {app, model, from}
# 0.13.3 status writers (read-only, on the Mac the collector runs on; "off" turns one off)
timemachine = ""              # tiles.json Backups: Time Machine (tmutil latestbackup) if no status file
dirlume_probe = ""            # tiles.json Dirlume: the installed version (dirlume --version, else the pipx venv)
# 0.13.8
dirlume_cache = ""            # Dirlume's cache folder for the index age ($XDG_CACHE_HOME/dirlume, ~/.cache/dirlume)
# swap_warn_mb / swap_stop_mb default to 1024 / 4096 (ops_core.swaplimits; the page and Models use the same)
```
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

DEFAULT_PATH = "~/.config/ops-centre/collector.toml"
DEFAULT_STATE = "~/Library/Application Support/ops-centre"
DEFAULT_LOG = "~/Library/Logs/ops-centre/collector.log"


@dataclass
class CollectorConfig:
    hostmap: str = "~/.config/ops-centre/hostmap.json"
    ssh_config: str = ""
    state_dir: str = DEFAULT_STATE
    loopback_only: bool = True
    connect_timeout_s: float = 3.0
    command_timeout_s: float = 5.0
    status_file: str = ""
    usage_file: str = ""
    usage_warn_pct: float = 87.0
    usage_hard_pct: float = 90.0
    notify: bool = True
    swap_warn_mb: int = 1024  # 0.13.8: ops_core.swaplimits WARN_MB / STOP_MB (the page and Models use the same)
    swap_stop_mb: int = 4096
    real_fleet: str = "~/.config/ops-centre/real-fleet.toml"
    sshush_dir: str = ""
    agent: str = ""
    log_file: str = ""
    log_max_bytes: int = 1048576
    log_backups: int = 3
    keys_sshush: str = ""
    keys_state: str = ""
    library_dir: str = ""
    backup_status_file: str = ""
    minecraft_server: str = ""
    dirlume_status_file: str = ""
    dirlume_settings: str = ""
    routes_file: str = ""
    timemachine: str = ""
    dirlume_probe: str = ""
    dirlume_cache: str = ""
    sources: dict[str, str] = field(default_factory=dict)

    @property
    def state_path(self) -> Path:
        return Path(self.state_dir).expanduser()


def load_config(path: str | Path | None = None) -> CollectorConfig:
    """Settings from ``path`` (default ``$OPS_COLLECTOR_CONFIG`` or ``~/.config/ops-centre/collector.toml``).
    ``sources`` records where each value came from (``default`` or the file)."""
    cfg = CollectorConfig()
    names = [f.name for f in fields(cfg) if f.name != "sources"]
    cfg.sources = {n: "default" for n in names}
    p = Path(path or os.environ.get("OPS_COLLECTOR_CONFIG") or DEFAULT_PATH).expanduser()
    if p.is_file():
        data: dict[str, Any] = tomllib.loads(p.read_text(encoding="utf-8"))
        for key, value in data.items():
            if key not in names:
                raise ValueError(f"collector.toml: unknown key {key!r}")
            want = type(getattr(cfg, key))
            if want is float and isinstance(value, int):
                value = float(value)
            if not isinstance(value, want):
                raise ValueError(f"collector.toml: {key} must be {want.__name__}")
            setattr(cfg, key, value)
            cfg.sources[key] = p.name
    if not cfg.usage_warn_pct < cfg.usage_hard_pct <= 100:
        raise ValueError("collector.toml: need usage_warn_pct < usage_hard_pct <= 100")
    return cfg
