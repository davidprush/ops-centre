"""``ops-agent`` command line.

``sample [--json]``, ``health [--json]``, ``act --plan <sha256> --step <n>`` (always refuses in 0.1.x), ``read-only``
(the forced command of the restricted ``ops-read`` key: runs only ``sample`` and ``health``), ``act-gate`` (the forced
command of the refuse-only ``ops-act`` key), ``run`` (foreground sampler with a memory-only ring), ``plist`` and
``disable`` (unload this agent's LaunchAgent; apps are not affected). No subcommand opens a listening socket.

0.1.1: ``sample`` serves the sampler's fresh private cache when there is one (no probes), else runs the parallel cold
path; heavy imports (ops_core, importlib.resources, subprocess) are lazy so the hot path stays stdlib-only.

0.2.0 (S12 model broker): ``models [--json]`` (this Mac's ``ops-models/1`` inventory, loopback only),
``models route --model M [--fleet FILE]`` (``pick_backend()``), ``models unload --model M`` (``keep_alive: 0``),
``models pull --model M --size-gb N [--approve TEXT]`` (plan first; pulls only with the exact typed phrase and a
passing size / RAM / swap check) and ``models tunnel-plan --host H`` (the restricted ``ops-models`` ssh command,
printed, not run). The ``ops-read`` key still runs only ``sample`` and ``health``.

0.3.0 (S13): ``relocate {demo-fleet,plan,run,move-back,finalise,merge,status,export}`` runs the relocation engine on a
**dry-run loopback fake fleet only** (real Macs are refused; see ``relocate_cli``). ``act`` still refuses.

0.4.0 (S14): the live ssh / rsync driver (``relocssh.LiveSshDriver``: BatchMode, IdentitiesOnly, ConnectTimeout 3,
pinned known_hosts; pre-move backup + checksum) for ``ops-collector`` only, ``nuzehub-server`` locked until S23,
replica add / remove (``relocate replica-plan`` / ``replica-run``) and the loopback drills ``relocate drill-collector``,
``drill-replica``, ``drill-all`` and ``drill-rollback`` (scratch sshd on 127.0.0.1, fake HOMEs, all removed afterwards).

0.6.0 (S16): ``keys --sshush BIN --sshush-state DIR [--out FILE]`` runs ``sshush keys --json`` read-only (no pty,
stdin closed) and prints / writes the validated, scrubbed ``ops-keys/1`` metadata (``invalid-keys`` otherwise). The
``ops-read`` key still runs only ``sample`` and ``health``.

0.9.0 (S18): ``research local`` (broker route, offline sources, a cited note in Second Brain; preview then the
confirm phrase) and ``research online`` (a Grok Bot request in the drop box after the typed phrase; cap from
``grokbot-status.json``; webhook wake with the Keychain key, never printed).
"""

from __future__ import annotations

import os
import sys


def _bytecode_cache() -> None:
    """For the ``ops-agent`` command only: when the interpreter's standard library ships without bytecode (Homebrew
    3.13 on these Macs), keep compiled modules in the agent's private cache folder (0700, ours) so each short
    ``sample`` run does not recompile argparse, json, tomllib and friends.

    Imports, tests and other apps are untouched."""
    if sys.pycache_prefix is not None or sys.flags.dont_write_bytecode:
        return
    if os.path.basename(sys.argv[0] if sys.argv else "") != "ops-agent":
        return
    if os.path.isdir(os.path.join(os.path.dirname(os.__file__), "__pycache__")):
        return
    base = os.path.expanduser(os.environ.get("OPS_AGENT_CACHE_DIR") or "~/Library/Caches/ops-centre/agent")
    folder = os.path.join(base, "pycache")
    try:
        os.makedirs(base, mode=0o700, exist_ok=True)
        os.makedirs(folder, mode=0o700, exist_ok=True)
        for d in (base, folder):
            st = os.lstat(d)
            if not os.path.isdir(d) or os.path.islink(d) or st.st_uid != os.getuid() or st.st_mode & 0o077:
                return
    except OSError:
        return
    sys.pycache_prefix = folder


_bytecode_cache()

import argparse  # noqa: E402
import json  # noqa: E402
import shlex  # noqa: E402
import time  # noqa: E402
from collections.abc import Sequence  # noqa: E402
from pathlib import Path  # noqa: E402

from . import LABEL, __version__  # noqa: E402

