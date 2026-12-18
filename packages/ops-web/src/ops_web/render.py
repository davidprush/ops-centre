"""HTML for the page and its refresh fragment. Every value is escaped; there are no ``<form>`` elements.

S15 (0.5.0) adds the GUI actions: service-role chips that can be dragged (Pointer Events, mouse or touch) or moved
with the keyboard (``m`` then Enter) onto another machine card, the Computer actions toolbar (Rename, Change IP, Merge
roles into..., Remove computer, Add computer) and the approval card. Every one of them only opens a plan; the engine
runs only after the exact typed phrase is recorded and Execute is pressed. Pinned chips refuse drags (lock + reason);
observe-only cards are never drop zones.

S19 (0.10.0): the fleet card and the Models card markup is compacted (``compact``: short class aliases, unquoted
values, optional end tags; pixel-identical) to keep /partial within budget; the page shell links the Grok Bot window.
S18 (0.9.0) adds the Research card (``research_card``) after the Deploy card in the same tools band.
S16 (0.6.0) adds the SSHush Keys card (``keys_card``) after the tiles band: fingerprints and metadata only, every key
change handed to SSHush's own preview and typed approval; Copy public key and Retire disabled (coming with SSHush
1.1.1).
"""

from __future__ import annotations

import re
from html import escape
from typing import Any
from urllib.parse import urlencode

from . import __version__, deploy_card, keys_card, models_card, relocation_card, research_card
from .compact import compact

# 0.14.0: the switch is HUDdy | Slate. HUDdy is the default; Slate is opt-in (picked here, never the default). The
# old "GitHub Dark" choice is gone: a saved or linked github-dark opens Slate.
THEMES = (("huddy", "HUDdy"), ("slate", "Slate"))
OPT_IN_THEMES: tuple[tuple[str, str], ...] = ()
THEME_ALIASES = {"github-dark": "slate"}
THEME_IDS = tuple(t for t, _ in THEMES) + tuple(THEME_ALIASES)


def canon_theme(theme: str) -> str:
    """``huddy`` or ``slate`` (an old ``github-dark`` is Slate; anything else is HUDdy)."""
    t = THEME_ALIASES.get(theme, theme)
    return t if t in ("huddy", "slate") else "huddy"


def theme_links(theme: str) -> tuple[tuple[str, str], ...]:
    """The header's theme links: HUDdy | Slate."""
    return THEMES
REFRESH_MS = 10000
CURRENT = ' aria-current="true"'
OBSERVE = ' data-observe-only="true"'
DOT = " \u00b7 "
# S16.1 (fix 3): the icons are defined once in the page shell (outside #ops-root, so a refresh keeps them) and each
# use is a short <use> reference: same SVG, same CSS (fill/stroke inherit into <use>), fewer bytes in /partial.
ICONS = ('<svg class="icons" aria-hidden="true"><symbol id="i-lk" viewBox="0 0 12 12"><rect x="2.5" y="5.5" width="7" '
         'height="5" rx="1"/><path d="M4 5.5V4a2 2 0 0 1 4 0v1.5"/></symbol><symbol id="i-ey" viewBox="0 0 14 10">'
         '<path d="M1 5s2.3-4 6-4 6 4 6 4-2.3 4-6 4-6-4-6-4z"/><circle cx="7" cy="5" r="1.6"/></symbol></svg>')
LOCK = '<svg class="lock" aria-label="pinned" role="img"><use href="#i-lk"/></svg>'
EYE = '<svg class="eye" aria-hidden="true"><use href="#i-ey"/></svg>'
PLANNED_ACTIONS = ("Rename", "Change IP", "Merge roles into\u2026", "Remove computer", "Add computer")
ACTION_IDS = ("rename", "change-ip", "merge", "remove", "add")
SELECTED = ' aria-selected="true"'
# S19: the Grok Bot window's entry. Ops.app opens it as its own window; a browser opens /grokbot. 0.14.0: it sits in
# the header's tool row beside the theme switch (it floated over the header's middle), and only while the Grok Bot
# window is on.
GROKBOT_ENTRY = '<a class="gentry" href="/grokbot" target="_blank" rel="noopener">Grok Bot window \u2197</a>'


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:48]


SEP_BREAK = re.compile(r"([./:])(?=\S)")


