"""0.13.6 visual checks on Textual SVG captures: #ffffff cells, the lowest text contrast on screen (WCAG), the menubar
and statusbar contrast, and a text dump. Usage: svgcheck136.py <svg dir> <report>"""
import html, re, sys
from pathlib import Path
CW, RH = 12.2, 24.4


def lum(h):
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def grid(svg):
    css = {m[1]: m[2].lower() for m in re.finditer(r"\.terminal-(?:\d+-)?(r\d+) \{ fill: (#[0-9a-fA-F]{6})", svg)}
    bg, cells = {}, {}
    for m in re.finditer(r'<rect fill="(#[0-9a-fA-F]{6})" x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="[\d.]+"', svg):
        x, y, w = float(m[2]), float(m[3]), float(m[4])
        for c in range(round(x / CW), round((x + w) / CW)):
            bg[(round((y - 1.5) / RH), c)] = m[1].lower()
    for m in re.finditer(r'<text class="terminal-(?:\d+-)?(r\d+)" x="([\d.]+)" y="([\d.]+)" textLength="[\d.]+"[^>]*>([^<]*)</text>', svg):
        row, c0 = round((float(m[3]) - 20) / RH), round(float(m[2]) / CW)
        for i, ch in enumerate(html.unescape(m[4])):
            cells[(row, c0 + i)] = (ch, css.get(m[1], "?"))
    return cells, bg


out = []
summary = []
for f in sorted(Path(sys.argv[1]).glob("*.svg")):
    cells, bg = grid(f.read_text())
    rows = 1 + max(k[0] for k in bg) if bg else 0
    whites_fg = sum(1 for (ch, fg) in cells.values() if fg == "#ffffff" and ch.strip())
    whites_bg = sum(1 for v in bg.values() if v == "#ffffff")
    pairs = {}
    for k, (ch, fg) in cells.items():
        if ch.strip() and fg.startswith("#") and k in bg:
            r = ratio(fg, bg[k]); key = (fg, bg[k]); pairs.setdefault(key, [r, 0, k[0]]); pairs[key][1] += 1
    low = sorted((v[0], k, v[1], v[2]) for k, v in pairs.items())
    bars = [v for v in low if v[3] in (0, rows - 1)]
    worst = low[0][0] if low else 0
    barw = bars[0][0] if bars else 0
    summary.append(f"{f.stem:44} white-fg={whites_fg:3} white-bg={whites_bg:3} min-text={worst:5.2f} bars-min={barw:5.2f} "
                   f"pairs<4.5={sum(1 for v in low if v[0] < 4.5)}")
    out.append(f"## {f.stem}")
    for r, (fg, b), n, row in low[:4]:
        out.append(f"   {r:5.2f}:1  {fg} on {b}  ({n} glyphs, first row {row})")
    text = ["".join(cells.get((r, c), (" ",))[0] for c in range(0, 1 + max((k[1] for k in cells if k[0] == r), default=0))).rstrip()
            for r in range(rows)]
    out += ["   | " + t for t in text] + [""]
Path(sys.argv[2]).write_text("\n".join(summary) + "\n\n" + "\n".join(out) + "\n")
print("\n".join(summary))
