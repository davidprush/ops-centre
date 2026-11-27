"""S14 drills over **real** scratch ``sshd`` + ``rsync`` on 127.0.0.1 (Spec 2.1 §13 items 4-5, §14).

``start_fleet(root)`` builds a live fleet folder on this Mac: one user-level ``sshd`` per fake host (``fake-airhub``,
``fake-alphapro``), each bound to 127.0.0.1 on its own free port with its own host key, a pinned ``known_hosts`` and
one ``ops-act`` client key (``IdentitiesOnly``); each host has an isolated fake HOME with the ``opsvc`` helper, a real
``ops-collector`` instance (process backend, state under ``~/ops-data/ops-collector``), a ``wikipedia-replica`` data
folder and planted secret-pattern files. ``stop_fleet(root)`` stops every service and ``sshd`` it started and deletes
the folder.

* ``drill_collector``: plan + typed approval -> the eight live steps (pre-move backup before the stop) ->
  ``fake-alphapro`` serves the collector -> **Move back** -> ``fake-airhub`` is live again; downtime is measured in ms
  both ways and the journal (mode 0600) is checked for the whole round trip.
* ``drill_replica``: add a ``wikipedia-replica`` copy on ``fake-alphapro`` (checksum verify, secret exclusion,
  ``fleet.json`` replica record) and remove it with ``APPROVE REMOVE REPLICA ...``; the primary must be identical
  before and after.

Nothing here contacts another Mac: every host name is ``fake-*`` and every address is 127.0.0.1.
"""

from __future__ import annotations

import getpass
import json
import os
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Callable, Mapping
from importlib.metadata import version
from importlib.resources import files
from pathlib import Path
from typing import Any

from .relocfleet import FLEET_SCHEMA
from .relocssh import LiveSshDriver

SSHD = "/usr/sbin/sshd"
KEYGEN = "/usr/bin/ssh-keygen"
HOSTS: tuple[tuple[str, str], ...] = (("fake-airhub", "airhub"), ("fake-alphapro", "alphapro"))
COLLECTOR_DATA = "ops-data/ops-collector"
REPLICA_DATA = "ops-data/wikipedia-replica"
PLANTED = (".env", "server.key", "api_token.txt", "creds/credentials.json")

ROLE = """schema = "ops-role/1"
id = "{id}"
app = "{app}"
class = "service"
allowed_hosts = ["airhub", "alphapro"]

[requires]
app_installed = true
ollama = false
disk_free_gb = 0.01
ram_free_gb = 0.01

[data]
paths = ["~/{data}"]
exclude = [".env", ".env.*", "*.key", "*.pem", ".ssh/"]
max_gb = 1

[service]
stop = ["opsvc", "stop", "{id}"]
start = ["opsvc", "start", "{id}"]
ready = ["opsvc", "ready", "{id}"]
ready_timeout_s = {ready}

[clients]
switch = ["placement:{id}"]
"""


def planted_value(i: int) -> str:
    """Secret-shaped values built at run time (no source file holds one)."""
    vals = ["sk-" + "Lv7Qe2" * 4, "gh" + "p_" + "Wd3Rt8Ny" * 3, "xoxb-" + "4417" * 3 + "-" + "Hq9Zs2" * 3]
    return vals[i % len(vals)]


FRAGMENTS = ("Lv7Qe2Lv7Qe2", "Wd3Rt8NyWd3Rt8Ny", "Hq9Zs2Hq9Zs2")


def free_ports(n: int) -> list[int]:
    socks, ports = [], []
    for _ in range(n):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        socks.append(s)
        ports.append(s.getsockname()[1])
    for s in socks:
        s.close()
    return ports