def breakable(v: Any) -> str:
    """0.13.9: a host or path label, escaped, with a <wbr> break point after each dot, slash and colon (never inside a
    word), so a narrow card wraps ``tb.host-a.example.test`` at its dots instead of cutting it with an ellipsis."""
    return SEP_BREAK.sub(r"\1<wbr>", e(v))


def e(v: Any) -> str:
    return escape(str(v), quote=True)


def _q(theme: str, alerts: str) -> str:
    params: dict[str, str] = {}
    if theme != "huddy":
        params["theme"] = theme
    if alerts != "all":
        params["alerts"] = alerts
    return ("?" + urlencode(params)) if params else "?"


def header(v: dict[str, Any], theme: str) -> str:
    h = v["header"]
    live_tone = {"live": "ok", "stale": "warn"}.get(v["status"], "down")
    links = "".join(
        f'<a href="{e(_q(t, v["alerts"]["filter"]))}" data-theme-set="{t}"'
        f'{CURRENT if t == theme else ""}>{e(name)}</a>' for t, name in theme_links(theme))
    return (
        '<header class="top"><div>'
        f'<div class="kicker"><span class="live-dot {live_tone}"></span>{e(h["kicker"])}</div>'
        f'<h1>{e(h["title"])}</h1><p class="sub">{e(h["subtitle"])}</p></div>'
        '<div class="header-right"><div class="hdr-tools">'
        + GROKBOT_ENTRY  # 0.14.1: always shown; /grokbot says "unavailable" when no Grok Bot config is set
        + f'<nav class="theme-toggle" aria-label="Theme">{links}</nav></div>'
        f'<div class="label">{e(h["fleet"])}</div>'
        f'<div class="value"><span class="online">{e(h["online"])}</span> \u00b7 last check '
        f'<span class="mono">{e(h["last_check"])}</span></div>'
        '</div></header>')


def banner(v: dict[str, Any]) -> str:
    b = v.get("banner")
    if not b:
        return ""
    return (f'<div class="banner {e(b["kind"])}" role="status"><span class="tag">{e(b["title"])}</span>'
            f'<span>{e(b["text"])}</span></div>')


def _chip_attrs(r: dict[str, Any], drag: dict[str, str], live: bool = True) -> str:
    rid = slug(str(r["name"]))
    if not live:  # actions off: no drag / keyboard affordances
        return ""
    if r["pinned"]:
        return (f' data-role="{e(rid)}" data-pinned="true" tabindex="0" '
                'aria-disabled="true" aria-label="pinned"')
    if r["class"] == "service":
        return (f' data-role="{e(rid)}" data-movable="true" tabindex="0" role="button" '
                f'aria-label="move {e(r["name"])} (m)"')
    return f' data-role="{e(rid)}"'


def _role(r: dict[str, Any], drag: dict[str, str], live: bool = True) -> str:
    ghost = " ghost" if drag.get("role") == slug(str(r["name"])) else ""
    return (f'<div class="role {e(r["class"])}{ghost}" title="{e(r["class"])}"{_chip_attrs(r, drag, live)}>'
            f'<span class="cls">{e(r["glyph"])}</span>'
            f'<span class="rname">{e(r["name"])}</span>{LOCK if r["pinned"] else ""}'
            f'<span class="hdot {e(r["tone"])}"></span></div>')


