"""S17 (0.8.0): the Deploy card (Homebrew, macOS settings, HUDdy themes) and its backend.

Observe first: one row per Mac (Homebrew formulae + casks, missing against the chosen profile, settings that differ
from the settings profile, theme files current against the vendored HUDdy pack), the selected Mac's details (missing
packages, every candidate setting with its current value, theme file hashes) and the manual privacy / admin list.

Every verb is dry-run -> plan -> typed approval -> execute on the **scratch fleet** (stub tools in scratch HOMEs,
``ops_agent.deploy``). A settings plan needs every row acknowledged (``ack``) before its phrase is accepted, every
time. Execute shows live output in the plan card; Undo opens its own plan and phrase. A live-fleet plan (airhub,
alphapro, airclient) is a preview only: it is never approved or applied from here.
"""

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from ops_core import deploy as d

from .actions import ActionError

ET = ZoneInfo("America/New_York")
KINDS = {
    "deploy-brew-make": "brew-make",
    "deploy-brew-diff": "brew-diff",
    "deploy-brew-install": "brew-install",
    "deploy-brew-cleanup": "brew-cleanup",
    "deploy-settings": "settings",
    "deploy-themes": "themes",
}
WRITES = ("brew-install", "brew-cleanup", "settings", "themes")  # change the Mac itself (not observe-only Macs)
MAX_PENDING = 16
MAX_LINES = 40
SEL = ' aria-selected="true"'


def e(v: Any) -> str:
    return escape(str(v), quote=True)


def et(iso: str) -> str:
    """0.14.0: ``Dec 5, 10:46 AM ET`` (the date as well as the time)."""
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ET).strftime("%b %-d, %-I:%M %p ET")
    except ValueError:
        return "\u2014"


REFRESH_S = 600.0  # 0.14.0: inventories are read again when older than this (they were cached until an apply)
APP_NAMES = {"ghostty": "Ghostty", "btop": "btop", "vscode": "VS Code", "obsidian": "Obsidian"}


