"""S16.1 offline local view (Spec 2.1 §5.3): what Ops.app shows on a Mac that cannot reach ops-web.

``ops-agent local-view --html [--last-seen ISO]`` renders this Mac's own agent sample as one self-contained page with
an ``OFFLINE · last seen …`` banner (ET), and nothing actionable: no buttons, no forms, no scripts, no links out.
Colours are the HUDdy Soft Contrast tokens (background ``#080e19``, accent ``#5ee1ff``, dark text on the accent),
with ``--theme github-dark`` the GitHub Dark tokens, or with ``--theme slate`` the opt-in HUDdy Slate tokens
(background ``#06090f``, accent ``#78c8dc``, dark text on the accent); never ``#ffffff``.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from html import escape
from typing import Any
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
THEMES = {  # (background, text, muted, hairline, accent, on_accent) from the huddy-theme tokens
    "huddy": ("#080e19", "#d6e4f2", "#7d93ad", "#1b2e41", "#5ee1ff", "#080e19"),
    "github-dark": ("#0d1117", "#e6edf3", "#8b949e", "#30363d", "#4493f8", "#0d1117"),
    "slate": ("#06090f", "#d9e4f1", "#7d93ad", "#162139", "#78c8dc", "#090e18"),
}
CSS = ("body{{margin:0;background:{0};color:{1};font:14px -apple-system,BlinkMacSystemFont,sans-serif}}"
       ".bar{{background:{4};color:{5};font-weight:700;letter-spacing:.08em;padding:10px 18px}}"
       "main{{padding:18px;max-width:980px}}h1{{font-size:18px;margin:0 0 4px}}.sub{{color:{2};font-size:12px}}"
       "table{{border-collapse:collapse;margin-top:14px;width:100%}}td,th{{text-align:left;padding:6px 10px;"
       "border-bottom:1px solid {3}}}th{{color:{2};font-weight:400;width:200px}}.note{{color:{2};"
       "font-size:12px;margin-top:16px}}")


def et_text(iso: str | None) -> str:
    if not iso:
        return "never"
    try:
        when = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return "unknown"
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return when.astimezone(ET).strftime("%b %-d, %Y, %-I:%M %p ET")


def render(sample: dict[str, Any], last_seen: str | None, theme: str = "huddy") -> str:
    e = escape
    ram = sample.get("ram") or {}
    disks = ", ".join(f"{d.get('volume')}: {d.get('free_gb')} GB free" for d in sample.get("disks") or []) or "\u2014"
    apps = ", ".join(f"{k} {v}" for k, v in sorted((sample.get("apps") or {}).items())) or "\u2014"
    models = sample.get("models") or {}
    rows = [("Sampled", et_text(str(sample.get("sampled_at") or ""))),
            ("CPU", f"{sample.get('cpu_pct', 0)} %"),
            ("Memory", f"{ram.get('used_mb', 0)} / {ram.get('total_mb', 0)} MB"),
            ("Swap used", f"{float(sample.get('swap_used_mb') or 0):.2f} MB"),
            ("Disks", disks), ("Apps", apps),
            ("Ollama", str(models.get("ollama") if not isinstance(models.get("ollama"), dict) else "answering")),
            ("Thunderbolt link", str(((sample.get("network") or {}).get("thunderbolt") or {}).get("link") or "\u2014"))]
    body = "".join(f"<tr><th>{e(k)}</th><td>{e(v)}</td></tr>" for k, v in rows)
    host = e(str(sample.get("host") or "this Mac"))
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>Ops Centre \u00b7 offline</title>"
            f"<style>{CSS.format(*THEMES.get(theme, THEMES['huddy']))}</style></head><body>"
            "<div class=\"bar\" role=\"status\">OFFLINE \u00b7 last seen "
            f"{e(et_text(last_seen))}</div><main><h1>{host} \u00b7 local view</h1><div class=\"sub\">"
            "This Mac's own agent sample. The collector (ops-web on AirHub) cannot be reached.</div>"
            f"<table>{body}</table>"
            "<p class=\"note\">Read-only: no actions are available offline.</p></main></body></html>")


def local_view(config: str | None, last_seen: str | None, theme: str = "huddy") -> str:
    from .config import load_config
    from .sample import collect

    sample = json.loads(json.dumps(collect(load_config(config))))
    return render(sample, last_seen, theme)
