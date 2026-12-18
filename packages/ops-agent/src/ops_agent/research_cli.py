"""S18 ``ops-agent research``: local research (preview, then the confirm phrase) and the online hand-off (preview with
the cap state, then the typed approval). The first run of each prints the plan and its phrase and saves the plan
(0600) under ``~/.config/ops-centre/research/plans/``; the run with ``--typed`` (or ``OPS_TYPED``) re-plans and goes
ahead only if the fresh plan is the saved one. Nothing here opens a listening socket.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

EXIT_REFUSED = 3


def add_parser(sub: Any) -> None:
    p = sub.add_parser("research", help="S18: local research (cited note, offline) or an online Grok Bot request")
    rs = p.add_subparsers(dest="rcmd", metavar="{local,online,arrival}")

    def common(q: argparse.ArgumentParser) -> None:
        q.add_argument("--question", required=True)
        q.add_argument("--typed", default=None, help="the phrase from the preview (or env OPS_TYPED)")
        q.add_argument("--state", default=None, help=argparse.SUPPRESS)  # tests: plans + journal folder

    lo = rs.add_parser("local", help="local model through the broker; a cited Markdown note in Second Brain")
    common(lo)
    lo.add_argument("--model", default=None, help="Ollama model (default: the largest local model that fits)")
    lo.add_argument("--source", action="append", choices=("wikipedia", "nuzehub"), default=None)
    lo.add_argument("--style", choices=("markdown", "plain"), default="markdown", help="citation style")
    lo.add_argument("--vault", default=None, help="Second Brain vault (default: $SB_VAULT / Second Brain config)")
    lo.add_argument("--brain", default="brain", help="the Second Brain CLI")
    lo.add_argument("--feeds", default=None, help="NuzeHub feed items (JSON export)")
    lo.add_argument("--fleet", default=None, help="other Macs' ops-models/1 documents (file)")
    lo.add_argument("--ollama-url", default=None, help=argparse.SUPPRESS)  # tests: a stub on a throwaway port
    lo.add_argument("--lmstudio-url", default=None, help=argparse.SUPPRESS)  # tests: never the live LM Studio port
    on = rs.add_parser("online", help="write a Grok Bot request to the drop box (typed approval; spends usage)")
    common(on)
    on.add_argument("--attach", action="append", default=[], help="a file to attach (25 MB max; repeat)")
    on.add_argument("--no-wake", action="store_true", help="do not ring the research webhook for this request")
    on.add_argument("--exchange-root", default=None, help="drop box root (default $OPS_EXCHANGE_ROOT or "
                                                          "/Users/Shared/GrokExchange)")
    on.add_argument("--status", default=None, help="grokbot-status.json (default: in the exchange root)")
    on.add_argument("--webhook-url", default=None, help="research routine webhook (default $OPS_RESEARCH_WEBHOOK)")
    on.add_argument("--keychain-service", default=None, help=argparse.SUPPRESS)
    ar = rs.add_parser("arrival", help="pending / arrived for a request name")
    ar.add_argument("request")
    ar.add_argument("--exchange-root", default=None)


def _state(args: argparse.Namespace) -> Path:
    return Path(args.state).expanduser() if args.state else Path.home() / ".config" / "ops-centre" / "research"


def _save(path: Path, plan: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(plan, fh, indent=1)
    os.replace(tmp, path)


def _show(plan: dict[str, Any]) -> list[str]:
    out = [f"research {plan['kind']} plan {plan['sha256'][:12]} · machine {plan['machine']}"]
    out += [f"  {x}" for x in plan["preview"]]
    out += [f"  check {c['id']}: {'ok' if c['ok'] else 'REFUSED'} ({c['detail']})" for c in plan["checks"]]
    if plan["ok"] and plan["phrase"]:
        out.append(f"To go ahead, paste again with OPS_TYPED='{plan['phrase']}'")
    elif not plan["ok"]:
        out.append("Refused: nothing will run for this plan.")
    return out


def _pick_model(doc: dict[str, Any]) -> str:
    from ops_core.backend import placement

    ram = doc.get("ram") or {}
    best = ""
    size = -1.0
    for m in (doc.get("ollama") or {}).get("models") or []:
        s = m.get("size_gb")
        if isinstance(s, (int, float)) and placement(s, ram.get("free_gb"), doc.get("swap_used_mb")).ok and s > size:
            best, size = str(m["name"]), float(s)
    return best


def _local(args: argparse.Namespace) -> tuple[int, str]:
    from dataclasses import replace

    from ops_core import research as r

    from . import broker
    from .config import load_config
    from .research import model_url_for, resolve_vault, run_local

    cfg = load_config(getattr(args, "config", None))
    s = broker.settings()
    if args.ollama_url:
        s = replace(s, ollama_url=args.ollama_url)
    if args.lmstudio_url:
        s = replace(s, lmstudio_url=args.lmstudio_url)
    doc = broker.inventory(cfg, s)
    model = args.model or _pick_model(doc)
    decision = broker.route(model or "(none)", doc, broker.load_fleet(args.fleet), s)
    plan = r.plan_local(cfg.host, args.question, decision, sources=args.source or r.SOURCES, style=args.style)
    st = _state(args)
    saved = st / "plans" / "local.json"
    typed = args.typed or os.environ.get("OPS_TYPED") or ""
    lines = [f"Ollama: {doc['ollama']['state']} ({len(doc['ollama']['models'])} models)"
             + (" · LM Studio up (fallback)" if doc["lmstudio"]["state"] == "up" else "")]  # silent otherwise
    if not typed:
        _save(saved, plan)
        return (0 if plan["ok"] else EXIT_REFUSED), "\n".join(lines + _show(plan))
    try:
        old = json.loads(saved.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return EXIT_REFUSED, "refused: no saved preview; paste without OPS_TYPED first"
    if old.get("sha256") != plan["sha256"]:
        return EXIT_REFUSED, "refused: this Mac changed since the preview (models, RAM or swap); preview again"
    try:
        vault = Path(args.vault).expanduser() if args.vault else resolve_vault()
        res = run_local(old, typed, vault=vault, brain=args.brain, feeds=args.feeds,
                        model_url=model_url_for(old["route"], s.ollama_url, s.lmstudio_url),
                        journal=r.ResearchJournal(st / "journal"), on_line=lambda x: lines.append(x))
    except r.ResearchRefused as exc:
        r.ResearchJournal(st / "journal").write("refused", old, reason=str(exc)[:120])
        return EXIT_REFUSED, "\n".join(lines + [f"refused: {exc}"])
    return 0, "\n".join(lines + [f"Done: {res['note']} in the Second Brain vault ({res['sources']} sources)."])


def _online(args: argparse.Namespace) -> tuple[int, str]:
    from ops_core import research as r
    from ops_core.status import load_status, status_path

    from .research import KEYCHAIN_SERVICE, keychain_key, write_request

    try:
        rows = r.attachment_rows(args.attach)
        status = load_status(args.status or status_path(args.exchange_root))
        plan = r.plan_online(args.question, rows, status, wake=not args.no_wake)
    except (r.ResearchRefused, ValueError) as exc:
        return EXIT_REFUSED, f"refused: {exc}"
    st = _state(args)
    saved = st / "plans" / "online.json"
    typed = args.typed or os.environ.get("OPS_TYPED") or ""
    if not typed:
        _save(saved, plan)
        return (0 if plan["ok"] else EXIT_REFUSED), "\n".join(_show(plan))
    try:
        old = json.loads(saved.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return EXIT_REFUSED, "refused: no saved preview; paste without OPS_TYPED first"
    if old.get("sha256") != plan["sha256"]:
        return EXIT_REFUSED, "refused: the question, attachments or cap state changed since the preview"
    service = args.keychain_service or KEYCHAIN_SERVICE
    lines: list[str] = []
    try:
        res = write_request(old, typed, root=args.exchange_root, attachments=args.attach, status=status,
                            webhook_url=args.webhook_url or os.environ.get("OPS_RESEARCH_WEBHOOK", ""),
                            key=lambda: keychain_key(service), journal=r.ResearchJournal(st / "journal"),
                            on_line=lines.append)
    except (r.ResearchRefused, ValueError) as exc:
        r.ResearchJournal(st / "journal").write("refused", old, reason=str(exc)[:120])
        return EXIT_REFUSED, f"refused: {exc}"
    return 0, "\n".join(lines + [f"Done: {res['request']} (reply expected in from-bots/research/)."])


def run(args: argparse.Namespace) -> tuple[int, str]:
    if args.rcmd == "local":
        return _local(args)
    if args.rcmd == "online":
        return _online(args)
    if args.rcmd == "arrival":
        from .research import arrival

        return 0, arrival(args.exchange_root, args.request)
    return 2, "usage: ops-agent research {local,online,arrival} ..."
