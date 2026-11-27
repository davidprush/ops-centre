"""Render the Textual snapshot SVGs to PNG with WebKit (``svgshot``, built from ``svgshot.swift``).

Quick Look only gives document icons for these SVGs, and BotMachine has no browser binary, so a small WebKit
snapshotter renders them. Each SVG is copied to a temp folder with its remote ``@font-face`` URLs removed (the local
monospace font is used, nothing is fetched), wrapped in a bare HTML page and captured at its own size.

Usage: python svg2png.py <svgshot binary> <snapshot dir> <out dir> <scratch dir>
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path


def main() -> int:
    shot, src, out, scratch = (Path(a) for a in sys.argv[1:5])
    out.mkdir(parents=True, exist_ok=True)
    scratch.mkdir(parents=True, exist_ok=True)
    done = 0
    for svg in sorted(src.glob("*.svg")):
        text = svg.read_text(encoding="utf-8")
        text = re.sub(r",?\s*url\(\"?https?://[^)]*\)\s*format\(\"[a-z0-9]+\"\)", "", text)
        m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', text)
        if not m:
            print(f"no viewBox: {svg.name}")
            continue
        w, h = (int(float(v)) + 1 for v in m.groups())
        html = scratch / (re.sub(r"[^A-Za-z0-9_.-]", "_", svg.stem) + ".html")
        html.write_text("<!doctype html><html><head><meta charset='utf-8'></head>"
                        "<body style='margin:0;background:#000;overflow:hidden'>" + text
                        + "</body></html>", encoding="utf-8")
        png = out / f"{svg.stem}.png"
        r = subprocess.run([str(shot), str(html), str(png), str(w), str(h)], capture_output=True, text=True,
                           timeout=60)
        if r.returncode == 0 and png.exists():
            done += 1
        else:
            print(f"not rendered: {svg.name} (rc {r.returncode}) {r.stderr.strip()[:200]}")
    shutil.rmtree(scratch, ignore_errors=True)
    print(f"rendered {done} PNGs into {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
