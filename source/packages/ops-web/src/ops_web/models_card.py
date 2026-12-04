"""The Models card (S12, Spec 2.1 §6.10): model x machine matrix, loaded state, RAM headroom, swap, the active route
per app, and plan-only actions.

Data comes from ``models.json`` in the collector folder (``ops-models-fleet/1``: one ``ops-models/1`` document per
Mac, the app routes and a small catalogue of pullable models with their download sizes). Routes are
``ops_core.pick_backend()`` decisions over that inventory. LM Studio being absent is shown as a muted dash, never as
a warning.

The three actions are **plans**, opened with plain ``GET`` links: "Use on this Mac" (the restricted loopback
``ops-models`` tunnel command, dry run), "Pull model" (download size plus the RAM / swap check, then the exact typed
approval phrase to give ``ops-agent`` on that Mac; refused when ``free_ram < size + 4 GB`` or swap is over the guard)
and "Unload" (the ``keep_alive: 0`` request). ops-web itself never runs any of them: it stays GET / HEAD only.
"""

from __future__ import annotations

from html import escape
from typing import Any
from urllib.parse import urlencode

from ops_core.backend import HEADROOM_GB, ModelSettings, pick_backend, placement, route_label
from ops_core.models import host_inventory

MATRIX_HOSTS = ("airhub", "alphapro", "airclient", "botmachine")
ACTIONS = ("use", "pull", "unload")
DASH = "\u2014"
MAX_MODELS = 8
MAX_ROUTES = 6
TUNNEL_LOCAL_PORT = 11501


def e(v: Any) -> str:
    return escape(str(v), quote=True)


def _d(v: Any) -> dict[str, Any]:
    return v if isinstance(v, dict) else {}


def _gb(v: Any) -> str:
    return f"{float(v):g} GB" if isinstance(v, (int, float)) and not isinstance(v, bool) else DASH


SWAP_FLAG_MB = 1024.0
DEFAULT_SWAP_GUARD_MB = 300.0  # 0.13.11: a 0 MB guard refused every Pull on a Mac with any swap (1.56 MB is normal)


def _swap(mb: Any, guard: float) -> tuple[str, str]:
    if not isinstance(mb, (int, float)) or isinstance(mb, bool):
        return f"swap {DASH}", "muted"
    label = f"swap {mb / 1024:.2f}G" if mb >= 1024 else f"swap {mb:.2f}M"
    # 0.13.1: the card only flags swap from 1 GB up (ops-core's 0 MB guard still decides whether a Pull is allowed)
    limit = max(guard, SWAP_FLAG_MB)
    return (label, "ok") if mb <= limit else (label + " (over 1 GB)", "warn")


def _href(theme: str, **q: str) -> str:
    params = {"theme": theme} if theme != "huddy" else {}
    params.update(q)
    return "?" + urlencode(params) + "#models"


def settings_of(data: dict[str, Any]) -> ModelSettings:
    try:
        s = ModelSettings.from_any({k: data[k] for k in ("lmstudio_fallback", "swap_guard_mb") if k in data})
    except (TypeError, ValueError):
        s = ModelSettings()
    if not s.swap_guard_mb or s.swap_guard_mb <= 0:  # 0.13.11: missing or 0 -> the 300 MB guard
        s = ModelSettings.from_any({"lmstudio_fallback": s.lmstudio_fallback, "swap_guard_mb": DEFAULT_SWAP_GUARD_MB})
    return s