def card(c: dict[str, Any], drag: dict[str, str] | None = None, selected: str = "", live: bool = True,
         launch_host: str = "") -> str:
    drag = drag or {}
    cls = ["card", f"tone-{c['tone']}"]
    if c["observe_only"]:
        cls.append("observe")
    if drag.get("target") == c["id"]:
        cls.append("drop-target")
    if drag.get("source") == c["id"]:
        cls.append("drag-source")
    chips = f'<span class="chip {e(c["tone"])}">{e(c["badge"])}</span>'
    if c["observe_only"]:
        chips += f'<span class="chip observe">{EYE}Observe-only</span>'
    addr = "".join(f'<div class="ip-row"><span class="ip-label">{e(a["label"])}</span>'
                   f'<span class="ip-val">{breakable(a["value"])}</span></div>' for a in c["addresses"])
    mets = "".join(
        f'<div class="metric"><span class="mlab">{e(m["label"])}</span><div class="bar {e(m["tone"])}">'
        + (f'<span style="width:{int(m["width"])}%"></span>' if int(m["width"]) else "<span></span>")
        + f'</div><span class="mval {e(m["tone"])}">{e(m["value"])}</span></div>' for m in c["metrics"])
    roles = "".join(_role(r, drag if drag.get("source") == c["id"] else {}, live) for r in c["roles"])
    if drag.get("source") == c["id"] and not any(slug(str(r["name"])) == drag.get("role") for r in c["roles"]):
        roles += (f'<div class="role service ghost" data-role="{e(drag["role"])}">'
                  f'<span class="rname">{e(drag["role"])}</span></div>')
    drives = ""
    if c["drives"]:
        pills = "".join(f'<span class="drive-pill"{_title(d.get("title"))}>'
                        f'<span>{e(d.get("kind", "SSD"))}</span>{e(d["name"])}{LOCK}'
                        f'<em class="{DRIVE_TONE.get(d["state"], "muted")}">'
                        f'{e(d.get("label") or d["state"])}</em>'
                        f'{("<small> " + e(d["free"]) + "</small>") if d.get("free") else ""}</span>'
                        for d in c["drives"])
        drives = ('<div class="drives"><div class="section-label">Drives</div>'
                  f'<div class="drive-list">{pills}</div></div>')
    apps = ""
    if c["apps"]:
        rows = "".join(f'<div class="app{" afail" if a.get("fail") else ""}">'
                       f'<span class="hdot {e(a["status"])}"></span><span class="aname">{e(a["app"])}'
                       f'</span><span class="aver">{e(a["version"])}</span></div>' for a in c["apps"])
        apps = f'<div class="apps"><div class="section-label">Apps</div>{rows}</div>'
    shown = c.get("tb_live_peers", c["tb_peers"])  # 0.14.1: never a peer over a cable that is out
    peers = (f'<span class="peers">TB to {breakable(", ".join(shown))}</span>' if shown else "")
    reason = f'<div class="reason">{e(c["reason"])}</div>' if c["reason"] and c["tone"] != "ok" else ""
    return (
        f'<article class="{" ".join(cls)}" id="m-{e(c["id"])}" data-state="{e(c["state"])}" data-host="{e(c["id"])}"'
        + (f' data-drop="{"false" if c["observe_only"] else "true"}" tabindex="0"' if live else '')
        + ''
        f'{SELECTED if selected == c["id"] else ""}'
        f'{OBSERVE if c["observe_only"] else ""}>'
        '<div class="card-head"><div class="ident">'
        f'<div class="glyph">{e(c["glyph"])}</div><div><div class="card-name">{e(c["name"])}</div>'
        f'<div class="card-model">{e(c["model"])}</div></div></div><div class="chips">{chips}</div></div>'
        f'<div class="ips">{addr}</div>'
        f'<div class="pathrow"><span class="linkchip {e(c["link_tone"])}"'
        f'{_title(c.get("link_title"))}>{e(c["link"])}</span>{peers}'
        f'{uptime_span(c["uptime"])}</div>{reason}'
        f'<div class="metrics">{mets}</div>'
        f'<div class="section-label">Roles</div><div class="roles">{roles}</div>{drives}{apps}'
        f'{launcher_row(c["id"], launch_host) if launch_host else ""}</article>')


DRIVE_TONE = {"mounted-writable": "ok", "check-failed": "warn"}  # 0.13.11: every other drive state is muted


def _title(v: Any) -> str:
    """0.13.11: a tooltip attribute, or nothing."""
    return f' title="{e(v)}"' if v else ""


def uptime_span(value: str) -> str:
    """0.13.2: the uptime on the path row; nothing at all when there is none (a lone dash was the stray line)."""
    return "" if value in ("", "\u2014", "n/a") else f'<span class="uptime">{e(value)}</span>'


