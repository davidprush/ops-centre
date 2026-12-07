"""S18 (0.9.0): the Research card and its backend (Spec 2.1 §6.9; Decisions 13 and 15; §19a.14).

Observe first: per work Mac its suitability (free RAM, swap, Ollama models, LM Studio as a muted dash when absent,
docked state) and who holds the ``research`` role; this week's Grok Bot usage and cap state from
``grokbot-status.json`` (honest "unavailable" / age when missing or stale). Defaults: AlphaPro, local model.

Actions (``--research-config``), each preview -> typed phrase -> run -> journal (0600):

* ``research-role``: assign the ``research`` role (a live Mac is a preview only);
* ``research-local``: a local-model job through the broker (``pick_backend()``), a cited note in Second Brain;
* ``research-online``: a request file in the drop box's ``to-bots/research/`` and the webhook wake (key from the
  Keychain, never shown), refused by the cap.

With no ``--research-config`` the card is read-only (suitability only; no status file is read).
"""

from __future__ import annotations

import json
import threading
import uuid
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from typing import Any

from ops_core import research as r
from ops_core.status import CapThresholds, GrokbotStatus, cap_verdict, load_status, status_path
from ops_core.swaplimits import fmt_mb

from .actions import ActionError

KINDS = ("research-local", "research-online", "research-role")
NAMES = {"airhub": "AirHub", "alphapro": "AlphaPro", "airclient": "AirClient"}
MAX_PENDING = 16
MAX_LINES = 24
DASH = "\u2014"
SEL = ' aria-selected="true"'


def e(v: Any) -> str:
    return escape(str(v), quote=True)


