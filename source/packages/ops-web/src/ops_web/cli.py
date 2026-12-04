"""``ops-web`` command line.

    ops-web [serve] [--host 127.0.0.1] [--port 8090] [--state-dir DIR] [--hostmap FILE] [--layout FILE]
    ops-web selftest [--state-dir DIR]      # ephemeral loopback port: GET/HEAD 200 (also /models/plan), others 405
    ops-web render [--theme huddy|github-dark|slate] [--state-dir DIR]   # the page HTML on stdout
    ops-web plist                           # LaunchAgent text for net.secondbrain.ops-web (printed, not installed)
    ops-web --version
"""

from __future__ import annotations

import argparse
import http.client
import os
import plistlib
import sys
import threading
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from . import DEFAULT_HOST, DEFAULT_PORT, SOURCE, __version__, render
from .layout import load_layout
from .server import App, NotLoopback, check_host, make_server, serve_in_thread
from .state import DEFAULT_HOSTMAP, StateReader, state_dir

LABEL = "net.secondbrain.ops-web"
MUTATING = ("POST", "PUT", "DELETE", "PATCH", "OPTIONS", "TRACE")


def _common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--state-dir", default=None, help="collector cache folder (default $OPS_STATE_DIR or "
                   "~/Library/Application Support/ops-centre)")
    p.add_argument("--hostmap", default=None, help="ops-hostmap/1 file for card addresses (default "
                   "~/.config/ops-centre/hostmap.json when present)")
    p.add_argument("--layout", default=None, help="ops-web-layout/1 file (default: the shipped layout)")
    p.add_argument("--stale-after", type=float, default=180.0, help="seconds before the cache counts as stale")


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ops-web", description="Read-only Ops Centre fleet page (GET/HEAD only).")
    p.add_argument("--version", action="version", version=SOURCE)
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("serve", help="serve the page (default)")
    s.add_argument("--host", default=os.environ.get("OPS_WEB_HOST", DEFAULT_HOST))
    s.add_argument("--port", type=int, default=int(os.environ.get("OPS_WEB_PORT", DEFAULT_PORT)))
    s.add_argument("--verbose", action="store_true", help="log each request to stderr")
    s.add_argument("--actions-fleet", default=None, help="S15: fake / scratch fleet folder (ops-reloc-fleet/1) the "
                   "GUI actions plan and execute on (Plan -> Approve -> execute, CSRF, loopback); off when not given")
    s.add_argument("--show-dry-run", action="store_true", help="0.13.11: dry-run mode (list the fake-* stand-ins) "
                   "with an actions fleet that comes from --live-config; --actions-fleet given here turns it on too")
    s.add_argument("--keys-clipboard-dir", default=None, help=argparse.SUPPRESS)  # tests: a scratch clipboard stand-in
    s.add_argument("--keys-sshush", default=None, help="S16: the sshush executable the Keys card hands key changes to "
                   "(its own preview and typed approval); key actions are off when not given")
    s.add_argument("--keys-state", default=None, help="S16: scratch SSHush state folder (the real one is refused)")
    s.add_argument("--keys-real", action="store_true", help="S29: allow the real SSHush state for the Keys card (every "
                   "change still opens SSHush's own preview and typed phrase)")
    s.add_argument("--actions-real-fleet", action="store_true", help="S29: plans and paste blocks for the three live "
                   "Macs in the actions fleet; live execute stays refused (run the plan's paste block)")
    s.add_argument("--keys-home", default=None, help="S16: scratch HOME for sshush (default: the state's parent)")
    s.add_argument("--deploy-fleet", default=None, help="S17: scratch deploy-fleet.json (stub brew/defaults/killall in "
                   "scratch HOMEs) the Deploy card plans and applies on; off when not given")
    s.add_argument("--research-config", default=None, help="S18: research.json (exchange root, status file, vault, "
                   "model URL, webhook) for Research-card jobs; read-only card when not given")
    s.add_argument("--grokbot-config", default=None, help="S19: grokbot.json (exchange root, status file, webhook, "
                   "Keychain service, download folder) for the Grok Bot window's actions; window off when not given")
    s.add_argument("--models-agent", default=None, help="S28: the ops-agent executable for Pull / Unload on this Mac "
                   "(typed phrase, swap guard on pulls); off when not given")
    s.add_argument("--launch-agent", default=None, help="0.13.1: the ops-agent executable for the card btop / ops "
                   "launchers (this Mac only, typed phrase); off when not given")
    s.add_argument("--mirror-source", default=None, help="0.13.1: http://127.0.0.1:PORT of AirHub's ops-web; its "
                   "collector cache is mirrored (read-only, every ~20 s) into the state folder")
    s.add_argument("--live-config", default=None, help="S26: ops-web-live/1 JSON naming the live backends (the "
                   "LaunchAgent passes ~/.config/ops-centre/ops-web-live.json); flags given here win")
    _common(s)
    t = sub.add_parser("selftest", help="check read-only behaviour on an ephemeral loopback port")
    _common(t)
    r = sub.add_parser("render", help="print the page HTML")
    r.add_argument("--theme", choices=render.THEME_IDS, default="huddy")
    _common(r)
    pl = sub.add_parser("plist", help="print a LaunchAgent plist for ops-web (not installed)")
    pl.add_argument("--live-config", default=None, help="S26: pass this ops-web-live/1 file to serve")
    pl.add_argument("--exe", default=None, help="S26: the ops-web executable (default: this Python -m ops_web)")
    pl.add_argument("--port", type=int, default=DEFAULT_PORT, help="S26: loopback port (AirHub 8090; AlphaPro / "
                    "AirClient 8091 so the S9 route to AirHub keeps 8090)")
    return p


