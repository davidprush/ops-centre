"""0.13.1: the machine-card launcher buttons (btop / ops in a new Ghostty window) on THIS Mac.

The same safe path as the TUI and ``ops-agent launch``: the plan is ``ops-agent launch --dry-run`` (it prints the exact
argv and starts nothing; the agent refuses any Mac, tool or alias outside the allowed set), then the typed phrase
``open <tool> on <host>``, then ``ops-agent launch`` for real. POST with the CSRF token behind the
loopback gate, like every other live action. btop and ``ops`` are read-only viewers; nothing here binds a
socket or reaches another Mac
(the Ghostty window opens on this Mac only; other Macs' cards have disabled buttons, use the TUI L / O keys).
"""

from __future__ import annotations

import hashlib
import json
import secrets
from collections.abc import Mapping
from html import escape
from typing import Any

from .actions import ActionError
from .models_actions import ModelsBackend, Runner

KINDS = {"launch-btop": "btop", "launch-ops": "ops"}
MACS = ("airhub", "alphapro", "airclient")


class LaunchBackend(ModelsBackend):
    """Plan (dry-run) -> typed phrase -> launch (``gl-`` ids). Reuses the Models backend's id / approval bookkeeping."""

    def __init__(self, agent: str, runner: Runner | None = None, host: str = "") -> None:
        super().__init__(agent, runner, host)  # asks this Mac's agent for its name (models --json) unless given
        if self.host not in MACS:
            raise ActionError(f"launchers run on AirHub, AlphaPro or AirClient only (this Mac is {self.host[:24]!r})")

    def plan(self, req: Mapping[str, Any]) -> dict[str, Any]:
        kind = str(req.get("kind") or "")
        if kind not in KINDS:
            raise ActionError(f"unknown launcher {kind[:40]!r}")
        raw = req.get("params") if isinstance(req.get("params"), dict) else {}
        host = str((raw or {}).get("host") or self.host)[:24]
        if host != self.host:
            raise ActionError(f"launchers open a window on this Mac only ({self.host}); use the TUI (L / O) for {host}")
        tool = KINDS[kind]
        base = [self.agent, "launch", "--mac", self.host, "--tool", tool]
        code, out = self.runner([*base, "--dry-run"])
        try:
            doc = json.loads(out) if code == 0 else {}
        except ValueError:
            doc = {}
        argv = doc.get("argv") if isinstance(doc, dict) else None
        ok = code == 0 and isinstance(argv, list) and bool(argv) and doc.get("dry_run") is True
        phrase = f"open {tool} on {self.host}"
        checks = [{"id": "ops-agent launch --dry-run", "ok": ok,
                   "detail": "allowed Mac and tool; nothing started" if ok else "refused by the agent"}]
        preview = [f"open {tool} in a new Ghostty window on {self.host} (HUDdy theme; a read-only viewer)"]
        if ok and isinstance(argv, list):
            preview.append("command: " + " ".join(str(a) for a in argv)[:200])
        aid = "gl-" + secrets.token_hex(5)
        sha = hashlib.sha256(json.dumps([kind, self.host, phrase]).encode()).hexdigest()
        en = {"id": aid, "kind": kind, "machine": self.host, "state": "planned", "preview": preview, "checks": checks,
              "ok": ok, "phrase": phrase, "plan_sha256": sha, "preview_only": False, "lines": [], "result": None,
              "error": "", "argv": base}
        with self._lock:
            self.pending = {k: v for k, v in self.pending.items() if v["state"] in ("planned", "approved", "running")}
            self.pending[aid] = en
        return self.public(en)

    def execute(self, aid: str, wait: bool = False) -> dict[str, Any]:
        en = self._entry(aid)
        if en["state"] != "approved":
            raise ActionError("approval card first: type the exact phrase")
        code, out = self.runner(list(en["argv"]))
        en["state"] = "done" if code == 0 else "failed"
        en["result"] = {"status": "launched" if code == 0 else "failed", "detail": ("" if code == 0 else out[:120])}
        en["lines"].append(f"{en['kind']}: {'opened' if code == 0 else 'failed'}")
        return self.public(en)


def card_row(card_id: str, host: str) -> str:
    """The launcher buttons on a machine card: live on this Mac's own card. 0.14.0: the other Macs' cards show no
    launcher at all (dim, disabled buttons there looked broken; each Mac opens its own windows from its own Ops)."""
    if card_id not in MACS or card_id != host:
        return ""
    mine = card_id == host
    off = "" if mine else ' disabled title="opens a window on this Mac only; use the TUI (L / O) for this Mac"'
    btns = "".join(f'<button class="act kact lbtn" data-lact="{k}" data-lp-host="{escape(card_id, quote=True)}"{off}>'
                   f'Open {t}</button>' for k, t in KINDS.items())
    # 0.13.11: a disabled button shows no tooltip in WebKit, so the reason is visible text on the other Macs' cards
    why = "" if mine else '<span class="lwhy">opens on this Mac only \u00b7 use that Mac&#39;s own Ops</span>'
    tip = "" if mine else ' title="opens a window on this Mac only; use that Mac&#39;s own Ops.app or the TUI (L / O)"'
    # 0.14.1: the buttons sit in their own wrapping box beside the label, so a wrapped button lines up with them
    return (f'<div class="launch-row" aria-label="Launchers"{tip}><span class="ro">Ghostty</span>'
            f'<div class="lbtns">{btns}</div>{why}</div>')