def models_view(data: dict[str, Any], names: dict[str, str], offline: bool, plan: dict[str, str]) -> dict[str, Any]:
    """The Models card as plain data (scrubbed later with the rest of the view)."""
    docs = {str(h.get("host")): h for h in data.get("hosts") or [] if isinstance(h, dict)
            and h.get("schema") == "ops-models/1" and h.get("host") in MATRIX_HOSTS}
    if offline or not docs:
        return {"status": "none", "text": "No model inventory yet. The card fills in when the agents report Ollama "
                                          "and LM Studio; apps keep working locally meanwhile.", "plan": None}
    s = settings_of(data)
    this_mac = str(data.get("this_mac") or "airhub")
    this_mac = this_mac if this_mac in MATRIX_HOSTS else "airhub"
    catalog = {str(c.get("name")): c.get("size_gb") for c in data.get("catalog") or [] if isinstance(c, dict)}
    machines: list[dict[str, Any]] = []
    models: dict[str, dict[str, Any]] = {}
    for hid in MATRIX_HOSTS:
        d = docs.get(hid)
        if d is None:
            machines.append({"id": hid, "name": names.get(hid, hid), "ollama": DASH, "ollama_tone": "muted",
                             "lmstudio": DASH, "lm_tone": "muted", "free": DASH, "pct": 0, "tone": "muted",
                             "swap": f"swap {DASH}", "swap_tone": "muted", "here": hid == this_mac})
            continue
        o, lm, ram = _d(d.get("ollama")), _d(d.get("lmstudio")), _d(d.get("ram"))
        free, total = ram.get("free_gb"), ram.get("total_gb")
        pct = int(max(0, min(100, 100 * float(free) / float(total)))) if isinstance(free, (int, float)) and \
            isinstance(total, (int, float)) and total > 0 else 0
        headroom = (free - HEADROOM_GB) if isinstance(free, (int, float)) else None
        swap, swap_tone = _swap(d.get("swap_used_mb"), s.swap_guard_mb)
        lm_state = str(lm.get("state"))
        machines.append({
            "id": hid, "name": names.get(hid, hid), "ollama": str(o.get("state")),
            "ollama_tone": "ok" if o.get("state") == "up" else "muted",
            "lmstudio": DASH if lm_state in ("absent", "disabled") else "not used"
            if lm_state == "down" and o.get("state") == "up" else lm_state,
            "lm_tone": "ok" if lm_state == "up" else "muted",
            "free": f"{_gb(free)} free" + (f" of {float(total):g}" if isinstance(total, (int, float)) else ""),
            "pct": pct, "tone": "ok" if headroom is not None and headroom >= 8 else "mid" if headroom and headroom > 0
            else "warn", "swap": swap, "swap_tone": swap_tone, "here": hid == this_mac})
        for m in o.get("models") or []:
            if isinstance(m, dict) and isinstance(m.get("name"), str):
                models.setdefault(m["name"], {})[hid] = m
    for name in catalog:
        models.setdefault(name, {})
    rows = []
    for name in sorted(models)[:MAX_MODELS]:
        size = next((m.get("size_gb") for m in models[name].values() if m.get("size_gb") is not None),
                    catalog.get(name))
        cells = []
        for hid in MATRIX_HOSTS:
            m = models[name].get(hid)
            up = _d(_d(docs.get(hid)).get("ollama")).get("state") == "up"
            if m and m.get("loaded"):
                cell = {"state": "loaded", "tone": "ok", "act": "unload", "label": "Unload"}
            elif m:
                cell = {"state": "ready", "tone": "accent", "act": "" if hid == this_mac else "use",
                        "label": "" if hid == this_mac else "Use on this Mac"}
            elif up:
                cell = {"state": DASH, "tone": "muted", "act": "pull", "label": "Pull model"}
            else:
                cell = {"state": DASH, "tone": "muted", "act": "", "label": ""}
            cell["host"] = hid
            cells.append(cell)
        rows.append({"model": name, "size": _gb(size), "cells": cells})
    invs = {hid: host_inventory(d) for hid, d in docs.items()}
    routes: list[dict[str, Any]] = []
    for r in data.get("routes") or []:
        if not isinstance(r, dict) or not isinstance(r.get("model"), str) or len(routes) >= MAX_ROUTES:
            continue
        origin = str(r.get("from") or this_mac)
        dec = pick_backend(r["model"], s, invs.get(origin), [v for k, v in invs.items() if k != origin])
        tone = {"local-ollama": "ok", "alphapro-tunnel": "accent", "remote-tunnel": "accent"}.get(dec.route, "muted")
        routes.append({"app": str(r.get("app") or "app")[:40], "model": r["model"][:60], "label": route_label(dec),
                       "tone": tone, "from": names.get(origin, origin)})
    default_route = False
    if not routes:  # 0.13.11: no app reported a route: show the route any app on this Mac gets by default
        here = _d(_d(docs.get(this_mac)).get("ollama")).get("models") or []
        named = [x for x in here if isinstance(x, dict) and isinstance(x.get("name"), str)]
        pick: str | None = next((str(x["name"]) for x in named if x.get("loaded")), None) \
            or (str(named[0]["name"]) if named else None) or (str(rows[0]["model"]) if rows else None)
        if pick:
            dec = pick_backend(pick, s, invs.get(this_mac), [v for k, v in invs.items() if k != this_mac])
            tone = {"local-ollama": "ok", "alphapro-tunnel": "accent",
                    "remote-tunnel": "accent"}.get(dec.route, "muted")
            routes.append({"app": "Any app", "model": pick[:60], "label": route_label(dec), "tone": tone,
                           "from": names.get(this_mac, this_mac)})
            default_route = True
    return {"status": "live", "this_mac": names.get(this_mac, this_mac), "machines": machines, "rows": rows,
            "routes": routes, "default_route": default_route, "fallback": "on" if s.lmstudio_fallback else "off",
            "guard": f"{s.swap_guard_mb:g} MB", "plan": plan_view(plan, docs, models, catalog, s, names, this_mac)}


