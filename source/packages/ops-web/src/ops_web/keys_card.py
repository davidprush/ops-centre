"""S16 (0.6.0): the SSHush Keys card and its handoff backend.

The card shows, per key SSHush 1.1.0 reports (``sshush keys --json``, validated and scrubbed by ``ops_core.keys``):
purpose, type, SHA-256 fingerprint, comment, created time (ET), passphrase yes/no, retired yes/no, installed-on member
names, age and pending-rekey state. Never key text: no public or private key, no ``private_path`` / ``public_text``.

Create, Rekey, Undo rekey, Install on host and Remove from host each open **SSHush's own preview and typed approval**
(``KeysBackend``: the SSHush verb runs once without ``--confirm`` to print its preview, the typed phrase must match,
then the same verb runs with ``--confirm``). Install / Remove act on this Mac's whole mesh key block on the target
host, not on one key chosen by fingerprint. 0.7.0 (S16.1, SSHush 1.1.2): Retire and Copy public key act on the selected
key by fingerprint through the same preview -> typed approval -> SSHush run (``APPROVE RETIRE <fp>`` /
``APPROVE COPY PUBLIC <fp>``); Retire shows SSHush's undo command; SSHush copies to the clipboard and never prints key
text.

Ops Centre 0.14.0 (ops-web 0.14.0): the card re-reads SSHush when its copy is over 5 minutes old (it said "checked"
with the time of the first read forever) and says the date with the time; Install / Remove on host refuse BotMachine
(ops-core 0.11.2) and the card says to use the ops-read installer; the ops-read row lists BotMachine, whose grokbot
account holds the ops-read lines the ops-read installer wrote (outside SSHush), with the collector's last login there;
the ops-act and ops-models rows say BotMachine does not take them (a read-only host).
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

from ops_core.keys import (
    DISABLED_KEY_ACTIONS,
    FINGERPRINT,
    FINGERPRINT_ACTIONS,
    KEY_ACTIONS,
    UNDO,
    HandoffJournal,
    KeysRefused,
    build_handoff,
    check_typed,
    handoff_argv,
    has_key_text,
    parse_phrase,
    preview_lines,
)

from .actions import ActionError

ET = ZoneInfo("America/New_York")
DASH = "\u2014"
SCOPE = ("Install and Remove act on this Mac's whole mesh key block on the target host, not on one key by fingerprint. "
         "BotMachine is never a target: its ops-read keys come from the ops-read installer.")
REFRESH_S = 300.0  # 0.14.0: the card's SSHush listing is read again when it is older than this
BOT_READ = {"ok": "login ok", "undocked": "login ok", "key-refused": "key not accepted",
            "hostkey-untrusted": "host key not trusted", "no-forced-command": "forced command did not run"}


def checked_et(text: str) -> str:
    """0.14.0: ``Dec 5, 10:46 AM ET`` (date and time) from an ISO time."""
    try:
        when = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return DASH
    if when.tzinfo is None:
        return DASH
    return when.astimezone(ET).strftime("%b %-d, %-I:%M %p ET")


def bot_note(purpose: str, bot_state: str) -> str:
    """What the Installed-on cell says about BotMachine for a key of this purpose."""
    if purpose == "ops-read":
        seen = BOT_READ.get(bot_state, "not checked yet")
        return f"BotMachine (ops-read installer; {seen})"
    if purpose in ("ops-act", "ops-models"):
        return "not BotMachine (read-only host)"
    return ""
def fp_short(fp: str) -> str:
    """0.13.11: the table shows ``SHA256:`` + the first 8 and last 6 characters (the full fingerprint is the cell's
    tooltip and what Copy public key / Retire act on), so the ten columns fit a 1024 px window without a scroll box."""
    head, sep, rest = str(fp).partition(":")
    if not sep or len(rest) <= 16:
        return e(str(fp))
    return f"{e(head)}:<wbr>{e(rest[:8])}\u2026{e(rest[-6:])}"


COLUMNS = ("Purpose", "Type", "Fingerprint", "Comment", "Created (ET)", "Passphrase", "Retired", "Installed on",
           "Age", "Pending rekey")
MAX_PENDING = 16
SEL = ' aria-selected="true"'


def e(v: Any) -> str:
    return escape(str(v), quote=True)


def created_et(text: str) -> str:
    """``Nov 20, 2026, 9:15 AM ET`` from SSHush's ISO time."""
    try:
        when = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return DASH
    if when.tzinfo is None:
        return DASH
    return when.astimezone(ET).strftime("%b %-d, %Y, %-I:%M %p ET")


