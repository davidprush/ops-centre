"""S18 (0.9.0): the agent side of the Research card (Spec 2.1 §6.9, §5.11, §5.12, §19a.14).

* **Local research** (``run_local``): sources from the offline Wikipedia Library through the Second Brain CLI
  (``brain --json wiki search``) and from NuzeHub feed items (a JSON file), a model call on a **loopback** Ollama (or
  LM Studio, only when the plan's route says so: ``pick_backend()`` picks it only when ``lmstudio_fallback`` is on)
  with ``keep_alive: 0`` so the model unloads after the job, and a Markdown note in the Second Brain vault
  (``$SB_VAULT``
  or the Second Brain config) with citations from the shared Cite formatter. Nothing leaves the Macs.
* **Online research** (``write_request``): after the typed phrase, a request file (question + attached file names)
  under ``<exchange-root>/to-bots/research/`` with copies of the attachments (25 MB each at most), then, unless wake is
  off for that request, one POST to Brainstorm's research-routine webhook. The webhook key is read from the macOS
  Keychain and is never printed, logged, journaled or returned. A 200 means a run **started**. A missing key still
  writes the request and reports that wake was skipped.

Everything that touches the network or a subprocess is injectable so the suite runs offline against stubs.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from ops_core import research as r
from ops_core.backend import LOOPBACK_HOSTS
from ops_core.cite import CiteRecord, CiteRefused, format_cite
from ops_core.status import GrokbotStatus, cap_verdict, exchange_dirs

ET = ZoneInfo("America/New_York")
KEYCHAIN_SERVICE = "ops-centre-research-webhook"
SECURITY = "/usr/bin/security"
TUNNEL_URL = "http://127.0.0.1:11501"  # the broker's ops-models tunnel (Models card "Use on this Mac")
MAX_SOURCES = 6
MAX_ANSWER = 20000
Runner = Callable[..., "subprocess.CompletedProcess[str]"]
Poster = Callable[[str, bytes, Mapping[str, str], float], tuple[int, bytes]]


def _http_post(url: str, body: bytes, headers: Mapping[str, str], timeout: float) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=body, headers=dict(headers), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - URL checked by the caller
            return int(resp.status), resp.read(1024 * 1024)
    except urllib.error.HTTPError as exc:
        return int(exc.code), b""


def loopback_url(url: str) -> str:
    """A model URL must be ``http://`` on loopback without a query string (Ollama / LM Studio stay on 127.0.0.1)."""
    p = urlsplit(url)
    if p.scheme != "http" or p.hostname not in LOOPBACK_HOSTS or p.query or "@" in p.netloc:
        raise r.ResearchRefused("model URL must be a loopback http URL (127.0.0.1)")
    return url.rstrip("/")


def webhook_url_ok(url: str) -> str:
    """The webhook: ``https://`` (Brainstorm's routine) or a loopback ``http://`` stub; never a key in the URL."""
    p = urlsplit(url)
    if p.query or p.fragment or "@" in p.netloc or not p.hostname:
        raise r.ResearchRefused("webhook URL refused (no query string, no credentials)")
    if p.scheme == "https" or (p.scheme == "http" and p.hostname in LOOPBACK_HOSTS):
        return url
    raise r.ResearchRefused("webhook URL must be https (or a loopback stub)")


# ---- Second Brain vault and sources --------------------------------------------------------------------------------
def resolve_vault(env: Mapping[str, str] | None = None, home: str | Path | None = None) -> Path:
    """The research vault, from the configured vault plug-in (F3; built-in: the Second Brain vault, as before)."""
    from .research_plugins import vault_plugin

    return vault_plugin()(env, home)


