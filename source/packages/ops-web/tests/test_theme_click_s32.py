"""Ops Centre 0.14.1 (item 12): one source of truth for the theme.

Root cause of David's bug: Ops.app's View > Theme put ?theme=slate in the address; the page's switch changed only
data-theme and localStorage; every navigation (a card, a row, a filter) copied location.search, so the stale
?theme=slate went back to the server, which renders the theme in the address.

The static tests below always run. The headless click-through (visual-check/theme-click.mjs) runs when Playwright
and a Chromium are available: OPS_PLAYWRIGHT_NODE_MODULES (a node_modules folder with playwright) and
OPS_CHROME (the browser executable); the release suite sets both.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from webhelpers import build_state, start

from ops_web import render

STATIC = Path(render.__file__).parent / "static"
SCRIPT = Path(__file__).resolve().parents[3] / "visual-check" / "theme-click.mjs"


def test_no_navigation_carries_a_theme() -> None:
    ops, gb = (STATIC / "ops.js").read_text(), (STATIC / "grokbot.js").read_text()
    assert "q.delete('theme');  // 0.14.1 (item 12): never carry a theme in the address" in ops
    assert "q.delete('theme');  // 0.14.1 (item 12)" in gb
    for js in (ops, gb):
        assert "window.opsTheme.set(t)" in js and "window.opsTheme.strip(" in js and "window.opsTheme.onChange(" in js


def test_boot_saves_an_explicit_theme_and_drops_it_from_the_address() -> None:
    boot = (STATIC / "boot.js").read_text()
    assert "if (asked) {\n    save(asked);\n    try { history.replaceState(" in boot
    assert "window.webkit.messageHandlers.opsTheme.postMessage(t)" in boot
    assert "window.opsSetTheme = function (t) { return apply(t, 'app'); };" in boot
    assert "#ffffff" not in boot.lower()


def test_ops_app_has_one_theme() -> None:
    swift = (Path(__file__).resolve().parents[3] / "apps" / "ops-app" / "main.swift").read_text()
    assert 'config.userContentController.add(self, name: "opsTheme")' in swift
    assert swift.count('config.userContentController.add(self, name: "opsTheme")') == 2  # both windows
    assert "var currentTheme: String { return theme }" in swift
    assert 'UserDefaults.standard.set(t, forKey: "theme")' in swift  # survives a relaunch
    assert "o.host == options.url.host, o.port == want" in swift  # only the ops-web origin may set it
    assert "options.url = c.url!\n        applyChrome()\n        load()" not in swift  # the old reload-with-?theme= pick


@pytest.mark.skipif(not (os.environ.get("OPS_PLAYWRIGHT_NODE_MODULES") and os.environ.get("OPS_CHROME")
                         and shutil.which("node")), reason="no Playwright / Chromium here")
def test_headless_click_through_keeps_the_theme(tmp_path: Path) -> None:
    run = tmp_path / "run"
    run.mkdir()
    shutil.copy(SCRIPT, run / "theme-click.mjs")
    (run / "node_modules").symlink_to(os.environ["OPS_PLAYWRIGHT_NODE_MODULES"])
    (tmp_path / "st").mkdir()
    state, hm = build_state(tmp_path / "st")
    srv, c = start(state, hm)
    try:
        r = subprocess.run([shutil.which("node") or "node", str(run / "theme-click.mjs"), f"http://127.0.0.1:{c.port}",
                            os.environ["OPS_CHROME"], str(tmp_path / "res.json"), "3"],
                           capture_output=True, text=True, timeout=600, check=False)
    finally:
        srv.shutdown()
        srv.server_close()
    res = json.loads((tmp_path / "res.json").read_text()) if (tmp_path / "res.json").exists() else {}
    assert r.returncode == 0 and res.get("failures") == [], (r.stdout[-2000:], r.stderr[-2000:])
    assert res["clicks"] >= 20 and res["checks"] >= 20


@pytest.mark.skipif(not (os.environ.get('OPS_PLAYWRIGHT_NODE_MODULES') and os.environ.get('OPS_CHROME')
                         and shutil.which('node')), reason='no Playwright / Chromium here')
def test_open_with_theme_slate_switch_to_huddy_click_everywhere_stays_huddy(tmp_path: Path) -> None:
    run = tmp_path / 'run'
    run.mkdir()
    shutil.copy(SCRIPT.parent / 'theme-url.mjs', run / 'theme-url.mjs')
    (run / 'node_modules').symlink_to(os.environ['OPS_PLAYWRIGHT_NODE_MODULES'])
    (tmp_path / 'st').mkdir()
    state, hm = build_state(tmp_path / 'st')
    srv, c = start(state, hm)
    try:
        r = subprocess.run([shutil.which('node') or 'node', str(run / 'theme-url.mjs'), f'http://127.0.0.1:{c.port}',
                            os.environ['OPS_CHROME'], str(tmp_path / 'res.json')],
                           capture_output=True, text=True, timeout=300, check=False)
    finally:
        srv.shutdown()
        srv.server_close()
    res = json.loads((tmp_path / 'res.json').read_text()) if (tmp_path / 'res.json').exists() else {}
    assert r.returncode == 0 and res.get('failures') == [], (r.stdout[-2000:], r.stderr[-2000:])
    assert res['checks'] >= 8