def plan_view(q: dict[str, str], docs: dict[str, Any], models: dict[str, Any], catalog: dict[str, Any],
              s: ModelSettings, names: dict[str, str], this_mac: str) -> dict[str, Any] | None:
    act, model, host = q.get("plan", ""), q.get("m", ""), q.get("h", "")
    if act not in ACTIONS:
        return None
    if host not in docs or model not in models:
        return {"action": act, "title": "Unknown model or Mac", "tone": "muted", "lines": [], "command": "",
                "verdict": "Nothing to plan: pick a cell in the matrix."}
    hname = names.get(host, host)
    m = models[model].get(host) or {}
    if act == "pull":
        size = catalog.get(model)
        if size is None:
            size = next((x.get("size_gb") for x in models[model].values() if x.get("size_gb") is not None), None)
        inv = host_inventory(docs[host])
        p = placement(size, inv.ram_free_gb, inv.swap_used_mb, s.swap_guard_mb)
        phrase = f"pull {model} on {host}"
        lines = [f"Download size {_gb(size)}",
                 f"Free RAM {_gb(inv.ram_free_gb)} \u00b7 needs {_gb(p.need_gb)} (model + {HEADROOM_GB:g} GB headroom)",
                 f"{_swap(inv.swap_used_mb, s.swap_guard_mb)[0]} \u00b7 guard {s.swap_guard_mb:g} MB"]
        if not p.ok:
            return {"action": act, "title": f"Pull {model} on {hname}", "tone": "refused", "lines": lines,
                    "verdict": f"Refused: {p.reason.removeprefix('refused, ')}. Nothing is downloaded.",
                    "command": ""}
        size_arg = f"{float(size):g}" if isinstance(size, (int, float)) else "0"
        return {"action": act, "title": f"Pull {model} on {hname}", "tone": "ok", "lines": lines,
                "verdict": f"Checks pass. To approve, type exactly: {phrase}",
                "command": f'ops-agent models pull --model {model} --size-gb {size_arg} --approve "{phrase}"'}
    if act == "unload":
        via = "loopback" if host == this_mac else "its ops-models tunnel"
        return {"action": act, "title": f"Unload {model} on {hname}", "tone": "ok",
                "lines": [f"Loaded: {'yes' if m.get('loaded') else 'no'}",
                          f'Request on {via}: POST /api/generate {{"model": "{model}", "keep_alive": 0}}'],
                "verdict": "Frees the model's RAM now; nothing else changes.",
                "command": f"ops-agent models unload --model {model}"}
    return {"action": act, "title": f"Use {model} from {hname} on {names.get(this_mac, this_mac)}", "tone": "ok",
            "lines": [f"Tunnel 127.0.0.1:{TUNNEL_LOCAL_PORT} \u2192 {hname} 127.0.0.1:11434 (ops-models key, "
                      "permitopen 11434 / 1234 only)",
                      "BatchMode=yes \u00b7 ConnectTimeout=3 \u00b7 ExitOnForwardFailure=yes \u00b7 "
                      "closes after 10 min idle \u00b7 never binds 0.0.0.0"],
            "verdict": "Dry run: this page opens nothing. Run the command on this Mac to open the tunnel.",
            "command": f"ops-agent models tunnel-plan --host {host} --target-port 11434"}


