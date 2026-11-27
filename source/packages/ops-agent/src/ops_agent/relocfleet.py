"""The S13 dry-run fake fleet: isolated fake HOMEs on this Mac, reached over loopback only (Spec 2.1 §5.8, §13 item 5).

A fleet folder holds ``fleet.json`` (``ops-reloc-fleet/1``), ``roles/*.toml`` (``ops-role/1``), one fake HOME per host
under ``hosts/`` and the relocation journal under ``journal/`` (0700; journal and results 0600). Services are state
files, sync is the system ``rsync`` (``--files-from`` the secret-filtered list, plus the secret patterns as
``--exclude``), the smoke check is a real HTTP ``GET`` on ``127.0.0.1``. Fault injection (``fail``, ``timeout``,
``link-drop``, ``link-blip``, ``not-ready``) exists only here, for the dry-run tests and demos.

Every host must be ``fake-<name>`` on a loopback address: ``ops_core.relocate`` refuses anything else.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import tomllib
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from ops_core.relocate import HostView, StepFailed
from ops_core.role import parse_role

FLEET_SCHEMA = "ops-reloc-fleet/1"
FAULT_MODES: tuple[str, ...] = ("fail", "timeout", "link-drop", "link-blip", "not-ready")


@dataclass
class Fault:
    step: int
    mode: str
    sleep_s: float = 0.5
    role: str | None = None


def _atomic_json(path: Path, data: Any, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=1, sort_keys=True)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


class FakeFleet:
    """``ops_core.relocate.Driver`` over a fake fleet folder. ``dry_run`` is always ``True``."""

    dry_run = True

    def __init__(self, root: str | Path, rsync: str | None = None, fault: Fault | None = None) -> None:
        self.root = Path(root).resolve()
        self.rsync = rsync if rsync is not None else (shutil.which("rsync") or "")
        self.fault = fault
        self.fault_target = ""
        self.on_hook: Callable[[str, int, str], None] | None = None
        self._lock = threading.Lock()
        data = json.loads((self.root / "fleet.json").read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("schema") != FLEET_SCHEMA or data.get("dry_run") is not True:
            raise ValueError("not an ops-reloc-fleet/1 dry-run fleet folder")

    # ---- fleet.json ----
    @property
    def journal_dir(self) -> Path:
        return self.root / "journal"

    def _load(self) -> dict[str, Any]:
        data: dict[str, Any] = json.loads((self.root / "fleet.json").read_text(encoding="utf-8"))
        return data

    def _save(self, data: dict[str, Any]) -> None:
        _atomic_json(self.root / "fleet.json", data, 0o644)

    def _edit(self, fn: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            d = self._load()
            fn(d)
            self._save(d)

    def hosts(self) -> Mapping[str, HostView]:
        out = {}
        for name, h in self._load()["hosts"].items():
            ws = h.get("work_ssd")
            out[name] = HostView(name, str(h.get("address") or ""), str(h.get("status") or "active"),
                                 h.get("stands_in_for"), self.root / "hosts" / name,
                                 (self.root / ws) if isinstance(ws, str) else None)
        return out

    def role(self, role_id: str) -> dict[str, Any]:
        r = self._load()["roles"].get(role_id)
        if not isinstance(r, dict):
            from ops_core.relocate import RelocationRefused

            raise RelocationRefused(f"unknown role {role_id}")
        return parse_role(tomllib.loads((self.root / r["file"]).read_text(encoding="utf-8")))

    def app(self, app_id: str) -> dict[str, Any]:
        a = self._load()["apps"].get(app_id)
        return a if isinstance(a, dict) else {}

    def port(self, role_id: str) -> int | None:
        p = (self._load()["roles"].get(role_id) or {}).get("port")
        return int(p) if isinstance(p, int) else None

    def placement(self, role_id: str) -> str | None:
        p = self._load()["placements"].get(role_id)
        return str(p) if p else None

    def set_placement(self, role_id: str, host: str) -> None:
        self._edit(lambda d: d["placements"].__setitem__(role_id, host))

    def data_path(self, role_id: str, host: str, rel: str) -> Path:
        roots = (self._load()["roles"].get(role_id) or {}).get("data_roots") or {}
        base = roots.get(host)
        root = (self.root / base) if isinstance(base, str) else self.root / "hosts" / host
        return root / rel

    def facts(self, host: str) -> dict[str, Any]:
        f = self._load()["hosts"][host].get("facts")
        return f if isinstance(f, dict) else {}

    def set_fact(self, host: str, key: str, value: Any) -> None:
        self._edit(lambda d: d["hosts"][host].setdefault("facts", {}).__setitem__(key, value))

    def set_host(self, host: str, key: str, value: Any) -> None:
        self._edit(lambda d: d["hosts"][host].__setitem__(key, value))

    def reachable(self, host: str) -> bool:
        return bool(self._load()["hosts"][host].get("link", "up") == "up")

    def set_link(self, host: str, up: bool) -> None:
        self.set_host(host, "link", "up" if up else "down")

    # ---- sync (system rsync, loopback-local paths only) ----
    def _rsync(self, src: Path, files: Sequence[str], dst: Path, excludes: Sequence[str], dry: bool) -> list[str]:
        if not files:
            return []
        if not self.rsync:
            lines = []
            for rel in files:
                lines.append(f">f+++++++ {rel}")
                if not dry:
                    (dst / rel).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src / rel, dst / rel)
            return lines
        tmp = self.root / ".tmp"
        tmp.mkdir(mode=0o700, exist_ok=True)
        fd, lst = tempfile.mkstemp(dir=tmp, prefix="files-", suffix=".txt")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write("".join(f"{f}\n" for f in files))
            argv = [self.rsync, "-a", "-i", f"--files-from={lst}"] + (["-n"] if dry else [])
            argv += [f"--exclude={p}" for p in excludes] + [f"{src}/", f"{dst}/"]
            r = subprocess.run(argv, capture_output=True, text=True, timeout=120, check=False)
        finally:
            Path(lst).unlink(missing_ok=True)
        if r.returncode != 0:
            raise StepFailed(f"rsync exit {r.returncode}")
        return [ln for ln in r.stdout.splitlines() if ln.strip()]

    def itemize(self, src: Path, files: Sequence[str], dst: Path, excludes: Sequence[str]) -> list[str]:
        empty = self.root / ".tmp" / "itemize-empty"  # always empty: the itemize list depends on the source only
        empty.mkdir(parents=True, exist_ok=True)
        return self._rsync(src, files, empty, excludes, dry=True)

    def sync(self, src: Path, files: Sequence[str], dst: Path, excludes: Sequence[str]) -> list[str]:
        dst.mkdir(parents=True, exist_ok=True)
        return self._rsync(src, files, dst, excludes, dry=False)

    # ---- services ----
    def _svc(self, host: str, role_id: str) -> Path:
        return self.root / "hosts" / host / ".ops-fake" / "services" / role_id

    def service_state(self, host: str, role_id: str) -> str:
        p = self._svc(host, role_id)
        return p.read_text(encoding="utf-8").strip() if p.is_file() else "down"

    def _set_svc(self, host: str, role_id: str, state: str) -> None:
        if not self.reachable(host):
            raise StepFailed(f"{host} unreachable")
        p = self._svc(host, role_id)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(state + "\n", encoding="utf-8")

    def service_stop(self, host: str, role_id: str) -> None:
        self._set_svc(host, role_id, "down")

    def service_start(self, host: str, role_id: str) -> None:
        self._set_svc(host, role_id, "up")

    def ready(self, host: str, role_id: str) -> str:
        if self.fault and self.fault.mode == "not-ready" and self.fault.role in (None, role_id):
            return "starting"
        if self.service_state(host, role_id) != "up":
            return "down"
        role = self.role(role_id)
        paths = [str(p).removeprefix("~/") for p in (role.get("data") or {}).get("paths") or []]
        return "ok" if all(self.data_path(role_id, host, p).is_dir() for p in paths) else "starting"

    def smoke(self, host: str, role_id: str) -> bool:
        """A real loopback HTTP 200 from a throwaway server that answers for the role on ``host``."""
        fleet = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                ok = self.path == "/health" and fleet.ready(host, role_id) == "ok"
                body = b'{"status":"ok"}' if ok else b'{"status":"down"}'
                self.send_response(200 if ok else 503)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        t.start()
        try:
            url = f"http://127.0.0.1:{srv.server_address[1]}/health"
            with urllib.request.urlopen(url, timeout=3) as r:  # noqa: S310 - loopback only
                return bool(r.status == 200)
        except OSError:
            return False
        finally:
            srv.shutdown()
            srv.server_close()

    # ---- client switch / serve handoff ----
    def serve_owner(self, port: int) -> str | None:
        o = self._load().get("serve", {}).get(str(port))
        return str(o) if o else None

    def serve_move(self, role_id: str, port: int, from_host: str, to_host: str) -> None:
        if not self.reachable(to_host) or not self.reachable(from_host):
            raise StepFailed("serve handoff needs both hosts reachable")

        def fn(d: dict[str, Any]) -> None:
            serve = d.setdefault("serve", {})
            if serve.get(str(port)) not in (None, from_host):
                raise StepFailed(f"port {port} is served by another host")
            serve[str(port)] = to_host
            d.setdefault("handoffs", []).append({"role": role_id, "port": port, "from": from_host, "to": to_host})
        self._edit(fn)

    # ---- fault injection (dry-run tests and demos only) ----
    def hook(self, event: str, step: int, role_id: str) -> None:
        if self.on_hook:
            self.on_hook(event, step, role_id)
        f = self.fault
        if f is None or (f.role is not None and f.role != role_id):
            return
        if event == "before" and step == f.step and f.mode in ("link-drop", "link-blip"):
            self.set_link(self.fault_target, False)
        elif event == "after" and step == f.step and f.mode == "fail":
            raise StepFailed(f"injected failure at step {step}")
        elif event == "after" and step == f.step and f.mode == "timeout":
            time.sleep(f.sleep_s)
        elif event == "rollback" and f.mode == "link-blip":
            self.set_link(self.fault_target, True)

    def inject(self, step: int, mode: str, target: str = "", sleep_s: float = 0.5, role: str | None = None) -> None:
        """Arm one fault for the next move (dry-run only). Link faults need the target host."""
        if mode not in FAULT_MODES or step not in range(1, 8):
            raise ValueError(f"fault must be one of {FAULT_MODES} at a step 1-7")
        if mode.startswith("link") and not target:
            raise ValueError("link faults need the target host")
        self.fault = Fault(step, mode, sleep_s, role)
        self.fault_target = target


# ---- building fleets (tests and the demo) --------------------------------------------------------------------------
ROLE_TOML = """schema = "ops-role/1"
id = "{id}"
app = "{app}"
class = "{cls}"
allowed_hosts = ["airhub", "alphapro", "airclient"]

