'''Ops Centre 0.14.1 (item 15): pressing a role chip (the NuzeHub server / ops collector status lines) threw
TypeError: Cannot read properties of null (reading 'from'). endDrag() cleared the drag and then dropCard() read
drag.from. The source card is now passed in. The headless test runs when Playwright and a Chromium are available
(OPS_PLAYWRIGHT_NODE_MODULES, OPS_CHROME); the release suite sets both.'''

from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest
from webhelpers import LIVE_NOW, build_state

from ops_agent.relocfleet import make_fleet
from ops_web import render
from ops_web.actions import ActionsBackend
from ops_web.server import app_for, serve_in_thread

STATIC = Path(render.__file__).parent / 'static'
SCRIPT = Path(__file__).resolve().parents[3] / 'visual-check' / 'role-click.mjs'


def test_drop_card_never_reads_the_cleared_drag() -> None:
    js = (STATIC / 'ops.js').read_text()
    assert 'function dropCard(x, y, from)' in js and 'c !== from ? c : null' in js
    assert 'c !== drag.from' not in js
    assert 'dropCard(ev.clientX, ev.clientY, drag.from)' in js and 'dropCard(ev.clientX, ev.clientY, d.from)' in js


@pytest.mark.skipif(not (os.environ.get('OPS_PLAYWRIGHT_NODE_MODULES') and os.environ.get('OPS_CHROME')
                         and shutil.which('node')), reason='no Playwright / Chromium here')
def test_headless_press_on_the_status_lines_has_zero_console_errors(tmp_path: Path) -> None:
    run = tmp_path / 'run'
    run.mkdir()
    shutil.copy(SCRIPT, run / 'role-click.mjs')
    (run / 'node_modules').symlink_to(os.environ['OPS_PLAYWRIGHT_NODE_MODULES'])
    (tmp_path / 'st').mkdir()
    state, hm = build_state(tmp_path / 'st')
    f = make_fleet(tmp_path / 'afleet', files=3)
    backend = ActionsBackend(f.root, clock=lambda: datetime(2026, 12, 5, 16, 10, tzinfo=UTC),
                             probe=lambda a, p: {'ping': True, 'ssh': True})
    srv, _ = serve_in_thread(app_for(state, hm, clock=lambda: LIVE_NOW, actions=backend), '127.0.0.1', 0)
    try:
        r = subprocess.run([shutil.which('node') or 'node', str(run / 'role-click.mjs'),
                            f'http://127.0.0.1:{int(srv.server_address[1])}', os.environ['OPS_CHROME'],
                            str(tmp_path / 'res.json')], capture_output=True, text=True, timeout=300, check=False)
    finally:
        srv.shutdown()
        srv.server_close()
    res = json.loads((tmp_path / 'res.json').read_text()) if (tmp_path / 'res.json').exists() else {}
    assert r.returncode == 0 and res.get('failures') == [] and res.get('errors') == [], (r.stdout[-1500:], r.stderr[-1500:])
    assert res['clicked'] >= 2
