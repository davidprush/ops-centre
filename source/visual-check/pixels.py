"""Pixel readings for the ops TUI Ghostty shots (Template 1.1 V1-V3, V14), same method as NuzeHub TUI 0.2.3: every
PNG is converted from its embedded display profile to sRGB first (Pillow ImageCms), then sampled. A glyph core is the
most common colour among the brightest ~4% of a text cell's pixels (on an accent fill: the 4% farthest from the fill).

The cell grid comes from the focused, accent-filled table row: its scanlines are the longest run of rows that are mostly
the accent colour; its left and right edges are columns 2 and cols-2 of the screen (one cell of margin, one of border).

Usage: python pixels.py <ghostty dir>   (reads cases.json and the PNGs, writes pixels.txt)
"""

from __future__ import annotations

import io
import json
import sys
from collections import Counter
from pathlib import Path

from PIL import Image, ImageCms

T = {
    "huddy": dict(bg="#080e19", surface="#0d192c", panel="#112138", fg="#c2cfdc", focus="#5ee1ff", up="#3dffa8",
                  down="#ff5470", warn="#ffb547", muted="#7d93ad"),
    "github-dark": dict(bg="#0d1117", surface="#161b22", panel="#30363d", fg="#e6edf3", focus="#4493f8", up="#3fb950",
                        down="#f85149", warn="#d29922", muted="#8b949e"),
    # S24: the opt-in HUDdy Slate (Brief S24 section 2)
    "slate": dict(bg="#090e18", surface="#10192b", panel="#16233c", fg="#d9e4f1", focus="#78c8dc", up="#3dffa8",
                  down="#ff5470", warn="#ffb547", muted="#7d93ad"),
}
SRGB = ImageCms.createProfile("sRGB")


def rgb(h: str) -> tuple[int, int, int]:
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def hx(c) -> str:
    return "#{:02x}{:02x}{:02x}".format(*c[:3])


def d(a, b) -> int:
    return max(abs(x - y) for x, y in zip(a, b, strict=False))


def lum(c) -> float:
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def load(path: Path):
    im = Image.open(path)
    icc = im.info.get("icc_profile")
    prof = "none"
    if icc:
        src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
        prof = ImageCms.getProfileDescription(src).strip()
        im = ImageCms.profileToProfile(im.convert("RGB"), src, SRGB, outputMode="RGB")
    return im.convert("RGB"), prof