LIVE_KEYS = ("actions_fleet", "keys_sshush", "keys_state", "keys_home", "deploy_fleet", "research_config",
             "grokbot_config", "state_dir", "hostmap", "models_agent", "launch_agent")


LIVE_URLS = ("mirror_source", "mirror_ssh")  # 0.13.1: loopback URL only; 0.13.2: mirror_ssh (AirHub over ssh)

LIVE_FLAGS = ("keys_real", "actions_real_fleet")  # S29: opt-ins (true / false only)


def apply_live_config(ns: argparse.Namespace) -> None:
    """S26: fill unset backend flags from an ``ops-web-live/1`` file. Unknown keys, a wrong schema or a host/port
    key are refused: the listening address stays 127.0.0.1 from the flags/environment only."""
    import json

    if getattr(ns, "actions_fleet_from_flag", None) is None:  # 0.13.11: before the file fills actions_fleet
        ns.actions_fleet_from_flag = bool(getattr(ns, "actions_fleet", None))
    path = getattr(ns, "live_config", None)
    if not path:
        return
    p = Path(path).expanduser()
    if not p.is_file():
        raise SystemExit(f"ops-web: live config {p.name} not found")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise SystemExit(f"ops-web: live config {p.name} is not JSON") from exc
    if not isinstance(data, dict) or data.get("schema") != "ops-web-live/1":
        raise SystemExit("ops-web: live config needs schema ops-web-live/1")
    extra = sorted(set(data) - set(LIVE_KEYS) - set(LIVE_FLAGS) - set(LIVE_URLS) - {"schema", "note"})
    if extra:
        raise SystemExit(f"ops-web: live config: unknown key(s) {', '.join(extra)}")
    for key in LIVE_FLAGS:
        if key in data:
            if data[key] not in (True, False):
                raise SystemExit(f"ops-web: live config: {key} must be true or false")
            if data[key]:
                setattr(ns, key, True)
    url = data.get("mirror_source")
    if url not in (None, ""):
        from .mirror import check_source

        try:
            url = check_source(url)
        except ValueError as exc:
            raise SystemExit(f"ops-web: live config: {exc}") from exc
        if not getattr(ns, "mirror_source", None):
            ns.mirror_source = url
    spec = data.get("mirror_ssh")
    if spec not in (None, "", {}):
        from .mirror import check_ssh

        if url not in (None, ""):
            raise SystemExit("ops-web: live config: use mirror_ssh or mirror_source, not both")
        try:
            ns.mirror_ssh = check_ssh(spec)
        except ValueError as exc:
            raise SystemExit(f"ops-web: live config: {exc}") from exc
    for key in LIVE_KEYS:
        value = data.get(key)
        if value in (None, ""):
            continue
        if not isinstance(value, str):
            raise SystemExit(f"ops-web: live config: {key} must be a path string")
        if getattr(ns, key, None) in (None, ""):
            setattr(ns, key, str(Path(value).expanduser()))


