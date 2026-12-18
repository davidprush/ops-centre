"""Side-by-side image: the vision infographic (left) and the S8 ops-web screenshot (right), same height.

Usage: python sidebyside.py <infographic.png> <s8.png> <out.png>
"""

from __future__ import annotations

import sys

from PIL import Image, ImageDraw

BG = (0x08, 0x0E, 0x19)
LABEL = (0x93, 0xA8, 0xBF)


def main(argv: list[str]) -> int:
    left, right = Image.open(argv[1]).convert("RGB"), Image.open(argv[2]).convert("RGB")
    h = 1080
    left = left.resize((round(left.width * h / left.height), h), Image.Resampling.LANCZOS)
    right = right.resize((round(right.width * h / right.height), h), Image.Resampling.LANCZOS)
    gap, top = 24, 40
    out = Image.new("RGB", (left.width + right.width + gap * 3, h + top + gap), BG)
    out.paste(left, (gap, top))
    out.paste(right, (gap * 2 + left.width, top))
    d = ImageDraw.Draw(out)
    d.text((gap, 12), "Vision infographic (reference, illustrative values)", fill=LABEL)
    d.text((gap * 2 + left.width, 12), "S8 ops-web 0.1.0, 1920x1080, HUDdy, live fake fleet (read-only)", fill=LABEL)
    out.save(argv[3], optimize=True)
    print(f"wrote {argv[3]} {out.width}x{out.height}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