def link_strip(v: dict[str, Any]) -> str:
    parts = []
    nodes: set[float] = set()
    for s in v["links"]:
        x1, x2 = float(s["x1"]), float(s["x2"])
        nodes.update((x1, x2))
        mid = (x1 + x2) / 2
        label = s["label"] + ("" if s["kind"] == "lan" else " \u00b7 " + s["state"])
        parts.append(f'<span class="seg {e(s["kind"])} {e(s["state"])}" style="left:{x1:g}%;width:{x2 - x1:g}%"'
                     f' data-from="{e(s["from"])}" data-to="{e(s["to"])}"></span>'
                     # 0.13.11: each label stays inside its own segment (ellipsis + title), so labels never overlap
                     f'<span class="seg-label {e(s["kind"])}" style="left:{mid:g}%;max-width:{x2 - x1:g}%"'
                     f' title="{e(label)}">{e(s["label"])}'
                     f'{"" if s["kind"] == "lan" else DOT + e(s["state"])}</span>')
    dots = "".join(f'<span class="node" style="left:{x:g}%"></span>' for x in sorted(nodes))
    # 0.13.11: the bridge note and the Temp note are their own lines under the strip (no overlap with the labels)
    notes = [x for x in (v.get("link_note"), v.get("temp_note")) if x]
    return (f'<div class="link-strip" aria-label="Link paths">{"".join(parts)}{dots}</div>'
            + "".join(f'<p class="link-note">{e(x)}</p>' for x in notes))


FIELDS = {"rename": (("new_name", "New name"),),
          "change-ip": (("address", "New address"), ("iface", "lan or thunderbolt")),
          "merge": (("into", "Merge into (machine)"),), "remove": (), "add": (("machine", "New machine id"),
                                                                              ("address", "Address"))}


def approval_card(p: dict[str, Any]) -> str:
    """The approval card: preview, checks, paste blocks, the exact phrase and the typed input. Nothing runs from here
    until the typed phrase is recorded (Approve) and Execute is pressed."""
    rows = "".join(f'<li>{e(x)}</li>' for x in p["preview"])
    checks = "".join(f'<li class="{"ok" if c["ok"] else "down"}">{e(c["id"])}: {e(c["detail"])}</li>'
                     for c in p["checks"])
    blocks = "".join(f'<li>{e(b["title"])}</li>' for b in p["paste_blocks"])
    state = p["state"]
    head = f'{e(p["kind"])} \u00b7 {e(p["machine"] or p["role"])} \u00b7 via {e(p["via"])}'
    if state == "planned":
        ctl = (f'<label class="typed-label" for="approve-typed">Type exactly: <code>{e(p["phrase"])}</code></label>'
               '<input id="approve-typed" class="typed" '
               'aria-label="Type the approval phrase">'
               '<div class="act-row"><button class="act primary" '
               f'data-op="approve" data-id="{e(p["id"])}">'
               f'Approve</button><button class="act" data-op="cancel" data-id="{e(p["id"])}">Cancel'
               '</button></div>')
    elif state == "approved":
        ctl = ('<div class="approved">Approval recorded for this plan only.</div>'
               '<div class="act-row"><button class="act primary" '
               f'data-op="execute" data-id="{e(p["id"])}">'
               f'Execute via engine</button><button class="act" data-op="cancel" data-id="{e(p["id"])}">'
               'Cancel</button></div>')
    else:
        r = p.get("result") or {}
        detail = r.get("detail") or r.get("reason") or p.get("error") or ""
        steps = "".join(f'<span class="stp {"ok" if s.get("status") == "ok" else "down"}">{int(s["n"])}</span>'
                        for s in r.get("steps") or [])
        ctl = (f'<div class="result {e(state)}"><span class="tag">{e(state)}</span> {e(detail)}</div>'
               + (f'<div class="steps">{steps}</div>' if steps else "")
               + "".join(f'<div class="chg">{e(x)}</div>' for x in r.get("changes") or [])
               + (f'<div class="chg undo">Undo with SSHush: <code>{e(r["undo"])}</code></div>'
                  if r.get("undo") else ""))
    return (f'<section class="approval" id="approval" data-state="{e(state)}" aria-label="Approval card">'
            f'<h3>{"Approval needed" if state == "planned" else "Plan " + e(state)}</h3><div class="ahead">{head}</div>'
            f'<div class="sha">plan {e(p["plan_sha256"][:12])}</div><ul class="preview">{rows}</ul>'
            + (f'<ul class="checks">{checks}</ul>' if checks else "")
            + (f'<div class="section-label">Admin paste blocks</div><ul class="blocks">{blocks}</ul>' if blocks else "")
            + f'{ctl}</section>')


DRY = '<em class="dry">dry-run</em>'


