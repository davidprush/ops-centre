"""HTML for the page and its refresh fragment. Every value is escaped; there are no forms, buttons or drag targets.

The only interactive elements are plain ``GET`` links (theme, alert filter, the Models card's plan links and the
Relocation Pipeline card's move links) and the client-side theme toggle.
"""

from __future__ import annotations

from html import escape
from typing import Any
from urllib.parse import urlencode

from . import __version__, models_card, relocation_card

THEMES = (("huddy", "HUDdy"), ("github-dark", "GitHub Dark"))
THEME_IDS = tuple(t for t, _ in THEMES)
REFRESH_MS = 10000
CURRENT = ' aria-current="true"'
OBSERVE = ' data-observe-only="true"'
DOT = " \u00b7 "
LOCK = ('<svg class="lock" viewBox="0 0 12 12" aria-label="pinned" role="img"><rect x="2.5" y="5.5" width="7" '
        'height="5" rx="1"/><path d="M4 5.5V4a2 2 0 0 1 4 0v1.5"/></svg>')
EYE = ('<svg class="eye" viewBox="0 0 14 10" aria-hidden="true"><path d="M1 5s2.3-4 6-4 6 4 6 4-2.3 4-6 4-6-4-6-4z"/>'
       '<circle cx="7" cy="5" r="1.6"/></svg>')
PLANNED_ACTIONS = ("Rename", "Change IP", "Merge roles into\u2026", "Remove computer", "Add computer")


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
        f'{CURRENT if t == theme else ""}>{e(name)}</a>' for t, name in THEMES)
    return (
        '<header class="top"><div>'
        f'<div class="kicker"><span class="live-dot {live_tone}"></span>{e(h["kicker"])}</div>'
        f'<h1>{e(h["title"])}</h1><p class="sub">{e(h["subtitle"])}</p></div>'
        '<div class="header-right">'
        f'<nav class="theme-toggle" aria-label="Theme">{links}</nav>'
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


def card(c: dict[str, Any]) -> str:
    cls = ["card", f"tone-{c['tone']}"]
    if c["observe_only"]:
        cls.append("observe")
    chips = f'<span class="chip {e(c["tone"])}">{e(c["badge"])}</span>'
    if c["observe_only"]:
        chips += f'<span class="chip observe">{EYE}Observe-only</span>'
    addr = "".join(f'<div class="ip-row"><span class="ip-label">{e(a["label"])}</span>'
                   f'<span class="ip-val">{e(a["value"])}</span></div>' for a in c["addresses"])
    mets = "".join(
        f'<div class="metric"><span class="mlab">{e(m["label"])}</span><div class="bar {e(m["tone"])}">'
        f'<span style="width:{int(m["width"])}%"></span></div><span class="mval {e(m["tone"])}">{e(m["value"])}</span>'
        '</div>' for m in c["metrics"])
    roles = "".join(
        f'<div class="role {e(r["class"])}" title="{e(r["class"])}"><span class="cls">{e(r["glyph"])}</span>'
        f'<span class="rname">{e(r["name"])}</span>{LOCK if r["pinned"] else ""}'
        f'<span class="hdot {e(r["tone"])}"></span></div>' for r in c["roles"])
    drives = ""
    if c["drives"]:
        pills = "".join(f'<span class="drive-pill"><span>SSD</span>{e(d["name"])}{LOCK}'
                        f'<em class="{"ok" if d["state"] == "mounted" else "muted"}">{e(d["state"])}</em></span>'
                        for d in c["drives"])
        drives = ('<div class="drives"><div class="section-label">Drives</div>'
                  f'<div class="drive-list">{pills}</div></div>')
    apps = ""
    if c["apps"]:
        rows = "".join(f'<div class="app"><span class="hdot {e(a["status"])}"></span><span class="aname">{e(a["app"])}'
                       f'</span><span class="aver">{e(a["version"])}</span></div>' for a in c["apps"])
        apps = f'<div class="apps"><div class="section-label">Apps</div>{rows}</div>'
    peers = (f'<span class="peers">TB to {e(", ".join(c["tb_peers"]))}</span>' if c["tb_peers"] else "")
    reason = f'<div class="reason">{e(c["reason"])}</div>' if c["reason"] and c["tone"] != "ok" else ""
    return (
        f'<article class="{" ".join(cls)}" id="m-{e(c["id"])}" data-state="{e(c["state"])}"'
        f'{OBSERVE if c["observe_only"] else ""}>'
        '<div class="card-head"><div class="ident">'
        f'<div class="glyph">{e(c["glyph"])}</div><div><div class="card-name">{e(c["name"])}</div>'
        f'<div class="card-model">{e(c["model"])}</div></div></div><div class="chips">{chips}</div></div>'
        f'<div class="ips">{addr}</div>'
        f'<div class="pathrow"><span class="linkchip {e(c["link_tone"])}">{e(c["link"])}</span>{peers}'
        f'<span class="uptime">{e(c["uptime"])}</span></div>{reason}'
        f'<div class="metrics">{mets}</div>'
        f'<div class="section-label">Roles</div><div class="roles">{roles}</div>{drives}{apps}'
        '</article>')


def link_strip(v: dict[str, Any]) -> str:
    parts = []
    nodes: set[float] = set()
    for s in v["links"]:
        x1, x2 = float(s["x1"]), float(s["x2"])
        nodes.update((x1, x2))
        mid = (x1 + x2) / 2
        parts.append(f'<span class="seg {e(s["kind"])} {e(s["state"])}" style="left:{x1:g}%;width:{x2 - x1:g}%"'
                     f' data-from="{e(s["from"])}" data-to="{e(s["to"])}"></span>'
                     f'<span class="seg-label {e(s["kind"])}" style="left:{mid:g}%">{e(s["label"])}'
                     f'{"" if s["kind"] == "lan" else DOT + e(s["state"])}</span>')
    dots = "".join(f'<span class="node" style="left:{x:g}%"></span>' for x in sorted(nodes))
    return (f'<div class="link-strip" aria-label="Link paths">{"".join(parts)}{dots}'
            '<span class="link-note">No direct AirHub \u2014 AirClient Thunderbolt link: that path uses Wi-Fi'
            '</span></div>')


def actions_panel() -> str:
    items = "".join(f'<div class="menu-item" aria-disabled="true"><span class="ico">\u2022</span>{e(a)}'
                    '<span class="soon">S15</span></div>' for a in PLANNED_ACTIONS)
    return ('<aside class="actions" aria-label="Computer actions (planned)"><h2>Computer actions</h2>'
            '<div class="on-machine">Read-only in S8. Rename, re-address, merge, remove and add arrive with typed '
            'approvals in S15.</div>'
            f'<div class="menu">{items}</div>'
            '<div class="hint">Nothing on this page changes a machine. Every route is GET or HEAD only.</div></aside>')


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
                    for k, val in (("Last check", o["last_check"]), ("Fleet uptime", o["fleet_uptime"])))
    small = (f'<div class="stat-line"><span>Cadence</span><span class="mono">{e(o["cadence"])}</span></div>'
             f'<div class="stat-line"><span>Mode</span><span class="mono">{e(o["mode"])}</span></div>')
    return ('<section class="monitor">'
            f'<div class="mon-col"><h2>Live system status</h2><div class="dots">{rows}</div></div>'
            f'<div class="mon-col"><h2>Alerts feed</h2><nav class="filters" aria-label="Alert filter">{filt}</nav>'
            f'<div class="alerts">{items}</div></div>'
            f'<div class="mon-col"><h2>Oversight</h2><div class="stats">{stats}</div>{small}</div>'
            '</section>')