[requires]
app_installed = true
ollama = {ollama}
disk_free_gb = 1
ram_free_gb = 2
manual_permissions = ["full-disk-access:node"]
secrets_present = ["{app}-keys"]

[data]
paths = ["~/Sites/{id}"]
exclude = [".env", ".env.*", "*.key", "*.pem", ".ssh/"]
max_gb = 1

[service]
stop = ["launchctl", "bootout", "gui/$UID/net.example.{id}"]
start = ["launchctl", "bootstrap", "gui/$UID", "~/Library/LaunchAgents/net.example.{id}.plist"]
ready = ["{app}", "health", "--json"]
ready_timeout_s = {ready}

[clients]
switch = ["launcher:{id}", "tailscale-serve:{port}", "tui-setting:server_host"]
"""


def _facts(apps: Mapping[str, str]) -> dict[str, Any]:
    return {"apps": dict(apps), "ollama": "up", "lmstudio": "absent", "disk_free_gb": 200, "ram_free_gb": 12,
            "swap_used_mb": 0.0, "permissions": ["full-disk-access:node"],
            "secrets": [f"{a}-keys" for a in apps], "ports_in_use": []}


def make_fleet(root: str | Path, ready_timeout_s: float = 5.0, files: int = 6,
               planted: Mapping[str, str] | None = None) -> FakeFleet:
    """A fresh fake fleet: four fake hosts (fake-mediaserver observe-only), two service roles on fake-airhub
    (``notes-server`` port 18080, ``feed-server`` 18081), one pinned role, demo data and, if given, planted secret
    files (name -> content) inside each service role's data folder."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    apps = {"sample-notes": "1.4.0", "sample-feed": "2.1.0", "sample-chat": "0.6.2", "sample-wiki": "0.9.0"}
    hosts = {
        "fake-airhub": {"stands_in_for": "airhub", "address": "127.0.0.1", "status": "active", "link": "up",
                        "facts": _facts(apps)},
        "fake-alphapro": {"stands_in_for": "alphapro", "address": "127.0.0.1", "status": "active", "link": "up",
                          "facts": _facts(apps)},
        "fake-airclient": {"stands_in_for": "airclient", "address": "127.0.0.1", "status": "active", "link": "up",
                           "facts": _facts(apps)},
        "fake-mediaserver": {"stands_in_for": "mediaserver", "address": "127.0.0.1", "status": "observe-only",
                             "link": "up", "facts": _facts(apps)},
    }
    roles = {"notes-server": {"file": "roles/notes-server.toml", "port": 18080},
             "feed-server": {"file": "roles/feed-server.toml", "port": 18081},
             "chat-server": {"file": "roles/chat-server.toml", "port": 18083},
             "wiki-library": {"file": "roles/wiki-library.toml", "port": None}}
    (root / "roles").mkdir(exist_ok=True)
    for rid, app, cls, port in (("notes-server", "sample-notes", "service", 18080),
                                ("feed-server", "sample-feed", "service", 18081),
                                ("chat-server", "sample-chat", "service", 18083),
                                ("wiki-library", "sample-wiki", "pinned-policy", 18082)):
        (root / "roles" / f"{rid}.toml").write_text(
            ROLE_TOML.format(id=rid, app=app, cls=cls, ollama="true" if rid == "notes-server" else "false",
                             ready=ready_timeout_s, port=port), encoding="utf-8")
    fleet = {"schema": FLEET_SCHEMA, "dry_run": True, "note": "S13 fake fleet: loopback only, never a real Mac",
             "hosts": hosts, "apps": {a: {"version": v, "uses_work_ssd": False} for a, v in apps.items()},
             "roles": roles, "placements": {r: "fake-airhub" for r in roles},
             "serve": {"18080": "fake-airhub", "18081": "fake-airhub", "18083": "fake-airhub"}, "handoffs": []}
    _atomic_json(root / "fleet.json", fleet, 0o644)
    for h in hosts:
        (root / "hosts" / h).mkdir(parents=True, exist_ok=True)
    home = root / "hosts" / "fake-airhub"
    for rid in roles:
        d = home / "Sites" / rid
        (d / "data" / "sub").mkdir(parents=True, exist_ok=True)
        for i in range(files):
            (d / "data" / f"note-{i:02d}.md").write_text(f"# {rid} note {i}\n" + "lorem ipsum " * (20 + i),
                                                         encoding="utf-8")
        (d / "data" / "sub" / "index.json").write_text(json.dumps({"role": rid, "items": files}), encoding="utf-8")
        (d / "config.toml").write_text(f'name = "{rid}"\nport = 18080\n', encoding="utf-8")
        for name, content in (planted or {}).items():
            p = d / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
        svc = home / ".ops-fake" / "services" / rid
        svc.parent.mkdir(parents=True, exist_ok=True)
        svc.write_text("up\n", encoding="utf-8")
    return FakeFleet(root)