def base_parts(ns: argparse.Namespace) -> tuple[StateReader, Any]:
    hostmap = Path(ns.hostmap).expanduser() if ns.hostmap else Path(DEFAULT_HOSTMAP).expanduser()
    reader = StateReader(state_dir(ns.state_dir), hostmap if hostmap.is_file() else None, ns.stale_after)
    return reader, load_layout(ns.layout)


BACKEND_ATTRS = ("actions", "keys", "deploy", "research", "grokbot", "models_actions", "launch_actions")


def dry_run_mode(ns: argparse.Namespace) -> bool:
    """0.13.11: dry-run mode (the fake-* stand-ins listed in Computer actions) is on when ``--actions-fleet`` is given
    on the command line, or with ``--show-dry-run``. A fleet named only by the installed ``--live-config`` file (the
    Ops.app setup on David's Macs) keeps the stand-ins hidden."""
    return bool(getattr(ns, "show_dry_run", False) or getattr(ns, "actions_fleet_from_flag", True))


def build_backends(ns: argparse.Namespace) -> dict[str, Any]:
    """The slow part (each backend probes its tool once): 0.13.1 runs it after the socket is listening."""
    actions = None
    if getattr(ns, "actions_fleet", None):
        from .actions import ActionsBackend

        actions = ActionsBackend(Path(ns.actions_fleet).expanduser(),
                                 real_fleet=bool(getattr(ns, "actions_real_fleet", False)))
        actions.show_dry = dry_run_mode(ns)
    keys = None
    if getattr(ns, "keys_sshush", None):
        from .keys_card import KeysBackend

        if not getattr(ns, "keys_state", None):
            raise SystemExit("ops-web: --keys-sshush needs --keys-state (an SSHush state folder)")
        from .actions import ActionError

        try:
            keys = KeysBackend(ns.keys_sshush, ns.keys_state, ns.keys_home,
                               clipboard_dir=getattr(ns, "keys_clipboard_dir", None),
                               allow_real=bool(getattr(ns, "keys_real", False)))
        except ActionError as exc:
            raise SystemExit(f"ops-web: {exc}") from exc
        keys.refresh()
    deploy = None
    if getattr(ns, "deploy_fleet", None):
        from .actions import ActionError as DeployError
        from .deploy_card import DeployBackend

        try:
            deploy = DeployBackend(Path(ns.deploy_fleet).expanduser())
        except DeployError as exc:
            raise SystemExit(f"ops-web: {exc}") from exc
        deploy.refresh()
    research = None
    if getattr(ns, "research_config", None):
        from .actions import ActionError as ResearchError
        from .research_card import ResearchBackend

        try:
            research = ResearchBackend(Path(ns.research_config).expanduser())
        except ResearchError as exc:
            raise SystemExit(f"ops-web: {exc}") from exc
    grokbot = None
    if getattr(ns, "grokbot_config", None):
        from .actions import ActionError as GrokbotError
        from .grokbot import GrokbotBackend

        try:
            grokbot = GrokbotBackend(Path(ns.grokbot_config).expanduser())
        except GrokbotError as exc:
            raise SystemExit(f"ops-web: {exc}") from exc
    models_actions = None
    if getattr(ns, "models_agent", None):
        from .actions import ActionError as ModelsError
        from .models_actions import ModelsBackend

        try:
            models_actions = ModelsBackend(str(Path(ns.models_agent).expanduser()))
        except ModelsError as exc:
            raise SystemExit(f"ops-web: {exc}") from exc
    launch_actions = None
    if getattr(ns, "launch_agent", None):
        from .actions import ActionError as LaunchError
        from .launch_actions import LaunchBackend

        try:
            launch_actions = LaunchBackend(str(Path(ns.launch_agent).expanduser()),
                                           host=str(getattr(models_actions, "host", "") or ""))
        except LaunchError as exc:
            raise SystemExit(f"ops-web: {exc}") from exc
    return {"actions": actions, "keys": keys, "deploy": deploy, "research": research, "grokbot": grokbot,
            "models_actions": models_actions, "launch_actions": launch_actions}


