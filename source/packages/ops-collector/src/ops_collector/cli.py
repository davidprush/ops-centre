"""``ops-collector`` command line: ``run [--once | --cycles N]`` (foreground), ``status``, ``plist``, ``--version``."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from importlib.resources import files
from pathlib import Path

from . import LABEL, __version__


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ops-collector", description="Ops Centre collector (read-only, no inbound port).")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--config", default=None, help="collector.toml (default ~/.config/ops-centre/collector.toml)")
    sub = p.add_subparsers(dest="command", metavar="{run,status,plist}")
    r = sub.add_parser("run", help="poll in the foreground (the LaunchAgent runs this)")
    r.add_argument("--once", action="store_true", help="one cycle, then exit")
    r.add_argument("--cycles", type=int, default=0, help="stop after N cycles")
    sub.add_parser("status", help="print the cached fleet picture")
    sub.add_parser("plist", help="print the LaunchAgent plist for this install")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    from .config import load_config

    if args.command == "run":
        from .collector import Collector
        from .notify import NullNotifier, OsascriptNotifier

        cfg = load_config(args.config)
        Collector(cfg, notifier=OsascriptNotifier() if cfg.notify else NullNotifier()).run(
            cycles=1 if args.once else args.cycles)
        return 0
    if args.command == "status":
        cfg = load_config(args.config)
        p = cfg.state_path / "fleet.json"
        if not p.exists():
            print(f"no collector cache at {p}")
            return 1
        d = json.loads(p.read_text(encoding="utf-8"))
        for h in d["hosts"]:
            print(f"{h['id']:<12} {h['status']:<13} {h['state']:<11} {h.get('reason') or ''}")
        return 0
    if args.command == "plist":
        exe = str(Path(sys.argv[0]).resolve())
        print(files("ops_collector").joinpath("data", f"{LABEL}.plist").read_text(encoding="utf-8").replace(
            "__OPS_COLLECTOR__", exe))
        return 0
    parser().print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