REFUSE_ACT = "ops-agent act-gate: refused. This key runs nothing (Spec 2.1 §14.3); approved steps use 'ops-agent act'."
ALLOWED = {("sample",), ("sample", "--json"), ("health",), ("health", "--json"), ("models", "--json")}
EXIT_REFUSED = 3


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ops-agent", description="Ops Centre agent (read-only, no listening port).")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--config", default=None, help="agent.toml path (default ~/.config/ops-centre/agent.toml)")
    sub = p.add_subparsers(dest="command",
                           metavar="{sample,health,models,keys,relocate,deploy,research,act,run,plist,disable,launchd,local-view,"
                                   "opsact-check}")
    s = sub.add_parser("sample", help="one ops-machine/1 sample")
    s.add_argument("--json", action="store_true")
    h = sub.add_parser("health", help="installed apps' health (2 s limit each)")
    h.add_argument("--json", action="store_true")
    a = sub.add_parser("act", help="ops-act forced command: one step of a typed-approved plan (stdin envelope)")
    a.add_argument("--plan", default=None)
    a.add_argument("--step", default=None)
    r = sub.add_parser("run", help="foreground sampler (memory-only ring); for the LaunchAgent")
    r.add_argument("--interval", type=float, default=5.0)
    r.add_argument("--count", type=int, default=0, help=argparse.SUPPRESS)
    sub.add_parser("plist", help="print the LaunchAgent plist for this install")
    d = sub.add_parser("disable", help="unload this agent's LaunchAgent (apps are unaffected)")
    d.add_argument("--dry-run", action="store_true")
    m = sub.add_parser("models", help="model inventory, routing and model actions (loopback only)")
    m.add_argument("--json", action="store_true")
    ms = m.add_subparsers(dest="mcmd", metavar="{route,unload,pull,tunnel-plan}")
    mr = ms.add_parser("route", help="pick_backend() for a model")
    mr.add_argument("--model", required=True)
    mr.add_argument("--fleet", default=None, help="file of other Macs' ops-models/1 documents")
    mu = ms.add_parser("unload", help="unload a model now (keep_alive: 0)")
    mu.add_argument("--model", required=True)
    mu.add_argument("--url", default=None, help="loopback Ollama URL (default: this Mac's, or a tunnel's)")
    mp = ms.add_parser("pull", help="plan, then pull with a typed approval")
    mp.add_argument("--model", required=True)
    mp.add_argument("--size-gb", type=float, required=True, help="download size shown in the plan")
    mp.add_argument("--approve", default=None, help='the exact phrase "pull <model> on <host>"')
    mt = ms.add_parser("tunnel-plan", help="print the restricted ops-models tunnel command (not run)")
    mt.add_argument("--host", required=True)
    mt.add_argument("--target-port", type=int, default=11434)
    mt.add_argument("--local-port", type=int, default=11501)
    mt.add_argument("--bind", default="127.0.0.1")
    mt.add_argument("--key", default="~/.ssh/ops-models")
    from .relocate_cli import add_parser as _relocate_parser

    _relocate_parser(sub)
    from .deploy_cli import add_parser as _deploy_parser

    _deploy_parser(sub)
    from .research_cli import add_parser as _research_parser

    _research_parser(sub)
    k = sub.add_parser("keys", help="S16: read-only `sshush keys --json` metadata from a scratch SSHush state")
    k.add_argument("--sshush", required=True, help="the sshush executable")
    k.add_argument("--sshush-state", required=True, help="scratch SSHush state folder (the real one is refused)")
    k.add_argument("--sshush-home", default=None, help="scratch HOME for sshush (default: the state's parent)")
    k.add_argument("--out", default=None, help="write the ops-keys/1 record here (atomic, 0600), e.g. keys.json")
    k.add_argument("--allow-real-read", action="store_true",
                   help="S26: allow the real SSHush state for this read-only listing (the collector's keys feed)")
    lv = sub.add_parser("local-view", help="S16.1: offline local view page (own sample, OFFLINE banner, no actions)")
    lv.add_argument("--html", action="store_true", required=True)
    lv.add_argument("--last-seen", default=None, help="ISO time ops-web last answered (Ops.app passes it)")
    lv.add_argument("--theme", choices=("huddy", "github-dark", "slate"), default="huddy")
    oc = sub.add_parser("opsact-check",
                        help="S16.1: read `sshush mesh ops-act --json` from stdin (noop / approve / done)")
    oc.add_argument("--mac", required=True, choices=("airhub", "alphapro", "airclient"))
    oc.add_argument("--command", dest="want", choices=("act", "act-gate"), default="act")
    ld = sub.add_parser("launchd", help="S16.1/S26: the Ops Centre LaunchAgents (write, load, unload, kill, uninstall)")
    ld.add_argument("verb", choices=("write", "load", "unload", "kill", "uninstall", "status"))
    ld.add_argument("--which", choices=("agent", "collector", "both", "web", "all"), default="agent")
    ld.add_argument("--from", dest="from_file", default=None, help="write: plist file to install (collector)")
    ld.add_argument("--dry-run", action="store_true", help="print what would run; change nothing")
    ld.add_argument("--plist-dir", default=None, help=argparse.SUPPRESS)
    ld.add_argument("--label-suffix", default="", help=argparse.SUPPRESS)  # tests: scratch .s161test-xxxx labels
    ld.add_argument("--launchctl", default=None, help=argparse.SUPPRESS)  # tests: a stub launchctl
    la = sub.add_parser("launch", help="S30: open btop or ops for a Mac in a new Ghostty window (HUDdy, ssh)")
    la.add_argument("--mac", required=True, choices=("airhub", "alphapro", "airclient"))
    la.add_argument("--tool", required=True, choices=("btop", "ops"))
    la.add_argument("--theme", choices=("huddy", "slate"), default="huddy")
    la.add_argument("--hostmap", default="~/.config/ops-centre/hostmap.json")
    la.add_argument("--dry-run", action="store_true", help="print the argv; open nothing")
    sub.add_parser("read-only", help=argparse.SUPPRESS)
    sub.add_parser("act-gate", help=argparse.SUPPRESS)
    return p