def build_app(ns: argparse.Namespace) -> App:
    apply_live_config(ns)
    reader, layout = base_parts(ns)
    return App(reader, layout, **build_backends(ns))


def wants_live(ns: argparse.Namespace) -> bool:
    keys = ("actions_fleet", "keys_sshush", "deploy_fleet", "research_config", "grokbot_config", "models_agent",
            "launch_agent", "mirror_source", "mirror_ssh")
    return bool(getattr(ns, "live_config", None) or any(getattr(ns, k, None) for k in keys))


def finish_live(app: App, ns: argparse.Namespace, args: list[str]) -> None:
    """Prepare the live backends after the socket is up, then say which are on (never leaves ops-web stuck)."""
    t0 = time.monotonic()
    parts: dict[str, Any] = {}
    try:
        parts = build_backends(ns)
    except BaseException as exc:  # noqa: BLE001 - a bad backend must leave the read-only page up
        print(f"ops-web: live config: {exc}; serving read-only (live backends off) until it is fixed",
              file=sys.stderr, flush=True)
        try:
            ns2 = parser().parse_args(args)
            ns2.live_config = None
            parts = build_backends(ns2)
        except BaseException:  # noqa: BLE001
            parts = {}
    for k in BACKEND_ATTRS:
        setattr(app, k, parts.get(k))
    app.starting = False
    on = live_parts(app)
    print(f"ops-web {__version__}: live parts ready after {time.monotonic() - t0:.1f} s: "
          f"{', '.join(on) if on else 'none (all backends off)'} (loopback only; every change needs its own preview "
          "and typed phrase)", flush=True)


def live_parts(app: App) -> list[str]:
    """0.13.1: the live parts that are really on (what the startup line and the LaunchAgent log report)."""
    parts: list[str] = []
    if app.actions is not None:
        parts.append("computer actions (plan + paste block; live execute waits for S31)"
                     if getattr(app.actions, "real_fleet", False) else "actions (demo fleet)")
    if getattr(app, "mirror", None) is not None:
        parts.append("mirror of AirHub's cache over ssh (read-only)" if getattr(app.mirror, "ssh", None) is not None
                     else "mirror of AirHub's cache (read-only)")
    if app.keys is not None:
        parts.append("keys (real SSHush state)" if getattr(app.keys, "real", False) else "keys (fixture state)")
    if app.deploy is not None:
        parts.append("deploy")
    if app.models_actions is not None:
        parts.append("models")
    if app.launch_actions is not None:
        parts.append("launchers")
    if app.research is not None:
        parts.append("research")
    if app.grokbot is not None:
        parts.append("grokbot window")
    return parts


def reader_state(app: App) -> Path:
    return Path(app.reader.state)


def startup_line(app: App, host: str, port: int) -> str:
    parts = live_parts(app)
    if not parts:
        return f"ops-web {__version__}: read-only, listening on http://{host}:{port}/ (GET/HEAD only; Ctrl-C stops)"
    return (f"ops-web {__version__}: listening on http://{host}:{port}/ (loopback only; live: {', '.join(parts)}; "
            "every change needs its own preview and typed phrase; Ctrl-C stops)")


def selftest(app: App) -> int:
    srv, _ = serve_in_thread(app, DEFAULT_HOST, 0)
    port = int(srv.server_address[1])
    passed = failed = 0

    def check(name: str, ok: bool) -> None:
        nonlocal passed, failed
        print(("PASS  " if ok else "FAIL  ") + name)
        passed, failed = passed + ok, failed + (not ok)

    try:
        for method, path, want in [("GET", "/", 200), ("HEAD", "/", 200), ("GET", "/partial", 200),
                                   ("GET", "/api/state", 200), ("GET", "/static/ops.css", 200),
                                   ("GET", "/healthz", 200), ("GET", "/models/plan?plan=pull", 200)] + [
                                   (m, "/", 405) for m in MUTATING] + [("POST", "/api/state", 405),
                                   ("DELETE", "/partial", 405), ("POST", "/models/plan", 405)]:
            conn = http.client.HTTPConnection(DEFAULT_HOST, port, timeout=5)
            conn.request(method, path, body=b"x" if method in ("POST", "PUT", "PATCH") else None)
            resp = conn.getresponse()
            body = resp.read()
            ok = resp.status == want
            if want == 405:
                ok = ok and resp.getheader("Allow") == "GET, HEAD"
            if method == "HEAD":
                ok = ok and body == b""
            check(f"{method} {path} -> {resp.status} (want {want})", ok)
            conn.close()
    finally:
        srv.shutdown()
        srv.server_close()
    print(f"selftest: {passed} passed, {failed} failed ({SOURCE}, loopback port closed)")
    return 0 if failed == 0 else 1