def age_text(seconds: int) -> str:
    s = max(0, int(seconds))
    d, h, m = s // 86400, (s % 86400) // 3600, (s % 3600) // 60
    if d:
        return f"{d}d {h}h"
    if h:
        return f"{h}h {m}m"
    return f"{m}m"


def pending_text(v: Any) -> str:
    if isinstance(v, str) and v:
        return v
    return "yes" if v is True else "no"


DISPLAY_NAMES = {"airhub": "AirHub", "alphapro": "AlphaPro", "airclient": "AirClient", "botmachine": "BotMachine",
                 "mediaserver": "MediaServer"}


def display_name(host: str) -> str:
    """0.14.1: a host SSHush names by id (``alphapro``) shows as its display name (``AlphaPro``)."""
    return DISPLAY_NAMES.get(host.strip().lower(), host)


def row_view(k: Mapping[str, Any], selected: str, bot_state: str = "") -> dict[str, Any]:
    pend = pending_text(k["rekey_pending"])
    on = [display_name(str(x)) for x in k["installed_on"]]
    note = "" if k["retired"] or any(str(x).lower().startswith("botmachine") for x in on) else \
        bot_note(str(k["purpose"]), bot_state)
    tone = "muted" if k["retired"] else "warn" if pend != "no" else "ok"
    return {"id": k["id"], "purpose": k["purpose"], "type": k["type"], "fingerprint": k["fingerprint"],
            "comment": k["comment"], "created": created_et(k["created_at"]),
            "passphrase": "yes" if k["has_passphrase"] else "no", "retired": "yes" if k["retired"] else "no",
            "installed_on": ", ".join(on + ([note] if note else [])) or "not installed", "age": age_text(k["age_s"]),
            "pending": pend,
            "rekey_id": pend if pend.startswith("rk_") else "", "tone": tone, "selected": k["id"] == selected}


def keys_view(doc: Mapping[str, Any] | None, selected: str = "", enabled: bool = False,
              pending: Mapping[str, Any] | None = None, bot_state: str = "") -> dict[str, Any]:
    """The Keys card as data: rows from an ``ops-keys/1`` record (``invalid-keys`` shows its reason only)."""
    d = dict(doc or {})
    state = str(d.get("state") or "none")
    raw = d.get("keys")
    keys = raw if state == "ok" and isinstance(raw, list) else []
    rows = [row_view(k, selected, bot_state) for k in keys]
    sel = next((r for r in rows if r["selected"]), None)
    src = d.get("source") if isinstance(d.get("source"), dict) else {}
    return {"state": state, "reason": str(d.get("reason") or "")[:120], "n_keys": len(rows),
            "checked": checked_et(str(d.get("read_at") or d.get("checked_at") or ""))
            if d.get("read_at") or d.get("checked_at") else DASH,
            "source_version": str((src or {}).get("version") or ""), "rows": rows,
            "selected": sel["id"] if sel else "", "enabled": enabled, "pending": dict(pending) if pending else None,
            "scope": SCOPE}


# ---- render --------------------------------------------------------------------------------------------------------
def _btn(label: str, kact: str, on: bool, why: str = "", **params: str) -> str:
    """``why`` (0.14.1) is for tests and the docs only: ops.js writes the reason beside the buttons."""
    data = "".join(f' data-kp-{e(k)}="{e(v)}"' for k, v in params.items() if v)
    return (f'<button class="act kact" data-kact="{e(kact)}"{data}'
            f'{"" if on else " disabled"}>{e(label)}</button>')