# ---- backend -------------------------------------------------------------------------------------------------------
class DeployBackend:
    """Deploy plans on the scratch fleet, or (S27, ``ops-deploy-live/1``) live on this Mac only: plan (dry-run) ->
    per-item ack -> typed approval -> execute -> Undo."""

    def __init__(self, fleet: str | Path, clock: Callable[[], datetime] | None = None) -> None:
        from ops_agent.deploy_cli import fleet_hosts

        try:
            self.cfg, self.hosts = fleet_hosts(fleet)
        except (d.DeployRefused, OSError, ValueError, KeyError) as exc:
            raise ActionError(f"deploy fleet refused: {exc}") from exc
        self.meta = {h["id"]: h for h in self.cfg["hosts"]}
        self.clock = clock or (lambda: datetime.now(UTC))
        self.journal = d.DeployJournal(Path(self.cfg["journal"]) / "ops-web")
        self.inv: dict[str, dict[str, Any]] = {}
        self.inv_at: datetime | None = None
        self.pending: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    # inventory (cached; refreshed after an apply)
    def refresh(self, host: str | None = None) -> None:
        if not host:
            self.inv_at = self.clock()
        for hid in [host] if host else list(self.hosts):
            try:
                self.inv[hid] = self.hosts[hid].inventory(self.clock())
            except d.DeployRefused as exc:
                self.inv[hid] = {"host": hid, "refused": str(exc)[:120]}

    def inventories(self) -> dict[str, dict[str, Any]]:
        if not self.inv or self.inv_at is None or (self.clock() - self.inv_at).total_seconds() > REFRESH_S:
            self.refresh()
        return self.inv

    def profiles(self) -> list[str]:
        p = Path(self.cfg["profiles"])
        return sorted(x.name for x in p.iterdir() if x.is_file() and x.name.startswith(("Brewfile.", "settings-")))

    def profile_text(self, name: str) -> str:
        if name not in self.profiles():
            raise d.DeployRefused(f"profile {name!r} not found")
        return (Path(self.cfg["profiles"]) / name).read_text(encoding="utf-8")

    def get(self, aid: str) -> dict[str, Any] | None:
        return self.pending.get(aid)

    def public(self, en: Mapping[str, Any]) -> dict[str, Any]:
        p = en["plan"]
        acks = set(en["acks"])
        needs = p["kind"] == "settings" or p.get("undo_kind") == "settings"
        items = [
            {"id": i["id"], "label": i["label"], "prev": i["prev"], "new": i["new"], "acked": i["id"] in acks}
            for i in p["items"]
        ]
        return {
            "id": en["id"],
            "kind": f"deploy {p['kind']}",
            "via": "deploy-card",
            "state": en["state"],
            "machine": p["host"],
            "role": "",
            "target": p["host"],
            "plan_sha256": p["sha256"],
            "phrase": "" if p.get("preview_only") else p["phrase"],
            "preview": list(p.get("dry_run", []))[:12],
            "items": items,
            "needs_ack": needs,
            "n_acked": len(acks & {i["id"] for i in items}),
            "preview_only": bool(p.get("preview_only")),
            "lines": list(en["lines"])[-MAX_LINES:],
            "result": en.get("result"),
            "error": en.get("error", ""),
            "approved": en["state"] == "approved",
            "can_undo": en["state"] == "done" and p["kind"] != "undo" and not en.get("undone"),
            "checks": [],
            "paste_blocks": [],
            "ok": True,
        }

    def _add(self, plan: dict[str, Any], host: str) -> dict[str, Any]:
        aid = "gd-" + uuid.uuid4().hex[:10]
        en = {"id": aid, "plan": plan, "host": host, "acks": [], "state": "planned", "lines": []}
        with self._lock:
            while len(self.pending) >= MAX_PENDING:
                self.pending.pop(next(iter(self.pending)))
            self.pending[aid] = en
        self.journal.write("plan", plan, self.clock())
        return en

    def plan(self, req: Mapping[str, Any]) -> dict[str, Any]:
        kind = KINDS.get(str(req.get("kind") or ""))
        if kind is None:
            raise ActionError(f"unknown deploy action {req.get('kind')!r}")
        raw = req.get("params") if isinstance(req.get("params"), dict) else {}
        prm = {str(k)[:16]: str(v)[:96] for k, v in (raw or {}).items() if isinstance(v, str)}
        host = prm.get("host", "")
        if host not in self.hosts:
            raise ActionError(f"unknown host {host!r} (live Macs are preview only; S27 live is this Mac only)")
        live = prm.get("live") == "1"
        if kind in WRITES and self.meta[host].get("observe_only") and not live:
            raise ActionError(f"{host} is observe-only: no Deploy changes")
        from ops_agent.deploy_cli import make_plan

        try:
            profile = prm.get("profile") or None
            if profile is not None:
                self.profile_text(profile)
            plan = make_plan(self.cfg, self.hosts, host, kind, profile, prm.get("other") or None, live)
        except d.DeployRefused as exc:
            self.journal.write("refused", None, self.clock(), action=kind, reason=str(exc)[:120])
            raise ActionError(str(exc)) from exc
        return self.public(self._add(plan, host))

    def _entry(self, aid: str) -> dict[str, Any]:
        en = self.pending.get(aid)
        if en is None:
            raise ActionError("no such pending Deploy plan (preview again)")
        return en

    def ack(self, aid: str, item: str, on: bool = True) -> dict[str, Any]:
        en = self._entry(aid)
        if en["state"] != "planned":
            raise ActionError(f"plan is {en['state']}")
        if item not in {i["id"] for i in en["plan"]["items"]}:
            raise ActionError("no such item in this plan")
        with self._lock:
            acks = [a for a in en["acks"] if a != item]
            en["acks"] = acks + [item] if on else acks
        return self.public(en)

    def approve(self, aid: str, typed: str) -> dict[str, Any]:
        en = self._entry(aid)
        if en["state"] != "planned":
            raise ActionError(f"plan is {en['state']}")
        try:
            d.check_approval(en["plan"], typed, en["acks"])
        except d.DeployRefused as exc:
            self.journal.write("refused", en["plan"], self.clock(), reason=str(exc)[:120])
            raise ActionError(str(exc)) from exc
        en["state"], en["typed"] = "approved", typed
        self.journal.write("approve", en["plan"], self.clock(), acks=len(en["acks"]))
        return self.public(en)

    def execute(self, aid: str, wait: bool = False) -> dict[str, Any]:
        en = self._entry(aid)
        if en["state"] != "approved":
            raise ActionError("approval card first: acknowledge every item and type the exact phrase")
        en["state"] = "running"
        t = threading.Thread(target=self._run, args=(en,), daemon=True)
        t.start()
        if wait:
            t.join(600)
        return self.public(en)

    def _run(self, en: dict[str, Any]) -> None:
        h = self.hosts[en["host"]]
        try:
            res = h.apply(
                en["plan"], str(en.get("typed", "")), en["acks"], on_line=en["lines"].append, now=self.clock()
            )
            en["state"] = res["status"]
            last = en["lines"][-1] if en["lines"] else ""
            en["result"] = {"status": res["status"], "detail": last[:160]}
        except d.DeployRefused as exc:
            en["state"], en["error"] = "refused", str(exc)[:160]
            en["result"] = {"status": "refused", "detail": en["error"]}
        except Exception as exc:  # noqa: BLE001 - shown on the card, never raised into the server thread
            en["state"], en["error"] = "failed", f"{type(exc).__name__}"
            en["result"] = {"status": "failed", "detail": en["error"]}
        en["typed"] = ""
        if en["plan"]["kind"] == "undo":
            src = next((x for x in self.pending.values() if x["plan"]["sha256"] == en["plan"].get("undo_of")), None)
            if src is not None and en["state"] == "done":
                src["undone"] = True
        self.refresh(en["host"])

    def cancel(self, aid: str) -> dict[str, Any]:
        en = self._entry(aid)
        if en["state"] not in ("planned", "approved"):
            raise ActionError(f"plan is {en['state']}; nothing to cancel")
        en["state"], en["typed"] = "cancelled", ""
        self.journal.write("cancel", en["plan"], self.clock())
        return self.public(en)

    def undo(self, aid: str) -> dict[str, Any]:
        en = self._entry(aid)
        if en["state"] != "done" or en["plan"]["kind"] == "undo" or en.get("undone"):
            raise ActionError("Undo is for an applied plan")
        h = self.hosts[en["host"]]
        rec = h.undo_record(str(en["plan"]["sha256"]))
        if rec is None:
            raise ActionError("no undo record for that plan")
        try:
            u = d.plan_undo(en["plan"], rec, self.clock())
        except d.DeployRefused as exc:
            raise ActionError(str(exc)) from exc
        return self.public(self._add(u, en["host"]))