def core(pixels, away=None):
    if not pixels:
        return None
    key = (lambda c: d(c, away)) if away else lum
    s = sorted(pixels, key=key, reverse=True)
    top = s[: max(3, len(s) * 4 // 100)]
    return Counter(top).most_common(1)[0][0]


def _runs(values: list[int]) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    for v in values:
        if runs and v <= runs[-1][1] + 1:
            runs[-1] = (runs[-1][0], v)
        else:
            runs.append((v, v))
    return runs


def grid(im, cols: int, sel_row: int, focus):
    """Cell geometry from the focused pane: the selected row's accent fill gives the row (the longest run of scanlines
    that are mostly accent) and the pane's two vertical accent border lines (columns 1 and cols-2) give the columns."""
    w, h = im.size
    px = im.load()
    f = rgb(focus)
    rows = [y for y in range(h) if sum(1 for x in range(0, w, 2) if d(px[x, y], f) <= 12) >= 0.06 * w]
    if not rows:
        return None
    merged: list[tuple[int, int]] = []
    for a, b in _runs(rows):
        if merged and a - merged[-1][1] <= 4:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    y0, y1 = max(merged, key=lambda r: r[1] - r[0])
    ch = y1 - y0 + 1
    mid = (y0 + y1) // 2
    xr = _runs([x for x in range(w) if d(px[x, mid], f) <= 12])
    if len(xr) < 3 or xr[0][1] - xr[0][0] > 8 or xr[-1][1] - xr[-1][0] > 8:
        return None
    left_line = (xr[0][0] + xr[0][1]) / 2
    right_line = (xr[-1][0] + xr[-1][1]) / 2
    cw = (right_line - left_line) / (cols - 3)
    return dict(x0=left_line - 1.5 * cw, y0=y0 - sel_row * ch, cw=cw, ch=ch, sel_y=y0)


def cells(im, g, cols, rows):
    px = im.load()
    for r in range(rows):
        for c in range(cols):
            x0 = int(g["x0"] + c * g["cw"])
            y0 = int(g["y0"] + r * g["ch"])
            box = [px[x, y] for y in range(max(0, y0 + 1), min(im.size[1], int(y0 + g["ch"]) - 1))
                   for x in range(max(0, x0 + 1), min(im.size[0], int(x0 + g["cw"]) - 1))]
            yield r, c, box


def measure(path: Path, case: dict) -> tuple[list[str], dict]:
    theme, cols, rows = case["theme"], case["cols"], case["rows"]
    pal = T[theme]
    im, prof = load(path)
    px = list(im.getdata())
    cnt = Counter(px)
    n = len(px)
    verdict: dict = {}
    out = [f"profile {prof} -> sRGB; {im.size[0]}x{im.size[1]} px",
           "top colours " + ", ".join(f"{hx(c)} {k * 100 // n}%" for c, k in cnt.most_common(3))]

    def exact(name: str) -> str:
        t = rgb(pal[name])
        k = cnt.get(t, 0)
        verdict[f"{name}_exact"] = bool(k)
        if k:
            return f"{name} {pal[name]}: exact, {k} px"
        near = min(cnt, key=lambda c: d(c, t))
        return f"{name} {pal[name]}: nearest {hx(near)} (delta {d(near, t)})"

    out += [exact("bg"), exact("surface"), exact("panel")]
    g = grid(im, cols, case["sel_row"], pal["focus"]) if case.get("sel_row") is not None else None
    if g:
        bgs = {rgb(pal[k]) for k in ("bg", "surface", "panel")}
        cores: Counter = Counter()
        sel = []
        top_px = int(g["y0"])
        for r, c, box in cells(im, g, cols, rows):
            if not box:
                continue
            fill = Counter(box).most_common(1)[0][0]
            if fill in bgs:
                k = core(box)
                if k and lum(k) - lum(fill) > 60 and max(k) - min(k) < 50:
                    cores[k] += 1
            elif d(fill, rgb(pal["focus"])) <= 2 and r == case["sel_row"]:
                k = core(box, away=fill)
                if k and d(k, fill) > 80:
                    sel.append((r, c, fill, k))
        out.append(f"grid cell {g['cw']:.2f}x{g['ch']} px at ({g['x0']:.1f},{g['y0']:.1f}); selected row {case['sel_row']}")
        out.append("neutral text glyph cores (cells): " + ", ".join(f"{hx(k)} x{v}" for k, v in cores.most_common(3)))
        body = max((k for k, v in cores.items() if v >= 20), key=lum, default=None)
        verdict["body"] = hx(body) if body else None
        out.append(f"body text core (brightest neutral core in >=20 cells): {hx(body) if body else 'none'} "
                   f"(target {pal['fg']})")
        if sel:
            sc = Counter(k for *_, k in sel).most_common(1)[0][0]
            sf = Counter(f for _, _, f, _ in sel).most_common(1)[0][0]
            verdict["selected"] = (hx(sc), hx(sf))
            out.append(f"accent-filled selected cells: {len(sel)} on row {case['sel_row']}; text core {hx(sc)} on fill "
                       f"{hx(sf)} (target {pal['bg']} on {pal['focus']})")
        else:
            out.append("accent-filled selected cells: none found")
        content = [p for i, p in enumerate(px) if i // im.size[0] >= top_px]
    else:
        out.append("grid: not measured for this view (no focused accent row on screen)")
        content = px
    whites = sum(1 for p in content if p == (255, 255, 255))
    verdict["white"] = whites
    out.append(f"#ffffff pixels in the content area: {whites}")
    for k in ("focus", "up", "down", "warn"):
        t = rgb(pal[k])
        near = min(cnt, key=lambda c: d(c, t))
        verdict[f"{k}_delta"] = d(near, t)
        out.append(f"{k} {pal[k]}: nearest {hx(near)} delta {d(near, t)} ({cnt[near]} px)")
    return out, verdict


def main() -> int:
    root = Path(sys.argv[1])
    meta = json.loads((root / "cases.json").read_text())
    lines = [__doc__.strip(), ""]
    table = ["| shot | bg exact | body core | selected text on fill | accent / up / down / warn delta | #ffffff |",
             "|---|---|---|---|---|---|"]
    for case in meta:
        png = root / f"{case['name']}.png"
        if not png.exists():
            lines += [f"## {case['name']}", "  missing", ""]
            continue
        out, v = measure(png, case)
        lines.append(f"## {case['name']}" + (f" ({case['forced']}: targets are informational)" if case["forced"] else ""))
        lines += ["  " + x for x in out] + [""]
        sel = " on ".join(v["selected"]) if v.get("selected") else "-"
        table.append(f"| {case['name']} | {'yes' if v.get('bg_exact') else 'no'} | {v.get('body') or '-'} | {sel} | "
                     f"{v['focus_delta']} / {v['up_delta']} / {v['down_delta']} / {v['warn_delta']} | {v['white']} |")
    lines += ["## Summary", ""] + table + [""]
    (root / "pixels.txt").write_text("\n".join(lines))
    print("\n".join(table))
    return 0


if __name__ == "__main__":
    sys.exit(main())