def wiki_sources(question: str, brain: str = "brain", k: int = 5, run: Runner | None = None,
                 env: Mapping[str, str] | None = None) -> tuple[list[dict[str, Any]], str]:
    """Wikipedia Library hits through ``brain --json wiki search`` (offline, local replica). ``(rows, note)``."""
    run = run or subprocess.run
    try:
        cp = run([brain, "--json", "wiki", "search", question, "-k", str(int(k))], capture_output=True, text=True,
                 timeout=60, check=False, env=dict(env) if env is not None else None)
    except (OSError, subprocess.TimeoutExpired):
        return [], "Wikipedia Library: Second Brain CLI not available"
    if cp.returncode != 0:
        return [], f"Wikipedia Library: brain exited {cp.returncode}"
    try:
        rows = json.loads(cp.stdout or "[]")
    except ValueError:
        return [], "Wikipedia Library: unreadable answer"
    out = []
    for row in rows if isinstance(rows, list) else []:
        if isinstance(row, dict) and row.get("title"):
            out.append({"source": "wikipedia", "title": str(row["title"])[:160], "url": str(row.get("url") or ""),
                        "id": row.get("wid") or row.get("rowid") or "-", "rev": row.get("revision") or "replica",
                        "text": " ".join(str(row.get("snip") or row.get("abstract") or "").split())[:600]})
    return out[:k], f"Wikipedia Library: {len(out[:k])} hits"


def feed_sources(question: str, feeds: str | Path | None, k: int = 3) -> tuple[list[dict[str, Any]], str]:
    """NuzeHub feed items from a JSON export (a list, or ``{"items": [...]}``), matched on question words."""
    if not feeds:
        return [], "NuzeHub feeds: none configured"
    try:
        doc = json.loads(Path(feeds).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [], "NuzeHub feeds: unreadable"
    items = doc.get("items") if isinstance(doc, dict) else doc
    words = {w for w in re.findall(r"[a-z0-9]{4,}", question.lower())}
    scored = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict) or not it.get("title"):
            continue
        text = f"{it.get('title')} {it.get('summary') or ''}".lower()
        score = sum(1 for w in words if w in text)
        if score:
            scored.append((score, it))
    scored.sort(key=lambda x: -x[0])
    out = [{"source": "nuzehub", "title": str(it["title"])[:160], "url": str(it.get("url") or ""),
            "id": it.get("id") or "-", "rev": it.get("published") or "feed",
            "text": " ".join(str(it.get("summary") or "").split())[:400]} for _, it in scored[:k]]
    return out, f"NuzeHub feeds: {len(out)} items"


# ---- model call ----------------------------------------------------------------------------------------------------
def model_answer(route: Mapping[str, Any], url: str, prompt: str, post: Poster | None = None,
                 timeout: float = 300.0) -> str:
    """One completion on a loopback model server. Ollama: ``/api/generate`` with ``keep_alive: 0`` (unload after);
    LM Studio (fallback only): its loopback OpenAI-style ``/v1/chat/completions``."""
    post = post or _http_post
    base = loopback_url(url)
    model = str(route.get("model") or "")
    if route.get("backend") == "lmstudio":
        body = {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False}
        code, data = post(base + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type":
                                                                                     "application/json"}, timeout)
        if code != 200:
            raise r.ResearchRefused(f"LM Studio answered HTTP {code}")
        doc = json.loads(data or b"{}")
        return str(((doc.get("choices") or [{}])[0].get("message") or {}).get("content") or "")[:MAX_ANSWER]
    body = {"model": model, "prompt": prompt, "stream": False, "keep_alive": 0}
    code, data = post(base + "/api/generate", json.dumps(body).encode(), {"Content-Type": "application/json"},
                      timeout)
    if code != 200:
        raise r.ResearchRefused(f"Ollama answered HTTP {code}")
    return str(json.loads(data or b"{}").get("response") or "")[:MAX_ANSWER]


def model_url_for(route: Mapping[str, Any], ollama_url: str = "http://127.0.0.1:11434",
                  lmstudio_url: str = "http://127.0.0.1:1234") -> str:
    """Where the plan's route is reached from this Mac: the local server, or the broker's loopback tunnel."""
    rt = str(route.get("route") or "")
    if rt == "local-ollama":
        return ollama_url
    if rt == "lmstudio-local":
        return lmstudio_url
    if rt in ("alphapro-tunnel", "remote-tunnel", "lmstudio-remote"):
        return TUNNEL_URL
    raise r.ResearchRefused("no model route (rules-only): nothing to run")


def prompt_for(question: str, sources: Sequence[Mapping[str, Any]]) -> str:
    lines = ["Answer the question using only the numbered sources. Cite them as [1], [2] ... Be concise.", "",
             f"Question: {question}", "", "Sources:"]
    for i, s in enumerate(sources, 1):
        lines.append(f"[{i}] {s['title']}: {s['text']}")
    return "\n".join(lines)