# ---- view ----------------------------------------------------------------------------------------------------------
def stale_names(apps: list[str]) -> list[str]:
    """0.14.1: one entry per app in pack order; an app with more than one theme file behind says how many, so the
    named files add up to the count (``1/6``: ``Ghostty (2 files), btop, VS Code, Obsidian``)."""
    n: dict[str, int] = {}
    for a in apps:
        n[a] = n.get(a, 0) + 1
    return [a if c == 1 else f"{a} ({c} files)" for a, c in n.items()]


def _row(
    hid: str,
    meta: Mapping[str, Any],
    inv: Mapping[str, Any],
    core: Mapping[str, list[str]],
    wanted: Mapping[str, Any],
    pack: Mapping[str, str],
    selected: str,
    apps: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    r: dict[str, Any] = {
        "id": hid,
        "name": str(meta.get("name") or hid),
        "observe": bool(meta.get("observe_only")),
        "selected": hid == selected,
        "refused": str(inv.get("refused") or ""),
    }
    if r["refused"]:
        return r
    b = inv.get("brew") or {}
    f, c = dict(b.get("formulae") or {}), dict(b.get("casks") or {})
    st, th = dict(inv.get("settings") or {}), dict(inv.get("themes") or {})
    r.update(
        {
            "brew": f"{len(f)} + {len(c)}" if b.get("state") == "ok" else "none",
            "missing": sorted(set(core["brew"]) - set(f)) + sorted(set(core["cask"]) - set(c)),
            "differ": [k for k, v in wanted.items() if st.get(k) != v],
            "current": sum(1 for rel, h in pack.items() if th.get(rel) == h),
            # 0.14.0: which apps' theme files are not current (by app, in pack order)
            "stale": stale_names([APP_NAMES.get((apps or {}).get(rel, ""), (apps or {}).get(rel, rel))
                                  for rel, h in pack.items() if th.get(rel) != h]),
            "n_themes": len(pack),
            "settings": st,
            "themes": th,
            "collected": et(str(inv.get("collected_at") or "")),
        }
    )
    return r


def deploy_view(
    backend: DeployBackend | None, selected: str = "", pending: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    manual = [n for n, _ in d.MANUAL]
    if backend is None:
        return {"enabled": False, "rows": [], "manual": manual, "pending": None, "selected": ""}
    invs = backend.inventories()
    profs = backend.profiles()
    try:
        core = d.parse_brewfile(backend.profile_text("Brewfile.core"))
    except d.DeployRefused:
        core = {"brew": [], "cask": [], "tap": []}
    try:
        wanted, _ = d.parse_settings_profile(backend.profile_text("settings-core.toml"))
    except d.DeployRefused:
        wanted = {}
    pk = d.pack_files()
    pack = {rel: d.sha256_bytes(pk[pf]) for _, pf, rel in d.theme_targets()}
    apps = {rel: app for app, _, rel in d.theme_targets()}
    rows = [
        _row(hid, backend.meta[hid], invs.get(hid) or {"refused": "no inventory"}, core, wanted, pack, selected, apps)
        for hid in backend.hosts
    ]
    sel = next((r for r in rows if r["selected"]), None)
    return {
        "enabled": True, "live_this_mac": bool(backend.cfg.get("live")),
        "rows": rows,
        "manual": manual,
        "pending": dict(pending) if pending else None,
        "selected": sel["id"] if sel else "",
        "wanted": wanted,
        "pack": pack,
        "brewfiles": [p for p in profs if p.startswith("Brewfile.")],
        "others": [r["id"] for r in rows],
        "live": {h: str(backend.meta[h].get("stands_in_for") or "") for h in backend.hosts},
    }


# ---- render --------------------------------------------------------------------------------------------------------
def _b(label: str, kind: str, host: str, **params: str) -> str:
    data = "".join(f' data-dp-{k}="{e(v)}"' for k, v in params.items() if v)
    return f'<button class="act kact" data-dact="deploy-{kind}" data-dp-host="{e(host)}"{data}>{e(label)}</button>'


def _short(v: Any) -> str:
    if v is None:
        return "\u2014"
    if isinstance(v, bool):
        return "on" if v else "off"
    return str(v)[:28]


def detail(dv: Mapping[str, Any], r: Mapping[str, Any]) -> str:
    h = r["id"]
    if r["refused"]:
        return f'<p class="knone warn">{e(r["name"])}: inventory refused ({e(r["refused"])}).</p>'
    opts = "".join(f"<option>{e(p)}</option>" for p in dv["brewfiles"])
    others = "".join(f"<option>{e(o)}</option>" for o in dv["others"] if o != h)
    live = dv["live"].get(h) or ""
    brew = (
        _b("Make Brewfile", "brew-make", h)
        + f'<select class="dsel" data-key="other" aria-label="Diff with">{others}</select>'
        + _b("Diff with", "brew-diff", h)
    )
    if not r["observe"]:
        brew += (
            f'<select class="dsel" data-key="profile" aria-label="Brewfile profile">{opts}</select>'
            + _b("Install missing", "brew-install", h)
            + _b("Cleanup plan", "brew-cleanup", h)
            + _b("Settings", "settings", h)
            + _b("Bring themes to current", "themes", h)
        )
    if live and live != "mediaserver":
        brew += _b(f"Preview on {live}", "brew-install", h, live="1")
    miss = ", ".join(r["missing"]) or "none"
    st = " \u00b7 ".join(f"{e(s.label)} <b>{e(_short(r['settings'].get(s.id)))}</b>" for s in d.SETTINGS)
    th = " \u00b7 ".join(
        f"{e(rel.rsplit('/', 1)[-1])} <b>{e((r['themes'].get(rel) or 'absent')[:8])}</b>"
        + ("" if r["themes"].get(rel) == want else "*")
        for rel, want in dv["pack"].items()
    )
    return (
        f'<div class="kbar">{brew}</div>'
        f'<p class="knote">Missing vs Brewfile.core: {e(miss)}</p><p class="knote">Settings now: {st}</p>'
        f'<p class="knote">Theme sha256 (* = not current): {th}</p>'
    )


def approval(p: Mapping[str, Any]) -> str:
    """The Deploy plan card: dry-run, every item (with its own acknowledgement for settings), phrase, live output."""
    st, aid = p["state"], e(p["id"])
    ack = p["needs_ack"] and st == "planned"

    def lab(i: Mapping[str, Any]) -> str:
        if not ack:
            return e(i["label"])
        on = " checked" if i["acked"] else ""
        return f'<label><input type="checkbox" class="dack" data-i="{e(i["id"])}"{on}> {e(i["label"])}</label>'

    rows = "".join(
        f"<tr><td>{lab(i)}</td><td>{e(_short(i['prev']))}</td><td>{e(_short(i['new']))}</td></tr>" for i in p["items"]
    )
    pre = "".join(f"<li>{e(x)}</li>" for x in p["preview"])
    if p["preview_only"]:
        ctl = '<div class="result"><span class="tag">preview only</span> live Macs are never changed from here</div>'
    elif st == "planned":
        need = (
            f'<div class="knote">Acknowledged {int(p["n_acked"])} of {len(p["items"])}: tick every row.</div>'
            if ack
            else ""
        )
        ctl = (
            f'{need}<label class="typed-label" for="approve-typed">Type exactly: <code>{e(p["phrase"])}</code>'
            '</label><input id="approve-typed" class="typed" aria-label="Type the approval phrase">'
            f'<div class="act-row"><button class="act primary" data-op="approve" data-id="{aid}">Approve</button>'
            f'<button class="act" data-op="cancel" data-id="{aid}">Cancel</button></div>'
        )
    elif st == "approved":
        ctl = (
            '<div class="approved">Approval recorded for this plan only.</div><div class="act-row">'
            f'<button class="act primary" data-op="execute" data-id="{aid}">Execute</button>'
            f'<button class="act" data-op="cancel" data-id="{aid}">Cancel</button></div>'
        )
    else:
        r = p.get("result") or {}
        ctl = (
            f'<div class="result {e(st)}"><span class="tag">{e(st)}</span> {e(r.get("detail") or p["error"])}</div>'
            + (
                f'<div class="act-row"><button class="act" data-op="undo" data-id="{aid}">Undo</button></div>'
                if p["can_undo"]
                else ""
            )
        )
    out = "".join(f"{e(x)}\n" for x in p["lines"])
    return (
        f'<section class="approval" id="approval" data-state="{e(st)}" aria-label="Deploy plan">'
        f"<h3>{'Approval needed' if st == 'planned' and not p['preview_only'] else 'Plan ' + e(st)}</h3>"
        f'<div class="ahead">{e(p["kind"])} \u00b7 {e(p["machine"])}</div>'
        f'<div class="sha">plan {e(p["plan_sha256"][:12])}</div><ul class="preview">{pre}</ul>'
        '<table class="kx"><thead><tr><th>Item</th><th>Now</th><th>New</th></tr></thead>'
        f"<tbody>{rows}</tbody></table>"
        + (f'<pre class="dlive" aria-label="Live output">{out}</pre>' if out else "")
        + f"{ctl}</section>"
    )


def render(dv: Mapping[str, Any]) -> str:
    head = (
        '<section class="keys" id="deploy" aria-label="Deploy"><div class="kh"><h2>Deploy</h2>'
        '<span class="ro">Homebrew \u00b7 settings \u00b7 HUDdy themes \u00b7 dry-run first \u00b7 '
        + ("live: this Mac only" if dv.get("live_this_mac") else "scratch fleet")
        + "</span></div>"
    )
    manual = (
        '<p class="knote">Manual only (never automated): '
        + ", ".join(e(m) for m in dv["manual"])
        + ". macOS does not let a script grant these.</p>"
    )
    if not dv["enabled"]:
        return head + '<p class="knone">Deploy is off (start ops-web with --deploy-fleet).</p>' + manual + "</section>"
    if dv.get("pending"):
        return head + approval(dv["pending"]) + "</section>"
    trs = "".join(
        f'<tr class="krow{" muted" if r["observe"] else ""}" data-drow="{e(r["id"])}" tabindex="0"'
        f"{SEL if r['selected'] else ''}><td>{e(r['name'])}</td>"
        + (
            f'<td colspan="4">refused: {e(r["refused"])}</td></tr>'
            if r["refused"]
            else f"<td>{e(r['brew'])}</td><td>{len(r['missing'])}</td><td>{len(r['differ'])}</td>"
            f"<td>{int(r['current'])}/{int(r['n_themes'])}"
            + (f'<small class="dstale">not current: {e(", ".join(r["stale"]))}</small>' if r.get("stale")
               else '<small class="dstale">all current</small>')
            + f"</td><td>{e(r['collected'])}</td></tr>"
        )
        for r in dv["rows"]
    )
    table = (
        '<table class="kx"><thead><tr><th>Mac</th><th>Homebrew</th><th>Missing</th><th>Settings differ</th>'
        f"<th>Themes current</th><th>Checked</th></tr></thead><tbody>{trs}</tbody></table>"
    )
    sel = next((r for r in dv["rows"] if r["selected"]), None)
    return head + table + (detail(dv, sel) if sel else "") + manual + "</section>"