def _dry_title(m: dict[str, Any]) -> str:
    """0.13.7: a scratch-fleet name (``fake-*``) is labelled as the dry-run stand-in for the real Mac."""
    real = str(m.get("stands_in_for") or "")
    return f' title="dry-run name for {e(real)}"' if real else ""


def sel_name(a: dict[str, Any], sel: str) -> str:
    """0.14.1: the selected Mac's display name (``AirClient``), not its id."""
    from .keys_card import display_name
    for m in a["machines"]:
        if m["id"] == sel and not m.get("stands_in_for"):
            return str(m["name"])
    return display_name(sel)


def actions_panel(a: dict[str, Any] | None = None) -> str:
    a = a or {"enabled": False, "machines": [], "pending": None, "selected": ""}
    if not a["enabled"]:
        items = "".join(f'<div class="menu-item" aria-disabled="true">{e(x)}</div>'
                        for x in PLANNED_ACTIONS)
        return ('<aside class="actions" aria-label="Computer actions"><h2>Computer actions</h2>'
                '<div class="on-machine">Actions are off (no --actions-fleet).</div>'
                f'<div class="menu">{items}</div>'
                '<div class="hint">Nothing on this page changes a machine without a plan and a typed approval.</div>'
                '</aside>')
    sel = a["selected"]
    # 0.13.11: the fake-* dry-run stand-ins are listed only in dry-run mode (--actions-fleet given as a flag, or
    # --show-dry-run); machine cards select as before
    shown = [m for m in a["machines"] if a.get("show_dry") or not m.get("stands_in_for")]
    rows = "".join(
        f'<div class="mrow" data-select="{e(m["stands_in_for"] or m["id"])}" tabindex="0"'
        f'{SELECTED if sel and sel in (m["id"], m["stands_in_for"]) else ""}>'
        f'<span class="mname"{_dry_title(m)}>{e(m["name"])}{DRY if m.get("stands_in_for") else ""}</span>'
        f'<span class="mst">{e(m["status"])}</span></div>'
        for m in shown)
    btns = "".join(f'<button class="act tool" data-act="{aid}"{"" if sel else " disabled"}>{e(name)}</button>'
                   for aid, name in zip(ACTION_IDS, PLANNED_ACTIONS, strict=True))
    fields = ""  # S17: ops.js builds the hidden per-action field forms from FIELDS (same markup, smaller /partial)
    pend = approval_card(a["pending"]) if a["pending"] else ""
    return ('<aside class="actions" aria-label="Computer actions"><h2>Computer actions</h2>'
            f'<div class="on-machine">{("Selected: " + e(sel_name(a, sel))) if sel else "Select a machine card"}'
            ' \u00b7 drag a '
            'service role onto a machine (or press m on it) to plan a move.'
            + (' The fake-* names are dry-run stand-ins for your Macs.' if any(m.get("stands_in_for")
               for m in shown) else '') + '</div>'
            + (f'<div class="mlist" aria-label="Actions fleet">{rows}</div>' if rows else '')
            + f'<div class="menu tools">{btns}</div>{fields}'
            '<div class="drag-status" role="status" aria-live="polite"></div>'
            f'{pend}'
            '<div class="hint">Every action is Plan \u2192 Approve \u2192 execute. One move at a time, fleet-wide.'
            '</div></aside>')