def cite_lines(sources: Sequence[Mapping[str, Any]], style: str) -> list[str]:
    out = []
    for i, s in enumerate(sources, 1):
        try:
            c = format_cite(CiteRecord(s["title"], s["id"], s["rev"], None, s["url"] or None), style)
            out.append(f"{i}. {c.text}")
        except CiteRefused:
            out.append(f"{i}. {s['title']} (link withheld)")
    return out


def render_note(plan: Mapping[str, Any], answer: str, sources: Sequence[Mapping[str, Any]], notes: Sequence[str],
                now: datetime) -> str:
    rt = plan["route"]
    when = now.astimezone(ET).strftime("%b %-d, %Y, %-I:%M %p ET")
    body = ["---", f"title: \"Research: {plan['question'][:120].replace(chr(34), chr(39))}\"", "tags: [research]",
            "source: ops-centre research card (local model)", f"model: {rt.get('model')}",
            f"route: {rt.get('route')}", "leaves_macs: false", f"plan: {str(plan['sha256'])[:12]}", "---", "",
            f"# {plan['question'][:200]}", "", f"*Local research · {when}*", "",
            r.scrub_text(answer.strip() or "(the model gave no answer)"), "", "## Sources", ""]
    body += cite_lines(sources, str(rt.get("style") or "markdown")) or ["(no sources matched)"]
    body += ["", "*" + " · ".join(notes) + "*", ""]
    return "\n".join(body)


def run_local(plan: Mapping[str, Any], typed: str, *, vault: str | Path, model_url: str, brain: str = "brain",
              feeds: str | Path | None = None, journal: r.ResearchJournal | None = None, now: datetime | None = None,
              run: Runner | None = None, post: Poster | None = None, env: Mapping[str, str] | None = None,
              on_line: Callable[[str], None] | None = None) -> dict[str, Any]:
    """Confirmed local research: sources -> loopback model (unloaded after) -> a cited Markdown note in the vault."""
    now = now or datetime.now(UTC)
    say = on_line or (lambda _s: None)
    if plan.get("kind") != "local":
        raise r.ResearchRefused("not a local research plan")
    r.check_approval(plan, typed, now)
    if journal:
        journal.write("confirm", plan, now)
    q = str(plan["question"])
    sources: list[dict[str, Any]] = []
    notes: list[str] = []
    if "wikipedia" in plan["sources"]:
        rows, n = source_plugin("wikipedia", "Wikipedia Library")(
            q, brain=brain, run=run, env=env)
        sources += rows
        notes.append(n)
        say(n)
    if "nuzehub" in plan["sources"]:
        rows, n = source_plugin("nuzehub", "NuzeHub feeds")(q, feeds=feeds)
        sources += rows
        notes.append(n)
        say(n)
    sources = sources[:MAX_SOURCES]
    say(f"asking {plan['route'].get('model')} via {plan['route'].get('route')} (loopback; unloaded after)")
    answer = model_answer(plan["route"], model_url, prompt_for(q, sources), post)
    v = Path(vault)
    if not v.is_dir():
        raise r.ResearchRefused("Second Brain vault not found (set SB_VAULT or the Second Brain config)")
    folder = v / "Research"
    folder.mkdir(exist_ok=True)
    path = folder / r.note_name(q, str(plan["sha256"]))
    tmp = path.with_suffix(".md.tmp")
    tmp.write_text(render_note(plan, answer, sources, notes, now), encoding="utf-8")
    os.replace(tmp, path)
    rel = str(path.relative_to(v))
    say(f"note written: {rel} ({len(sources)} sources)")
    if journal:
        journal.write("local-done", plan, now, note=rel, sources=len(sources))
    return {"status": "done", "note": rel, "sources": len(sources), "notes": notes}