def _w(path: Path, text: str, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    os.chmod(path, mode)


def _collector_exe() -> str:
    exe = Path(sys.executable).with_name("ops-collector")
    if not exe.exists():
        found = shutil.which("ops-collector")
        if not found:
            raise RuntimeError("ops-collector is not installed next to this Python")
        exe = Path(found)
    return str(exe)


def start_fleet(root: str | Path, collector: str | None = None, ready_timeout_s: float = 30.0,
                articles: int = 12) -> LiveSshDriver:
    """A fresh live loopback fleet under ``root`` (must not exist yet) with the collector running on fake-airhub."""
    root = Path(root)
    root.mkdir(parents=True, mode=0o700)
    os.chmod(root, 0o700)
    exe = collector or _collector_exe()
    me = getpass.getuser()
    keys = root / "keys"
    keys.mkdir(mode=0o700)
    subprocess.run([KEYGEN, "-q", "-t", "ed25519", "-N", "", "-C", "ops-act-s14-drill", "-f", str(keys / "ops-act")],
                   check=True)
    ports = free_ports(len(HOSTS))
    known: list[str] = []
    hosts: dict[str, Any] = {}
    opsvc = files("ops_agent").joinpath("data", "opsvc.sh").read_text(encoding="utf-8")
    cver = version("ops-collector")
    for (name, stands), port in zip(HOSTS, ports, strict=True):
        home = root / "hosts" / name
        sd = root / "sshd" / name
        sd.mkdir(parents=True, mode=0o700)
        subprocess.run([KEYGEN, "-q", "-t", "ed25519", "-N", "", "-C", f"{name}-host", "-f", str(sd / "host")],
                       check=True)
        shutil.copy(keys / "ops-act.pub", sd / "authorized")
        _w(sd / "sshd_config", "\n".join([
            "ListenAddress 127.0.0.1", f"Port {port}", f"HostKey {sd / 'host'}",
            f"AuthorizedKeysFile {sd / 'authorized'}",
            f"PidFile {sd / 'sshd.pid'}", "UsePAM no", "StrictModes no", "PasswordAuthentication no",
            "KbdInteractiveAuthentication no", "PubkeyAuthentication yes", f"AllowUsers {me}",
            "PermitUserEnvironment no", "AllowTcpForwarding no", "X11Forwarding no", "PermitTTY no", ""]))
        known.append(f"[127.0.0.1]:{port} " + " ".join((sd / "host.pub").read_text().split()[:2]))
        bin_dir = home / ".ops-relocate" / "bin"
        _w(bin_dir / "opsvc", opsvc, 0o700)
        state = f"$HOME/{COLLECTOR_DATA}"
        cfg = "$HOME/.config/ops-centre/collector.toml"
        _w(home / ".ops-relocate" / "services" / "ops-collector.env", "\n".join([
            "KIND=process", "APP=ops-collector", f"VERSION_CMD={shlex.quote(exe + ' --version')}",
            f"START={shlex.quote(shlex.quote(exe) + ' --config ' + cfg + ' run')}",
            f'READY_FILE="{state}/fleet.json"',
            f"SMOKE={shlex.quote(shlex.quote(exe) + ' --config ' + cfg + ' status')}", ""]))
        _w(home / ".ops-relocate" / "facts.json", json.dumps({"permissions": [], "secrets": []}))
        _w(home / ".config" / "ops-centre" / "collector.toml",
           f'hostmap = "~/.config/ops-centre/hostmap.json"\nstate_dir = "~/{COLLECTOR_DATA}"\nnotify = false\n')
        hosts[name] = {"stands_in_for": stands, "address": "127.0.0.1", "status": "active", "home": str(home),
                       "svc": str(bin_dir / "opsvc"), "sshd_pid_file": str(sd / "sshd.pid"),
                       "ssh": {"hostname": "127.0.0.1", "port": port, "user": me, "identity": str(keys / "ops-act"),
                               "known_hosts": str(root / "known_hosts")}}
    _w(root / "known_hosts", "\n".join(known) + "\n")
    src = Path(hosts["fake-airhub"]["home"])
    (src / COLLECTOR_DATA).mkdir(parents=True)
    _w(src / COLLECTOR_DATA / "history" / "README.md", "# collector history (S14 drill)\n", 0o644)
    for k in range(articles):
        _w(src / REPLICA_DATA / "articles" / f"article-{k:03d}.md",
           f"# Article {k}\n" + "Lorem ipsum dolor sit amet. " * (30 + k), 0o644)
    _w(src / REPLICA_DATA / "index.json", json.dumps({"articles": articles}), 0o644)
    for i, name in enumerate(PLANTED):
        for d in (COLLECTOR_DATA, REPLICA_DATA):
            _w(src / d / name, f"value = {planted_value(i)}\n")
    (root / "roles").mkdir()
    for rid, app, data in (("ops-collector", "ops-collector", COLLECTOR_DATA),
                           ("wikipedia-replica", "wikipedia-replica", REPLICA_DATA),
                           ("nuzehub-server", "nuzehub", "ops-data/nuzehub-server")):
        _w(root / "roles" / f"{rid}.toml", ROLE.format(id=rid, app=app, data=data, ready=ready_timeout_s), 0o644)
    fleet = {"schema": FLEET_SCHEMA, "live": True, "dry_run": False, "transport": "ssh",
             "note": "S14 live loopback fleet: scratch sshd on 127.0.0.1, isolated fake HOMEs, never a real Mac",
             "hosts": hosts,
             "apps": {"ops-collector": {"version": cver, "uses_work_ssd": False},
                      "wikipedia-replica": {"version": "", "uses_work_ssd": False},
                      "nuzehub": {"version": "1.1.0", "uses_work_ssd": False}},
             "roles": {r: {"file": f"roles/{r}.toml", "port": None}
                       for r in ("ops-collector", "wikipedia-replica", "nuzehub-server")},
             "placements": {"ops-collector": "fake-airhub", "wikipedia-replica": "fake-airhub",
                            "nuzehub-server": "fake-airhub"},
             "serve": {}, "handoffs": [], "replicas": {}, "replica_history": []}
    _w(root / "fleet.json", json.dumps(fleet, indent=1, sort_keys=True), 0o644)
    for name in hosts:
        subprocess.run([SSHD, "-f", str(root / "sshd" / name / "sshd_config"),
                        "-E", str(root / "sshd" / name / "sshd.log")], check=True)
    for port in ports:
        for _ in range(80):
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    break
            time.sleep(0.05)
    drv = LiveSshDriver(root)
    drv.service_start("fake-airhub", "ops-collector")
    t0 = time.monotonic()
    while drv.ready("fake-airhub", "ops-collector") != "ok":
        if time.monotonic() - t0 > ready_timeout_s:
            raise RuntimeError("the drill collector did not become ready on fake-airhub")
        time.sleep(0.2)
    return drv


def restart_sshd(root: str | Path, host: str) -> None:
    """Start a host's scratch sshd again after a drill link drop."""
    sd = Path(root) / "sshd" / host
    subprocess.run([SSHD, "-f", str(sd / "sshd_config"), "-E", str(sd / "sshd.log")], check=True)
    port = int(json.loads((Path(root) / "fleet.json").read_text())["hosts"][host]["ssh"]["port"])
    for _ in range(80):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.05)


