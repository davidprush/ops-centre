"""Test fixture for the 0.13.1 block harness: write a REAL ops-collector cache (fresh timestamps, the in-process fake
fleet) into <state-dir>, and a placeholder host map at <hostmap>. Usage: fixture-cache.py <state-dir> <hostmap>.
Run with a Python that has ops-collector importable (the dev venv). Never contacts a host."""

import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source" / "tools"))
import fleetfixtures  # noqa: E402

state, hostmap = Path(sys.argv[1]), Path(sys.argv[2])
state.mkdir(parents=True, exist_ok=True)
hostmap.parent.mkdir(parents=True, exist_ok=True)
hostmap.write_text(json.dumps(fleetfixtures.hostmap()), encoding="utf-8")
usage = Path(tempfile.mkdtemp()) / "usage.json"
usage.write_text(json.dumps({"weekly_pct": 40.0}), encoding="utf-8")
col = fleetfixtures.make_collector(str(state), str(hostmap), time.time, transport=fleetfixtures.FakeTransport(None),
                                   usage_file=str(usage))
col.cfg.notify = False
col.cycle()
(state / "ui-open").unlink(missing_ok=True)