# ---- backend -------------------------------------------------------------------------------------------------------
class ResearchBackend:
    """Research plans from ops-web: preview -> typed phrase -> run -> journal. Paths come from one JSON config."""

    def __init__(self, config: str | Path, clock: Callable[[], datetime] | None = None,
                 key: Callable[[], str | None] | None = None) -> None:
        try:
            cfg = json.loads(Path(config).read_text(encoding="utf-8"))
            if not isinstance(cfg, dict):
                raise ValueError("not a JSON object")
            self.thresholds = CapThresholds.from_any(cfg.get("thresholds")) if cfg.get("thresholds") else None
        except (OSError, ValueError, TypeError) as exc:
            raise ActionError(f"research config refused: {exc}") from exc
        self.cfg: dict[str, Any] = cfg
        self.clock = clock or (lambda: datetime.now(UTC))
        self.root = cfg.get("exchange_root")
        self.status_file = Path(cfg.get("status_file") or status_path(self.root))
        self.journal = r.ResearchJournal(Path(cfg["journal"]) if cfg.get("journal") else
                                         Path.home() / ".config" / "ops-centre" / "research" / "journal")
        self.role_file = Path(cfg.get("role_file") or self.journal.folder.parent / "role.json")
        self.key = key
        self.pending: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    # observe
    def status(self) -> GrokbotStatus:
        return load_status(self.status_file, self.clock(), self.thresholds)

    def placements(self) -> dict[str, Any]:
        try:
            doc = json.loads(self.role_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        m = doc.get("machine") if isinstance(doc, dict) else None
        return {r.ROLE: m} if isinstance(m, str) else {}

    def models(self) -> list[dict[str, Any]]:
        from ops_agent.broker import load_fleet

        return load_fleet(self.cfg.get("fleet"))

    def get(self, aid: str) -> dict[str, Any] | None:
        return self.pending.get(aid)

    def public(self, en: Mapping[str, Any]) -> dict[str, Any]:
        p = en["plan"]
        return {"id": en["id"], "kind": f"research {p['kind']}", "via": "research-card", "state": en["state"],
                "machine": p["machine"], "plan_sha256": p["sha256"], "phrase": p["phrase"],
                "preview": list(p["preview"])[:10], "checks": list(p["checks"]), "ok": bool(p["ok"]),
                "preview_only": bool(p["preview_only"]), "lines": list(en["lines"])[-MAX_LINES:],
                "result": en.get("result"), "error": en.get("error", "")}

    def _add(self, plan: dict[str, Any], extra: Mapping[str, Any]) -> dict[str, Any]:
        aid = "gr-" + uuid.uuid4().hex[:10]
        en = {"id": aid, "plan": plan, "state": "planned", "lines": [], **extra}
        with self._lock:
            while len(self.pending) >= MAX_PENDING:
                self.pending.pop(next(iter(self.pending)))
            self.pending[aid] = en
        self.journal.write("plan", plan, self.clock(), ok=bool(plan["ok"]))
        return en

    def _attachments(self, names: str) -> list[str]:
        out = []
        base = Path(self.cfg["attach_dir"]) if self.cfg.get("attach_dir") else None
        for n in [x.strip() for x in names.split(",") if x.strip()][: r.MAX_ATTACH + 1]:
            if base is None:
                raise r.ResearchRefused("attachments are off (no attach_dir in the research config)")
            if "/" in n or n.startswith("."):
                raise r.ResearchRefused("attachment: a plain file name from the attach folder")
            out.append(str(base / n))
        return out

    def plan(self, req: Mapping[str, Any]) -> dict[str, Any]:
        kind = str(req.get("kind") or "")
        if kind not in KINDS:
            raise ActionError(f"unknown research action {kind!r}")
        raw = req.get("params") if isinstance(req.get("params"), dict) else {}
        prm = {str(k)[:16]: str(v)[:r.MAX_QUESTION] for k, v in (raw or {}).items() if isinstance(v, str)}
        host = prm.get("host") or r.DEFAULT_MACHINE
        if r.machine_kind(host) == "unknown":
            raise ActionError(f"{host[:40]!r} is not a fleet machine")
        now = self.clock()
        extra: dict[str, Any] = {}
        try:
            if kind == "research-role":
                plan = r.plan_assign_role(host[:48], self.placements(), now,
                                          allow_live=bool(self.cfg.get("allow_live_role")))
            elif kind == "research-local":
                live = r.machine_kind(host) == "live" and not self.cfg.get("allow_live")
                plan = r.plan_local(host[:48], prm.get("question", ""), self._decision(host),
                                    style="plain" if prm.get("style") == "plain" else "markdown",
                                    preview_only=live, now=now)
            else:
                files = self._attachments(prm.get("attach", ""))
                rows = r.attachment_rows(files)
                plan = r.plan_online(prm.get("question", ""), rows, self.status(), wake=prm.get("wake", "1") != "0",
                                     thresholds=self.thresholds, machine=host[:48], now=now)
                extra["files"] = files
        except (r.ResearchRefused, ValueError) as exc:
            self.journal.write("refused", None, now, action=kind, reason=str(exc)[:120])
            raise ActionError(str(exc)) from exc
        return self.public(self._add(plan, extra))

    def _decision(self, host: str) -> dict[str, Any]:
        from ops_agent.broker import route
        from ops_core.backend import ModelSettings

        docs = self.models()
        local = next((d for d in docs if d.get("host") == host), None)
        model = str(self.cfg.get("model") or "")
        s = ModelSettings.from_any(self.cfg.get("models") or {})
        return route(model or "(none)", local, [d for d in docs if d is not local], s)

    def _entry(self, aid: str) -> dict[str, Any]:
        en = self.pending.get(aid)
        if en is None:
            raise ActionError("no such pending research plan (preview again)")
        return en

    def approve(self, aid: str, typed: str) -> dict[str, Any]:
        en = self._entry(aid)
        if en["state"] != "planned":
            raise ActionError(f"plan is {en['state']}")
        try:
            en["approval"] = r.check_approval(en["plan"], typed, self.clock())
        except r.ResearchRefused as exc:
            self.journal.write("refused", en["plan"], self.clock(), reason=str(exc)[:120])
            raise ActionError(str(exc)) from exc
        en["state"], en["typed"] = "approved", typed
        self.journal.write("approve", en["plan"], self.clock())
        return self.public(en)

    def execute(self, aid: str, wait: bool = False) -> dict[str, Any]:
        en = self._entry(aid)
        if en["state"] != "approved":
            raise ActionError("approval first: type the exact phrase")
        en["state"] = "running"
        t = threading.Thread(target=self._run, args=(en,), daemon=True)
        t.start()
        if wait:
            t.join(600)
        return self.public(en)

    def _run(self, en: dict[str, Any]) -> None:
        from ops_agent import research as ra

        p, typed, now = en["plan"], str(en.get("typed", "")), self.clock()
        try:
            if p["kind"] == "assign-role":
                r.check_binding(p, en["approval"], self.placements(), now)
                self._write_role(p, now)
                en["lines"].append(f"research role assigned to {p['machine']}")
                res = {"status": "done", "detail": f"research role on {p['machine']}"}
            elif p["kind"] == "local":
                c = self.cfg
                url = c.get("ollama_url") or ra.model_url_for(p["route"])
                out = ra.run_local(p, typed, vault=c.get("vault") or ra.resolve_vault(), model_url=url,
                                   brain=str(c.get("brain") or "brain"), feeds=c.get("feeds"), journal=self.journal,
                                   now=now, on_line=en["lines"].append)
                res = {"status": "done", "detail": f"note {out['note']} ({out['sources']} sources)"}
            else:
                out = ra.write_request(p, typed, root=self.root, attachments=en.get("files") or [],
                                       status=self.status(), webhook_url=str(self.cfg.get("webhook_url") or ""),
                                       key=self.key or (lambda: ra.keychain_key(str(self.cfg.get(
                                           "keychain_service") or ra.KEYCHAIN_SERVICE))),
                                       journal=self.journal, now=now, on_line=en["lines"].append)
                res = {"status": "done", "detail": f"{out['request']} · wake {out['wake']}"}
            en["state"], en["result"] = "done", res
        except r.ResearchRefused as exc:
            en["state"], en["error"] = "refused", str(exc)[:160]
            en["result"] = {"status": "refused", "detail": en["error"]}
            self.journal.write("refused", p, now, reason=en["error"])
        except Exception as exc:  # noqa: BLE001 - shown on the card, never raised into the server thread
            en["state"], en["error"] = "failed", type(exc).__name__
            en["result"] = {"status": "failed", "detail": en["error"]}
            self.journal.write("failed", p, now, error=en["error"])
        en["typed"] = ""

    def _write_role(self, plan: Mapping[str, Any], now: datetime) -> None:
        import os

        self.role_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.role_file.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({"role": r.ROLE, "machine": plan["machine"], "plan_sha256": plan["sha256"],
                       "assigned_at": r.now_z(now)}, fh)
        os.replace(tmp, self.role_file)
        self.journal.write("role-assigned", plan, now)

    def cancel(self, aid: str) -> dict[str, Any]:
        en = self._entry(aid)
        if en["state"] not in ("planned", "approved"):
            raise ActionError(f"plan is {en['state']}; nothing to cancel")
        en["state"], en["typed"] = "cancelled", ""
        self.journal.write("cancel", en["plan"], self.clock())
        return self.public(en)


# ---- view ----------------------------------------------------------------------------------------------------------
def _gb(v: Any) -> str:
    return f"{float(v):g} GB" if isinstance(v, (int, float)) and not isinstance(v, bool) else DASH


def _from_sample(sm: Mapping[str, Any] | None) -> dict[str, Any]:
    """Suitability from an ``ops-machine/1`` sample when there is no model inventory: free RAM, swap, Ollama state."""
    if not sm:
        return {}
    ram = sm.get("ram") or {}
    used, total = ram.get("used_mb"), ram.get("total_mb")
    free: float | None = None
    if isinstance(used, (int, float)) and isinstance(total, (int, float)):
        free = round((total - used) / 1024, 1)
    ol = str((sm.get("models") or {}).get("ollama") or "")
    return {"ram": {"free_gb": free}, "swap_used_mb": sm.get("swap_used_mb"),
            "ollama": {"state": "answering" if ol == "answering" else ol or None}, "lmstudio": {}}


def _n(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _swap(v: Any) -> tuple[str, bool]:
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return DASH, False
    return fmt_mb(float(v)), v > 0  # 0.14.0 (REVIEW R2): the one swap format (300 MB, 1.08 GB)


def research_view(models: Mapping[str, Any], hosts: list[dict[str, Any]], backend: ResearchBackend | None,
                  selected: str = "", pending: Mapping[str, Any] | None = None) -> dict[str, Any]:
    docs = {str(h.get("host")): h for h in models.get("hosts") or [] if isinstance(h, dict)
            and h.get("schema") == "ops-models/1"}
    states = {str(h.get("id")): str(h.get("state") or "") for h in hosts if isinstance(h, dict)}
    samples = {str(h.get("id")): h.get("sample") for h in hosts
               if isinstance(h, dict) and isinstance(h.get("sample"), dict)}
    holder = (backend.placements().get(r.ROLE) if backend is not None else None) or ""
    rows = []
    for hid in r.WORK_MACS:
        d = docs.get(hid) or _from_sample(samples.get(hid))  # the model inventory, else the collector's sample
        o, lm, ram = d.get("ollama") or {}, d.get("lmstudio") or {}, d.get("ram") or {}
        sw, sw_warn = _swap(d.get("swap_used_mb"))
        st = states.get(hid, "")
        lm_state = str(lm.get("state") or "absent")
        rows.append({"id": hid, "name": NAMES[hid], "default": hid == r.DEFAULT_MACHINE,
                     "free": _gb(ram.get("free_gb")),
                     "swap": sw, "swap_warn": sw_warn,
                     "ollama": (_n(len(o.get("models") or []), "model") if o.get("state") == "up"
                                else str(o.get("state") or DASH)),
                     "lmstudio": "up" if lm_state == "up" else DASH if lm_state in ("absent", "disabled", "")
                     else "not used",  # 0.13.7: Ollama is the default; no LM Studio is never an error
                     "docked": "yes" if st == "ok" else "no" if st == "undocked" else DASH,
                     "role": hid == holder, "selected": hid == selected})
    out: dict[str, Any] = {"enabled": backend is not None, "rows": rows, "pending": dict(pending) if pending else None,
                           "selected": selected if selected in r.WORK_MACS else "", "holder": holder}
    if backend is None:
        out["usage"] = None
        return out
    s = backend.status()
    ok, why = cap_verdict(s, backend.thresholds)
    out["usage"] = {"available": s.available, "pct": s.usage_pct, "cap": s.cap_state, "reset": s.reset_et,
                    "age": s.age_text(), "reason": s.reason, "online_ok": ok, "verdict": why}
    return out


# ---- render --------------------------------------------------------------------------------------------------------
def _usage(u: Mapping[str, Any] | None) -> str:
    if u is None:
        return '<p class="knote">Read-only: start ops-web with --research-config for usage and jobs.</p>'
    if not u["available"]:
        return f'<p class="knote">Grok Bot usage <b>{DASH}</b> · {e(u["reason"])} · online research off</p>'
    tone = "" if u["online_ok"] else ' class="warn"'
    return (f'<p class="knote">Grok Bot usage <b>{u["pct"]:g}%</b> · cap <b{tone}>{e(u["cap"])}</b> · resets '
            f'{e(u["reset"])} · status {e(u["age"])}{"" if u["online_ok"] else " · online refused"}</p>')


def _b(label: str, kind: str, host: str) -> str:
    return f'<button class="act kact" data-ract="research-{kind}" data-rp-host="{e(host)}">{e(label)}</button>'


def _detail(rv: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    h = row["id"]
    return (f'<div class="kbar"><input class="kfld rfld" data-key="question" aria-label="Research question" '
            f'placeholder="Question for {e(row["name"])}">' + _b("Local preview", "local", h)
            + _b("Grok Bot online preview", "online", h) + _b("Assign research role", "role", h)
            + '<input class="kfld rfld" data-key="attach" aria-label="Attach files" placeholder="attach: a.pdf, b.md">'
            '<label class="knote"><input type="checkbox" class="rfld" data-key="wake" checked> wake</label></div>')


def approval(p: Mapping[str, Any]) -> str:
    st, aid = p["state"], e(p["id"])
    pre = "".join(f"<li>{e(x)}</li>" for x in p["preview"])
    chk = "".join(f'<li{"" if c["ok"] else " class=warn"}>{e(c["id"])}: {"ok" if c["ok"] else "REFUSED"} · '
                  f'{e(c["detail"])}</li>' for c in p["checks"])
    cancel = f'<button class="act" data-op="cancel" data-id="{aid}">Cancel</button>'
    if p["preview_only"]:
        ctl = '<div class="result"><span class="tag">preview only</span> live Macs are never changed from here</div>'
    elif st == "planned" and not p["ok"]:
        ctl = f'<div class="result refused"><span class="tag">refused</span> nothing will run</div>{cancel}'
    elif st == "planned":
        ctl = (f'<label class="typed-label" for="approve-typed">Type exactly: <code>{e(p["phrase"])}</code></label>'
               '<input id="approve-typed" class="typed" aria-label="Type the phrase">'
               f'<div class="act-row"><button class="act primary" data-op="approve" data-id="{aid}">Approve</button>'
               f'{cancel}</div>')
    elif st == "approved":
        ctl = (f'<div class="act-row"><button class="act primary" data-op="execute" data-id="{aid}">Run</button>'
               f'{cancel}</div>')
    else:
        res = p.get("result") or {}
        ctl = f'<div class="result {e(st)}"><span class="tag">{e(st)}</span> {e(res.get("detail") or p["error"])}</div>'
    out = "".join(f"{e(x)}\n" for x in p["lines"])
    head = "Approval needed" if st == "planned" and p["ok"] and not p["preview_only"] else "Plan " + e(st)
    return (f'<section class="approval" id="approval" data-state="{e(st)}" aria-label="Research plan"><h3>{head}</h3>'
            f'<div class="ahead">{e(p["kind"])} · {e(p["machine"])} · plan {e(p["plan_sha256"][:12])}</div>'
            f'<ul class="preview">{pre}{chk}</ul>'
            + (f'<pre class="dlive" aria-label="Live output">{out}</pre>' if out else "") + f"{ctl}</section>")


def render(rv: Mapping[str, Any]) -> str:
    head = ('<section class="keys" id="research" aria-label="Research"><div class="kh"><h2>Research</h2>'
            '<span class="ro">local model first · AlphaPro default · online needs a typed approval</span></div>')
    trs = "".join(
        f'<tr class="rrow" data-rrow="{e(x["id"])}" tabindex="0"{SEL if x["selected"] else ""}>'
        f'<td>{e(x["name"])}{" ★" if x["default"] else ""}</td><td>{e(x["free"])}</td>'
        f'<td>{e(x["swap"])}</td><td>{e(x["ollama"])}</td><td>{e(x["lmstudio"])}</td><td>{e(x["docked"])}</td>'
        f'<td>{"research" if x["role"] else "none"}</td></tr>' for x in rv["rows"])
    table = ('<table class="kx"><thead><tr><th>Mac</th><th>Free RAM</th><th>Swap</th><th>Ollama</th>'
             '<th>LM Studio</th><th>Docked</th><th>Role</th></tr></thead>'
             f'<tbody>{trs}</tbody></table><p class="mnote">Ollama is the default; LM Studio is optional '
             '(a dash or \u201cnot used\u201d is fine).</p>')
    sel = next((x for x in rv["rows"] if x["selected"]), None)
    body = _usage(rv.get("usage")) + table
    if rv.get("pending"):
        return head + body + approval(rv["pending"]) + "</section>"
    return head + body + (_detail(rv, sel) if sel and rv["enabled"] else "") + "</section>"