def stop_fleet(root: str | Path) -> dict[str, Any]:
    """Stop every collector and scratch sshd under ``root``, then delete ``root``. Returns what was stopped."""
    root = Path(root)
    stopped: dict[str, Any] = {"services": [], "sshd": [], "ports": []}
    if not root.is_dir():
        return stopped
    for pidf in sorted(root.glob("hosts/*/.ops-relocate/run/*.pid")):
        try:
            pid = int(pidf.read_text().strip())
            os.kill(pid, signal.SIGTERM)
            stopped["services"].append(pidf.stem)
        except (OSError, ValueError):
            pass
    try:
        fleet = json.loads((root / "fleet.json").read_text())
        stopped["ports"] = sorted(int(h["ssh"]["port"]) for h in fleet["hosts"].values())
    except (OSError, ValueError, KeyError):
        pass
    for pidf in sorted(root.glob("sshd/*/sshd.pid")):
        try:
            os.kill(int(pidf.read_text().strip()), signal.SIGTERM)
            stopped["sshd"].append(pidf.parent.name)
        except (OSError, ValueError):
            pass
    time.sleep(0.4)
    shutil.rmtree(root, ignore_errors=True)
    return stopped


def _journal_check(path: Path, kinds: tuple[str, ...]) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    events = [json.loads(x) for x in text.splitlines() if x.strip()]
    return {"name": path.name, "mode": oct(path.stat().st_mode & 0o777)[2:] if path.exists() else None,
            "events": len(events), "kinds": sorted({e["kind"] for e in events}),
            "has_all": all(any(e["kind"] == k for e in events) for k in kinds),
            "secret_fragments": sum(text.count(f) for f in FRAGMENTS),
            "all_schema": all(e.get("schema") == "ops-reloc-event/1" for e in events)}


