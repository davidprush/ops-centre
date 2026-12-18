"""S18 (0.9.0): research-job plans and typed approvals (Spec 2.1 §6.9, §5.11 / Decision 13, Decision 15, §19a.14).

Three plan kinds, each a deterministic, scrubbed ``ops-research-plan/1`` document with its own sha256 and phrase:

* ``assign-role``: give the ``research`` role to a machine. Phrase ``APPROVE RESEARCH ROLE <machine> <sha8>``; the
  approval is bound to the current ``research`` placement only, so routine collector writes (status, samples) never
  expire it. A live-fleet machine is a **preview only** (no phrase; nothing is ever assigned from here).
* ``local``: a local-model job routed by ``pick_backend()`` (Ollama first, LM Studio only as the silent fallback),
  refused by the §5.11 swap / RAM rule. Phrase ``CONFIRM LOCAL RESEARCH <sha8>``. Local research never leaves the
  Macs: no drop box, no webhook, no xAI.
* ``online``: an explicit hand-off to Grok Bot (not an inference API): after the typed phrase
  ``APPROVE ONLINE RESEARCH <sha8>`` a request file with the question and the attached file names goes to
  ``<exchange-root>/to-bots/research/``. Refused by the cap read from ``grokbot-status.json`` (``ops_core.status``).

Defaults (Decision 15): machine AlphaPro, backend local model. Request names start with ``research-`` (never a
date). Attachments are at most 25 MB each. Importing this module starts nothing.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .relocate import APPROVAL_TTL_S, FAKE_HOST, REAL_HOSTS, canonical, is_secret_path
from .scrub import scan, scan_obj, scrub, scrub_obj
from .status import CapThresholds, GrokbotStatus, cap_verdict
from .validate import schema_errors

PLAN_SCHEMA = "ops-research-plan/1"
REQUEST_SCHEMA = "grokbot-research-request/1"
KINDS: tuple[str, ...] = ("assign-role", "local", "online")
BACKENDS: tuple[str, ...] = ("local", "online")
ROLE = "research"
DEFAULT_MACHINE = "alphapro"
DEFAULT_BACKEND = "local"
WORK_MACS: tuple[str, ...] = ("airhub", "alphapro", "airclient")
MAX_QUESTION = 2000
MAX_ATTACH = 8
MAX_ATTACH_BYTES = 25 * 1024 * 1024
SOURCES: tuple[str, ...] = ("wikipedia", "nuzehub")
JOURNAL_NAME = "research.jsonl"
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._-]{0,120}$")
PRIVATE = re.compile(
    r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b|\b169\.254\.\d{1,3}\.\d{1,3}\b"
    r"|\b[a-z0-9-]+\.local\b",
    re.I,
)  # same rule as ops_core.deploy: private addresses and house .local names


class ResearchRefused(ValueError):
    """A research plan, approval or request is refused before anything is written."""


def now_z(now: datetime | None = None) -> str:
    return (now or datetime.now(UTC)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def machine_kind(name: str) -> str:
    """``live`` (a real Mac: preview only), ``scratch`` (``fake-*``) or ``unknown``."""
    if name in REAL_HOSTS:
        return "live"
    if FAKE_HOST.match(name):
        return "scratch"
    return "unknown"


def clean_question(text: Any) -> str:
    """The question, trimmed. Refused when empty, longer than 2,000 characters or carrying secret-like text."""
    q = " ".join(str(text or "").split())
    if len(q) < 3:
        raise ResearchRefused("type a question (3 characters or more)")
    if len(q) > MAX_QUESTION:
        raise ResearchRefused(f"question is longer than {MAX_QUESTION} characters")
    if scan(q):
        raise ResearchRefused("question contains secret-like text; remove it (nothing was written)")
    return q


def slug(text: str, n: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:n].strip("-")
    return s or "question"


def request_name(question: str, sha: str) -> str:
    """``research-<slug>-<sha8>.json``: never starts with a date."""
    return f"research-{slug(question)}-{sha[:8]}.json"


def note_name(question: str, sha: str) -> str:
    return f"research-{slug(question)}-{sha[:8]}.md"


def attachment_rows(paths: Iterable[str | Path]) -> list[dict[str, Any]]:
    """``[{name, size}]`` for each attached file: a regular file, at most 25 MB, a plain name, not a secret file."""
    rows: list[dict[str, Any]] = []
    for raw in list(paths):
        p = Path(raw)
        name = p.name
        if not NAME_RE.match(name) or scan(name):
            raise ResearchRefused("attachment name refused (plain file names only)")
        if is_secret_path(name):
            raise ResearchRefused(f"{name} looks like a secret file; it is never attached")
        try:
            st = p.stat()
        except OSError:
            raise ResearchRefused(f"{name}: no such file") from None
        if not p.is_file() or p.is_symlink():
            raise ResearchRefused(f"{name}: not a regular file")
        if st.st_size > MAX_ATTACH_BYTES:
            raise ResearchRefused(f"{name} is over 25 MB")
        rows.append({"name": name, "size": int(st.st_size)})
    if len(rows) > MAX_ATTACH:
        raise ResearchRefused(f"at most {MAX_ATTACH} attachments")
    if len({r["name"] for r in rows}) != len(rows):
        raise ResearchRefused("two attachments have the same name")
    return rows


def plan_sha(plan: Mapping[str, Any]) -> str:
    body = {k: v for k, v in plan.items() if k not in ("sha256", "phrase", "created_at")}
    return hashlib.sha256(canonical(body).encode()).hexdigest()


def phrase_for(plan: Mapping[str, Any]) -> str:
    sha8 = str(plan.get("sha256") or "")[:8]
    kind = plan.get("kind")
    if kind == "assign-role":
        return f"APPROVE RESEARCH ROLE {plan['machine']} {sha8}"
    if kind == "local":
        return f"CONFIRM LOCAL RESEARCH {sha8}"
    if kind == "online":
        return f"APPROVE ONLINE RESEARCH {sha8}"
    raise ResearchRefused(f"unknown research plan kind {kind!r}")


def seal(body: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    body, _ = scrub_obj(body)
    body["ok"] = all(bool(c["ok"]) for c in body["checks"])
    body["sha256"] = plan_sha(body)
    body["phrase"] = "" if body.get("preview_only") else phrase_for(body)
    body["created_at"] = now_z(now)
    return body


def _base(kind: str, machine: str, backend: str) -> dict[str, Any]:
    return {"schema": PLAN_SCHEMA, "kind": kind, "machine": machine, "backend": backend, "preview_only": False,
            "question": "", "sources": [], "route": {}, "attachments": [], "wake": False, "request": "",
            "binding_sha256": "", "preview": [], "checks": []}


def role_binding(placements: Mapping[str, Any]) -> str:
    """What an ``assign-role`` approval is bound to: only where the ``research`` role is now."""
    return hashlib.sha256(canonical({ROLE: placements.get(ROLE)}).encode()).hexdigest()


def plan_assign_role(machine: str, placements: Mapping[str, Any], now: datetime | None = None,
                     allow_live: bool = False) -> dict[str, Any]:
    """Give the ``research`` role to ``machine``. A live Mac is a preview only unless ``allow_live`` (S28: the
    research config's ``allow_live_role``, set once David says so); an unknown id is refused."""
    kind = machine_kind(machine)
    if kind == "unknown":
        raise ResearchRefused(f"{machine[:40]!r} is not a fleet machine (live Mac or fake-<name>)")
    if machine in ("botmachine", "mediaserver"):
        raise ResearchRefused(f"{machine} never takes the research role")
    holder = placements.get(ROLE)
    b = _base("assign-role", machine, "")
    b["preview_only"] = kind == "live" and not allow_live
    b["binding_sha256"] = role_binding(placements)
    b["preview"] = [f"research role: {holder or 'not assigned'} -> {machine}",
                    "the Research card's jobs default to this machine",
                    "nothing else moves; the journal records the assignment (0600)"]
    if b["preview_only"]:
        b["preview"].append(f"{machine} is a live Mac: preview only, never assigned from here")
    b["checks"] = [{"id": "not-already", "ok": holder != machine,
                    "detail": "already holds the research role" if holder == machine else "changes the holder"}]
    return seal(b, now)


def plan_local(machine: str, question: str, decision: Mapping[str, Any], *, sources: Sequence[str] = SOURCES,
               style: str = "markdown", preview_only: bool = False, now: datetime | None = None) -> dict[str, Any]:
    """A local-model research job. ``decision`` is a ``pick_backend()`` result as a dict (backend, host, model,
    route, reason, considered). Refused (``ok`` false) when no backend has the model with RAM / swap headroom."""
    q = clean_question(question)
    if style not in ("markdown", "plain"):
        raise ResearchRefused("citation style is markdown or plain")
    srcs = [s for s in SOURCES if s in set(sources)]
    if not srcs:
        raise ResearchRefused("pick at least one source (wikipedia, nuzehub)")
    be = str(decision.get("backend") or "rules-only")
    route = {"backend": be, "host": str(decision.get("host") or ""), "model": str(decision.get("model") or ""),
             "route": str(decision.get("route") or "rules-only"), "reason": str(decision.get("reason") or "")[:160],
             "style": style}
    b = _base("local", machine, "local")
    b.update(question=q, sources=srcs, route=route, preview_only=bool(preview_only))
    n_other = len(decision.get("considered") or [])
    b["preview"] = [f"question: {q[:160]}", f"sources: {', '.join(srcs)} (offline)",
                    f"model: {route['model'] or '-'} via {route['route']} ({route['reason'] or 'no route'})",
                    "result: a Markdown note in Second Brain with citations (Cite formatter)",
                    "never leaves the Macs: no drop box, no webhook, no online API; model unloaded after"]
    if preview_only:
        b["preview"].append(f"{machine} is a live Mac: preview only from this build (nothing runs)")
    if be not in ("ollama", "lmstudio"):  # refused: say why (cannot be confirmed, so the numbers may vary)
        b["preview"] += [str(x)[:120] for x in decision.get("considered") or []][:4]
    elif n_other:
        b["preview"].append(f"{n_other} other route(s) refused by the RAM / swap rule or missing the model")
    b["checks"] = [{"id": "backend", "ok": be in ("ollama", "lmstudio"),
                    "detail": route["reason"] or "no backend"}]
    return seal(b, now)


def plan_online(question: str, attachments: Sequence[Mapping[str, Any]], status: GrokbotStatus, *, wake: bool = True,
                thresholds: CapThresholds | Mapping[str, Any] | None = None, machine: str = DEFAULT_MACHINE,
                now: datetime | None = None) -> dict[str, Any]:
    """An online hand-off to Grok Bot. ``ok`` is false when the cap refuses it (the plan still shows why)."""
    q = clean_question(question)
    rows: list[dict[str, Any]] = []
    for a in attachments:
        name, size = str(a["name"]), int(a["size"])
        if size > MAX_ATTACH_BYTES or not NAME_RE.match(name):
            raise ResearchRefused("attachment refused (plain name, at most 25 MB)")
        rows.append({"name": name, "size": size})
    ok, why = cap_verdict(status, thresholds)
    b = _base("online", machine, "online")
    b.update(question=q, attachments=rows, wake=bool(wake))
    b["request"] = request_name(q, hashlib.sha256(canonical([q, rows]).encode()).hexdigest())
    use = "unknown" if status.usage_pct is None else f"{status.usage_pct:g}%"
    b["route"] = {"usage": use, "cap_state": status.cap_state or "unavailable", "reset": status.reset_et,
                  "verdict": why[:160]}
    names = ", ".join(str(r["name"]) for r in rows) or "none"
    b["preview"] = [f"question: {q[:160]}", f"attachments: {names}",
                    f"weekly usage {use} · cap {status.cap_state or 'unavailable'} · resets {status.reset_et or '-'}",
                    f"writes to-bots/research/{b['request']} (question and file names only)",
                    "then rings Brainstorm's research webhook (a 200 means a run started)" if wake
                    else "webhook wake is off for this request",
                    "spends weekly Grok Bot usage; the reply arrives in from-bots/research/"]
    b["checks"] = [{"id": "cap", "ok": ok, "detail": why[:160]}]
    return seal(b, now)


def research_plan_errors(plan: Any) -> list[str]:
    out = schema_errors(PLAN_SCHEMA, plan)
    if isinstance(plan, dict) and not out and plan_sha(plan) != plan.get("sha256"):
        out.append("sha256: does not match the plan body")
    f = scan_obj(plan)
    return sorted(set(out + ([f"secret-like content: {f.summary()}"] if f else [])))


@dataclass(frozen=True)
class ResearchApproval:
    """A recorded typed approval: bound to one plan hash (and, for a role change, to the research placement)."""

    plan_sha256: str
    kind: str
    binding_sha256: str
    approved_at: datetime
    ttl_s: float = APPROVAL_TTL_S

    def expired(self, now: datetime) -> bool:
        return (now - self.approved_at).total_seconds() > self.ttl_s


def check_approval(plan: Mapping[str, Any], typed: str, now: datetime | None = None) -> ResearchApproval:
    """Accept only the exact typed phrase for an unchanged, passing, non-preview plan."""
    if plan.get("schema") != PLAN_SCHEMA or plan.get("kind") not in KINDS:
        raise ResearchRefused("not a research plan")
    if plan_sha(plan) != plan.get("sha256"):
        raise ResearchRefused("plan hash does not match its body (the plan changed)")
    if plan.get("preview_only"):
        raise ResearchRefused("live-fleet plans are a preview only: nothing to approve")
    if not plan.get("ok"):
        detail = "; ".join(str(c.get("detail")) for c in plan.get("checks") or [] if not c.get("ok"))
        raise ResearchRefused(f"plan is refused: {detail[:160]}")
    want = phrase_for(plan)
    if typed != want:
        raise ResearchRefused("phrase does not match: type exactly " + want)
    return ResearchApproval(str(plan["sha256"]), str(plan["kind"]), str(plan.get("binding_sha256") or ""),
                            now or datetime.now(UTC))


def check_binding(plan: Mapping[str, Any], approval: ResearchApproval, placements: Mapping[str, Any],
                  now: datetime) -> None:
    """A role approval still holds: same plan, not too old, and the research placement has not changed. Status and
    sample files are not part of the binding, so collector cycles never expire it."""
    if approval.plan_sha256 != plan.get("sha256"):
        raise ResearchRefused("approval is bound to a different plan")
    if approval.expired(now):
        raise ResearchRefused("approval expired (too old); preview again")
    if plan.get("kind") == "assign-role" and role_binding(placements) != approval.binding_sha256:
        raise ResearchRefused("approval expired: the research role moved since the preview")


def request_doc(plan: Mapping[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """The request file body: the question and the attached file names only (no secrets, no history)."""
    if plan.get("kind") != "online":
        raise ResearchRefused("only an online plan writes a request")
    doc = {"schema": REQUEST_SCHEMA, "name": plan["request"], "question": plan["question"],
           "attachments": [a["name"] for a in plan.get("attachments") or []], "plan_sha256": plan["sha256"],
           "created_at": now_z(now), "wake": bool(plan.get("wake")), "reply_to": "from-bots/research/"}
    if scan_obj(doc) or PRIVATE.search(canonical(doc)):
        raise ResearchRefused("request refused: secret-like or private content")
    return doc


class ResearchJournal:
    """One scrubbed JSON line per event (plan sha256, kind, machine, outcome), file ``0600`` in a ``0700`` folder.
    The webhook key, notes and answers never go in it."""

    def __init__(self, folder: str | Path) -> None:
        self.folder = Path(folder)
        self.path = self.folder / JOURNAL_NAME

    def write(self, event: str, plan: Mapping[str, Any] | None = None, now: datetime | None = None,
              **extra: Any) -> dict[str, Any]:
        entry: dict[str, Any] = {"ts": now_z(now), "event": event}
        if plan is not None:
            entry.update({"kind": plan.get("kind"), "machine": plan.get("machine"),
                          "plan_sha256": plan.get("sha256"), "phrase": plan.get("phrase"),
                          "request": plan.get("request") or None})
        entry.update({k: v for k, v in list(extra.items())[:8]})
        clean, found = scrub_obj(entry)
        if found or PRIVATE.search(canonical(clean)):
            clean = {"ts": entry["ts"], "event": event, "note": "entry withheld: secret-like or private content"}
        self.folder.mkdir(parents=True, exist_ok=True)
        os.chmod(self.folder, 0o700)
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.fchmod(fd, 0o600)
            os.write(fd, (canonical(clean) + "\n").encode())
        finally:
            os.close(fd)
        return dict(clean)

    def entries(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return [json.loads(ln) for ln in self.path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def scrub_text(text: str) -> str:
    """Text that goes into a note: the scrubber's output (a planted secret becomes a marker, never the value)."""
    clean, _ = scrub(text)
    return clean
