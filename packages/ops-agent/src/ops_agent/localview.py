"""S16.1 offline local view (Spec 2.1 §5.3): what Ops.app shows on a Mac that cannot reach ops-web.

``ops-agent local-view --html [--last-seen ISO]`` renders this Mac's own agent sample as one self-contained page with
an ``OFFLINE · last seen …`` status chip (ET), and nothing actionable: no buttons, no forms, no scripts, no links out.

0.11.2 (Ops Centre 0.13.7): the page is drawn like an ops-web card instead of a bare table: the HUDdy fonts (IBM Plex
Sans / Mono, then the system fonts), the dark HUDdy surfaces, a hairline frame, an amber outlined ``Offline`` chip in
place of the bright accent banner, a compact grid of stat tiles (no large empty area), and readable units: memory
``17.2 / 24 GB``, swap ``0 MB`` / ``1.3 GB``. Colours are the HUDdy Soft Contrast tokens (background ``#080e19``,
accent ``#5ee1ff``), with ``--theme github-dark`` the GitHub Dark tokens, or with ``--theme slate`` the opt-in HUDdy
Slate tokens (background ``#06090f``, accent ``#78c8dc``); never ``#ffffff``.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from html import escape
from typing import Any
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
# (background, surface, raised, line, text, ink, muted, accent, warn, ok) from the huddy-theme tokens
THEMES = {
    "huddy": ("#080e19", "#0d192c", "#112138", "#1b2e41", "#c2cfdc", "#d6e4f2", "#7d93ad", "#5ee1ff", "#ffb547",
              "#3dffa8"),
    "github-dark": ("#0d1117", "#161b22", "#21262d", "#30363d", "#e6edf3", "#e6edf3", "#8b949e", "#4493f8", "#d29922",
                    "#3fb950"),
    # 0.11.4 (Ops Centre 0.14.1, item 14): Slate is GitHub Dark
    "slate": ("#0d1117", "#161b22", "#21262d", "#30363d", "#e6edf3", "#e6edf3", "#8b949e", "#4493f8", "#d29922",
              "#3fb950"),
}
SANS = '"IBM Plex Sans",-apple-system,BlinkMacSystemFont,"SF Pro Text","Helvetica Neue",sans-serif'
MONO = '"IBM Plex Mono","SF Mono",ui-monospace,Menlo,monospace'
CSS = ("*{{box-sizing:border-box;margin:0;padding:0}}"
       "html,body{{background:{0};color:{4};font:14px/1.4 " + SANS + ";-webkit-font-smoothing:antialiased}}"
       "main{{max-width:880px;margin:24px auto;padding:20px 22px;border:1px solid {3};border-radius:18px;"
       "background:{1}}}"
       ".kicker{{display:flex;align-items:center;gap:10px;font:600 12px " + MONO + ";letter-spacing:.16em;"
       "text-transform:uppercase;color:{7};margin-bottom:8px}}"
       ".dot{{width:8px;height:8px;border-radius:50%;background:{8}}}"
       "header{{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;margin-bottom:16px}}"
       "h1{{font-size:22px;font-weight:600;color:{5};line-height:1.2;white-space:nowrap}}"
       ".sub{{color:{6};font-size:12.5px;margin-top:4px}}"
       ".chip{{font:500 10px " + MONO + ";letter-spacing:.08em;text-transform:uppercase;padding:4px 10px;"
       "border-radius:999px;border:1px solid {8};color:{8};background:{0};white-space:nowrap}}"
       ".grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:12px}}"
       ".stat{{background:{0};border:1px solid {3};border-radius:12px;padding:10px 12px;min-width:0}}"
       ".k{{font:10px " + MONO + ";letter-spacing:.12em;text-transform:uppercase;color:{6}}}"
       ".v{{font:600 15px " + MONO + ";color:{5};margin-top:4px;overflow-wrap:normal}}"
       ".v.ok{{color:{9}}}.v.muted{{color:{6};font-weight:400}}"
       "h2{{font:600 11px " + MONO + ";letter-spacing:.16em;text-transform:uppercase;color:{7};margin:18px 0 8px}}"
       ".row{{display:flex;justify-content:space-between;gap:12px;padding:6px 0;border-bottom:1px solid {3};"
       "font-size:13px}}.row span:first-child{{color:{6}}}.row span:last-child{{color:{5};font-family:" + MONO + "}}"
       ".note{{color:{6};font-size:12px;margin-top:16px;line-height:1.5}}")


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


def _num(v: Any) -> float:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


def gb_text(mb: Any) -> str:
    """``17.2`` for 17628 MB, ``24`` for 24576 MB (one decimal, no trailing ``.0``)."""
    return f"{_num(mb) / 1024:.1f}".removesuffix(".0")


def memory_text(ram: dict[str, Any]) -> str:
    """``17.2 / 24 GB``."""
    return f"{gb_text(ram.get('used_mb'))} / {gb_text(ram.get('total_mb'))} GB"


def swap_text(mb: Any) -> str:
    """``0 MB``, ``512 MB``, ``1.3 GB``."""
    v = _num(mb)
    return f"{v:.0f} MB" if v < 1024 else f"{v / 1024:.1f} GB"


def render(sample: dict[str, Any], last_seen: str | None, theme: str = "huddy") -> str:
    e = escape
    ram = sample.get("ram") or {}
    models = sample.get("models") or {}
    ollama = models.get("ollama")
    ollama_text = "answering" if isinstance(ollama, dict) else str(ollama or "\u2014")
    tb = str(((sample.get("network") or {}).get("thunderbolt") or {}).get("link") or "\u2014")
    stats = [("CPU", f"{_num(sample.get('cpu_pct')):.0f} %", ""), ("Memory", memory_text(ram), ""),
             ("Swap used", swap_text(sample.get("swap_used_mb")), ""),
             ("Thunderbolt link", tb, "ok" if tb == "up" else "muted"),
             ("Ollama", ollama_text, "ok" if ollama_text in ("answering", "up") else "muted"),
             ("Sampled", et_text(str(sample.get("sampled_at") or "")).removesuffix(" ET").split(", ")[-1] + " ET"
              if sample.get("sampled_at") else "\u2014", "")]
    tiles = "".join(f'<div class="stat"><div class="k">{e(k)}</div><div class="v{(" " + c) if c else ""}">{e(v)}'
                    "</div></div>" for k, v, c in stats)
    disks = "".join(f'<div class="row"><span>{e(str(d.get("volume")))}</span><span>{e(str(d.get("free_gb")))} GB free'
                    "</span></div>" for d in sample.get("disks") or [])
    apps = "".join(f'<div class="row"><span>{e(str(k))}</span><span>{e(str(v))}</span></div>'
                   for k, v in sorted((sample.get("apps") or {}).items()))
    host = e(str(sample.get("host") or "this Mac"))
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>Ops Centre \u00b7 offline"
            f"</title><style>{CSS.format(*THEMES.get(theme, THEMES['huddy']))}</style></head><body><main>"
            "<header><div><div class=\"kicker\"><span class=\"dot\"></span>Ops Centre \u00b7 local view</div>"
            f"<h1>{host} \u00b7 local view</h1><div class=\"sub\">This Mac's own agent sample. ops-web on this Mac "
            "(the AirHub collector or its mirror) is not answering.</div></div>"
            f"<span class=\"chip\" role=\"status\">OFFLINE \u00b7 last seen {e(et_text(last_seen))}</span></header>"
            f"<div class=\"grid\">{tiles}</div>"
            + (f"<h2>Disks</h2>{disks}" if disks else "") + (f"<h2>Apps</h2>{apps}" if apps else "")
            + "<p class=\"note\">Read-only: no actions are available offline. Ops.app keeps checking ops-web and "
            "switches to the live page when it answers.</p></main></body></html>")


def local_view(config: str | None, last_seen: str | None, theme: str = "huddy") -> str:
    from .config import load_config
    from .sample import collect

    sample = json.loads(json.dumps(collect(load_config(config))))
    return render(sample, last_seen, theme)
