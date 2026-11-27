"""Write huddy_theme/data/* from the code (run before building the wheel; a test checks there is no drift).

Usage: python tools/gen-theme-data.py   (from the work tree root, with packages/huddy-theme/src on sys.path)
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages/huddy-theme/src"))

from huddy_theme import PALETTES, export  # noqa: E402

DATA = ROOT / "packages/huddy-theme/src/huddy_theme/data"
DATA.mkdir(parents=True, exist_ok=True)
(DATA / "huddy-theme.css").write_text(export.css_all(), encoding="utf-8")
for p in PALETTES:
    (DATA / f"{p.id}.tcss").write_text(export.tcss(p.id), encoding="utf-8")
tokens = {p.id: p.to_dict() for p in PALETTES}
tokens["huddy"]["ansi"] = list(export.HUDDY_ANSI)
tokens["huddy"]["terminal"] = export.HUDDY_TERMINAL
(DATA / "tokens.json").write_text(json.dumps(tokens, indent=2) + "\n", encoding="utf-8")
print("wrote", sorted(x.name for x in DATA.iterdir()))