def _tree_secret_hits(home: Path, rel: str) -> int:
    d = home / rel
    hits = 0
    for p in d.rglob("*") if d.is_dir() else []:
        if p.is_file():
            t = p.read_text(encoding="utf-8", errors="replace")
            hits += sum(t.count(f) for f in FRAGMENTS)
    return hits


def drill_collector(drv: LiveSshDriver, approve: Callable[[str], str] | None = None,
                    save: Callable[[dict[str, Any]], None] | None = None) -> dict[str, Any]:
    """Drill 1: ops-collector fake-airhub -> fake-alphapro -> back, over real sshd + rsync."""
    from ops_core.relocate import Relocator

    rel = Relocator(drv, drv.journal_dir)
    src, tgt = "fake-airhub", "fake-alphapro"
    plan = rel.plan("ops-collector", tgt)
    typed = approve(plan["approval_phrase"]) if approve else plan["approval_phrase"]
    appr = rel.approve(plan, typed)
    t0 = time.monotonic()
    res = rel.execute(plan, appr).as_dict()
    if save:
        save(res)
    homes = {h.name: h.home for h in drv.hosts().values()}
    out: dict[str, Any] = {"plan_sha256": plan["sha256"], "approval_phrase": plan["approval_phrase"],
                           "forward": {k: res.get(k) for k in ("move_id", "status", "downtime_ms", "checksum_match",
                                                               "frozen_until", "backup", "failed_step", "reason",
                                                               "excluded_secret_files")}}
    if res["status"] != "moved":
        out["ok"] = False
        return out
    out["after_forward"] = {"placement": drv.placement("ops-collector"),
                            "target_state": drv.service_state(tgt, "ops-collector"),
                            "target_ready": drv.ready(tgt, "ops-collector"),
                            "source_state": drv.service_state(src, "ops-collector"),
                            "secret_files_on_target": sum(1 for p in (homes[tgt] / COLLECTOR_DATA).rglob("*")
                                                          if p.is_file() and p.name in {Path(x).name
                                                                                        for x in PLANTED}),
                            "secret_fragments_on_target": _tree_secret_hits(homes[tgt], COLLECTOR_DATA)}
    back = rel.move_back("ops-collector").as_dict()
    if save:
        save(back)
    out["back"] = {k: back.get(k) for k in ("move_id", "status", "downtime_ms", "checksum_match", "recovery")}
    deadline = time.monotonic() + 30
    while drv.ready(src, "ops-collector") != "ok" and time.monotonic() < deadline:
        time.sleep(0.2)
    out["after_back"] = {"placement": drv.placement("ops-collector"),
                         "source_state": drv.service_state(src, "ops-collector"),
                         "source_ready": drv.ready(src, "ops-collector"),
                         "source_smoke": drv.smoke(src, "ops-collector"),
                         "target_state": drv.service_state(tgt, "ops-collector")}
    out["journal"] = _journal_check(rel.journal.path, ("plan", "approve", "step", "backup", "downtime", "outcome",
                                                       "move-back"))
    out["round_trip_s"] = round(time.monotonic() - t0, 2)
    out["ssh_sessions"] = drv.sessions
    out["ok"] = (res["status"] == "moved" and back["status"] == "moved-back"
                 and out["after_back"]["placement"] == src and out["after_back"]["source_ready"] == "ok"
                 and out["journal"]["mode"] == "600" and out["journal"]["secret_fragments"] == 0
                 and bool((res.get("backup") or {}).get("matches_plan")))
    return out