def render(mv: dict[str, Any], theme: str) -> str:
    head = ('<section class="models" id="models" aria-label="Models"><div class="mh"><h2>Models</h2>'
            '<span class="ro">local first \u00b7 plans only, nothing runs from this page</span></div>')
    if mv.get("status") != "live":
        return head + f'<p class="mnone">{e(mv.get("text", ""))}</p></section>'
    cols = "".join(
        f'<th scope="col"{" class=here" if m["here"] else ""}><b>{e(m["name"])}</b>'
        f'<i class="{e(m["ollama_tone"])}">Ollama {e(m["ollama"])}</i>'
        f'<i class="{e(m["lm_tone"])}" title="LM Studio">LM Studio {e(m["lmstudio"])}</i>'
        f'<span class="hb {e(m["tone"])}"><span style="width:{int(m["pct"])}%"></span></span>'
        f'<i>{e(m["free"])}</i><i class="{e(m["swap_tone"])}">{e(m["swap"])}</i></th>' for m in mv["machines"])
    body = []
    for r in mv["rows"]:
        tds = "".join(
            f'<td><span class="st {e(c["tone"])}">{e(c["state"])}</span>'
            + (f'<a class="ma" href="{e(_href(theme, plan=c["act"], m=r["model"], h=c["host"]))}">{e(c["label"])}</a>'
               if c["act"] else "") + "</td>" for c in r["cells"])
        body.append(f'<tr><th scope="row">{e(r["model"])}<i>{e(r["size"])}</i></th>{tds}</tr>')
    routes = "".join(f'<li><b>{e(r["app"])}</b> {e(r["model"])} <span class="rt {e(r["tone"])}">{e(r["label"])}'
                     f'</span></li>' for r in mv["routes"]) or f'<li class="muted">{DASH}</li>'
    if mv.get("default_route"):
        routes += ('<li class="muted rdef">No app has reported its own route yet; this is the default route on '
                   f'{e(mv["this_mac"])}.</li>')
    plan = ""
    p = mv.get("plan")
    if p:
        lines = "".join(f"<li>{e(x)}</li>" for x in p["lines"])
        cmd = f'<code>{e(p["command"])}</code>' if p["command"] else ""
        plan = (f'<div class="plan {e(p["tone"])}" role="status" data-plan="{e(p["action"])}"><b>{e(p["title"])}</b>'
                f'<ul>{lines}</ul><p>{e(p["verdict"])}</p>{cmd}'
                f'<a class="ma" href="{e(_href(theme))}">Close plan</a></div>')
    return (head + f'<div class="mgrid"><table class="mx"><thead><tr><th scope="col">Model</th>{cols}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table><div class="mside"><h3>Active route per app</h3>'
            f'<ul class="routes">{routes}</ul><p class="mnote">This Mac: {e(mv["this_mac"])} \u00b7 LM Studio fallback '
            f'{e(mv["fallback"])} \u00b7 swap guard {e(mv["guard"])} (a Pull waits while swap is above it)</p>'
            f'{plan}</div></div></section>')
