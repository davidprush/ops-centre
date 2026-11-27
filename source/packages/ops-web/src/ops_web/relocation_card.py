"""The Relocation Pipeline card (S13, Spec 2.1 §6.3): a move's plan hash, a 6-stage progress strip with
per-stage timings and status (``ok`` / ``rolled-back`` / ``needs-attention``), the rollback trace, the red recovery
card, the frozen-source 7-day badge and the journal summary.

S14 (0.4.0) adds the live / drill trace: the transport (``dry-run`` or ``live drill · ssh``), measured downtime in
ms, the pre-move backup badge, the frozen 7-day window with its move-back state, the forward + back round trip, and
the replica rows the Library tile shows (``replica_rows``).

Data comes from ``relocation.json`` (``ops-relocation-view/1``, written by ``ops-agent relocate export``) in the
collector folder; a missing file shows the calm idle strip. ``?move=<move id>`` (a plain ``GET`` link) picks which
recorded move the strip shows. Nothing here runs a move: ops-web stays GET / HEAD only.
"""

from __future__ import annotations

from datetime import datetime
from html import escape
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
# The 8 engine steps grouped into the 6 stages of the infographic strip; step 8 is the frozen-source badge.
STAGES: tuple[tuple[str, str, tuple[int, ...]], ...] = (
    ("Check target", "disk, RAM, swap, ports", (1,)),
    ("Stop on source", "service.stop, confirm down", (3,)),
    ("Sync data", "pre-sync + final checksum", (2, 4)),
    ("Start on target", "promote staging, start", (5,)),
    ("Health check", "ready + smoke on loopback", (6,)),
    ("Switch clients", "placement + serve handoff", (7,)),
)
STATUS_LABEL = {"moved": ("Moved", "ok"), "rolled-back": ("Rolled back", "warn"),
                "needs-attention": ("Needs attention", "down"), "moved-back": ("Moved back", "ok")}
CURRENT = ' aria-current="true"'
MAX_HISTORY = 4
MAX_TRACE = 6
MAX_RECOVERY = 4
MAX_REPLICA_ROWS = 3
DASH = "\u2014"


def e(v: Any) -> str:
    return escape(str(v), quote=True)


def _d(v: Any) -> dict[str, Any]:
    return v if isinstance(v, dict) else {}


def _l(v: Any) -> list[Any]:
    return v if isinstance(v, list) else []


def _et(text: Any) -> str:
    if not isinstance(text, str) or not text.endswith("Z"):
        return "\u2014"
    try:
        w = datetime.fromisoformat(text[:-1] + "+00:00").astimezone(ET)
    except ValueError:
        return "\u2014"
    return f"{w.strftime('%b')} {w.day}, {w.strftime('%I:%M %p').lstrip('0')} ET"


def _ms(v: Any) -> str:
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return "\u2014"
    return f"{v / 1000:.2f} s" if v >= 1000 else f"{v:.0f} ms"


def stages(move: dict[str, Any]) -> list[dict[str, str]]:
    """Six stage rows from a recorded move's step list."""
    steps = {int(s["n"]): s for s in _l(move.get("steps")) if isinstance(s, dict) and isinstance(s.get("n"), int)}
    status = str(move.get("status") or "")
    out = []
    for title, sub, ns in STAGES:
        got = [steps[n] for n in ns if n in steps]
        ms = sum(float(s.get("ms") or 0) for s in got)
        bad = [s for s in got if s.get("status") != "ok"]
        if not got:
            state, label = "idle", "not run"
        elif bad:
            state = "na" if status == "needs-attention" else "rb"
            label = f"{bad[0].get('status')} \u00b7 {'needs attention' if state == 'na' else 'rolled back'}"
        elif status in ("rolled-back", "needs-attention") or len(got) < len(ns):
            state, label = "rb", "ok \u00b7 undone"
        else:
            state, label = "ok", "ok"
        out.append({"title": title, "sub": sub, "steps": "+".join(str(n) for n in ns), "state": state,
                    "label": label, "ms": _ms(ms) if got else "\u2014"})
    return out


