"""S17 ``ops-agent deploy``: Homebrew / settings / themes inventory, plans, typed-approved apply and Undo.

* ``--fleet <deploy-fleet.json>``: the scratch fleet (stub tools in scratch HOMEs), the only place apply runs here.
* ``--local``: this Mac, real HOME and real Homebrew; the block David runs himself (dry-run first, then his phrase).
* S27 (0.13.0): ``--fleet <deploy-live.json>`` (``ops-deploy-live/1``) is the same live this-Mac host for ops-web's
  Deploy card: plan, acks, typed phrase and Undo all unchanged.
Live-fleet plans (``--preview-live``) are preview only: they can never be applied.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # the heavy imports stay out of the agent's hot path (sample)
    from .deploy import DeployHost

KINDS = ("brew-make", "brew-diff", "brew-install", "brew-cleanup", "settings", "themes")
LIVE = ("airhub", "alphapro", "airclient", "mediaserver")
EXIT_REFUSED = 3


def add_parser(sub: Any) -> None:
    p = sub.add_parser("deploy", help="S17: Homebrew, settings and themes (dry-run, plan, typed approval, Undo)")
    ds = p.add_subparsers(dest="dcmd", metavar="{demo-fleet,inventory,plan,apply,undo-plan}")

    def common(q: argparse.ArgumentParser) -> None:
        g = q.add_mutually_exclusive_group(required=True)
        g.add_argument("--fleet", default=None, help="scratch deploy-fleet.json")
        g.add_argument("--local", action="store_true", help="this Mac (real HOME, real Homebrew)")
        q.add_argument("--host", required=False, default=None, help="host id (scratch id, or this Mac's name)")
        q.add_argument(
            "--profiles", default=None, help="profiles folder (default ~/.config/ops-centre/deploy/profiles)"
        )
        for tool in ("brew", "defaults", "killall"):  # --local only; the paste-block harness passes offline stubs
            q.add_argument(f"--{tool}", default=None, help=argparse.SUPPRESS)

    df = ds.add_parser("demo-fleet", help="write the scratch fleet (stub brew/defaults/killall) under a folder")
    df.add_argument("folder")
    df.add_argument("--sshush-python", default=None)
    inv = ds.add_parser("inventory", help="ops-deploy-inventory/1 per host (read-only)")
    common(inv)
    inv.add_argument("--out", default=None, help="write the ops-deploy-fleet/1 document here (0600)")
    pl = ds.add_parser("plan", help="dry-run + plan (prints the phrase; changes nothing)")
    common(pl)
    pl.add_argument("--kind", required=True, choices=KINDS)
    pl.add_argument("--profile", default=None, help="Brewfile.<name> or settings-<name>.toml")
    pl.add_argument("--other", default=None, help="brew-diff: the other host id")
    pl.add_argument(
        "--preview-live", action="store_true", help="name the live Mac this host stands in for; preview only"
    )
    pl.add_argument("--out", default=None, help="write the plan JSON here")
    ap = ds.add_parser("apply", help="apply a plan: needs the exact phrase (and every --ack for settings)")
    common(ap)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--typed", default=None, help="the phrase (or env OPS_TYPED)")
    ap.add_argument("--ack", action="append", default=[], help="acknowledge one item id (repeat; or env OPS_ACK)")
    up = ds.add_parser("undo-plan", help="the Undo plan for an applied plan (its own phrase)")
    common(up)
    up.add_argument("--plan", required=True, help="the applied plan JSON")
    up.add_argument("--out", default=None)


def fleet_hosts(cfg_path: str | Path) -> tuple[dict[str, Any], dict[str, DeployHost]]:
    from ops_core import deploy as d

    from .deploy import DeployHost

    cfg = json.loads(Path(cfg_path).read_text(encoding="utf-8"))
    if cfg.get("schema") == "ops-deploy-live/1":
        return live_hosts(cfg)
    if cfg.get("schema") != "ops-deploy-scratch-fleet/1":
        raise d.DeployRefused("not an ops-deploy-scratch-fleet/1 or ops-deploy-live/1 file")
    hosts = {}
    for h in cfg["hosts"]:
        hosts[h["id"]] = DeployHost(
            h["id"],
            h["home"],
            brew=h["brew"],
            defaults=h["defaults"],
            killall=h["killall"],
            sshush_python=cfg.get("sshush_python") or None,
            vault=h.get("vault", "Obsidian"),
            profiles=cfg["profiles"],
            journal_dir=Path(cfg["journal"]) / h["id"],
        )
    return cfg, hosts


LIVE_NAMES = {"airhub": "AirHub", "alphapro": "AlphaPro", "airclient": "AirClient"}
LIVE_KEYS = {"schema", "this_mac", "profiles", "journal", "brew", "defaults", "killall", "vault", "note"}


def live_hosts(cfg: dict[str, Any]) -> tuple[dict[str, Any], dict[str, DeployHost]]:
    """S27 (0.13.0): live Deploy for THIS Mac only (real HOME, real Homebrew/defaults), from ``ops-deploy-live/1``::

        {"schema": "ops-deploy-live/1", "this_mac": "airhub",
         "profiles": "~/.config/ops-centre/deploy/profiles",
         "journal": "~/Library/Application Support/ops-centre/deploy-journal"}

    Each Mac's own ops-web deploys only to itself (no remote apply); every apply keeps the dry-run plan, the per-row
    acks, the typed phrase and the Undo record. MediaServer and BotMachine are refused (enrolment deferred)."""
    from ops_core import deploy as d

    from .deploy import DeployHost

    extra = sorted(set(cfg) - LIVE_KEYS)
    if extra:
        raise d.DeployRefused(f"ops-deploy-live/1: unknown key(s) {', '.join(extra)}")
    this = str(cfg.get("this_mac") or "")
    if this not in LIVE_NAMES:
        raise d.DeployRefused(f"ops-deploy-live/1: this_mac must be one of {', '.join(LIVE_NAMES)}")
    home = Path.home()
    profiles = Path(str(cfg.get("profiles") or "~/.config/ops-centre/deploy/profiles")).expanduser()
    journal = Path(str(cfg.get("journal") or "~/Library/Application Support/ops-centre/deploy-journal")).expanduser()
    host = DeployHost(
        this,
        home,
        brew=str(cfg.get("brew") or shutil.which("brew") or "/opt/homebrew/bin/brew"),
        defaults=str(cfg.get("defaults") or "/usr/bin/defaults"),
        killall=str(cfg.get("killall") or "/usr/bin/killall"),
        vault=str(cfg.get("vault") or "Obsidian"),
        profiles=profiles,
        journal_dir=journal / this,
        real_home=home,
    )
    out = {"schema": "ops-deploy-live/1", "profiles": str(profiles), "journal": str(journal), "live": True,
           "hosts": [{"id": this, "name": LIVE_NAMES[this], "stands_in_for": this, "live": True,
                      "observe_only": False}]}
    return out, {this: host}


def _hosts(args: argparse.Namespace) -> tuple[dict[str, Any], dict[str, DeployHost]]:
    from ops_core import deploy as d

    from .deploy import DeployHost

    if args.fleet:
        return fleet_hosts(args.fleet)
    if not args.host:
        raise d.DeployRefused("--local needs --host (this Mac's name, e.g. airhub)")
    home = Path.home()
    profiles = Path(args.profiles).expanduser() if args.profiles else home / ".config/ops-centre/deploy/profiles"
    brew = args.brew or shutil.which("brew") or "/opt/homebrew/bin/brew"
    h = DeployHost(
        args.host,
        home,
        brew=brew,
        defaults=args.defaults or "/usr/bin/defaults",
        killall=args.killall or "/usr/bin/killall",
        profiles=profiles,
        real_home=home,
    )
    return {"profiles": str(profiles), "hosts": [{"id": args.host}]}, {args.host: h}


def _one(args: argparse.Namespace, hosts: dict[str, DeployHost]) -> DeployHost:
    from ops_core import deploy as d

    if args.host not in hosts:
        raise d.DeployRefused(f"unknown host {args.host!r}")
    return hosts[args.host]


def _profile(cfg: dict[str, Any], name: str | None, kind: str) -> tuple[str, str]:
    from ops_core import deploy as d

    default = "settings-core.toml" if kind == "settings" else "Brewfile.core"
    n = name or default
    p = Path(cfg["profiles"]) / n
    if "/" in n or not p.is_file():
        raise d.DeployRefused(f"profile {n!r} not found in the profiles folder")
    return n, p.read_text(encoding="utf-8")


def make_plan(
    cfg: dict[str, Any],
    hosts: dict[str, DeployHost],
    host: str,
    kind: str,
    profile: str | None = None,
    other: str | None = None,
    preview_live: bool = False,
) -> dict[str, Any]:
    from ops_core import deploy as d

    h = hosts[host]
    inv = h.inventory()
    live = ""
    if preview_live:
        live = next((str(x.get("stands_in_for")) for x in cfg["hosts"] if x["id"] == host), "")
        if live not in LIVE:
            raise d.DeployRefused(f"{host} does not stand in for a live Mac")
        inv = {**inv, "host": live}
    if kind == "brew-make":
        return d.plan_brew_make(inv)
    if kind == "brew-diff":
        if not other or other not in hosts:
            raise d.DeployRefused("brew-diff needs --other <host id>")
        return d.plan_brew_diff(inv, hosts[other].inventory())
    if kind in ("brew-install", "brew-cleanup"):
        n, text = _profile(cfg, profile, kind)
        dry = h.dry_run(kind, text)
        if kind == "brew-install":
            return d.plan_brew_install(inv, n, text, dry, preview_only=preview_live)
        if preview_live:
            raise d.DeployRefused("cleanup has no live preview")
        return d.plan_brew_cleanup(inv, n, text, dry)
    if kind == "settings":
        n, text = _profile(cfg, profile, kind)
        wanted, shareable = d.parse_settings_profile(text)
        return d.plan_settings(inv, wanted, n, h.zsh_fragments(shareable), preview_only=preview_live)
    return d.plan_themes(inv, h.vault, preview_only=preview_live)


def _write(path: str | None, doc: Any) -> None:
    if path:
        p = Path(path).expanduser()
        p.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=1)


def _show(plan: dict[str, Any]) -> str:
    out = [
        f"plan {plan['kind']} on {plan['host']}  sha256 {plan['sha256'][:16]}"
        + ("  PREVIEW ONLY (live Mac: never applied from here)" if plan.get("preview_only") else "")
    ]
    out += [f"  dry-run: {ln}" for ln in plan.get("dry_run", [])]
    out += [f"  - {i['id']}: {i['prev']!s} -> {i['new']!s}" for i in plan["items"]]
    if not plan.get("preview_only"):
        out.append(f"  phrase: {plan['phrase']}")
    return "\n".join(out)


def run(args: argparse.Namespace) -> tuple[int, str]:
    from ops_core import deploy as d

    try:
        if args.dcmd == "demo-fleet":
            from .deployfix import make_deploy_fleet

            return 0, str(make_deploy_fleet(args.folder, sshush_python=args.sshush_python))
        if args.dcmd not in ("inventory", "plan", "apply", "undo-plan"):
            return 2, "usage: ops-agent deploy {demo-fleet,inventory,plan,apply,undo-plan} ..."
        cfg, hosts = _hosts(args)
        if args.dcmd == "inventory":
            sel = [args.host] if args.host else list(hosts)
            doc = {
                "schema": d.FLEET_SCHEMA,
                "hosts": {k: _one(argparse.Namespace(host=k), hosts).inventory() for k in sel},
            }
            d.load_fleet(doc)
            _write(args.out, doc)
            return 0, json.dumps(doc, separators=(",", ":")) if not args.out else f"wrote {len(sel)} host(s)"
        h = _one(args, hosts)
        if args.dcmd == "plan":
            plan = make_plan(cfg, hosts, h.host, args.kind, args.profile, args.other, args.preview_live)
            _write(args.out, plan)
            return 0, _show(plan)
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        if args.dcmd == "undo-plan":
            rec = h.undo_record(str(plan.get("sha256", "")))
            if rec is None:
                raise d.DeployRefused("no undo record for that plan on this host")
            u = d.plan_undo(plan, rec)
            _write(args.out, u)
            return 0, _show(u)
        if plan.get("host") != h.host:
            raise d.DeployRefused("plan is for another host")
        typed = args.typed if args.typed is not None else os.environ.get("OPS_TYPED", "")
        acks = list(args.ack) + [a for a in os.environ.get("OPS_ACK", "").split(",") if a.strip()]
        res = h.apply(plan, typed, [a.strip() for a in acks], on_line=lambda ln: print(f"  | {ln}", flush=True))
        return (0 if res["status"] == "done" else 1), f"{res['status']}: {len(res['lines'])} line(s); undo record saved"
    except d.DeployRefused as exc:
        return EXIT_REFUSED, f"ops-agent deploy: refused: {exc}"
    except (OSError, ValueError, KeyError) as exc:
        return EXIT_REFUSED, f"ops-agent deploy: refused: {type(exc).__name__}: {str(exc)[:160]}"


def main(argv: list[str] | None = None) -> int:  # pragma: no cover - via ops-agent
    p = argparse.ArgumentParser(prog="ops-agent")
    add_parser(p.add_subparsers(dest="command"))
    code, text = run(p.parse_args(argv))
    print(text, file=sys.stdout if code in (0, 1) else sys.stderr)
    return code