def _sample(config: str | None) -> str:
    from . import fastpath
    from .config import load_config

    cfg = load_config(config)
    cached = fastpath.cached_sample(cfg.host)
    if cached is not None:  # warm: the sampler's fresh private cache, no probes spawned
        return json.dumps(cached, separators=(",", ":"))
    from .sample import collect

    sample = collect(cfg, persist_slow=True)
    fastpath.store_sample(sample)
    return json.dumps(sample, separators=(",", ":"))


def _health(config: str | None) -> str:
    from .config import load_config
    from .health import collect_json

    return collect_json(load_config(config))


def models_cmd(args: argparse.Namespace) -> tuple[int, str]:
    from . import broker
    from . import models as client
    from .config import load_config

    sub = getattr(args, "mcmd", None)
    if sub == "tunnel-plan":
        from .tunnel import TunnelManager, TunnelRefused, TunnelSpec

        try:
            spec = TunnelSpec(args.host, args.target_port, args.local_port, args.bind)
        except TunnelRefused as exc:
            return EXIT_REFUSED, f"ops-agent models tunnel-plan: refused: {exc}"
        argv = TunnelManager(os.path.expanduser(args.key)).plan(spec)
        return 0, json.dumps({"action": "use-on-this-mac", "host": spec.host, "argv": argv,
                              "url": f"http://127.0.0.1:{spec.local_port}", "idle_close_s": 600}, indent=1)
    cfg = load_config(args.config)
    s = broker.settings()
    doc = broker.inventory(cfg, s)
    if sub == "route":
        return 0, json.dumps(broker.route(args.model, doc, broker.load_fleet(args.fleet), s), indent=1)
    if sub == "unload":
        try:
            return 0, json.dumps(client.unload(args.url or s.ollama_url, args.model))
        except client.NotLoopback as exc:
            return EXIT_REFUSED, f"ops-agent models unload: refused: {exc}"
    if sub == "pull":
        plan = broker.pull_plan(args.model, args.size_gb, doc, s)
        if args.approve is None:
            return 0, json.dumps(plan, indent=1)
        res = client.pull(s.ollama_url, args.model, cfg.host, args.approve, plan["check"])
        return (0 if res["status"] == "pulled" else EXIT_REFUSED if res["status"] == "refused" else 1), json.dumps(res)
    return 0, json.dumps(doc, separators=(",", ":")) if args.json else _models_summary(doc)


def _models_summary(doc: dict[str, object]) -> str:
    o, lm = doc["ollama"], doc["lmstudio"]
    assert isinstance(o, dict) and isinstance(lm, dict)
    names = ", ".join(f"{m['name']}{' (loaded)' if m['loaded'] else ''}" for m in o["models"]) or "no models"
    lms = "\u2014" if lm["state"] == "absent" else str(lm["state"])
    return f"{doc['host']} \u00b7 ollama {o['state']}: {names} \u00b7 lm studio {lms}"