def drill_replica(drv: LiveSshDriver, approve: Callable[[str], str] | None = None,
                  save: Callable[[dict[str, Any]], None] | None = None) -> dict[str, Any]:
    """Drill 2: wikipedia-replica add on fake-alphapro (checksum + secret exclusion) and remove, primary untouched."""
    from ops_core.replica import ReplicaManager

    rm = ReplicaManager(drv, drv.journal_dir)
    tgt = "fake-alphapro"
    homes = {h.name: h.home for h in drv.hosts().values()}
    p_add = rm.plan("wikipedia-replica", tgt, "add")
    added = rm.add(p_add, rm.approve(p_add, approve(p_add["approval_phrase"]) if approve else p_add["approval_phrase"]))
    if save:
        save(added)
    on_target = homes[tgt] / REPLICA_DATA
    mid: dict[str, Any] = {"replicas": drv.replicas("wikipedia-replica"),
                           "files_on_replica": sum(1 for p in on_target.rglob("*") if p.is_file()),
                           "secret_files_on_replica": sum(1 for p in on_target.rglob("*")
                                                          if p.is_file() and p.name in {Path(x).name for x in PLANTED}),
                           "secret_fragments_on_replica": _tree_secret_hits(homes[tgt], REPLICA_DATA)}
    p_rm = rm.plan("wikipedia-replica", tgt, "remove")
    removed = rm.remove(p_rm, rm.approve(p_rm, approve(p_rm["approval_phrase"]) if approve
                                         else p_rm["approval_phrase"]))
    if save:
        save(removed)
    out: dict[str, Any] = {
        "add": {k: added.get(k) for k in ("replica_id", "status", "checksum_match", "primary_untouched", "files",
                                          "excluded_secret_files", "ms")},
        "add_phrase": p_add["approval_phrase"], "remove_phrase": p_rm["approval_phrase"],
        "after_add": mid,
        "remove": {k: removed.get(k) for k in ("replica_id", "status", "primary_untouched", "set_aside", "ms")},
        "after_remove": {"replicas": drv.replicas("wikipedia-replica"), "replica_path_present": on_target.exists()},
        "primary_fingerprints": [added.get("primary_fingerprint_before"), added.get("primary_fingerprint_after"),
                                 removed.get("primary_fingerprint_before"), removed.get("primary_fingerprint_after")],
        "journal": _journal_check(rm.journal.path, ("plan", "approve", "replica")),
    }
    out["ok"] = (added["status"] == "replica-added" and removed["status"] == "replica-removed"
                 and len(set(out["primary_fingerprints"])) == 1 and mid["secret_files_on_replica"] == 0
                 and mid["secret_fragments_on_replica"] == 0 and not out["after_remove"]["replicas"]
                 and out["journal"]["mode"] == "600")
    return out


