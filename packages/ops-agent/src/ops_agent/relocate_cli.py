"""``ops-agent relocate ...``: the relocation engine (Spec 2.1 §5.8) on a dry-run fake fleet (S13) or, since 0.4.0
(S14), on a **live** fleet folder over real ssh / rsync (``LiveSshDriver``; loopback scratch fleets unless
``--real-fleet`` is given). Live moves are limited to ``ops-collector``; ``nuzehub-server`` is locked until S23.

``demo-fleet --fleet DIR`` builds a fake fleet; ``plan --fleet DIR --role R --target H`` prints the plan and the exact
approval phrase (and keeps the plan in the fleet's journal folder); ``run --fleet DIR --plan SHA8 --approve TEXT
[--inject STEP:MODE]`` executes steps 1-8 with rollback; ``move-back --role R``; ``finalise --role R --approve
TEXT``; ``merge --plans SHA8,SHA8 --approve TEXT --approve TEXT``; ``status``; ``export --out FILE`` (the
``ops-relocation-view/1`` summary that ops-web's Relocation Pipeline card reads). Every host must be a loopback
``fake-*`` host: real Macs are refused. Refusals exit 3.

S14 adds ``replica-plan --role R --target H --action add|remove``, ``replica-run --plan SHA8 --approve TEXT``,
``drill-collector``, ``drill-replica``, ``drill-all`` (both drills on one fleet) and ``drill-rollback`` (injected
failure and a real sshd link drop mid-move). Each drill builds a scratch live
fleet of two ``sshd`` on 127.0.0.1 with fake HOMEs under ``${TMPDIR}``, runs, prints the result and removes everything
unless ``--keep``; ``--export FILE`` writes the card view first. ``--real-fleet`` on the fleet commands is the explicit
opt-in for real fleet ids.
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
    r = sub.add_parser("relocate", help="relocation engine (dry-run fake fleet, live ssh fleet, drills)")
    rs = r.add_subparsers(dest="rcmd", metavar="{demo-fleet,plan,run,move-back,finalise,merge,status,export,"
                                               "replica-plan,replica-run,drill-collector,drill-replica,drill-all,"
                                               "drill-rollback}")
    for name in ("drill-collector", "drill-replica", "drill-all", "drill-rollback"):
        p = rs.add_parser(name)
        p.add_argument("--workdir", default=None, help="new folder for the scratch fleet (default under $TMPDIR)")
        p.add_argument("--keep", action="store_true", help="keep the scratch fleet (sshd stopped) for inspection")
        p.add_argument("--export", default=None, help="write the ops-relocation-view/1 card file here")
        p.add_argument("--approve", default=None, help="typed approval (default: prompt on the terminal)")
        p.add_argument("--yes-phrase", action="store_true", help="tests only: use the printed phrase as approval")
        p.add_argument("--json", action="store_true")
    ri = rs.add_parser("real-fleet-init", help="S16.1: write the act-gated fleet folder from David's local config")
    ri.add_argument("--config", dest="fleet_config", required=True, help="real-fleet.toml (David-local, gitignored)")
    ri.add_argument("--out", required=True, help="new fleet folder (mode 0700)")
    for name in ("demo-fleet", "plan", "run", "move-back", "finalise", "merge", "status", "export", "replica-plan",
                 "replica-run"):
        p = rs.add_parser(name)
        p.add_argument("--fleet", required=True, help="fleet folder (ops-reloc-fleet/1, dry-run or live)")
        p.add_argument("--real-fleet", action="store_true",
                       help="live fleets only: allow real fleet ids (explicit opt-in; never used by the drills)")
        if name == "replica-plan":
            p.add_argument("--role", required=True)
            p.add_argument("--target", required=True)
            p.add_argument("--action", required=True, choices=("add", "remove"))
        if name == "replica-run":
            p.add_argument("--plan", required=True)
            p.add_argument("--approve", action="append", default=[])
        if name in ("plan", "move-back", "finalise"):
            p.add_argument("--role", required=True)
        if name == "plan":
            p.add_argument("--target", required=True)
        if name in ("run", "finalise", "merge", "move-back"):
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


def results(journal: Path, folder: str = "results") -> list[dict[str, Any]]:
    out = []
    for p in sorted((journal / folder).glob("*.json"), key=lambda x: (x.stat().st_mtime_ns, x.name), reverse=True):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(d, dict):
            out.append(d)
    return out


def build_view(fleet_dir: Path, real_fleet: bool = False) -> dict[str, Any]:
    """``ops-relocation-view/1``: the newest moves, frozen sources, lock and journal summary (scrubbed)."""
    from ops_core.relocate import FleetLock, Journal, fs_of, is_live
    from ops_core.scrub import scrub_obj

    from .relocssh import open_fleet

    fl = open_fleet(fleet_dir, real_fleet=real_fleet)
    live = is_live(fl)
    act_fleet = getattr(fl, "transport", "") == "ops-act"
    fs = fs_of(fl)
    j = Journal(fl.journal_dir)
    events = j.read()
    frozen = []
    for h in fl.hosts().values():
        if live and h.status != "active":
            continue
        if act_fleet and h.name != getattr(fl, "this", ""):
            continue  # S16.1: frozen records live on the engine Mac; other Macs are read only under an approval
        folder = h.home / ".ops-relocate" / "frozen"
        for name in fs.files(h.name, folder):
            if not name.endswith(".json") or "/" in name:
                continue
            d = json.loads(fs.read_text(h.name, folder / name) or "{}")
            frozen.append({"role": d.get("role"), "host": h.name, "target": d.get("target"),
                           "frozen_until": d.get("frozen_until"), "finalised": bool(d.get("finalised")),
                           "backup": bool(d.get("backup"))})
    mode = oct(j.path.stat().st_mode & 0o777)[2:] if j.path.exists() else None
    holder = FleetLock(fl.journal_dir).holder()
    data = fl._load()
    reps = [{"role": role, "host": host, "status": "added", "added_at": rec.get("added_at"),
             "checksum": str(rec.get("tree_sha256") or "")[:12]}
            for role, by in (data.get("replicas") or {}).items() for host, rec in by.items()]
    view = {"schema": VIEW_SCHEMA, "generated_at": _now().strftime("%Y-%m-%dT%H:%M:%SZ"), "dry_run": not live,
            "live": live, "transport": str(getattr(fl, "transport", "ssh")) if live else "local",
            "fleet": "live loopback fleet over ssh (scratch sshd, fake HOMEs)" if live and not real_fleet
            else "live fleet over ops-act (typed-approved steps only)" if live and act_fleet
            else "live fleet over ssh" if live else "fake fleet on loopback (dry-run)",
            "replicas": reps[:6], "replica_history": [h for h in data.get("replica_history") or []][-6:],
            "replica_results": results(fl.journal_dir, "replica-results")[:4],
            "lock": {"held": holder is not None, "role": (holder or {}).get("role")},
            "journal": {"name": j.path.name, "mode": mode, "events": len(events),
                        "last": [{k: e.get(k) for k in ("ts", "kind", "role", "status", "step")} for e in events[-6:]]},
            "moves": results(fl.journal_dir)[:MAX_MOVES], "frozen": frozen,
            "placements": {k: v for k, v in data["placements"].items()}}
    clean, _ = scrub_obj(view)
    out: dict[str, Any] = clean
    return out


def run(args: argparse.Namespace) -> tuple[int, str]:
    from ops_core.relocate import RelocationRefused, Relocator

    from .relocfleet import make_fleet
    from .relocssh import open_fleet

    cmd = args.rcmd
    if cmd in ("drill-collector", "drill-replica", "drill-all", "drill-rollback"):
        return drill(args)
    if cmd == "real-fleet-init":
        from .relocact import write_real_fleet

        try:
            out = write_real_fleet(Path(args.fleet_config).expanduser(), Path(args.out).expanduser())
        except (RelocationRefused, ValueError, OSError) as exc:
            return EXIT_REFUSED, f"ops-agent relocate real-fleet-init: refused: {exc}"
        this = json.loads((out / "fleet.json").read_text())["this"]
        return 0, f"act-gated fleet folder written: {out.name}/ (this Mac: {this})"
    fleet_dir = Path(args.fleet).expanduser()
    real = bool(getattr(args, "real_fleet", False))
    try:
        if cmd == "demo-fleet":
            if (fleet_dir / "fleet.json").exists():
                raise RelocationRefused("a fleet already exists there")
            make_fleet(fleet_dir)
            return 0, f"fake fleet written to {fleet_dir.name}/ (dry-run, loopback only)"
        fl = open_fleet(fleet_dir, real_fleet=real)
        if cmd in ("replica-plan", "replica-run"):
            return replica(args, fl)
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
            res = rel.move_back(args.role, (args.approve or [None])[-1]).as_dict()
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
            v = build_view(fleet_dir, real)
            if args.json:
                return 0, json.dumps(v, indent=1)
            lines = [f"lock {'held by ' + str(v['lock']['role']) if v['lock']['held'] else 'free'}; journal "
                     f"{v['journal']['events']} events (mode {v['journal']['mode']})"]
            lines += [f"{m['move_id']} {m['role']} {m['source']} -> {m['target']}: {m['status']}" for m in v["moves"]]
            return 0, "\n".join(lines)
        if cmd == "export":
            out = Path(args.out).expanduser()
            v = build_view(fleet_dir, real)
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_suffix(".tmp")
            tmp.write_text(json.dumps(v, separators=(",", ":")), encoding="utf-8")
            os.replace(tmp, out)
            return 0, f"wrote {out.name}: {len(v['moves'])} moves, {len(v['frozen'])} frozen sources"
    except RelocationRefused as exc:
        return EXIT_REFUSED, f"ops-agent relocate {cmd}: refused: {exc}"
    return 2, "ops-agent relocate: choose a subcommand"


def replica(args: argparse.Namespace, fl: Any) -> tuple[int, str]:
    from ops_core.relocate import RelocationRefused
    from ops_core.replica import ReplicaManager

    rm = ReplicaManager(fl, fl.journal_dir)
    if args.rcmd == "replica-plan":
        plan = rm.plan(args.role, args.target, args.action)
        _write_private(fl.journal_dir / "plans" / f"{plan['sha256']}.json", plan)
        return 0, json.dumps(plan, indent=1)
    plan = _find_plan(fl.journal_dir, args.plan)
    if plan.get("schema") != "ops-replica-plan/1":
        raise RelocationRefused("that plan is not a replica plan")
    appr = rm.approve(plan, (args.approve or [""])[-1])
    res = rm.add(plan, appr) if plan["action"] == "add" else rm.remove(plan, appr)
    _write_private(fl.journal_dir / "replica-results" / f"{res['replica_id']}.json", res)
    return (0 if res["status"] in ("replica-added", "replica-removed") else 1), json.dumps(res, indent=1)


def _prompt(phrase: str) -> str:
    print(f"Type exactly to approve:  {phrase}", flush=True)
    try:
        return input("> ").strip()
    except EOFError:
        return ""


def drill(args: argparse.Namespace) -> tuple[int, str]:
    """``drill-collector`` / ``drill-replica`` on a fresh scratch live fleet (loopback sshd, fake HOMEs)."""
    import tempfile

    from ops_core.relocate import RelocationRefused

    from .relocdrill import drill_collector, drill_replica, drill_rollback, start_fleet, stop_fleet, summary_lines

    if args.workdir:
        root = Path(args.workdir).expanduser()
    else:
        root = Path(tempfile.mkdtemp(prefix="ops-s14-drill.", dir=os.environ.get("TMPDIR") or "/tmp")) / "fleet"

    def approve(phrase: str) -> str:
        if args.approve is not None:
            return str(args.approve)
        if args.yes_phrase:
            return phrase
        return _prompt(phrase)

    stopped: dict[str, Any] = {}
    kind = {"drill-collector": "collector", "drill-replica": "replica",
            "drill-rollback": "rollback"}.get(str(args.rcmd), "all")
    out: dict[str, Any] = {}
    try:
        drv = start_fleet(root)

        def save(res: dict[str, Any]) -> None:
            folder = "replica-results" if "replica_id" in res else "results"
            key = res.get("replica_id") or res.get("move_id")
            _write_private(drv.journal_dir / folder / f"{key}.json", res)

        if kind == "all":  # both drills on one scratch fleet: the card shows the round trip and the replica rows
            out = {"collector": drill_collector(drv, approve, save), "replica": drill_replica(drv, approve, save)}
            out["ok"] = bool(out["collector"].get("ok")) and bool(out["replica"].get("ok"))
        else:
            fn = {"collector": drill_collector, "replica": drill_replica, "rollback": drill_rollback}[kind]
            out = fn(drv, approve, save)
        if args.export:
            dest = Path(args.export).expanduser()
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(json.dumps(build_view(root), separators=(",", ":")), encoding="utf-8")
            out["exported"] = dest.name
    except RelocationRefused as exc:
        return EXIT_REFUSED, f"ops-agent relocate {args.rcmd}: refused: {exc}"
    finally:
        if args.keep:
            for pidf in root.glob("sshd/*/sshd.pid"):
                try:
                    os.kill(int(pidf.read_text().strip()), 15)
                except (OSError, ValueError):
                    pass
            for pidf in root.glob("hosts/*/.ops-relocate/run/*.pid"):
                try:
                    os.kill(int(pidf.read_text().strip()), 15)
                except (OSError, ValueError):
                    pass
        else:
            stopped = stop_fleet(root)
            if not args.workdir and root.parent.name.startswith("ops-s14-drill."):
                root.parent.rmdir()
    out["cleanup"] = {"kept": bool(args.keep), "stopped_sshd": stopped.get("sshd", []),
                      "stopped_services": stopped.get("services", []), "closed_ports": len(stopped.get("ports", []))}
    if args.json:
        text = json.dumps(out, indent=1)
    elif kind == "all":
        lines = summary_lines("collector", out.get("collector") or {})
        lines += summary_lines("replica", out.get("replica") or {})
        text = "\n".join([*lines, f"drill-all: {'PASS' if out.get('ok') else 'FAIL'}"])
    else:
        text = "\n".join(summary_lines(kind, out))
    return (0 if out.get("ok") else 1), text