def why_off(sel: Mapping[str, Any] | None) -> dict[str, str]:
    """0.14.1: why each selection-bound Keys button is disabled (empty when it is not)."""
    if sel is None:
        return dict.fromkeys(("Rekey", "Undo rekey", "Copy public key", "Retire"), "select a key first")
    out: dict[str, str] = {}
    if sel["retired"] != "no":
        out["Rekey"] = out["Retire"] = "the selected key is retired"
    if not sel["rekey_id"]:
        out["Undo rekey"] = "the selected key has no pending rekey"
    return out


def why_line(why: Mapping[str, str]) -> str:
    """``Rekey, Undo rekey, Copy public key, Retire: select a key first.`` (grouped by reason)."""
    by: dict[str, list[str]] = {}
    for name, reason in why.items():
        by.setdefault(reason, []).append(name)
    return " ".join(f"{', '.join(names)}: {reason}." for reason, names in by.items())


def actions_bar(kv: Mapping[str, Any]) -> str:
    sel = next((r for r in kv["rows"] if r["selected"]), None)
    if not kv["enabled"]:
        names = ("Create", "Rekey", "Undo rekey", "Copy public key", "Retire", "Install on host", "Remove from host")
        items = "".join(f'<span class="kact off" aria-disabled="true">{n}</span>' for n in names)
        return (f'<div class="kbar">{items}</div><p class="knote">Key actions are off (no --keys-sshush). '
                f'{e(kv["scope"])}</p>')
    live = sel is not None and sel["retired"] == "no"
    fp = sel["fingerprint"] if sel else ""
    why = why_off(sel)
    off = (_btn("Copy public key", "keys-copy-public", sel is not None, why.get("Copy public key", ""), fingerprint=fp)
           + _btn("Retire", "keys-retire", live, why.get("Retire", ""), fingerprint=fp))
    btns = (_btn("Create mesh keys", "keys-create", True, set="mesh")
            + _btn("Create Ops keys", "keys-create", True, set="ops")
            + _btn("Rekey", "keys-rekey", live, why.get("Rekey", ""), purpose=sel["purpose"] if sel else "")
            + _btn("Undo rekey", "keys-undo-rekey", bool(sel and sel["rekey_id"]), why.get("Undo rekey", ""),
                   rekey_id=sel["rekey_id"] if sel else ""))
    whyp = ""  # 0.14.1: ops.js adds <p class="knote kwhy"> (why_line wording) and each disabled button's title
    # S17: the Install / Remove host fields are built by ops.js into this bar (same markup, smaller /partial)
    return (f'<div class="kbar">{btns}{off}</div>{whyp}<div class="kbar" data-kf></div>'
            f'<p class="knote">{e(kv["scope"])} Every change opens SSHush\'s own preview and typed approval.</p>')


def render(kv: Mapping[str, Any], approval: Callable[[dict[str, Any]], str]) -> str:
    head = ('<section class="keys" id="keys" aria-label="SSHush Keys"><div class="kh"><h2>SSHush Keys</h2>'
            f'<span class="ro">SSHush {e(kv["source_version"] or "1.1.0")} \u00b7 fingerprints only \u00b7 '
            f'checked {e(kv["checked"])}</span></div>')
    if kv["state"] == "invalid-keys":
        table = (f'<p class="knone warn">Keys record invalid (invalid-keys): {e(kv["reason"])}. Nothing from it is '
                 'shown.</p>')
    elif kv["state"] != "ok":
        table = '<p class="knone">No keys record yet (run ops-agent keys).</p>'
    elif not kv["rows"]:
        table = '<p class="knone">0 keys: SSHush reports no keys.</p>'
    else:
        th = "".join(f'<th>{c}</th>' for c in COLUMNS)  # thead cells are column headers already
        trs = "".join(
            f'<tr class="krow {e(r["tone"])}" data-krow="{e(r["id"])}" tabindex="0"'
            f'{SEL if r["selected"] else ""}>'
            f'<td>{e(r["purpose"])}</td><td>{e(r["type"])}</td>'
            f'<td title="{e(r["fingerprint"])}">{fp_short(r["fingerprint"])}</td>'
            f'<td>{e(r["comment"])}</td><td>{e(r["created"])}</td><td>{e(r["passphrase"])}</td>'
            f'<td>{e(r["retired"])}</td><td>{e(r["installed_on"])}</td><td>{e(r["age"])}</td>'
            f'<td>{e(r["pending"])}</td></tr>' for r in kv["rows"])
        table = (f'<table class="kx"><caption>{int(kv["n_keys"])} keys</caption><thead><tr>{th}</tr></thead>'
                 f'<tbody>{trs}</tbody></table>')
    pend = approval(kv["pending"]) if kv.get("pending") else ""
    return head + table + actions_bar(kv) + pend + '</section>'