def relocation_view(data: dict[str, Any], move_id: str, offline: bool) -> dict[str, Any]:
    moves = [m for m in _l(data.get("moves")) if isinstance(m, dict) and m.get("status") in STATUS_LABEL]
    if not data or not moves:
        return {"idle": True, "offline": offline, "stages": [
            {"title": t, "sub": s, "steps": "+".join(map(str, ns)), "state": "idle", "label": "idle", "ms": "\u2014"}
            for t, s, ns in STAGES]}
    cur = next((m for m in moves if m.get("move_id") == move_id), moves[0])
    live = data.get("live") is True
    drill = str(data.get("fleet") or "").startswith("live loopback")
    mode = ("live drill \u00b7 ssh" if drill else "live \u00b7 ssh") if live else "dry-run"
    trip, fwd = None, None
    if cur.get("status") == "moved-back":
        later = moves[moves.index(cur) + 1:]
        fwd = next((m for m in later if m.get("role") == cur.get("role") and m.get("status") == "moved"), None)
        trip = {"forward": _down(fwd) if fwd else DASH, "back": _down(cur),
                "until": _et(fwd.get("frozen_until")) if fwd else DASH}
    bk, fb = _d(cur.get("backup")), _d((fwd or {}).get("backup"))
    if fb and (not bk or bk.get("path") == fb.get("path")):  # a move back points at the forward leg's backup
        bk = fb
    backup = {"files": int(bk.get("files") or 0), "sha": str(bk.get("sha256") or "")[:8],
              "host": str(bk.get("host") or "")[:40], "ok": bk.get("matches_plan") is True} if bk else None
    label, tone = STATUS_LABEL[str(cur["status"])]
    frozen = next((f for f in _l(data.get("frozen")) if isinstance(f, dict) and f.get("role") == cur.get("role")
                   and not f.get("finalised")), None)
    j = _d(data.get("journal"))
    return {
        "idle": False, "offline": offline, "move_id": str(cur.get("move_id"))[:40], "role": str(cur.get("role"))[:40],
        "source": str(cur.get("source"))[:40], "target": str(cur.get("target"))[:40],
        "plan": str(cur.get("plan_sha256") or "")[:8], "status": label, "tone": tone,
        "reason": str(cur.get("reason") or "")[:160], "downtime": _down(cur),
        "live": live, "mode": mode, "backup": backup, "trip": trip,
        "moveback": "available" if frozen and cur.get("status") == "moved" else "done"
        if cur.get("status") == "moved-back" else None,
        "checksum": "match" if cur.get("checksum_match") else "\u2014",
        "excluded": int(cur.get("excluded_secret_files") or 0),
        "stages": stages(cur),
        "frozen": {"host": str(frozen.get("host"))[:40], "until": _et(frozen.get("frozen_until")),
                   "backup": bool(frozen.get("backup"))}
        if frozen and cur.get("status") == "moved" else None,
        "trace": [{"action": str(r.get("action"))[:60], "side": str(r.get("side"))[:8],
                   "status": str(r.get("status"))[:10], "ms": _ms(r.get("ms"))}
                  for r in _l(cur.get("rollback"))[:MAX_TRACE] if isinstance(r, dict)],
        "recovery": [str(x)[:150] for x in _l(cur.get("recovery"))[:MAX_RECOVERY]],
        "journal": {"name": str(j.get("name") or "relocate.jsonl")[:32], "mode": str(j.get("mode") or "\u2014")[:4],
                    "events": int(j.get("events") or 0)},
        "lock": "held" if _d(data.get("lock")).get("held") else "free",
        "history": [{"id": str(m.get("move_id"))[:40], "role": str(m.get("role"))[:40],
                     "status": STATUS_LABEL[str(m["status"])][0], "tone": STATUS_LABEL[str(m["status"])][1],
                     "current": m is cur} for m in moves[:MAX_HISTORY]],
    }


def _down(m: dict[str, Any]) -> str:
    """Measured downtime: ``downtime_ms`` (S14) when present, else ``downtime_s`` (S13)."""
    if isinstance(m.get("downtime_ms"), (int, float)) and not isinstance(m.get("downtime_ms"), bool):
        return _ms(m["downtime_ms"])
    if isinstance(m.get("downtime_s"), (int, float)) and not isinstance(m.get("downtime_s"), bool):
        return _ms(m["downtime_s"] * 1000)
    return "\u2014"


def replica_rows(data: dict[str, Any], names: dict[str, str]) -> list[dict[str, str]]:
    """Library tile rows (S14): replicas recorded as added, then the newest removals (set aside, never deleted)."""
    rows: list[dict[str, str]] = []
    for r in _l(data.get("replicas")):
        if isinstance(r, dict):
            host = str(r.get("host") or "?")
            rows.append({"k": f"Replica \u00b7 {names.get(host, host)[:40]}",
                         "v": f"added \u00b7 {str(r.get('checksum') or '')[:8] or DASH} \u00b7 checksum ok",
                         "tone": "ok"})
    added = {str(r.get("host")) for r in _l(data.get("replicas")) if isinstance(r, dict)}
    for h in reversed(_l(data.get("replica_history"))):
        if isinstance(h, dict) and h.get("status") == "removed" and str(h.get("host")) not in added:
            host = str(h.get("host") or "?")
            rows.append({"k": f"Replica \u00b7 {names.get(host, host)[:40]}", "v": "removed \u00b7 set aside",
                         "tone": "muted"})
            added.add(host)
    return rows[:MAX_REPLICA_ROWS]