def read_only(original: str | None, config: str | None = None) -> tuple[int, str]:
    """Dispatch ``SSH_ORIGINAL_COMMAND`` for the ``ops-read`` key: only ``sample`` / ``health`` (``--json``)."""
    try:
        words = tuple(shlex.split(original or ""))
    except ValueError:
        words = ()
    if words[:1] == ("ops-agent",):
        words = words[1:]
    if words not in ALLOWED:
        return EXIT_REFUSED, "ops-agent read-only: refused. This key runs only 'sample', 'health' and 'models --json'."
    if words[0] == "models":
        return 0, _models_json(config)
    return 0, _sample(config) if words[0] == "sample" else _health(config)


def _models_json(config: str | None) -> str:
    """S26 (0.13.0): this Mac's ops-models/1 inventory for the collector's models.json feed (read-only, loopback)."""
    from . import broker
    from .config import load_config

    return json.dumps(broker.inventory(load_config(config), broker.settings()), separators=(",", ":"))


def plist_text() -> str:
    from importlib.resources import files

    exe = str(Path(sys.argv[0]).resolve()) if sys.argv and sys.argv[0] else "ops-agent"
    return files("ops_agent").joinpath("data", f"{LABEL}.plist").read_text(encoding="utf-8").replace(
        "__OPS_AGENT__", exe)


def disable(dry_run: bool = False, launchctl: str = "/bin/launchctl") -> tuple[int, str]:
    import subprocess

    target = f"gui/{os.getuid()}/{LABEL}"
    plist = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
    if dry_run:
        return 0, f"would run: {launchctl} bootout {target}; would remove {plist.name}"
    loaded = subprocess.run([launchctl, "print", target], capture_output=True, check=False).returncode == 0
    if loaded:
        subprocess.run([launchctl, "bootout", target], capture_output=True, check=False)
    if plist.exists():
        plist.unlink()
    return 0, f"{LABEL}: {'unloaded' if loaded else 'was not loaded'}; apps are not affected"


def run_loop(config: str | None, interval: float, count: int = 0) -> int:
    from . import fastpath
    from .config import load_config
    from .sample import Ring, collect

    cfg = load_config(config)
    ring = Ring(every=max(1, int(interval)))
    n = 0
    while True:
        sample = collect(cfg, sampler=True)  # tick-delta CPU; slow readings stay in this process's memo
        ring.add(sample)
        fastpath.store_sample(sample)  # atomic, 0600: what ``sample`` serves while it is fresh
        n += 1
        if count and n >= count:
            return 0
        time.sleep(interval)


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    cmd = args.command
    if cmd == "sample":
        print(_sample(args.config) if args.json else _summary(_sample(args.config)))
        return 0
    if cmd == "health":
        print(_health(args.config))
        return 0
    if cmd == "models":
        code, text = models_cmd(args)
        print(text, file=sys.stdout if code == 0 else sys.stderr)
        return code
    if cmd == "relocate":
        from .relocate_cli import run as relocate_run

        code, text = relocate_run(args)
        print(text, file=sys.stdout if code in (0, 1) else sys.stderr)  # 1 = rolled back: still a result
        return code
    if cmd == "deploy":
        from .deploy_cli import run as deploy_run

        code, text = deploy_run(args)
        print(text, file=sys.stdout if code in (0, 1) else sys.stderr)
        return code
    if cmd == "research":
        from .research_cli import run as research_run

        code, text = research_run(args)
        print(text, file=sys.stdout if code == 0 else sys.stderr)
        return code
    if cmd == "keys":
        from ops_core.keys import KeysRefused

        from .keys import SshushCli, collect

        try:
            cli = SshushCli(args.sshush, args.sshush_state, args.sshush_home,
                           allow_real=bool(getattr(args, "allow_real_read", False)))
        except KeysRefused as exc:
            print(f"ops-agent keys: {exc}", file=sys.stderr)
            return EXIT_REFUSED
        doc = collect(cli, Path(args.out).expanduser() if args.out else None)
        print(json.dumps(doc, separators=(",", ":")))
        return 0 if doc.get("state") == "ok" else 1
    if cmd == "local-view":
        from .localview import local_view

        print(local_view(args.config, args.last_seen, args.theme))
        return 0
    if cmd == "launchd":
        return launchd_cmd(args)
    if cmd == "launch":
        import subprocess

        from ops_core.launch import LaunchRefused, launch_argv

        from .config import load_config

        try:
            argv = launch_argv(args.mac, args.tool, args.theme, args.hostmap, local=load_config(args.config).host)
        except LaunchRefused as exc:
            print(f"ops-agent launch: refused: {exc}", file=sys.stderr)
            return EXIT_REFUSED
        print(json.dumps({"argv": argv, "dry_run": bool(args.dry_run)}))
        if not args.dry_run:
            subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        return 0
    if cmd == "opsact-check":
        from .opsactcheck import interpret

        code, line = interpret(sys.stdin.read(1024 * 1024), args.mac, args.want)
        print(line, file=sys.stdout if code in (0, 10) else sys.stderr)
        return code
    if cmd == "act":
        from .act import main_act  # S16.1: one typed-approved plan step, nothing else

        return main_act(args.config)
    if cmd == "act-gate":
        print(REFUSE_ACT, file=sys.stderr)
        return EXIT_REFUSED
    if cmd == "read-only":
        code, text = read_only(os.environ.get("SSH_ORIGINAL_COMMAND"), args.config)
        print(text, file=sys.stdout if code == 0 else sys.stderr)
        return code
    if cmd == "run":
        return run_loop(args.config, args.interval, args.count)
    if cmd == "plist":
        print(plist_text())
        return 0
    if cmd == "disable":
        code, text = disable(args.dry_run)
        print(text)
        return code
    parser().print_help()
    return 0