# ---- online hand-off -----------------------------------------------------------------------------------------------
def keychain_key(service: str = KEYCHAIN_SERVICE, run: Runner | None = None) -> str | None:
    """The webhook key from the login Keychain, or None. The value is never printed or logged."""
    run = run or subprocess.run
    try:
        cp = run([SECURITY, "find-generic-password", "-s", service, "-w"], capture_output=True, text=True,
                 timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    key = (cp.stdout or "").strip() if cp.returncode == 0 else ""
    return key or None


def write_request(plan: Mapping[str, Any], typed: str, *, root: str | Path | None, attachments: Sequence[str | Path]
                  = (), status: GrokbotStatus | None = None, webhook_url: str = "",
                  key: Callable[[], str | None] | None = None, post: Poster | None = None,
                  journal: r.ResearchJournal | None = None, now: datetime | None = None,
                  on_line: Callable[[str], None] | None = None) -> dict[str, Any]:
    """Approved online research: the request file (and attachment copies) in ``to-bots/research/``, then the wake."""
    now = now or datetime.now(UTC)
    say = on_line or (lambda _s: None)
    if plan.get("kind") != "online":
        raise r.ResearchRefused("not an online research plan")
    r.check_approval(plan, typed, now)
    if status is not None:
        ok, why = cap_verdict(status)
        if not ok:
            raise r.ResearchRefused(why)
    rows = r.attachment_rows(attachments)
    if [(a["name"], a["size"]) for a in rows] != [(a["name"], a["size"]) for a in plan.get("attachments") or []]:
        raise r.ResearchRefused("attachments changed since the preview; preview again")
    doc = r.request_doc(plan, now)
    dirs = exchange_dirs(root)
    to = dirs["to"]
    to.mkdir(parents=True, exist_ok=True)
    dest = to / str(plan["request"])
    if dest.exists():
        raise r.ResearchRefused("that request was already written")
    if rows:
        box = to / dest.stem
        box.mkdir(exist_ok=True)
        for src in attachments:
            shutil.copyfile(src, box / Path(src).name)
    tmp = to / ("." + dest.name + ".tmp")
    tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o640)
    os.replace(tmp, dest)
    say(f"request written: to-bots/research/{dest.name}")
    wake = "skipped: wake is off for this request"
    if plan.get("wake"):
        wake = ring(webhook_url, str(plan["request"]), key, post)
    say(f"wake: {wake}")
    if journal:
        journal.write("online-written", plan, now, attachments=len(rows), wake=wake)
    return {"status": "done", "request": dest.name, "wake": wake, "attachments": len(rows)}


def ring(webhook_url: str, request: str, key: Callable[[], str | None] | None = None, post: Poster | None = None,
         timeout: float = 15.0) -> str:
    """One POST to the research-routine webhook. Returns words for the card; the key never appears in them."""
    if not webhook_url:
        return "skipped: no webhook configured"
    try:
        url = webhook_url_ok(webhook_url)
    except r.ResearchRefused as exc:
        return f"skipped: {exc}"
    secret = (key or keychain_key)()
    if not secret:
        return "skipped: no webhook key in the Keychain (the request file is written)"
    body = json.dumps({"event": "research-request", "request": request}).encode()
    try:
        code, _ = (post or _http_post)(url, body, {"Content-Type": "application/json",
                                                   "Authorization": f"Bearer {secret}"}, timeout)
    except (OSError, ValueError):
        return "failed: the webhook did not answer (the request file is written)"
    finally:
        secret = ""
    if 200 <= code < 300:
        return f"rang: HTTP {code} (a run started; it has not finished)"
    return f"failed: webhook answered HTTP {code} (the request file is written)"


def arrival(root: str | Path | None, request: str) -> str:
    """``pending`` or ``arrived (n files)``: files in ``from-bots/research/`` whose names start with the request's
    stem."""
    stem = Path(request).stem
    try:
        got = [p for p in exchange_dirs(root)["from"].iterdir() if p.name.startswith(stem)]
    except OSError:
        got = []
    return f"arrived ({len(got)} file{'s' if len(got) != 1 else ''})" if got else "pending"


def _register_builtins() -> None:
    from .research_plugins import register_source

    def wiki(question: str, k: int = 5, *, brain: str = "brain", run: Runner | None = None,
             env: Mapping[str, str] | None = None, **_ctx: Any) -> tuple[list[dict[str, Any]], str]:
        return wiki_sources(question, brain, k, run, env)

    def feeds_(question: str, k: int = 3, *, feeds: str | Path | None = None,
               **_ctx: Any) -> tuple[list[dict[str, Any]], str]:
        return feed_sources(question, feeds, k)

    register_source("wikipedia", "second-brain-wiki", wiki)
    register_source("nuzehub", "nuzehub-feeds", feeds_)


def source_plugin(slot: str, label: str) -> Any:
    from .research_plugins import source_plugin as pick

    _register_builtins()
    return pick(slot, label)
