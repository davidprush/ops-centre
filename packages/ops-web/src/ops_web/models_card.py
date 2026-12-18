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
from ops_core.swaplimits import MODEL_GUARD_MB, fmt_mb, limits_text
from ops_core.swaplimits import tone as swap_tone

MATRIX_HOSTS = ("airhub", "alphapro", "airclient", "botmachine")
ACTIONS = ("use", "pull", "unload")
DASH = "n/a"
MAX_MODELS = 8  # 0.14.1: the rows 0.14.0 showed stay; every installed model is added (item 2)
MAX_ROUTES = 6
TUNNEL_LOCAL_PORT = 11501


def e(v: Any) -> str:
    return escape(str(v), quote=True)


def _d(v: Any) -> dict[str, Any]:
    return v if isinstance(v, dict) else {}


def _gb(v: Any) -> str:
    return f"{float(v):g} GB" if isinstance(v, (int, float)) and not isinstance(v, bool) else DASH


SWAP_FLAG_MB = 1024.0
DEFAULT_SWAP_GUARD_MB = MODEL_GUARD_MB  # 0.14.0: ops_core.swaplimits (the model load guard, 300 MB)


def _swap(mb: Any, guard: float = MODEL_GUARD_MB) -> tuple[str, str]:
    """0.14.0: ``swap 1.08 GB`` in the one swap format, toned by the one fleet threshold source (amber 1 GB, red
    4 GB). The model load guard (``guard``) decides only whether a Pull waits; the plan line says so."""
    if not isinstance(mb, (int, float)) or isinstance(mb, bool):
        return f"swap {DASH}", "muted"
    return f"swap {fmt_mb(float(mb))}", swap_tone(float(mb))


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


def serves(d: dict[str, Any] | None) -> bool:
    """A Mac with a model server answering (Ollama or LM Studio up) or a model on disk."""
    if not isinstance(d, dict):
        return False
    o, lm = _d(d.get("ollama")), _d(d.get("lmstudio"))
    return o.get("state") == "up" or lm.get("state") == "up" or bool(o.get("models")) or bool(lm.get("models"))


def default_pick(docs: dict[str, Any], invs: dict[str, Any], s: ModelSettings, this_mac: str,
                 hosts: tuple[str, ...]) -> tuple[str, Any] | tuple[None, list[str]]:
    """0.14.0: the default route resolves to a model that is installed on a Mac that answered (Ollama first, LM
    Studio as the silent fallback): this Mac's loaded models, then its installed ones, then the other Macs' (loaded
    first). The first one ops-core can route is the pick; None when no installed model can be routed."""
    cands: list[str] = []
    order = [this_mac] + [h for h in hosts if h != this_mac]
    for loaded in (True, False):
        for hid in order:
            d = _d(docs.get(hid))
            if not serves(d):
                continue
            for src in ("ollama", "lmstudio"):
                for x in _d(d.get(src)).get("models") or []:
                    if isinstance(x, dict) and isinstance(x.get("name"), str) and bool(x.get("loaded")) == loaded \
                            and x["name"] not in cands:
                        cands.append(x["name"])
    others = [v for k, v in invs.items() if k != this_mac]
    why: list[str] = []
    for name in cands:
        dec = pick_backend(name, s, invs.get(this_mac), others)
        if dec.route not in ("rules-only", "none", "refused"):
            return name, dec
        why += [f"{name}: {c}" for c in dec.considered if "refused" in c and f"{name}: {c}" not in why]
    return None, why


