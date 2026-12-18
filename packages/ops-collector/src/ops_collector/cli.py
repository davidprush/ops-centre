"""``ops-collector`` command line: ``run [--once | --cycles N] [--real-fleet]`` (foreground), ``status``,
``plist [--real-fleet]``, ``--version``.

S16.1 (0.7.0): ``--real-fleet`` is the explicit opt-in for David's Macs. Without it every endpoint must resolve to
loopback whatever the config says; with it, ``loopback_only = false`` in the David-local ``collector.toml`` (whose host
map holds the Thunderbolt / Wi-Fi names) is honoured. Endpoints are tried Thunderbolt first, then Wi-Fi.

S25 (0.12.0): ``run --real-fleet`` reads real-fleet.toml as the fleet source, reads the engine Mac locally and uses
only the collector's own strict ssh settings. ``run`` logs to ``~/Library/Logs/ops-centre/collector.log`` (size
rotation) unless collector.toml sets ``log_file``.

S25 (0.12.1): ``run`` turns SIGTERM (launchctl stop, ``kickstart -k``) into a normal exit, so the collector's own ssh
masters are closed on the way out instead of outliving it.

Ops Centre 0.14.0 (ops-collector 0.13.8): ``check <mac> [--real-fleet]`` makes one read-only call to one Mac with the
collector's own ssh settings (the same fleet source, account, ops-read key and pinned host key) and prints only the
result: the state, the path, the host key status and the ops-read key fingerprint. No address is printed.
"""

from __future__ import annotations

import argparse
import json
import signal
import sys
from collections.abc import Sequence
from importlib.resources import files
from pathlib import Path

from . import LABEL, __version__


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ops-collector", description="Ops Centre collector (read-only, no inbound port).")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--config", default=None, help="collector.toml (default ~/.config/ops-centre/collector.toml)")
    sub = p.add_subparsers(dest="command", metavar="{run,status,plist,check}")
    r = sub.add_parser("run", help="poll in the foreground (the LaunchAgent runs this)")
    r.add_argument("--once", action="store_true", help="one cycle, then exit")
    r.add_argument("--cycles", type=int, default=0, help="stop after N cycles")
    r.add_argument("--real-fleet", action="store_true",
                   help="S16.1: allow non-loopback endpoints from the local host map")
    sub.add_parser("status", help="print the cached fleet picture")
    pl = sub.add_parser("plist", help="print the LaunchAgent plist for this install")
    pl.add_argument("--real-fleet", action="store_true", help="S16.1: the plist runs 'run --real-fleet'")
    ck = sub.add_parser("check", help="0.13.8: one read-only call to one Mac as the collector makes it")
    ck.add_argument("mac", help="fleet member id, e.g. botmachine")
    ck.add_argument("--real-fleet", action="store_true", help="use real-fleet.toml, like the LaunchAgent")
    return p


def _stop_on_sigterm(signum: int, frame: object) -> None:
    """launchd stops the collector with SIGTERM: leave through ``Collector.run``'s ``finally`` (closes ssh masters)."""
    raise SystemExit(0)


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    from .config import load_config

    if args.command == "run":
        from .collector import Collector
        from .notify import NullNotifier, OsascriptNotifier

        cfg = load_config(args.config)
        if not args.real_fleet:
            cfg.loopback_only = True  # S16.1: only the explicit --real-fleet opt-in leaves loopback
        if cfg.sources.get("log_file") == "default":
            from .config import DEFAULT_LOG

            cfg.log_file = DEFAULT_LOG
        signal.signal(signal.SIGTERM, _stop_on_sigterm)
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
        text = files("ops_collector").joinpath("data", f"{LABEL}.plist").read_text(encoding="utf-8").replace(
            "__OPS_COLLECTOR__", exe)
        if args.real_fleet:
            text = text.replace("<string>run</string></array>",
                                "<string>run</string><string>--real-fleet</string></array>")
        print(text)
        return 0
    if args.command == "check":
        from .checkone import check_one

        cfg = load_config(args.config)
        if not args.real_fleet:
            cfg.loopback_only = True
        code, lines = check_one(cfg, args.mac, bool(args.real_fleet))
        for line in lines:
            print(line)
        return code
    parser().print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
