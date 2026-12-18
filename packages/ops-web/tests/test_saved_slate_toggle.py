"""Held offline-theme prep: a saved Slate theme must show a highlighted Slate toggle."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from ops_web import assets

JS_SIM = r'''
const fs = require('fs');
const ops = fs.readFileSync(process.argv[1], 'utf8');
function mockDom(initialTheme, hasSlateLink) {
  const links = [];
  function link(init) {
    const a = {
      textContent: init.text || '',
      attrs: Object.assign({}, init.attrs || {}),
      getAttribute(k) { return this.attrs[k]; },
      setAttribute(k, v) { this.attrs[k] = v; },
      removeAttribute(k) { delete this.attrs[k]; },
      remove() { const i = links.indexOf(this); if (i >= 0) links.splice(i, 1); },
    };
    return a;
  }
  if (hasSlateLink) {
    links.push(link({attrs: {'data-theme-set': 'slate'}}));
  }
  const nav = {
    querySelector(sel) {
      if (sel === '[data-theme-set="slate"]') {
        return links.find((l) => l.getAttribute('data-theme-set') === 'slate') || null;
      }
      return null;
    },
    appendChild(a) { links.push(a); return a; },
  };
  const document = {
    querySelector(sel) { return sel === '.theme-toggle' ? nav : null; },
    querySelectorAll(sel) { return sel === '[data-theme-set]' ? links : []; },
    createElement() { return link({attrs: {}}); },
  };
  const root = { getAttribute() { return initialTheme; } };
  const start = ops.indexOf('function ensureSlateToggle');
  const markEnd = ops.indexOf('function setTheme');
  if (start < 0 || markEnd < 0) { console.error('MISSING_FUNCS'); process.exit(1); }
  const fn = ops.slice(start, markEnd);
  const runner = new Function('document', 'root', fn + '; ensureSlateToggle(root.getAttribute("data-theme")); mark(); return document.querySelectorAll("[data-theme-set]");');
  return runner(document, root);
}
const added = mockDom('slate', false);
const slate = added.find((l) => l.getAttribute('data-theme-set') === 'slate');
if (!slate) { console.error('NO_LINK'); process.exit(1); }
if (slate.getAttribute('aria-current') !== 'true') { console.error('NO_CURRENT'); process.exit(1); }
if (slate.getAttribute('data-theme-injected') !== 'true') { console.error('NOT_INJECTED'); process.exit(1); }
const hid = mockDom('huddy', false);
if (hid.some((l) => l.getAttribute('data-theme-set') === 'slate')) { console.error('LEAK'); process.exit(1); }
const keep = mockDom('huddy', true);
const leftover = keep.find((l) => l.getAttribute('data-theme-set') === 'slate');
if (!leftover) { console.error('DROPPED_SERVER_LINK'); process.exit(1); }
if (leftover.getAttribute('aria-current') === 'true') { console.error('WRONG_CURRENT'); process.exit(1); }
console.log('JS_TOGGLE_OK');
'''


def test_ops_and_grokbot_scripts_include_ensure_slate_toggle() -> None:
    js = Path(assets.__file__).parent / "static"
    for name in ("ops.js", "grokbot.js"):
        src = (js / name).read_text()
        assert "function ensureSlateToggle" in src
        assert "data-theme-injected" in src


def test_saved_slate_theme_gets_a_highlighted_toggle() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not available for the toggle simulation")
    ops_js = Path(assets.__file__).parent / "static" / "ops.js"
    r = subprocess.run([node, "-e", JS_SIM, str(ops_js)], capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "JS_TOGGLE_OK" in r.stdout
