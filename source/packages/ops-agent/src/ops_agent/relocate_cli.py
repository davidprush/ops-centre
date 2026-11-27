"""``ops-agent relocate ...``: the S13 relocation engine on a **dry-run fake fleet only** (Spec 2.1 §5.8).

``demo-fleet --fleet DIR`` builds a fake fleet; ``plan --fleet DIR --role R --target H`` prints the plan and the exact
approval phrase (and keeps the plan in the fleet's journal folder); ``run --fleet DIR --plan SHA8 --approve TEXT
[--inject STEP:MODE]`` executes steps 1-8 with rollback; ``move-back --role R``; ``finalise --role R --approve
TEXT``; ``merge --plans SHA8,SHA8 --approve TEXT --approve TEXT``; ``status``; ``export --out FILE`` (the
``ops-relocation-view/1`` summary that ops-web's Relocation Pipeline card reads). Every host must be a loopback
``fake-*`` host: real Macs are refused. Refusals exit 3.
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

EXIT_REFUSED = 3
VIEW_SCHEMA = "ops-relocation-view/1"
MAX_MOVES = 6


def add_parser(sub: Any) -> None:
    r = sub.add_parser("relocate", help="S13 relocation engine (dry-run fake fleet only)")
    rs = r.add_subparsers(dest="rcmd", metavar="{demo-fleet,plan,run,move-back,finalise,merge,status,export}")
    for name in ("demo-fleet", "plan", "run", "move-back", "finalise", "merge", "status", "export"):
        p = rs.add_parser(name)
        p.add_argument("--fleet", required=True, help="fake fleet folder (ops-reloc-fleet/1)")
        if name in ("plan", "move-back", "finalise"):
            p.add_argument("--role", required=True)
        if name == "plan":
            p.add_argument("--target", required=True)
        if name in ("run", "finalise", "merge"):
            p.add_argument("--approve", action="append", default=[], help="the exact typed approval phrase")
        if name == "run":
            p.add_argument("--plan", required=True, help="plan sha256 (or its first 8 characters)")
            p.add_argument("--inject", default=None, help="STEP:MODE fault (dry-run tests and demos only)")
            p.add_argument("--step-timeout", type=float, default=120.0)
        if name == "merge":
            p.add_argument("--plans", required=True, help="comma-separated plan hashes, in order")
        if name == "export":
            p.add_argument("--out", required=True)
        if name == "status":
            p.add_argument("--json", action="store_true")


def _now() -> datetime:
    return datetime.now(UTC)


def _write_private(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
    os.chmod(path, 0o600)


def _find_plan(journal: Path, ref: str) -> dict[str, Any]:
    from ops_core.relocate import RelocationRefused

    hits = sorted((journal / "plans").glob(f"{ref}*.json")) if len(ref) >= 8 else []
    if len(hits) != 1:
        raise RelocationRefused(f"no single saved plan matches {ref[:12]}")
    data: dict[str, Any] = json.loads(hits[0].read_text(encoding="utf-8"))
    return data


def results(journal: Path) -> list[dict[str, Any]]:
    out = []
    for p in sorted((journal / "results").glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(d, dict):
            out.append(d)
    return out


def build_view(fleet_dir: Path) -> dict[str, Any]:
    """``ops-relocation-view/1``: the newest moves, frozen sources, lock and journal summary (scrubbed)."""
    from ops_core.relocate import FleetLock, Journal
    from ops_core.scrub import scrub_obj

    from .relocfleet import FakeFleet

    fl = FakeFleet(fleet_dir)
    j = Journal(fl.journal_dir)
    events = j.read()
    frozen = []
    for h in fl.hosts().values():
        for f in sorted((h.home / ".ops-relocate" / "frozen").glob("*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            frozen.append({"role": d.get("role"), "host": h.name, "target": d.get("target"),
                           "frozen_until": d.get("frozen_until"), "finalised": bool(d.get("finalised"))})
    mode = oct(j.path.stat().st_mode & 0o777)[2:] if j.path.exists() else None
    holder = FleetLock(fl.journal_dir).holder()
    view = {"schema": VIEW_SCHEMA, "generated_at": _now().strftime("%Y-%m-%dT%H:%M:%SZ"), "dry_run": True,
            "fleet": "fake fleet on loopback (dry-run)",
            "lock": {"held": holder is not None, "role": (holder or {}).get("role")},
            "journal": {"name": j.path.name, "mode": mode, "events": len(events),
                        "last": [{k: e.get(k) for k in ("ts", "kind", "role", "status", "step")} for e in events[-6:]]},
            "moves": results(fl.journal_dir)[:MAX_MOVES], "frozen": frozen,
            "placements": {k: v for k, v in fl._load()["placements"].items()}}
    clean, _ = scrub_obj(view)
    out: dict[str, Any] = clean
    return out


def run(args: argparse.Namespace) -> tuple[int, str]:
    from ops_core.relocate import RelocationRefused, Relocator

    from .relocfleet import FakeFleet, make_fleet

    cmd = args.rcmd
    fleet_dir = Path(args.fleet).expanduser()
    try:
        if cmd == "demo-fleet":
            if (fleet_dir / "fleet.json").exists():
                raise RelocationRefused("a fleet already exists there")
            make_fleet(fleet_dir)
            return 0, f"fake fleet written to {fleet_dir.name}/ (dry-run, loopback only)"
        fl = FakeFleet(fleet_dir)
        rel = Relocator(fl, fl.journal_dir, step_timeout_s=getattr(args, "step_timeout", 120.0))
        if cmd == "plan":
            plan = rel.plan(args.role, args.target)
            _write_private(fl.journal_dir / "plans" / f"{plan['sha256']}.json", plan)
            return 0, json.dumps(plan, indent=1)
        if cmd == "run":
            plan = _find_plan(fl.journal_dir, args.plan)
            if args.inject:
                step, _, mode = str(args.inject).partition(":")
                fl.inject(int(step), mode, str(plan["target"]))
            appr = rel.approve(plan, (args.approve or [""])[-1])
            res = rel.execute(plan, appr).as_dict()
            _write_private(fl.journal_dir / "results" / f"{res['move_id']}.json", res)
            return (0 if res["status"] == "moved" else 1), json.dumps(res, indent=1)
        if cmd == "move-back":
            res = rel.move_back(args.role).as_dict()
            _write_private(fl.journal_dir / "results" / f"{res['move_id']}.json", res)
            return (0 if res["status"] == "moved-back" else 1), json.dumps(res, indent=1)
        if cmd == "finalise":
            return 0, json.dumps(rel.finalise(args.role, (args.approve or [""])[-1]), indent=1)
        if cmd == "merge":
            refs = [r for r in str(args.plans).split(",") if r]
            if len(refs) != len(args.approve):
                raise RelocationRefused("merge needs one typed approval per role, in the same order")
            items = []
            for ref, typed in zip(refs, args.approve, strict=True):
                plan = _find_plan(fl.journal_dir, ref)
                items.append((plan, rel.approve(plan, typed)))
            batch = rel.merge(items)
            for r in batch["results"]:
                if "move_id" in r:
                    _write_private(fl.journal_dir / "results" / f"{r['move_id']}.json", r)
            return (0 if batch["status"] == "done" else 1), json.dumps(batch, indent=1)
        if cmd == "status":
            v = build_view(fleet_dir)
            if args.json:
                return 0, json.dumps(v, indent=1)
            lines = [f"lock {'held by ' + str(v['lock']['role']) if v['lock']['held'] else 'free'}; journal "
                     f"{v['journal']['events']} events (mode {v['journal']['mode']})"]
            lines += [f"{m['move_id']} {m['role']} {m['source']} -> {m['target']}: {m['status']}" for m in v["moves"]]
            return 0, "\n".join(lines)
        if cmd == "export":
            out = Path(args.out).expanduser()
            v = build_view(fleet_dir)
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_suffix(".tmp")
            tmp.write_text(json.dumps(v, separators=(",", ":")), encoding="utf-8")
            os.replace(tmp, out)
            return 0, f"wrote {out.name}: {len(v['moves'])} moves, {len(v['frozen'])} frozen sources"
    except RelocationRefused as exc:
        return EXIT_REFUSED, f"ops-agent relocate {cmd}: refused: {exc}"
    return 2, "ops-agent relocate: choose a subcommand"