def monitor(v: dict[str, Any], theme: str) -> str:
    rows = "".join(
        f'<div class="dot-row"><span class="dot {e(r["tone"])}"></span><span class="host">{e(r["name"])}</span>'
        f'<span class="st {e(r["tone"])}">{e(r["state"])}</span><span class="up">{e(r["uptime"])}</span></div>'
        for r in v["live"])
    al = v["alerts"]
    filt = "".join(
        f'<a class="filter" href="{e(_q(theme, f))}"{CURRENT if al["filter"] == f else ""}>'
        f'{e(f.title())} {int(al["counts"][f])}</a>' for f in ("all", "red", "warn"))
    items = "".join(
        f'<div class="alert {e(a["level"])}{" acked" if a["acked"] else ""}"><span class="tag">{e(a["tag"])}</span>'
        f'<div><div class="msg">{e(a["text"])}</div><span class="when">{e(a["host"])} \u00b7 {e(a["when"])}'
        f'{DOT + "acknowledged" if a["acked"] else ""}</span></div></div>' for a in al["items"])
    if not items:
        items = '<div class="alert none"><span class="tag">None</span><div><div class="msg">No alerts in this view'
        items += '</div></div></div>'
    o = v["oversight"]
    stats = "".join(f'<div class="stat"><div class="k">{e(k)}</div><div class="v">{e(val)}</div></div>'
                    for k, val in (("Last check", o["last_check"]), ("Online now", o["fleet_uptime"])))
    small = (f'<div class="stat-line"><span>Cadence</span><span class="mono">{e(o["cadence"])}</span></div>'
             f'<div class="stat-line"><span>Mode</span><span class="mono">{e(o["mode"])}</span></div>')
    return ('<section class="monitor">'
            f'<div class="mon-col"><h2>Live system status</h2><div class="dots">{rows}</div></div>'
            f'<div class="mon-col"><h2>Alerts feed</h2><nav class="filters" aria-label="Alert filter">{filt}</nav>'
            f'<div class="alerts">{items}</div></div>'
            f'<div class="mon-col"><h2>Oversight</h2><div class="stats">{stats}</div>{small}</div>'
            '</section>')


from .launch_actions import card_row as launcher_row  # noqa: E402


def models_live(ml: dict[str, Any] | None) -> str:
    """S28: Pull / Unload on this Mac (buttons, then the typed-phrase approval card for a gm- plan)."""
    if not ml:
        return ""
    from .research_card import approval as _approval

    return str(ml.get("strip") or "") + (_approval(ml["pending"]) if ml.get("pending") else "")


def launch_live(ll: dict[str, Any] | None) -> str:
    """0.13.1: the typed-phrase approval card for a gl- launcher plan (the buttons sit on the machine cards)."""
    if not ll or not ll.get("pending"):
        return ""
    from .research_card import approval as _approval

    return str(_approval(ll["pending"]))


def tiles(v: dict[str, Any]) -> str:
    out = []
    for key, title in (("library", "Library"), ("backups", "Backups"), ("minecraft", "Minecraft"),
                       ("dirlume", "Dirlume")):
        rows = "".join(f'<div class="kv note">{e(r["v"])}</div>' if r.get("note") else
                       f'<div class="kv"><span class="k">{e(r["k"])}</span>'
                       f'<span class="{e(("v " + r["tone"]) if r["tone"] else "v")}">'
                       f'{e(r["v"])}</span></div>' for r in v["tiles"][key])
        out.append(f'<section class="tile" id="tile-{key}"><h2>{title}<span class="ro">read-only</span></h2>{rows}'
                   '</section>')
    return f'<div class="tiles">{"".join(out)}</div>'


def _legend_items() -> str:
    items = (('<span class="swatch ok"></span>Healthy'), ('<span class="swatch warn"></span>Warning'),
             ('<span class="swatch down"></span>Down'), ('<span class="swatch accent"></span>Accent'),
             (f'<span class="swatch-icon">{LOCK}</span>Pinned'),
             (f'<span class="swatch-icon">{EYE}</span>Observe-only'),
             ('<span class="swatch line"></span>Thunderbolt Bridge'),
             ('<span class="swatch dash"></span>Ethernet / LAN'))
    return "".join(f'<div class="leg">{i}</div>' for i in items)


FOOTNOTE = 'GET is read-only; actions need a plan and a typed approval \u00b7 times in ET'


def legend() -> str:
    return (f'<footer class="legend"><div class="legend-items">{_legend_items()}</div>'
            f'<div class="footnote">ops-web {e(__version__)} \u00b7 {FOOTNOTE}</div></footer>')


VIEWS = (("fleet", "Fleet"), ("actions", "Actions"), ("models", "Models"), ("status", "Status"), ("keys", "Keys"),
         ("deploy", "Deploy & Research"))


def tabbar(v: dict[str, Any] | None = None) -> str:
    """0.14.5: the view tabs, the computer page's back / breadcrumb / switch chips and the legend. Static: it sits
    outside #ops-root (a refresh never rebuilds it) and ops.js marks the current view and computer."""
    tabs = "".join(f'<a href="/?view={k}" data-view-set="{k}" role="tab">{e(n)}</a>' for k, n in VIEWS)
    return (f'<nav class="tabbar" aria-label="Views"><div class="tabs" role="tablist">{tabs}</div>'
            '<div class="cbar"><a class="back" href="/?view=fleet" data-view-set="fleet">\u2190 Back to Fleet</a>'
            '<span class="crumb">Fleet overview \u203a <b class="crumb-name"></b></span>'
            '<span class="cswitch"></span></div>'  # ops.js adds a chip per machine card
            f'<div class="legend"><div class="legend-items">{_legend_items()}</div>'
            f'<div class="footnote">ops-web {e(__version__)} \u00b7 {FOOTNOTE}</div></div></nav>')


