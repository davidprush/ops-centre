"""0.13.10 (David's review of 0.13.9): the Computer actions panel never covers card content at any window size. Below
1600 px it follows the cards; ops.js pins it to the bottom of the window only while the whole panel fits below every
card at the top of the page."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ops_web import render

STATIC = Path(render.__file__).parent / "static"


def _css() -> str:
    return (STATIC / "ops.css").read_text()


def _tail() -> str:
    css = _css()
    return css[css.index("/* 0.13.10") :]


def test_the_panel_is_unpinned_by_default_below_1600() -> None:
    tail = _tail()
    m = re.search(r"@media \(max-width: 1599px\) \{\s*\.fleet > \.actions \{([^}]*)\}", tail)
    assert m is not None
    assert "position: relative" in m.group(1) and "bottom: auto" in m.group(1) and "sticky" not in m.group(1)
    # it comes after the 0.13.8 pinned rule and the 0.13.9 short-window rule, so it wins over both
    css = _css()
    assert (
        css.index("/* 0.13.10")
        > css.index("(max-height: 800px)")
        > css.index("0.13.8: when the Computer actions panel")
    )


def test_only_the_pin_class_pins_it() -> None:
    tail = _tail()
    m = re.search(r"\.fleet > \.actions\.pin \{([^}]*)\}", tail)
    assert m is not None and "position: sticky" in m.group(1) and "bottom: 0" in m.group(1)
    assert tail.count("sticky") == 1 and "#ffffff" not in tail.lower()


def _fit_js() -> str:
    js = (STATIC / "ops.js").read_text()
    i = js.index("/* ops-web 0.13.10")
    return js[i:]


def test_ops_js_pins_only_when_the_panel_fits_below_the_cards() -> None:
    src = _fit_js()
    assert "classList.toggle('pin', pin)" in src and "max-width: 1599px" in src
    assert "fetch(" not in src and "XMLHttpRequest" not in src  # layout only: no request


SIM = r"""
const fs = require('fs');
const all = fs.readFileSync(process.argv[1], 'utf8');
const src = all.slice(all.indexOf('/* ops-web 0.13.10'));
function run(cardsBottom, panelH, viewH, narrow, scrollY, hidden) {
  const cls = new Set();
  const panel = { offsetHeight: panelH, classList: { contains: (c) => cls.has(c), toggle: (c, on) => { if (on) cls.add(c); else cls.delete(c); } } };
  const cards = { getBoundingClientRect: () => ({ bottom: cardsBottom - scrollY }) };
  const document = { body: {}, getElementById: () => null,
    querySelector: (s) => (s === '.fleet > .actions' ? panel : s === '.fleet .cards' ? cards : null) };
  const window = { innerHeight: viewH, scrollY: scrollY, matchMedia: () => ({ matches: narrow }),
    addEventListener: () => {}, requestAnimationFrame: (f) => { if (!hidden) f(); }, setTimeout: (f) => f() };
  new Function('window', 'document', src)(window, document);
  return cls.has('pin');
}
const cases = [
  [776, 69, 900, true, 0, true],     // 1440x900, actions off: fits below the cards -> pinned (as 0.13.8)
  [776, 213, 900, true, 0, false],   // 1440x900, actions on: would cover the drive rows -> follows the cards
  [776, 213, 900, true, 300, false], // the same after scrolling (the check does not depend on the scroll)
  [800, 69, 800, true, 0, false],    // 1280x800
  [1213, 69, 768, true, 0, false],   // 1024x768
  [776, 69, 1050, false, 0, false],  // 1600 px and wider: the side panel, never pinned
  [823, 69, 900, true, 0, true],     // exactly fits (8 px gap)
  [824, 69, 900, true, 0, false],
];
for (const [cb, ph, vh, nar, sy, want] of cases) {
  for (const hidden of [false, true]) {  // hidden: a background window that gets no animation frames
    const got = run(cb, ph, vh, nar, sy, hidden);
    if (got !== want) { console.error('CASE', cb, ph, vh, nar, sy, hidden, 'got', got); process.exit(1); }
  }
}
console.log('FIT_OK');
"""


def test_fit_simulation() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not available for the fit simulation")
    tmp = STATIC / "ops.js"
    r = subprocess.run([node, "-e", SIM, str(tmp)], capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "FIT_OK" in r.stdout


def test_label_wrapping_is_kept_from_0139() -> None:
    assert render.breakable("tb.host-a.example.test") == "tb.<wbr>host-a.<wbr>example.<wbr>test"
    css = _css()
    assert "0.13.9: host and path labels" in css and "text-overflow: clip" in css


def test_fit_runs_without_animation_frames() -> None:
    """A hidden window (WKWebView in the background) gets no requestAnimationFrame callbacks: fit() also runs on a timer."""
    js = (STATIC / "ops.js").read_text(encoding="utf-8")
    part = js[js.index("/* ops-web 0.13.10:") :]
    soon = part[part.index("function soon()") : part.index("window.opsFitActions")]
    assert "window.setTimeout(fit, 120)" in soon
    assert "window.requestAnimationFrame(fit)" in soon
    assert "queued = false;" in part[part.index("function fit()") : part.index("function soon()")]