def tiles(v: dict[str, Any]) -> str:
    out = []
    for key, title in (("library", "Library"), ("backups", "Backups"), ("minecraft", "Minecraft"),
                       ("dirlume", "Dirlume")):
        rows = "".join(f'<div class="kv"><span class="k">{e(r["k"])}</span><span class="v {e(r["tone"])}">'
                       f'{e(r["v"])}</span></div>' for r in v["tiles"][key])
        out.append(f'<section class="tile" id="tile-{key}"><h2>{title}<span class="ro">read-only</span></h2>{rows}'
                   '</section>')
    return f'<div class="tiles">{"".join(out)}</div>'


def legend() -> str:
    items = (('<span class="swatch ok"></span>Healthy'), ('<span class="swatch warn"></span>Warning'),
             ('<span class="swatch down"></span>Down'), ('<span class="swatch accent"></span>Accent'),
             (f'<span class="swatch-icon">{LOCK}</span>Pinned'),
             (f'<span class="swatch-icon">{EYE}</span>Observe-only'),
             ('<span class="swatch line"></span>Thunderbolt Bridge'),
             ('<span class="swatch dash"></span>Ethernet / LAN'))
    legs = "".join(f'<div class="leg">{i}</div>' for i in items)
    return (f'<footer class="legend"><div class="legend-items">{legs}</div>'
            f'<div class="footnote">ops-web {e(__version__)} \u00b7 read-only \u00b7 times in ET</div></footer>')


def body(v: dict[str, Any], theme: str) -> str:
    """The refresh fragment: everything inside ``#ops-root``."""
    cards = "".join(card(c) for c in v["cards"])
    return (header(v, theme) + banner(v)
            + f'<section class="fleet"><div class="fleet-main"><div class="cards">{cards}</div>{link_strip(v)}'
            + f'</div>{actions_panel()}</section>'
            + models_card.render(v["models"], theme)
            + relocation_card.render(v["relocation"], theme) + monitor(v, theme) + tiles(v) + legend())


def page(v: dict[str, Any], theme: str = "huddy") -> str:
    theme = theme if theme in THEME_IDS else "huddy"
    return (
        '<!DOCTYPE html>\n'
        f'<html lang="en" data-theme="{theme}" data-refresh-ms="{REFRESH_MS}" data-status="{e(v["status"])}">'
        '<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="color-scheme" content="dark"><title>Ops Centre</title>'
        '<link rel="stylesheet" href="/static/ops.css"><script src="/static/boot.js"></script>'
        '<script src="/static/ops.js" defer></script></head>'
        '<body><div class="canvas">'
        '<div class="unreachable" role="status"><span class="tag">ops-web not answering</span>'
        '<span>Showing the last view. Retrying every 10 s.</span></div>'
        f'<div class="frame" id="ops-root">{body(v, theme)}</div></div></body></html>\n')


def not_found() -> str:
    return ('<!DOCTYPE html>\n<html lang="en" data-theme="huddy"><head><meta charset="utf-8"><title>Not found</title>'
            '<link rel="stylesheet" href="/static/ops.css"></head><body><div class="canvas"><div class="frame">'
            '<p class="sub">Not found. <a href="/">Back to the fleet</a></p></div></div></body></html>\n')