def plist_text(live_config: str | None = None, exe: str | None = None, port: int = DEFAULT_PORT) -> str:
    logs = str(Path("~/Library/Logs/ops-centre/ops-web.log").expanduser())
    argv = [exe, "serve"] if exe else [sys.executable, "-m", "ops_web", "serve"]
    if not 1024 <= int(port) <= 65535:
        raise SystemExit("ops-web plist: port must be 1024-65535")
    argv += ["--host", DEFAULT_HOST, "--port", str(int(port))]
    if live_config:
        argv += ["--live-config", str(Path(live_config).expanduser())]
    data = {"Label": LABEL, "ProgramArguments": argv, "RunAtLoad": True,
            "KeepAlive": True, "ProcessType": "Background", "StandardOutPath": logs, "StandardErrorPath": logs,
            "EnvironmentVariables": {"OPS_WEB_HOST": DEFAULT_HOST, "OPS_WEB_PORT": str(int(port))}}
    return plistlib.dumps(data).decode("utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in ("serve", "selftest", "render", "plist", "--version", "-h", "--help"):
        args = ["serve", *args]
    ns = parser().parse_args(args)
    cmd = str(ns.cmd)
    if cmd == "plist":
        sys.stdout.write(plist_text(getattr(ns, "live_config", None), getattr(ns, "exe", None),
                                    getattr(ns, "port", DEFAULT_PORT)))
        return 0
    lazy = False
    if cmd == "serve":
        print(f"ops-web {__version__}: starting (reading the live config)", flush=True)
        try:
            apply_live_config(ns)
        except SystemExit as exc:
            print(f"ops-web: live config: {exc}; serving read-only (live backends off) until it is fixed",
                  file=sys.stderr, flush=True)
            ns = parser().parse_args(args)
            ns.live_config = None
        lazy = wants_live(ns)
    if lazy:
        reader, layout = base_parts(ns)
        app = App(reader, layout)
        app.starting = True  # 0.13.1: /healthz answers at once; the live backends are prepared in the background
    else:
        try:
            app = build_app(ns)
        except SystemExit as exc:
            if not getattr(ns, "live_config", None):
                raise
            print(f"ops-web: live config: {exc}; serving read-only (live backends off) until it is fixed",
                  file=sys.stderr, flush=True)
            ns = parser().parse_args(args)
            ns.live_config = None
            app = build_app(ns)
    if cmd == "selftest":
        return selftest(app)
    if cmd == "render":
        sys.stdout.write(render.page(app.view(), ns.theme))
        return 0
    try:
        check_host(ns.host)
        srv = make_server(app, ns.host, ns.port, quiet=not ns.verbose)
    except NotLoopback as exc:
        print(f"ops-web: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"ops-web: cannot listen on {ns.host}:{ns.port}: {exc.strerror or exc}", file=sys.stderr)
        return 1
    host, port = str(srv.server_address[0]), int(srv.server_address[1])
    if getattr(ns, "mirror_ssh", None):
        from .mirror import Mirror, SshSource

        dest = reader_state(app)
        app.mirror = Mirror("ssh", dest, ssh=SshSource(ns.mirror_ssh, dest))
        app.mirror.start()
    elif getattr(ns, "mirror_source", None):
        from .mirror import Mirror

        app.mirror = Mirror(str(ns.mirror_source), reader_state(app))
        app.mirror.start()
    if lazy:
        print(f"ops-web {__version__}: listening on http://{host}:{port}/ (loopback only; the live parts are being "
              "prepared and stay off until the ready message follows)", flush=True)
        threading.Thread(target=finish_live, args=(app, ns, args), daemon=True).start()
    else:
        print(startup_line(app, host, port), flush=True)
    try:
        srv.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0
