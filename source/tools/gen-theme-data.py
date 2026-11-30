"""Write huddy_theme/data/* from the code (run before building the wheel; a test checks there is no drift).

Usage: python tools/gen-theme-data.py   (from the work tree root, with packages/huddy-theme/src on sys.path)
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages/huddy-theme/src"))

from huddy_theme import PALETTES, SLATE, export  # noqa: E402
from huddy_theme.palette import SLATE_EXTRAS  # noqa: E402

DATA = ROOT / "packages/huddy-theme/src/huddy_theme/data"
DATA.mkdir(parents=True, exist_ok=True)
(DATA / "huddy-theme.css").write_text(export.css_all(), encoding="utf-8")
for p in PALETTES:
    (DATA / f"{p.id}.tcss").write_text(export.tcss(p.id), encoding="utf-8")
tokens = {p.id: p.to_dict() for p in PALETTES}
tokens["huddy"]["ansi"] = list(export.HUDDY_ANSI)
tokens["huddy"]["terminal"] = export.HUDDY_TERMINAL
(DATA / "tokens.json").write_text(json.dumps(tokens, indent=2) + "\n", encoding="utf-8")
# 0.2.0: the opt-in HUDdy Slate data files (the three default files above stay byte-identical to 0.1.0).
(DATA / "huddy-slate.css").write_text(export.css_slate(), encoding="utf-8")
(DATA / "slate.tcss").write_text(export.tcss(SLATE.id), encoding="utf-8")
slate = {SLATE.id: SLATE.to_dict()}
slate[SLATE.id]["ansi"] = list(export.SLATE_ANSI)
slate[SLATE.id]["terminal"] = export.SLATE_TERMINAL
slate[SLATE.id]["extras"] = SLATE_EXTRAS
(DATA / "tokens-slate.json").write_text(json.dumps(slate, indent=2) + "\n", encoding="utf-8")
print("wrote", sorted(x.name for x in DATA.iterdir()))
