"""S28 (0.13.0): live Models actions on THIS Mac from the Models card: Pull and Unload.

Every action is a plan first (``ops-agent models pull`` without ``--approve`` gives the size / RAM / swap check and
the phrase), then the exact typed phrase, then ``ops-agent`` runs it against this Mac's loopback Ollama. The swap
guard stays for model pulls: the agent's check refuses a pull while swap is above the guard, and so does this plan.
Nothing here binds a socket or reaches another Mac (other Macs use their own Ops.app, or the restricted tunnel).
"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import subprocess
import threading
from collections.abc import Callable, Mapping
from typing import Any

from .actions import ActionError

KINDS = ("models-pull", "models-unload")
MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,95}$")
Runner = Callable[[list[str]], tuple[int, str]]


PROBE_TIMEOUT_S = 30.0  # 0.13.1: the start-up "who am I" probe of this Mac's agent is bounded


def _run(argv: list[str], timeout: float = 3600) -> tuple[int, str]:
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, json.dumps({"status": "error", "reason": type(exc).__name__})
    return r.returncode, (r.stdout or r.stderr or "").strip()


class ModelsBackend:
    """Pull / Unload on this Mac: plan -> typed phrase -> run (``gm-`` ids)."""

    def __init__(self, agent: str, runner: Runner | None = None, host: str = "") -> None:
        self.agent = agent
        self.runner = runner or _run
        self.pending: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()
        if host:  # 0.13.1: a second backend reuses the name the first one already learned (one probe, not two)
            self.host = host
            return
        probe = self.runner if runner is not None else (lambda argv: _run(argv, PROBE_TIMEOUT_S))
        code, out = probe([agent, "models", "--json"])
        try:
            doc = json.loads(out) if code == 0 else {}
        except ValueError:
            doc = {}
        self.host = str(doc.get("host") or "") if isinstance(doc, dict) else ""
        if not self.host:
            raise ActionError("models actions: ops-agent models --json did not answer on this Mac")

    def get(self, aid: str) -> dict[str, Any] | None:
        return self.pending.get(aid)

    def public(self, en: Mapping[str, Any]) -> dict[str, Any]:
        return {k: en[k] for k in ("id", "kind", "machine", "state", "preview", "checks", "ok", "phrase",
                                   "plan_sha256", "preview_only", "lines", "result", "error")}

    def plan(self, req: Mapping[str, Any]) -> dict[str, Any]:
        kind = str(req.get("kind") or "")
        if kind not in KINDS:
            raise ActionError(f"unknown models action {kind[:40]!r}")
        raw = req.get("params") if isinstance(req.get("params"), dict) else {}
        prm = {str(k)[:16]: str(v)[:96] for k, v in (raw or {}).items() if isinstance(v, str)}
        model = prm.get("model", "")
        if not MODEL_RE.match(model):
            raise ActionError("models: a plain model name (letters, digits, . _ : / -)")
        host = prm.get("host") or self.host
        if host != self.host:
            raise ActionError(f"models actions run on this Mac only ({self.host}); use that Mac's Ops.app")
        if kind == "models-pull":
            try:
                size = float(prm.get("size_gb", ""))
            except ValueError as exc:
                raise ActionError("models-pull needs size_gb (the download size shown in the plan)") from exc
            if not 0 < size < 500:
                raise ActionError("models-pull: size_gb out of range")
            code, out = self.runner([self.agent, "models", "pull", "--model", model, "--size-gb", f"{size:g}"])
            try:
                p = json.loads(out)
            except ValueError as exc:
                raise ActionError("models-pull: the agent's plan was not JSON") from exc
            if not isinstance(p, dict):
                raise ActionError("models-pull: the agent's plan was not a JSON object")
            check: dict[str, Any] = p["check"] if isinstance(p.get("check"), dict) else {}
            ok = bool(check.get("ok")) and code == 0
            phrase = str(p.get("approval") or f"pull {model} on {self.host}")
            checks = [{"id": "size / RAM / swap guard", "ok": ok,
                       "detail": str(check.get("reason") or ("passed" if ok else "refused"))[:160]}]
            preview = [f"pull {model} ({size:g} GB) into Ollama on {self.host} (loopback only)",
                       "swap guard: a pull is refused while swap is above the guard"]
            argv = [self.agent, "models", "pull", "--model", model, "--size-gb", f"{size:g}", "--approve", phrase]
        else:
            ok, phrase = True, f"unload {model} on {self.host}"
            checks = [{"id": "loopback Ollama", "ok": True, "detail": "keep_alive 0 on this Mac"}]
            preview = [f"unload {model} from memory on {self.host} (the model stays installed)"]
            argv = [self.agent, "models", "unload", "--model", model]
        aid = "gm-" + secrets.token_hex(5)
        sha = hashlib.sha256(json.dumps([kind, model, self.host, phrase]).encode()).hexdigest()
        en = {"id": aid, "kind": kind, "machine": self.host, "state": "planned", "preview": preview,
              "checks": checks, "ok": ok, "phrase": phrase, "plan_sha256": sha, "preview_only": False,
              "lines": [], "result": None, "error": "", "argv": argv}
        with self._lock:
            self.pending = {k: v for k, v in self.pending.items() if v["state"] in ("planned", "approved",
                                                                                  "running")}
            self.pending[aid] = en
        return self.public(en)

    def _entry(self, aid: str) -> dict[str, Any]:
        en = self.pending.get(aid)
        if en is None:
            raise ActionError("no such models plan (it may have expired)")
        return en

    def approve(self, aid: str, typed: str) -> dict[str, Any]:
        en = self._entry(aid)
        if en["state"] != "planned" or not en["ok"]:
            raise ActionError(f"plan is {en['state'] if en['ok'] else 'refused'}")
        if typed != en["phrase"]:
            raise ActionError(f"type exactly: {en['phrase']}")
        en["state"] = "approved"
        return self.public(en)

    def execute(self, aid: str, wait: bool = False) -> dict[str, Any]:
        en = self._entry(aid)
        if en["state"] != "approved":
            raise ActionError("approval card first: type the exact phrase")
        en["state"] = "running"

        def work() -> None:
            code, out = self.runner(list(en["argv"]))
            try:
                res = json.loads(out)
            except ValueError:
                res = {"status": "error", "reason": out[:120]}
            st = str(res.get("status") or "") if isinstance(res, dict) else ""
            en["state"] = "done" if code == 0 and st in ("pulled", "unloaded") else "failed"
            en["result"] = {"status": st, "detail": str(res.get("reason") or st)[:160] if isinstance(res, dict)
                            else ""}
            en["lines"].append(f"{en['kind']}: {st or 'no answer'}")

        t = threading.Thread(target=work, daemon=True)
        t.start()
        if wait:
            t.join(3600)
        return self.public(en)

    def cancel(self, aid: str) -> dict[str, Any]:
        en = self._entry(aid)
        if en["state"] in ("planned", "approved"):
            en["state"] = "cancelled"
        return self.public(en)


def strip(doc: Mapping[str, Any], host: str) -> str:
    """The Models card's "on this Mac" buttons (Unload a loaded model, Pull a catalog model not installed)."""
    from html import escape

    mine = next((h for h in doc.get("hosts") or [] if isinstance(h, dict) and h.get("host") == host), {})
    oll: dict[str, Any] = mine["ollama"] if isinstance(mine.get("ollama"), dict) else {}
    have = [m for m in oll.get("models") or [] if isinstance(m, dict) and m.get("name")]
    names = {str(m["name"]) for m in have}
    btn = []
    for m in have[:8]:
        if m.get("loaded"):
            n = escape(str(m["name"]), quote=True)
            btn.append(f'<button class="act kact" data-mact="models-unload" data-mp-model="{n}">Unload {n}</button>')
    for c in (doc.get("catalog") or [])[:8]:
        if isinstance(c, dict) and c.get("name") and str(c["name"]) not in names and c.get("size_gb"):
            n = escape(str(c["name"]), quote=True)
            btn.append(f'<button class="act kact" data-mact="models-pull" data-mp-model="{n}" '
                       f'data-mp-size="{escape(str(c["size_gb"]), quote=True)}">Pull {n}</button>')
    if not btn:
        return ""
    return ('<div class="act-row" aria-label="Models on this Mac"><span class="ro">On this Mac (typed phrase; swap '
            'guard on pulls):</span>' + "".join(btn) + "</div>")