def _drag(v: dict[str, Any]) -> dict[str, str]:
    """A pending move plan shows its drag: the ghost chip on the source card and the drop zone on the target card."""
    a = v.get("actions") or {}
    p = a.get("pending")
    if not p or p["kind"] != "move":
        return {}
    stand = {m["id"]: m["stands_in_for"] or m["id"] for m in a.get("machines") or []}
    return {"role": p["role"], "source": stand.get(p["machine"], p["machine"]),
            "target": stand.get(p["target"], p["target"])}


def body(v: dict[str, Any], theme: str) -> str:
    """The refresh fragment: everything inside ``#ops-root`` (S17: the static legend sits after it, in the page)."""
    drag = _drag(v)
    sel = str((v.get("actions") or {}).get("selected") or "")
    live = bool((v.get("actions") or {}).get("enabled"))
    lhost = str((v.get("launch_live") or {}).get("host") or "")
    cards = "".join(card(c, drag, sel, live, lhost) for c in v["cards"])
    status = ""
    if drag:
        status = (f'<div class="drag-pill" role="status">{e(drag["role"])} \u00b7 drag in progress \u2192 plan opened'
                  f' for {e(drag["target"])} (nothing moves until approved)</div>')
    # S19: the fleet card and the Models card go through compact() (same rendering, fewer /partial bytes)
    # 0.14.5: the page is shown as views (tabs, ops.css); only the Models group gets a wrapper (/partial budget)
    ll = launch_live(v.get("launch_live"))
    return (header(v, theme) + banner(v)
            + compact(f'<section class="fleet"><div class="fleet-main">{status}<div class="cards">{cards}</div>'
                      f'{link_strip(v)}</div>{actions_panel(v.get("actions"))}</section>', spans=True)
            + ll + '<div data-p=models>'
            + compact(models_card.render(v["models"], theme), models=True) + models_live(v.get("models_live"))
            + '</div>' + relocation_card.render(v["relocation"], theme) + monitor(v, theme) + tiles(v)
            + (keys_card.render(v["keys"], approval_card) if v.get("keys") else "")
            + (deploy_card.render(v["deploy"]) if v.get("deploy") else "")
            + (research_card.render(v["research"]) if v.get("research") else ""))


def page(v: dict[str, Any], theme: str = "huddy", csrf: str = "") -> str:
    theme = canon_theme(theme)
    meta = f'<meta name="ops-csrf" content="{e(csrf)}">' if csrf else ""
    return (
        '<!DOCTYPE html>\n'
        f'<html lang="en" data-theme="{theme}" data-refresh-ms="{REFRESH_MS}" data-status="{e(v["status"])}">'
        f'<head><meta charset="utf-8">{meta}<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="color-scheme" content="dark"><title>Ops Centre</title>'
        '<link rel="stylesheet" href="/static/ops.css"><script src="/static/boot.js"></script>'
        # 0.14.2 (item 16): first paint waits for ops.js (row alignment, actions panel fit): nothing moves after it
        '<script src="/static/ops.js" defer blocking="render"></script></head>'
        f'<body>{ICONS}<div class="canvas">'
        '<div class="unreachable" role="status"><span class="tag">ops-web not answering</span>'
        '<span>Showing the last view. Retrying every 10 s.</span></div>'
        f'<div class="frame"><div id="ops-root">{body(v, theme)}</div>{tabbar(v)}</div>'
        '</div></body></html>\n')


def not_found() -> str:
    return ('<!DOCTYPE html>\n<html lang="en" data-theme="huddy"><head><meta charset="utf-8"><title>Not found</title>'
            '<link rel="stylesheet" href="/static/ops.css"></head><body><div class="canvas"><div class="frame">'
            '<p class="sub">Not found. <a href="/">Back to the fleet</a></p></div></div></body></html>\n')
