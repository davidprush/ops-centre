"""``ops`` command line. ``force_truecolor()`` runs before the Textual app module is imported or the App exists, so
the TUI reached over ssh from Ghostty (``COLORTERM`` not forwarded) still gets 24-bit colour."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from . import __version__

STARTS = ("fleet", "detail", "settings", "library", "alerts", "themes", "menu")


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ops", description="Ops Centre fleet view (read-only).")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--theme", default=None,
                   help="huddy (default, alias gods-eye-hud), github-dark, or slate (opt-in HUDdy Slate)")
    p.add_argument("--ascii", action="store_true", help="ASCII glyphs and borders (automatic when not UTF-8)")
    p.add_argument("--state-dir", default=None, help="collector cache folder (default: the collector's)")
    p.add_argument("--select", type=int, default=None, help=argparse.SUPPRESS)
    p.add_argument("--start", choices=STARTS, default=None, help=argparse.SUPPRESS)
    sub = p.add_subparsers(dest="command", metavar="{about}")
    sub.add_parser("about", help="package versions and the default theme")
    return p


def about() -> str:
    import huddy_theme
    import ops_agent
    import ops_core

    lines = [f"huddy-theme {huddy_theme.__version__}", f"ops-core {ops_core.__version__}",
             f"ops-agent {ops_agent.__version__}"]
    try:
        import ops_collector

        lines.append(f"ops-collector {ops_collector.__version__}")
    except ImportError:
        pass
    lines += [f"ops-tui {__version__}", f"default theme {huddy_theme.get(None).name}"]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.command == "about":
        print(about())
        return 0
    from huddy_theme.terminal import colour_env, force_truecolor

    seen = colour_env()
    force_truecolor()
    from .app import OpsApp

    OpsApp(theme_id=args.theme, ascii_mode=True if args.ascii else None, state=args.state_dir, select=args.select,
           start=args.start, env_seen=seen, theme_source="--theme" if args.theme else "default").run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
