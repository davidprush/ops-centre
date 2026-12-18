"""S8 demo: a live fake-fleet collector cache for ops-web screenshots and the Ops.app check (BotMachine only).

Runs the real ops-collector 0.1.0 against the in-process FakeTransport (no socket, no real machine): AirHub healthy,
AlphaPro timeout, AirClient invalid JSON, BotMachine undocked, MediaServer observe-only. Writes ``hostmap.json``
(placeholder names only) and example ``tiles.json`` values, then cycles on the real clock so the cache stays live.

Usage: python demo_state.py <root> [cycles] [interval_s]
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fleetfixtures  # noqa: E402

EXAMPLE_TILES = {
    "note": "example values for the S8 demo",
    "library": {"primary": {"host": "airhub", "age_s": 1260, "checksum": "4f1c09d2ab37"},
                "replicas": [{"host": "alphapro", "age_s": 9900, "checksum": "4f1c09d2ab37", "match": True},
                             {"host": "airclient", "age_s": 11400, "checksum": "4f1c09d2ab37", "match": True}]},
    "backups": {"last_snapshot_age_s": 15800, "check": "ok", "tool": "restic"},
    "minecraft": {"state": "up", "version": "1.21.4", "players": 2},
    "dirlume": {"state": "paused", "index_age_s": 190000, "pending": 0, "plan_approved": False, "undo_journals": 0,
                "work_ssd": "not checked"},
}


def main(argv: list[str]) -> int:
    root = Path(argv[1])
    cycles = int(argv[2]) if len(argv) > 2 else 1
    interval = float(argv[3]) if len(argv) > 3 else 10.0
    state = root / "state"
    hm = root / "hostmap.json"
    root.mkdir(parents=True, exist_ok=True)
    hm.write_text(json.dumps(fleetfixtures.hostmap()), encoding="utf-8")
    usage = root / "usage.json"
    usage.write_text(json.dumps({"weekly_pct": 80.0}), encoding="utf-8")
    col = fleetfixtures.make_collector(str(state), str(hm), time.time, transport=fleetfixtures.FakeTransport(),
                                       usage_file=str(usage))
    col.cfg.notify = False
    (state).mkdir(parents=True, exist_ok=True)
    (state / "tiles.json").write_text(json.dumps(EXAMPLE_TILES), encoding="utf-8")
    for i in range(cycles):
        col.cycle()
        (state / "ui-open").unlink(missing_ok=True)
        print(f"cycle {i + 1}/{cycles} written to {state}", flush=True)
        if i + 1 < cycles:
            time.sleep(interval)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