def drill_rollback(drv: LiveSshDriver, approve: Callable[[str], str] | None = None,
                   save: Callable[[dict[str, Any]], None] | None = None) -> dict[str, Any]:
    """Kill-switch drill: an injected failure at step 5 must roll back over ssh, and a real link drop (the target's
    sshd is stopped mid-move) must leave the source running and placed, with a recovery card; sshd then comes back."""
    from ops_core.relocate import FleetLock, Relocator

    rel = Relocator(drv, drv.journal_dir)
    src, tgt = "fake-airhub", "fake-alphapro"
    out: dict[str, Any] = {}
    for name, mode in (("injected_failure", "fail"), ("link_drop", "link-drop")):
        drv.inject(5, mode, target=tgt if mode == "link-drop" else "")
        plan = rel.plan("ops-collector", tgt)
        typed = approve(plan["approval_phrase"]) if approve else plan["approval_phrase"]
        res = rel.execute(plan, rel.approve(plan, typed)).as_dict()
        drv.live_fault = None
        if save:
            save(res)
        out[name] = {"status": res["status"], "failed_step": res["failed_step"],
                     "source_state": drv.service_state(src, "ops-collector"),
                     "placement": drv.placement("ops-collector"),
                     "target_reachable": drv.reachable(tgt),
                     "target_data_present": (drv.hosts()[tgt].home / COLLECTOR_DATA).exists(),
                     "recovery": list(res.get("recovery") or [])[:2],
                     "lock_free": FleetLock(drv.journal_dir).holder() is None}
        if mode == "link-drop":
            restart_sshd(drv.root, tgt)
            out[name]["target_reachable_after_restart"] = drv.reachable(tgt)
    out["journal"] = _journal_check(drv.journal_dir / "relocate.jsonl", ("plan", "approve", "step", "rollback",
                                                                         "outcome"))
    a, b = out["injected_failure"], out["link_drop"]
    out["ok"] = (a["status"] == "rolled-back" and a["source_state"] == "up" and a["placement"] == src
                 and not a["target_data_present"] and a["lock_free"]
                 and b["status"] == "needs-attention" and b["source_state"] == "up" and b["placement"] == src
                 and not b["target_reachable"] and bool(b["recovery"]) and b["lock_free"]
                 and b.get("target_reachable_after_restart") is True
                 and out["journal"]["mode"] == "600" and out["journal"]["secret_fragments"] == 0)
    return out


def summary_lines(kind: str, d: Mapping[str, Any]) -> list[str]:
    if kind == "rollback":
        a, b = d.get("injected_failure") or {}, d.get("link_drop") or {}
        return [f"drill-rollback: {'PASS' if d.get('ok') else 'FAIL'}",
                f"  injected failure at step 5: {a.get('status')}, source {a.get('source_state')}, placement "
                f"{a.get('placement')}, target data present {a.get('target_data_present')}",
                f"  link drop at step 5 (target sshd stopped): {b.get('status')}, source {b.get('source_state')}, "
                f"placement {b.get('placement')}, sshd back {b.get('target_reachable_after_restart')}",
                f"  journal: mode {(d.get('journal') or {}).get('mode')}, secret fragments "
                f"{(d.get('journal') or {}).get('secret_fragments')}"]
    if kind == "collector":
        f, b = d.get("forward") or {}, d.get("back") or {}
        bk = f.get("backup") or {}
        return [f"drill-collector: {'PASS' if d.get('ok') else 'FAIL'}",
                f"  forward fake-airhub -> fake-alphapro: {f.get('status')}, downtime {f.get('downtime_ms')} ms, "
                f"checksum {f.get('checksum_match')}",
                f"  pre-move backup: {bk.get('files')} files, sha256 {str(bk.get('sha256'))[:12]}, matches plan "
                f"{bk.get('matches_plan')}",
                f"  move back fake-alphapro -> fake-airhub: {b.get('status')}, downtime {b.get('downtime_ms')} ms",
                f"  journal: mode {(d.get('journal') or {}).get('mode')}, {(d.get('journal') or {}).get('events')} "
                f"events, secret fragments {(d.get('journal') or {}).get('secret_fragments')}"]
    a, r = d.get("add") or {}, d.get("remove") or {}
    return [f"drill-replica: {'PASS' if d.get('ok') else 'FAIL'}",
            f"  add on fake-alphapro: {a.get('status')}, checksum {a.get('checksum_match')}, {a.get('files')} files, "
            f"{a.get('excluded_secret_files')} secret files excluded",
            f"  remove: {r.get('status')} (set aside, not deleted), primary untouched {r.get('primary_untouched')}"]