def launchd_cmd(args: argparse.Namespace) -> int:
    from .launchd import AGENT_LABEL, COLLECTOR_LABEL, WEB_LABEL, Launchctl, agent_plist

    lc = Launchctl(args.plist_dir, dry_run=args.dry_run, **({"launchctl": args.launchctl} if args.launchctl else {}))
    names = {"agent": (AGENT_LABEL,), "collector": (COLLECTOR_LABEL,), "both": (AGENT_LABEL, COLLECTOR_LABEL),
             "web": (WEB_LABEL,), "all": (AGENT_LABEL, COLLECTOR_LABEL, WEB_LABEL)}
    labels = tuple(lb + args.label_suffix for lb in names[args.which])
    try:
        if args.verb == "write":
            for lb in labels:
                if lb.startswith(COLLECTOR_LABEL) or lb.startswith(WEB_LABEL):
                    if not args.from_file:
                        raise ValueError("collector/web: pass --from <plist> (from 'ops-collector plist --real-fleet' "
                                         "or 'ops-web plist --live-config FILE')")
                    text = Path(args.from_file).read_text(encoding="utf-8")
                else:
                    text = Path(args.from_file).read_text(encoding="utf-8") if args.from_file else agent_plist(
                        str(Path(sys.argv[0]).resolve()))
                if args.dry_run:
                    print(f"--- {lc.plist_path(lb).name} (dry run, not written) ---")
                    print(text)
                else:
                    print(f"wrote {lc.write_plist(lb, text).name} (plutil -lint OK)")
            return 0
        if args.verb == "status":
            for lb in labels:
                print(f"{lb}: {'loaded' if lc.loaded(lb) else 'not loaded'}")
            return 0
        if args.verb == "load":
            res = [lc.load(lb) for lb in labels]
        elif args.verb == "unload":
            res = [lc.unload(lb) for lb in labels]
        elif args.verb == "kill":
            res = lc.kill(labels)
        else:
            res = lc.uninstall(labels)
    except ValueError as exc:
        print(f"ops-agent launchd: refused: {exc}", file=sys.stderr)
        return EXIT_REFUSED
    for line in lc.log if args.dry_run else []:
        print(f"would run: {line}")
    for d in res:
        print(f"{d.label}: {d.action} {'ok' if d.ok else 'FAILED'} ({d.detail})")
    return 0 if all(d.ok for d in res) else 1


def _summary(text: str) -> str:
    d = json.loads(text)
    tb = d["network"]["thunderbolt"]["link"]
    return (f"{d['host']} · cpu {d['cpu_pct']}% · ram {d['ram']['used_mb']:.0f}/{d['ram']['total_mb']:.0f} MB · "
            f"swap {d['swap_used_mb']} MB · {'docked' if tb == 'up' else 'undocked'} · ollama {d['models']['ollama']}")


if __name__ == "__main__":
    sys.exit(main())
