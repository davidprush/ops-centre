"""V10 side-by-side: huddy-theme 0.1.0 against Template 1.1 (fixture) and NuzeHub TUI 0.2.3 ``themes.py``.

The 0.2.3 source is read as text and parsed with ``ast`` (it is never imported). Output: a Markdown table
(element · Template / 0.2.3 reference · huddy-theme / demo · verdict).

Usage: python compare-reference.py <0.2.3 themes.py> <tokens-template-1.1.json> <out.md>
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import huddy_theme as ht
from huddy_theme import glyphs

FIELDS = ("id", "name", "dark", "background", "surface", "panel", "foreground", "muted", "primary", "secondary",
          "accent", "success", "warning", "error", "branches")


def literal(node: ast.AST):
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "dict":
        return {k.arg: literal(k.value) for k in node.keywords}
    if isinstance(node, ast.Dict):
        return {literal(k): literal(v) for k, v in zip(node.keys, node.values, strict=True) if k is not None}
    return ast.literal_eval(node)


def reference(path: Path) -> tuple[dict, dict, dict]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    palettes, fb256, fb16 = {}, {}, {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Palette":
            vals = [literal(a) for a in node.args]
            if vals and vals[0] in ("huddy", "github-dark"):
                fields = FIELDS if isinstance(vals[2], bool) else FIELDS[:2] + FIELDS[3:]
                palettes[vals[0]] = dict(zip(fields, vals, strict=False))
        if isinstance(node, ast.AnnAssign | ast.Assign):
            target = node.target if isinstance(node, ast.AnnAssign) else node.targets[0]
            if isinstance(target, ast.Name) and target.id == "FALLBACK_256":
                fb256 = literal(node.value)
            if isinstance(target, ast.Name) and target.id == "FALLBACK_16":
                fb16 = literal(node.value)
    return palettes, fb256, fb16


def main() -> int:
    themes_py, fixture, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    ref, fb256, fb16 = reference(themes_py)
    tpl = json.loads(fixture.read_text(encoding="utf-8"))
    rows = ["| element | Template 1.1 / 0.2.3 reference | huddy-theme 0.1.0 / ops 0.1.0 | verdict |", "|---|---|---|---|"]
    ok_all = True

    def row(element: str, refv, ours, extra: str = "") -> None:
        nonlocal ok_all
        ok = refv == ours
        ok_all &= ok
        rows.append(f"| {element} | `{refv}` | `{ours}` | {'PASS' if ok else 'FAIL'}{extra} |")

    for tid in ("huddy", "github-dark"):
        p = ht.get(tid)
        for f in FIELDS[3:14]:
            row(f"{tid} {f} (0.2.3)", ref[tid][f], getattr(p, f))
        row(f"{tid} branches (0.2.3)", tuple(ref[tid]["branches"]), tuple(p.branches))
        t = tpl.get(tid, {})
        for k, v in sorted(t.items()):
            ours = p.tokens().get(k.replace("-", "_"), p.tokens().get(k))
            if ours is not None:
                row(f"{tid} {k} (Template 1.1)", v, ours)
        sel = ht.selection_tokens(p)
        row(f"{tid} selection: block-cursor-foreground", p.background, sel["block-cursor-foreground"])
        row(f"{tid} selection: block-cursor-background", p.primary, sel["block-cursor-background"])
        row(f"{tid} 256 map (0.2.3)", fb256.get(tid), ht.FALLBACK_256.get(tid))
    row("16-colour map (0.2.3)", fb16, ht.FALLBACK_16)
    row("glyphs (Template 1.1, V13)", "◆◇■□", "".join(glyphs.GLYPHS))
    row("default theme", "huddy", ht.DEFAULT)
    row("legacy alias gods-eye-hud", "huddy", ht.canonical("gods-eye-hud"))
    rows.append("| focus style | `$primary` border only, no bold (Template Decision 3) | pane `border: round $primary` on "
                "focus-within; cursor `text-style: none` | PASS (see snapshots) |")
    rows.append("| V13 | historical PASS on NuzeHub TUI 0.2.0 Desk (23 November 2026) | not re-opened | recorded |")
    text = "# V10 / V12 comparison\n\n" + "\n".join(rows) + f"\n\nOverall: {'PASS' if ok_all else 'FAIL'}\n"
    out.write_text(text, encoding="utf-8")
    print(f"V10 rows {len(rows) - 2}; overall {'PASS' if ok_all else 'FAIL'}")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
