"""0.13.6 visual evidence: every ops-tui view as Textual SVG, HUDdy (default) and Slate (opt-in), from fixture state
only. Usage: tuishots136.py <states dir> <out dir>"""
import asyncio, sys, traceback
from datetime import UTC, datetime
from pathlib import Path
from ops_tui.app import OpsApp

states, out = Path(sys.argv[1]), Path(sys.argv[2])
(out / "svg").mkdir(parents=True, exist_ok=True)
log = []
NOW = datetime.now(UTC)


async def shoot(tag, theme, size, steps, state="full", system="truecolor", ascii_mode=False):
    app = OpsApp(theme_id=theme, ascii_mode=ascii_mode, state=str(states / state), now=NOW, live=False,
                 color_system=system, local_sample=lambda: None, state_source="--state-dir")
    try:
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            for name, keys in steps:
                for k in keys:
                    await pilot.press(k)
                await pilot.pause()
                await pilot.pause()
                (out / "svg" / f"{tag}-{name}.svg").write_text(app.export_screenshot(), encoding="utf-8")
        log.append((tag, "ok"))
    except Exception:
        log.append((tag, "EXC " + traceback.format_exc()[-500:]))


TABS = [("fleet", []), ("detail", ["2"]), ("settings", ["3"]), ("library", ["4"])]


async def main():
    for theme in ("huddy", "slate"):
        for w, h in ((80, 24), (120, 40)):
            await shoot(f"{theme}-{w}x{h}", theme, (w, h), TABS)
        await shoot(f"{theme}-120x40-row", theme, (120, 40), [("fleet-selected", ["down"]), ("detail-selected", ["enter"])])
        await shoot(f"{theme}-80x24", theme, (80, 24), [("menu-f10", ["f10"])])
        await shoot(f"{theme}-80x24", theme, (80, 24), [("alerts", ["a"])])
        await shoot(f"{theme}-120x40", theme, (120, 40), [("themes", ["T"])])
        await shoot(f"{theme}-ascii-80x24", theme, (80, 24), [("fleet", [])], ascii_mode=True)
        await shoot(f"{theme}-16colour-80x24", theme, (80, 24), [("fleet", []), ("library", ["4"])], system="standard")
        await shoot(f"{theme}-256colour-80x24", theme, (80, 24), [("fleet", [])], system="256")
        for st in ("tm-newest", "tm-notmounted", "tm-noaccess", "tm-nodest", "empty"):
            await shoot(f"{theme}-120x40-state-{st}", theme, (120, 40), [("library", ["4"])], state=st)
        await shoot(f"{theme}-120x40-state-empty", theme, (120, 40), [("fleet", [])], state="empty")
    for r in log:
        print(*r)
    if any(r[1] != "ok" for r in log):
        sys.exit(1)


asyncio.run(main())
