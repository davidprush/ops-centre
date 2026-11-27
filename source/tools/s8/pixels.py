"""Pixel checks for S8 screenshots: exact counts of the theme background, the accent and pure white (#ffffff).

Usage: python pixels.py <out.json> <png>...   (theme from the file name: "github-dark" -> GitHub Dark, else HUDdy)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

THEMES = {"huddy": {"bg": (0x08, 0x0E, 0x19), "accent": (0x5E, 0xE1, 0xFF)},
          "github-dark": {"bg": (0x0D, 0x11, 0x17), "accent": (0x44, 0x93, 0xF8)}}
WHITE = (255, 255, 255)


def hexc(rgb: tuple[int, ...]) -> str:
    return "#" + "".join(f"{v:02x}" for v in rgb[:3])


def check(path: Path) -> dict[str, object]:
    theme = "github-dark" if "github-dark" in path.name else "huddy"
    im = Image.open(path).convert("RGB")
    w, h = im.size
    counts: dict[tuple[int, int, int], int] = {}
    for c, rgb in im.getcolors(maxcolors=w * h) or []:
        counts[rgb] = c
    t = THEMES[theme]
    total = w * h
    bg, accent, white = counts.get(t["bg"], 0), counts.get(t["accent"], 0), counts.get(WHITE, 0)
    near_white = sum(c for rgb, c in counts.items() if min(rgb) >= 245)
    return {"file": path.name, "size": f"{w}x{h}", "theme": theme, "bg_hex": hexc(t["bg"]),
            "bg_pixels": bg, "bg_pct": round(100.0 * bg / total, 2), "accent_hex": hexc(t["accent"]),
            "accent_pixels": accent, "white_ffffff_pixels": white, "near_white_ge245_pixels": near_white,
            "sample_10_10": hexc(im.getpixel((10, 10))),
            "pass": bg > 0 and accent > 0 and white == 0}


def main(argv: list[str]) -> int:
    results = [check(Path(p)) for p in argv[2:]]
    Path(argv[1]).write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    for r in results:
        print(f"{'PASS' if r['pass'] else 'FAIL'}  {r['file']}: bg {r['bg_hex']} {r['bg_pct']}% | accent "
              f"{r['accent_hex']} {r['accent_pixels']} px | #ffffff {r['white_ffffff_pixels']} px")
    return 0 if all(r["pass"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