def _href(theme: str, move: str) -> str:
    q = {"theme": theme} if theme != "huddy" else {}
    q["move"] = move
    return "?" + urlencode(q) + "#reloc"


def render(rv: dict[str, Any], theme: str) -> str:
    strip = []
    for i, s in enumerate(rv["stages"], 1):
        strip.append(f'<div class="rs {e(s["state"])}"><span class="step-num">{i}</span><div class="step-text">'
                     f'<div class="step-title">{e(s["title"])}</div><div class="step-sub">{e(s["label"])} \u00b7 '
                     f'{e(s["ms"])}</div></div></div>')
    steps = '<span class="chev">\u203a</span>'.join(strip)
    if rv["idle"]:
        return ('<section class="pipeline reloc" id="reloc"><div class="pipeline-head"><h2>Relocation pipeline '
                '\u00b7 idle</h2><span class="rollback">Dry-run only \u00b7 no move recorded</span></div>'
                f'<div class="steps">{steps}</div></section>')
    head = (f'<div class="pipeline-head"><h2>Relocation pipeline \u00b7 {e(rv.get("mode", "dry-run"))}</h2>'
            f'<span class="chip {e(rv["tone"])}">{e(rv["status"])}</span>'
            f'<span class="rmeta mono">{e(rv["role"])} \u00b7 {e(rv["source"])} \u203a {e(rv["target"])} \u00b7 plan '
            f'{e(rv["plan"])} \u00b7 downtime {e(rv["downtime"])} \u00b7 checksum {e(rv["checksum"])} \u00b7 '
            f'{int(rv["excluded"])} secret files excluded</span></div>')
    side = []
    if rv.get("backup"):
        b = rv["backup"]
        tone, mark = ("ok", "\u2713") if b["ok"] else ("warn", "?")
        side.append(f'<span class="rbackup {tone}">Backup {mark} '
                    f'\u00b7 {int(b["files"])} files \u00b7 sha {e(b["sha"])} \u00b7 on {e(b["host"])}</span>')
    if rv["frozen"]:
        side.append(f'<span class="frozen">Source frozen 7 days \u00b7 {e(rv["frozen"]["host"])} \u00b7 until '
                    f'{e(rv["frozen"]["until"])} \u00b7 Move back available</span>')
    if rv.get("trip"):
        t = rv["trip"]
        side.append(f'<span class="rtrip">Round trip \u00b7 forward downtime {e(t["forward"])} \u00b7 back downtime '
                    f'{e(t["back"])}</span>')
        side.append(f'<span class="frozen">Frozen 7-day window (until {e(t["until"])}) \u00b7 Moved back \u00b7 '
                    'source live again</span>')
    if rv["reason"] and rv["status"] != "Moved":
        side.append(f'<span class="rreason">{e(rv["reason"])}</span>')
    trace = "".join(f'<li class="{e(t["status"])}">{e(t["action"])} <i>{e(t["side"])} \u00b7 {e(t["status"])} '
                    f'\u00b7 {e(t["ms"])}</i></li>' for t in rv["trace"])
    rec = ""
    if rv["recovery"]:
        rec = ('<div class="recovery" role="alert"><b>Needs attention \u00b7 manual recovery</b><ol>'
               + "".join(f"<li>{e(x)}</li>" for x in rv["recovery"]) + "</ol></div>")
    hist = "".join(f'<a class="rh {e(h["tone"])}" href="{e(_href(theme, h["id"]))}"'
                   f'{CURRENT if h["current"] else ""}>{e(h["role"])} \u00b7 {e(h["status"])}</a>'
                   for h in rv["history"])
    j = rv["journal"]
    foot = (f'<div class="rfoot"><span class="mono">{e(j["name"])} \u00b7 mode {e(j["mode"])} \u00b7 '
            f'{int(j["events"])} events \u00b7 lock {e(rv["lock"])}</span><nav class="rhist">{hist}</nav></div>')
    body = f'<div class="rside">{"".join(side)}</div>' if side else ""
    if trace:
        body += f'<ul class="rtrace">{trace}</ul>'
    return (f'<section class="pipeline reloc" id="reloc">{head}<div class="steps">{steps}</div>{body}{rec}{foot}'
            '</section>')