def models_view(data: dict[str, Any], names: dict[str, str], offline: bool, plan: dict[str, str],
                this_mac: str = "") -> dict[str, Any]:
    """The Models card as plain data (scrubbed later with the rest of the view). 0.14.0: ``this_mac`` is the Mac
    this ops-web runs on (the mirror of AirHub's cache says AirHub); a Mac with no model server answering and no
    model has no column (listed in a note instead of a column of dashes)."""
    docs = {str(h.get("host")): h for h in data.get("hosts") or [] if isinstance(h, dict)
            and h.get("schema") == "ops-models/1" and h.get("host") in MATRIX_HOSTS}
    if offline or not docs:
        return {"status": "none", "text": "No model inventory yet. The card fills in when the agents report Ollama "
                                          "and LM Studio; apps keep working locally meanwhile.", "plan": None}
    s = settings_of(data)
    known = this_mac or str(data.get("this_mac") or "")
    known_here = known in MATRIX_HOSTS  # OPS-POLISH-W1: no "here" marker when this Mac is unknown
    this_mac = this_mac or str(data.get("this_mac") or "airhub")
    this_mac = this_mac if this_mac in MATRIX_HOSTS else "airhub"
    shown = tuple(h for h in MATRIX_HOSTS if h == this_mac or serves(docs.get(h)))
    hidden = [names.get(h, h) for h in MATRIX_HOSTS if h not in shown]
    here_name = names.get(this_mac, this_mac) if known_here else "not identified"  # OPS-POLISH-W1c: approved by David 2026-12-17 06:17 ET
    catalog = {str(c.get("name")): c.get("size_gb") for c in data.get("catalog") or [] if isinstance(c, dict)}
    machines: list[dict[str, Any]] = []
    models: dict[str, dict[str, Any]] = {}
    for hid in shown:
        d = docs.get(hid)
        if d is None:
            machines.append({"id": hid, "name": names.get(hid, hid), "ollama": DASH, "ollama_tone": "muted",
                             "lmstudio": DASH, "lm_tone": "muted", "free": DASH, "pct": 0, "tone": "muted",
                             "swap": f"swap {DASH}", "swap_tone": "muted", "here": known_here and hid == this_mac})
            continue
        o, lm, ram = _d(d.get("ollama")), _d(d.get("lmstudio")), _d(d.get("ram"))
        free, total = ram.get("free_gb"), ram.get("total_gb")
        pct = int(max(0, min(100, 100 * float(free) / float(total)))) if isinstance(free, (int, float)) and \
            isinstance(total, (int, float)) and total > 0 else 0
        headroom = (free - HEADROOM_GB) if isinstance(free, (int, float)) else None
        swap, sw_tone = _swap(d.get("swap_used_mb"), s.swap_guard_mb)
        lm_state = str(lm.get("state"))
        machines.append({
            "id": hid, "name": names.get(hid, hid), "ollama": str(o.get("state")),
            "ollama_tone": "ok" if o.get("state") == "up" else "muted",
            "lmstudio": DASH if lm_state in ("absent", "disabled") else "not used"
            if lm_state == "down" and o.get("state") == "up" else lm_state,
            "lm_tone": "ok" if lm_state == "up" else "muted",
            "free": f"{_gb(free)} free" + (f" of {float(total):g}" if isinstance(total, (int, float)) else ""),
            "pct": pct, "tone": "ok" if headroom is not None and headroom >= 8 else "mid" if headroom and headroom > 0
            else "warn", "swap": swap, "swap_tone": sw_tone, "here": known_here and hid == this_mac})
        for m in o.get("models") or []:
            if isinstance(m, dict) and isinstance(m.get("name"), str):
                models.setdefault(m["name"], {})[hid] = m
    for name in catalog:
        models.setdefault(name, {})
    rows = []
    keep = set(sorted(models)[:MAX_MODELS]) | {n for n in models if models[n]}
    for name in sorted(keep):
        size = next((m.get("size_gb") for m in models[name].values() if m.get("size_gb") is not None),
                    catalog.get(name))
        cells = []
        for hid in shown:
            m = models[name].get(hid)
            up = _d(_d(docs.get(hid)).get("ollama")).get("state") == "up"
            if m and m.get("loaded"):
                cell = {"state": "loaded", "tone": "ok", "act": "unload", "label": "Unload"}
            elif m:
                # 0.14.0: the button names the Mac it is used on (the column is the Mac it runs on)
                cell = {"state": "ready", "tone": "accent", "act": "" if hid == this_mac or not known_here else "use",
                        "label": "" if hid == this_mac else f"Use on {here_name}",
                        "title": "" if hid == this_mac else
                        f"runs on {names.get(hid, hid)}; {here_name} uses it through the ops-models tunnel (a plan)"}
            elif up:
                cell = {"state": "", "tone": "muted", "act": "pull", "label": "Pull model"}
            else:
                cell = {"state": "", "tone": "muted", "act": "", "label": ""}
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
        got = default_pick(docs, invs, s, this_mac, MATRIX_HOSTS)
        if got[0] is not None:  # 0.14.0: an installed model on a Mac that answered, never a catalogue name
            pick, dec = str(got[0]), got[1]
            tone = {"local-ollama": "ok", "alphapro-tunnel": "accent",
                    "remote-tunnel": "accent"}.get(dec.route, "muted")
            routes.append({"app": "Any app", "model": pick[:60], "label": route_label(dec), "tone": tone,
                           "from": here_name})
        elif got[1]:  # installed somewhere, but every candidate is refused (say why, e.g. the model load guard)
            why: list[str] = list(got[1])
            routes.append({"app": "Any app", "model": "no route now", "tone": "warn", "from": here_name,
                           "label": "; ".join(why[:2])[:160]})
        else:
            routes.append({"app": "Any app", "model": "no installed model", "tone": "muted", "from": here_name,
                           "label": "no Mac that answered has a model installed (Pull one first)"})
        default_route = True
    return {"status": "live", "this_mac": here_name, "machines": machines, "rows": rows,
            "routes": routes, "default_route": default_route, "fallback": "on" if s.lmstudio_fallback else "off",
            "guard": fmt_mb(s.swap_guard_mb), "limits": limits_text(),
            "hidden": ", ".join(hidden),
            "plan": plan_view(plan, docs, models, catalog, s, names, this_mac)}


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
                 f"{_swap(inv.swap_used_mb, s.swap_guard_mb)[0]} \u00b7 model load guard {fmt_mb(s.swap_guard_mb)}"]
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
            + (f'<a class="ma" href="{e(_href(theme, plan=c["act"], m=r["model"], h=c["host"]))}"'
               + (f' title="{e(c["title"])}"' if c.get("title") else "") + f'>{e(c["label"])}</a>'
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
            f'{e(mv["fallback"])} \u00b7 model load guard {e(mv["guard"])} (a Pull waits while swap is above it) '
            f'\u00b7 {e(mv.get("limits") or "")}</p>'
            + (f'<p class="mnote">No column: {e(mv["hidden"])} (no model server answering, no model on disk).</p>'
               if mv.get("hidden") else "")
            + f'{plan}</div></div></section>')