# ---- backend -------------------------------------------------------------------------------------------------------
class KeysBackend:
    """Keys-card handoffs to SSHush: plan (SSHush preview) -> typed approval -> execute (SSHush). Scratch state by
    default; S29 (0.13.0) ``allow_real`` (``--keys-real``) uses the real state with the same preview and phrase."""

    def __init__(self, sshush: str | Path, state: str | Path, home: str | Path | None = None,
                 journal_dir: str | Path | None = None, clock: Callable[[], datetime] | None = None,
                 clipboard_dir: str | Path | None = None, allow_real: bool = False) -> None:
        from ops_agent.keys import SshushCli

        self.real = allow_real  # S29 (0.13.0): David's real SSHush state; every change is still SSHush's own preview
        try:
            self.cli = SshushCli(sshush, state, home, allow_real=allow_real, clipboard_dir=clipboard_dir)
        except KeysRefused as exc:
            raise ActionError(str(exc)) from exc
        self.clock = clock or (lambda: datetime.now(UTC))
        self.journal = HandoffJournal(Path(journal_dir) if journal_dir else self.cli.state.parent / "ops-keys-journal")
        self.pending: dict[str, dict[str, Any]] = {}
        self.latest: dict[str, Any] | None = None
        self.latest_at: datetime | None = None
        self._lock = threading.Lock()

    def refresh(self) -> dict[str, Any]:
        now = self.clock()
        # 0.14.0 (REVIEW R1): "checked" is when this page last read SSHush, not a time carried in SSHush's reply
        self.latest = dict(self.cli.keys_json(now)) | {"read_at": now.astimezone(UTC).isoformat()}
        self.latest_at = now
        return self.latest

    def doc(self) -> dict[str, Any]:
        """0.14.0: SSHush's listing, read again once the copy is over 5 minutes old (never frozen at first read)."""
        if self.latest is None or self.latest_at is None or \
                (self.clock() - self.latest_at).total_seconds() > REFRESH_S:
            return self.refresh()
        return self.latest

    def get(self, aid: str) -> dict[str, Any] | None:
        return self.pending.get(aid)

    def public(self, entry: Mapping[str, Any]) -> dict[str, Any]:
        p = entry["plan"]
        return {"id": entry["id"], "kind": entry["kind"], "via": "keys-card", "state": entry["state"],
                "machine": entry.get("machine", ""), "role": "", "target": entry.get("machine", ""),
                "phrase": p.get("phrase", ""), "plan_sha256": p.get("sha256", ""), "ok": True,
                "preview": list(p.get("preview", [])), "checks": [], "paste_blocks": [],
                "scope": p.get("scope", ""), "result": entry.get("result"), "error": entry.get("error", ""),
                "approved": entry["approval"] is not None}

    def _fingerprints(self, kind: str, params: Mapping[str, Any]) -> list[str]:
        keys = [k for k in (self.doc().get("keys") or []) if isinstance(k, dict)]
        if kind in FINGERPRINT_ACTIONS:
            return [str(k["fingerprint"]) for k in keys if k["fingerprint"] == params.get("fingerprint")]
        if kind in ("keys-install", "keys-remove"):  # this Mac's whole mesh key block
            return [str(k["fingerprint"]) for k in keys if not k["retired"] and str(k["purpose"]).startswith("mesh-")]
        if kind == "keys-rekey":
            return [str(k["fingerprint"]) for k in keys if k["purpose"] == params.get("purpose") and not k["retired"]]
        if kind == "keys-undo-rekey":
            return [str(k["fingerprint"]) for k in keys if k["rekey_pending"] == params.get("rekey_id")]
        return []

    def plan(self, req: Mapping[str, Any]) -> dict[str, Any]:
        kind = str(req.get("kind") or "")
        if kind in DISABLED_KEY_ACTIONS:
            raise ActionError(f"{kind} is not available: {DISABLED_KEY_ACTIONS[kind]}")
        if kind not in KEY_ACTIONS:
            raise ActionError(f"unknown keys action {kind!r}")
        raw = req.get("params") if isinstance(req.get("params"), dict) else {}
        params = {str(k)[:24]: v for k, v in (raw or {}).items() if isinstance(v, str | bool) and len(str(v)) < 80}
        if kind in ("keys-install", "keys-remove") and not params.get("via"):
            params["via"] = "lan"
        try:
            argv = handoff_argv(kind, params)
            out = self.cli.preview(argv)
            phrase = parse_phrase(kind, out.out)
            if kind in FINGERPRINT_ACTIONS and phrase != KEY_ACTIONS[kind] + str(params.get("fingerprint")):
                raise KeysRefused("SSHush asked to approve a different key than the one selected")
            plan = build_handoff(kind, params, argv, preview_lines(out.out), phrase,
                                 [f for f in self._fingerprints(kind, params) if FINGERPRINT.match(f)], self.clock())
        except KeysRefused as exc:
            self.journal.write("refused", None, self.clock(), action=kind, reason=str(exc)[:120])
            raise ActionError(str(exc)) from exc
        self.journal.write("plan", plan, self.clock())
        aid = "gk-" + uuid.uuid4().hex[:10]
        target = str(params.get("host") or params.get("purpose") or params.get("rekey_id") or params.get("set")
                     or str(params.get("fingerprint") or "")[:19])
        entry = {"id": aid, "kind": kind, "plan": plan, "approval": None, "state": "planned", "machine": target}
        with self._lock:
            while len(self.pending) >= MAX_PENDING:
                self.pending.pop(next(iter(self.pending)))
            self.pending[aid] = entry
        return self.public(entry)

    def _entry(self, aid: str) -> dict[str, Any]:
        e_ = self.pending.get(aid)
        if e_ is None:
            raise ActionError("no such pending keys handoff (preview again)")
        return e_

    def approve(self, aid: str, typed: str) -> dict[str, Any]:
        en = self._entry(aid)
        if en["state"] != "planned":
            raise ActionError(f"handoff is {en['state']}")
        try:
            check_typed(en["plan"], typed)
        except KeysRefused as exc:
            self.journal.write("refused", en["plan"], self.clock(), reason="typed phrase did not match")
            raise ActionError(str(exc)) from exc
        en["approval"] = {"plan_sha256": en["plan"]["sha256"], "at": self.clock().isoformat()}
        en["state"] = "approved"
        self.journal.write("approve", en["plan"], self.clock())
        return self.public(en)

    def execute(self, aid: str) -> dict[str, Any]:
        en = self._entry(aid)
        if en["approval"] is None or en["state"] != "approved":
            raise ActionError("approval card first: type SSHush's exact phrase before SSHush runs")
        plan = en["plan"]
        try:
            check_typed(plan, str(plan["phrase"]))
        except KeysRefused as exc:
            en["state"], en["approval"], en["error"] = "refused", None, str(exc)
            return self.public(en)
        r = self.cli.apply(plan["argv"], str(plan["phrase"]))
        lines = preview_lines(r.out, 8)
        status = "done" if r.code == 0 else "failed"
        en["state"] = status
        en["result"] = {"status": status, "detail": (lines[-1] if lines else f"sshush exited {r.code}"),
                        "changes": [ln for ln in lines[:-1] if not has_key_text(ln)][:6], "code": r.code}
        undo = UNDO.search(r.out) if status == "done" and en["kind"] == "keys-retire" else None
        if undo:
            en["result"]["undo"] = f"sshush undo apply {undo.group(1)}"
        self.journal.write("execute", plan, self.clock(), status=status, code=r.code)
        self.refresh()
        return self.public(en)

    def cancel(self, aid: str) -> dict[str, Any]:
        en = self._entry(aid)
        if en["state"] not in ("planned", "approved"):
            raise ActionError(f"handoff is {en['state']}; nothing to cancel")
        en["state"], en["approval"] = "cancelled", None
        self.journal.write("cancel", en["plan"], self.clock())
        return self.public(en)
