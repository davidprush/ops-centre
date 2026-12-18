"""One collector cycle: poll what is due, validate and scrub every reply, update state files and alerts.

A reply that is not valid JSON, fails its schema, or carries secret-like text is never stored: the machine is recorded
as ``unknown`` with reason ``invalid-health`` (and the health list as ``ops_core.mark_invalid`` payloads). Observe-only
machines are sampled like the others, and every action request is refused (0.1.0 ships no machine actions).

S25 (0.12.0): a failed call is recorded honestly, never as an invalid reply: ``hostkey-untrusted``, ``key-refused``,
``no-dns``, ``unreachable`` or ``no-forced-command`` (the login worked but something other than the forced
``ops-agent`` answered, e.g. ``/usr/bin/sample``), each with its own alert. With ``--real-fleet`` the fleet comes from
real-fleet.toml and the engine Mac (``this``) is read locally with no ssh. State changes go to the rotating log.

S25 (0.12.1): at start-up the legacy ``cm-*`` ControlMaster sockets an older collector left are closed (``ssh -O exit``,
logged as a count only); this collector uses ``s25-*`` sockets and closes them when it stops.

Ops Centre 0.14.0 (ops-collector 0.13.8): a refusal is kept through sshd's "closed the connection" penalty only for
10 minutes after the last real refusal (it never pins a Mac on "Key not installed" after its key went in); alerts of
Macs outside the fleet are dropped at start; BotMachine and MediaServer (Ethernet) are never "undocked"; the Dirlume
tile carries this Mac's Work SSD state and free space and the age of Dirlume's newest index (read-only).

Ops Centre 0.14.3 (ops-collector 0.13.9), independence: every Mac runs its own collector and reads itself locally.
Peers are optional direct reads. This Mac is read first, then the peers one at a time, each within ``PEER_BUDGET_S``
(on top of the per-call ssh timeouts); a peer whose sample fails is not asked for health or models in the same cycle,
so one dead peer (or all of them) only adds its bounded time and can never stop this Mac's own reading or
``fleet.json``. One at a time keeps the ssh calls of one cycle strictly ordered, as in 0.13.8. In real-fleet mode
with no read identity (and no collector ssh_config) the collector reads only this Mac: the peers stay "not polled
yet" and raise no alerts. ``fleet.json`` names ``this_mac`` so the page can tell this Mac's own sample from the
peers'.

Ops Centre 0.14.4 (ops-collector 0.13.10): when this Mac and peers are both polled, this Mac's own reading is
written to ``fleet.json`` before the first peer is asked, so a slow or silent peer can delay only the peers' own
cards, never this Mac's.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any

from ops_core.health import ensure_health, mark_invalid
from ops_core.hostlist import ethernet_ids
from ops_core.machine import machine_errors
from ops_core.scrub import scan_obj, scrub_obj
from ops_core.timefmt import iso_z

from . import __version__
from .alerts import AlertBook
from .cadence import UI_FRESH_S, Cadence, machine_interval
from .config import CollectorConfig
from .fleetsrc import load_fleet
from .librarycfg import default_library_dir
from .notify import Notifier, NullNotifier
from .store import HISTORY_CAP, JOURNAL_CAP, append_capped, read_json, write_json
from .transport import FleetTransport, LocalTransport, Reply, SshTransport, Transport, control_dir_for, endpoints

FLEET_SCHEMA = "ops-fleet/0"  # collector cache format (internal to Ops Centre, not a published contract)
UI_HEARTBEAT = "ui-open"
ACKS = "acks.json"
# transport failure -> machine state (S25): each one is its own state, alert and badge
STICKY_CLOSED = "the Mac closed the connection"
STICKY_S = 600.0  # 0.13.8: how long a refusal outlives sshd's penalty close (then the honest state shows)
ETHERNET_HOSTS = ethernet_ids()  # F1: host-map config; no Thunderbolt Bridge: never "undocked"
CONN_STATES = {"hostkey": "hostkey-untrusted", "auth": "key-refused", "dns": "no-dns", "unreachable": "unreachable",
               "forced": "no-forced-command"}


MASTER_GRACE_S = 5.0  # 0.13.10: first cycle after start: this Mac's own card waits at most this long for the peers' ssh masters
PEER_BUDGET_S = 20.0  # 0.13.9: wall-clock budget for one peer's calls in one cycle (each call has its own timeouts)


class _Batch:
    """0.13.9: the replies of one cycle, fetched Mac by Mac before the (unchanged) polling code reads them."""

    def __init__(self, inner: Transport, replies: dict[tuple[str, str], Reply]) -> None:
        self.inner = inner
        self.replies = replies

    def call(self, machine: Mapping[str, Any], command: str) -> Reply:
        r = self.replies.get((str(machine.get("name")), command))
        return r if r is not None else self.inner.call(machine, command)


DEFAULT_LIBRARY_DIR = default_library_dir()  # F3: config data/library.json; used only if the folder exists

class Refused(Exception):
    """An action request was refused; the message says why."""


def _iso(now: float) -> str:
    return iso_z(datetime.fromtimestamp(now, UTC))


def _age_s(iso: Any, now: float) -> float | None:
    if not isinstance(iso, str):
        return None
    try:
        return now - datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def is_tb_host(m: dict[str, Any]) -> bool:
    return m.get("link") == "thunderbolt" or (m.get("link") != "ethernet" and m["name"] not in ETHERNET_HOSTS)


def parse_json(raw: bytes) -> Any:
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None


class Collector:
    def __init__(self, cfg: CollectorConfig, transport: Transport | None = None,
                 clock: Callable[[], float] = time.time, notifier: Notifier | None = None) -> None:
        self.cfg = cfg
        self.state = cfg.state_path
        self.clock = clock
        real = not cfg.loopback_only
        self.source = load_fleet(cfg.hostmap, cfg.real_fleet, real)
        self.machines = [m for m in self.source.machines if m.get("status") != "removed"]
        # 0.13.9: real-fleet with no key to offer peers reads only this Mac (peers optional, never a dependency)
        self.local_only = bool(real and self.source.this and not self.source.read_identity and not cfg.ssh_config)
        from . import logfile

        self.log: logging.Logger = logfile.setup(cfg.log_file, cfg.log_max_bytes, cfg.log_backups,
                                                 log_names(self.machines))
        for note in self.source.notes:
            self.log.info("fleet: %s", note)
        if transport is None:
            from .sshsetup import prepare_ssh

            plan = prepare_ssh(cfg, self.source, self.state, real)
            for note in plan.notes:
                self.log.info("%s", note)
            ssh = SshTransport(plan, control_dir_for(self.state), cfg.connect_timeout_s, cfg.command_timeout_s,
                               cfg.loopback_only)
            local = LocalTransport(agent_path(cfg), cfg.command_timeout_s) if self.source.this else None
            transport = FleetTransport(ssh, local, self.source.this)
            if ssh.control_dir is not None:
                ssh.control_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
                stale = ssh.close_legacy()
                if stale:
                    self.log.info("ssh: closed %d stale connection(s) left by an older collector (legacy cm-* sockets)",
                                  stale)
        self.transport: Transport = transport
        self.log.info("ops-collector %s started: fleet from %s, %d Mac(s)%s", __version__, self.source.origin,
                      len(self.machines), f", {self.source.this} read locally" if self.source.this else "")
        self.notifier: Notifier = notifier or NullNotifier()
        self.cadence = Cadence(status_enabled=bool(cfg.status_file))
        self.book = AlertBook()
        self.book.load(read_json(self.state / "alerts.json"))
        dropped = self.book.prune({str(m["name"]) for m in self.machines})
        if dropped:
            self.log.info("alerts: dropped %d alert(s) of Macs that are not in the fleet", dropped)
        prev = read_json(self.state / "fleet.json") or {}
        self.hosts: dict[str, dict[str, Any]] = {h["id"]: h for h in prev.get("hosts", []) if "id" in h}
        self.health: dict[str, Any] = (read_json(self.state / "health.json") or {}).get("hosts", {})
        self.models: dict[str, Any] = {}
        self.grokbot: dict[str, Any] = prev.get("grokbot") or {"state": "unknown", "checked_at": None}

    # ---- inputs ------------------------------------------------------------------------------------------------
    def ui_open(self, now: float) -> bool:
        p = self.state / UI_HEARTBEAT
        try:
            return now - p.stat().st_mtime <= UI_FRESH_S
        except OSError:
            return False

    def usage_pct(self) -> float | None:
        if not self.cfg.usage_file:
            return None
        from pathlib import Path

        data = read_json(Path(self.cfg.usage_file).expanduser())
        v = data.get("weekly_pct") if isinstance(data, dict) else None
        return float(v) if isinstance(v, (int, float)) else None

    # ---- polling -----------------------------------------------------------------------------------------------
    def poll_machine(self, m: dict[str, Any], now: float) -> None:
        hid = m["name"]
        prev = self.hosts.get(hid, {})
        reply: Reply = self.transport.call(m, "sample --json")
        entry: dict[str, Any] = {
            "id": hid, "display_name": m.get("display_name", hid), "status": m.get("status", "active"),
            "endpoint": reply.endpoint, "checked_at": _iso(now), "last_seen": prev.get("last_seen"),
            "sample": prev.get("sample"), "failures": int(prev.get("failures", 0)), "reason": None,
        }
        sample = parse_json(reply.stdout) if reply.status == "ok" else None
        if reply.status == "ok" and isinstance(sample, dict) and not machine_errors(sample, False) \
                and sample.get("host") == hid:
            tb = sample["network"]["thunderbolt"]["link"]
            entry.update(state="undocked" if tb == "down" and is_tb_host(m) else "ok", sample=sample,
                         last_seen=_iso(now), failures=0)
        elif reply.status == "ok":
            reason = "secret-like content" if scan_obj(reply.stdout.decode("utf-8", "replace")) else "invalid-health"
            entry.update(state="unknown", reason="invalid-health", sample=None, failures=0)
            self.journal(now, hid, "invalid-reply", reason)
        elif reply.status in CONN_STATES:
            entry["failures"] += 1
            entry.update(state=CONN_STATES[reply.status], reason=reply.detail[:160] or None)
            if entry["state"] in ("key-refused", "hostkey-untrusted"):
                entry["refused_at"] = _iso(now)
            since = _age_s(prev.get("refused_at"), now)
            if (reply.status == "unreachable" and STICKY_CLOSED in reply.detail
                    and prev.get("state") in ("key-refused", "hostkey-untrusted")
                    and since is not None and since <= STICKY_S):
                # sshd stops answering a source after repeated refusals (PerSourcePenalties): the cause is unchanged
                entry.update(state=prev["state"], endpoint=prev.get("endpoint"), refused_at=prev.get("refused_at"),
                             reason=f"{str(prev.get('reason') or '').split(' [')[0]} [repeat attempts paused by sshd]")
        else:
            entry["failures"] += 1
            entry.update(state="timeout" if reply.status == "timeout" else "unreachable", reason=reply.detail)
            if entry["failures"] >= 2:
                entry["state"] = "silent" if reply.status != "timeout" else "timeout"
        self.hosts[hid] = entry
        self.book.connection(hid, entry["state"], entry.get("reason") or "", now)
        self.book.machine(hid, entry["sample"] if entry["state"] in ("ok", "undocked") else None,
                          entry["failures"], now, self.cfg.swap_warn_mb, self.cfg.swap_stop_mb, is_tb_host(m))
        if entry["state"] in ("ok", "undocked"):
            s = entry["sample"]
            append_capped(self.state / "history.jsonl", {
                "t": s["sampled_at"], "host": hid, "cpu": s["cpu_pct"], "ram": s["ram"]["used_mb"],
                "swap": s["swap_used_mb"], "tb": s["network"]["thunderbolt"]["link"]}, HISTORY_CAP)
        if entry["state"] != prev.get("state") or entry.get("reason") != prev.get("reason"):
            self.log.info("%s: %s -> %s via %s%s", hid, prev.get("state", "new"), entry["state"],
                          entry.get("endpoint") or "-", f" ({entry['reason']})" if entry.get("reason") else "")
        if entry["state"] != prev.get("state"):
            self.journal(now, hid, "state", f"{prev.get('state', 'new')} -> {entry['state']}")

    def poll_health(self, m: dict[str, Any], now: float) -> None:
        hid = m["name"]
        reply = self.transport.call(m, "health --json")
        data = parse_json(reply.stdout) if reply.status == "ok" else None
        if reply.status == "timeout":
            state, apps = "timeout", [mark_invalid("timed out", host=hid)]
        elif reply.status in CONN_STATES:  # the machine card and its alert already say why; no invalid-reply alert
            state, apps = CONN_STATES[reply.status], []
        elif reply.status != "ok":
            state, apps = "error", []
        elif not isinstance(data, dict) or not isinstance(data.get("apps"), list):
            state, apps = "unknown", [mark_invalid("not ops-health/1 JSON", host=hid)]
        else:
            state = "ok"
            apps = [ensure_health(json.dumps(p) if isinstance(p, dict) else "", app=str(
                p.get("app", "unknown")) if isinstance(p, dict) else "unknown", host=hid) for p in data["apps"][:32]]
        self.health[hid] = {"checked_at": _iso(now), "state": state, "apps": apps}
        self.book.health(hid, state, apps, now)

    def poll_models(self, m: dict[str, Any], now: float) -> None:
        """S26: one Mac's ``ops-models/1`` (``models --json`` over the ops-read key); kept only when valid and clean."""
        hid = m["name"]
        reply = self.transport.call(m, "models --json")
        data = parse_json(reply.stdout) if reply.status == "ok" else None
        if isinstance(data, dict) and data.get("schema") == "ops-models/1" and not scan_obj(
                json.dumps(data)):
            data["host"] = hid
            self.models[hid] = data
        elif reply.status != "ok":
            self.models.pop(hid, None)

    def write_models(self, now: float) -> None:
        docs = self.models
        if not docs:
            return
        this = getattr(self.transport, "this", None) or getattr(self.source, "this", None) or None
        from .tiles_extra import collect_routes

        # OPS-POLISH-W1b: when this Mac is not set, say so (null) instead of naming AirHub
        write_json(self.state / "models.json", {"schema": "ops-models-fleet/1", "updated_at": _iso(now),
                                                "this_mac": str(this) if this else None, "hosts": [docs[k] for k in sorted(docs)],
                                            "routes": collect_routes(self.cfg.routes_file, self.cfg.dirlume_settings,
                                                                         str(this) if this else "")})

    def poll_keys(self, now: float) -> None:
        """S26: ``keys.json`` from ``ops-agent keys --allow-real-read`` (sshush keys --json, metadata only)."""
        if not (self.cfg.keys_sshush and self.cfg.keys_state):
            return
        import subprocess
        from pathlib import Path

        argv = [agent_path(self.cfg), "keys", "--sshush", str(Path(self.cfg.keys_sshush).expanduser()),
                "--sshush-state", str(Path(self.cfg.keys_state).expanduser()), "--allow-real-read",
                "--out", str(self.state / "keys.json")]
        try:
            r = subprocess.run(argv, capture_output=True, timeout=max(5.0, self.cfg.command_timeout_s * 2),
                               check=False, stdin=subprocess.DEVNULL)
            if r.returncode not in (0, 1):
                self.log.info("keys feed: ops-agent keys exit %d", r.returncode)
        except (OSError, subprocess.TimeoutExpired):
            self.log.info("keys feed: ops-agent keys did not answer")

    def _cached(self, key: str, ttl: float, now: float, fn: Callable[[], Any]) -> Any:
        """0.13.3: a slow read-only probe (tmutil, dirlume) runs at most every ``ttl`` seconds."""
        cache: dict[str, tuple[float, Any]] = self.__dict__.setdefault("_probe_cache", {})
        hit = cache.get(key)
        if hit is not None and 0 <= now - hit[0] < ttl:
            return hit[1]
        val = fn()
        cache[key] = (now, val)
        return val

    def poll_tiles(self, now: float) -> None:
        """S26: ``tiles.json`` Library (this Mac's vault: newest change age and a checksum of the name/size/mtime
        listing; no file content is read) and Backups (only from a restic status file that exists). Other tile
        sections already in the file are kept."""
        import hashlib
        from datetime import datetime as _dt
        from pathlib import Path

        libcfg = self.cfg.library_dir or DEFAULT_LIBRARY_DIR
        if libcfg == "off":
            libcfg = ""
        probes_on = self.cfg.timemachine != "off" or self.cfg.dirlume_probe != "off"
        if not (libcfg or self.cfg.backup_status_file or self.cfg.minecraft_server or self.cfg.dirlume_status_file
                or probes_on):
            return
        tiles = read_json(self.state / "tiles.json")
        tiles = tiles if isinstance(tiles, dict) else {}
        this = str(getattr(self.transport, "this", None) or getattr(self.source, "this", None) or "airhub")
        lib = Path(libcfg).expanduser() if libcfg else None
        if lib is not None and lib.is_dir():
            h = hashlib.sha256()
            newest = 0.0
            notes = 0
            for i, p in enumerate(sorted(lib.rglob("*.md"))):
                if i >= 200000:
                    break
                if any(part.startswith(".") for part in p.relative_to(lib).parts):
                    continue  # .obsidian, .trash: not notes
                notes += 1
                try:
                    st = p.stat()
                except OSError:
                    continue
                newest = max(newest, st.st_mtime)
                h.update(f"{p.relative_to(lib)}\0{st.st_size}\0{int(st.st_mtime)}\n".encode())
            if newest:
                tiles["library"] = {"primary": {"host": this, "age_s": max(0, int(now - newest)),
                                                "checksum": h.hexdigest()[:12], "notes": notes},
                                    "replicas": []}
        bfile = Path(self.cfg.backup_status_file).expanduser() if self.cfg.backup_status_file else None
        bk = read_json(bfile) if bfile is not None and bfile.is_file() else None
        if isinstance(bk, dict) and isinstance(bk.get("last_snapshot_at"), str):
            try:
                when = _dt.fromisoformat(bk["last_snapshot_at"].replace("Z", "+00:00")).timestamp()
                tiles["backups"] = {"last_snapshot_age_s": max(0, int(now - when)), "tool": "restic",
                                    "check": str(bk.get("check") or "")[:16] or None}
            except ValueError:
                pass
        from .tiles_extra import (
            dirlume_index_age,
            dirlume_installed,
            dirlume_status,
            minecraft_status,
            timemachine_status,
        )

        if not (isinstance(bk, dict) and isinstance(bk.get("last_snapshot_at"), str)) and self.cfg.timemachine != "off":
            tm = self._cached("timemachine", 300.0, now, lambda: timemachine_status(now))
            if tm:
                tiles["backups"] = tm

        if self.cfg.minecraft_server:
            tiles["minecraft"] = minecraft_status(self.cfg.minecraft_server)
        dl = dirlume_status(self.cfg.dirlume_status_file)
        if self.cfg.dirlume_probe != "off":
            ver = self._cached("dirlume", 600.0, now, dirlume_installed)
            if ver:
                dl = dict(dl or {})
                dl["version"] = ver
                dl.setdefault("state", "installed")
        if dl:
            dl = dict(dl)
            work = self.work_ssd(this)
            if work:  # 0.13.8: this Mac's own Work drive reading (the card's Work pill), not "not reported"
                dl["work_ssd"] = work
            if dl.get("index_age_s") is None:
                idx = dirlume_index_age(now, self.cfg.dirlume_cache)
                dl["index_age_s"] = idx
                dl["index"] = "none" if idx is None else "found"
            tiles["dirlume"] = dl
        if tiles:
            write_json(self.state / "tiles.json", tiles)

    def work_ssd(self, host: str) -> str:
        """``mounted · 599 GB free`` from the host's last sample (ops-agent's Work volume state and free space)."""
        s = (self.hosts.get(host) or {}).get("sample")
        if not isinstance(s, dict):
            return ""
        vols: dict[str, Any] = s["volumes"] if isinstance(s.get("volumes"), dict) else {}
        state = {"mounted-writable": "mounted", "mounted-readonly": "read-only", "not-mounted": "not mounted",
                 "absent": "not mounted", "check-failed": "check failed"}.get(str(vols.get("work")), "")
        if not state:
            return ""
        disks: list[Any] = s["disks"] if isinstance(s.get("disks"), list) else []
        gb = next((d.get("free_gb") for d in disks if isinstance(d, dict) and d.get("volume") == "Work"), None)
        if state in ("mounted", "read-only") and isinstance(gb, (int, float)) and not isinstance(gb, bool):
            return f"{state} \u00b7 {gb:.0f} GB free"
        return state

    def poll_status(self, now: float) -> None:
        """S19: read ``grokbot-status.json`` (every 5 min) with the shared ``ops_core.status`` loader and cache the
        summary the Grok Bot window shows: usage, reset (ET), cap state, stage, roster size and the file's age. A
        missing, unreadable or secret-bearing file is ``unknown`` with the loader's "unavailable: ..." reason; an old
        one is ``stale``."""
        from pathlib import Path

        from ops_core.status import load_status

        if not self.cfg.status_file:
            self.grokbot = {"state": "unknown", "checked_at": _iso(now)}
            return
        s = load_status(Path(self.cfg.status_file).expanduser(), datetime.fromtimestamp(now, UTC))
        doc: dict[str, Any] = {"state": ("stale" if s.stale else "ok") if s.available else "unknown",
                               "checked_at": _iso(now), "reason": s.reason[:80], "age": s.age_text()}
        if s.available:
            doc.update(usage_pct=s.usage_pct, reset_et=s.reset_et, cap_state=s.cap_state, stage=s.stage,
                       bots=len(s.bots))
        clean, _ = scrub_obj(doc)
        self.grokbot = clean

    # ---- cycle -------------------------------------------------------------------------------------------------
    def cycle(self, now: float | None = None) -> list[str]:
        t = self.clock() if now is None else now
        ui = self.ui_open(t)
        due = self.cadence.due(t, ui)
        acks = read_json(self.state / ACKS)
        if isinstance(acks, list):
            self.book.ack({str(k) for k in acks})
        polled = self.polled()
        cmds = (["sample --json"] if "machine" in due else []) + (["health --json", "models --json"]
                                                                   if "health" in due else [])
        this = str(self.source.this or "")
        mine = [m for m in polled if str(m["name"]) == this]
        peers = [m for m in polled if str(m["name"]) != this]
        groups = [mine, peers] if mine and peers else [polled]
        cold = not getattr(self, "_warm", False)
        self._warm = True
        ahead: tuple[threading.Thread, dict[str, Any]] | None = None
        for i, group in enumerate(groups):
            self._poll_group(group, due, cmds, t, ahead)
            if i == 0 and len(groups) == 2:
                # 0.13.10: this Mac's own reading is published before any peer is read. Right after a start (no ssh master
                # exists yet) the peers' reads begin first and the write waits for their masters to be up, or MASTER_GRACE_S,
                # whichever is first: a master being set up is never what a reader of fleet.json finds, and a hung peer
                # still delays this Mac's card by 5 s at most. Later cycles write at once.
                if cold and cmds and callable(getattr(self.transport, "masters_up", None)):
                    ahead = self._start_peers(peers, cmds)
                    self._await_masters(len(peers), ahead[0])
                self.write(t, ui)
        if "status" in due:
            self.poll_status(t)
        if "health" in due:
            self.write_models(t)
            self.poll_keys(t)
            self.poll_tiles(t)
        self.book.usage(self.usage_pct(), self.cfg.usage_warn_pct, self.cfg.usage_hard_pct, t)
        for task in due:
            self.cadence.mark(task, t)
        self.write(t, ui)
        for a in self.book.new:
            if a.level == "red" and self.cfg.notify:
                self.notifier.notify("Ops Centre", f"{a.text} · {a.first_seen_et}")
        self.book.new = []
        return due

    def _start_peers(self, peers: list[dict[str, Any]], cmds: list[str]) -> tuple[threading.Thread, dict[str, Any]]:
        """0.13.10: begin the peers' prefetch in the background (the same calls, in the same order, as ``prefetch``)."""
        box: dict[str, Any] = {}

        def go() -> None:
            box["replies"] = self.prefetch(peers, cmds)

        th = threading.Thread(target=go, name="ops-read-peers", daemon=True)
        th.start()
        return th, box

    def _await_masters(self, want: int, th: threading.Thread) -> None:
        """Wait until ``want`` ssh masters are established, the peers' reads have ended, or MASTER_GRACE_S has passed."""
        up = getattr(self.transport, "masters_up", None)
        end = time.monotonic() + MASTER_GRACE_S
        while th.is_alive() and time.monotonic() < end and callable(up) and up() < want:
            time.sleep(0.05)

    def _poll_group(self, group: list[dict[str, Any]], due: list[str], cmds: list[str], t: float,
                    ahead: tuple[threading.Thread, dict[str, Any]] | None = None) -> None:
        """Read and process one group of Macs (this Mac alone, then the peers) with the cycle's prefetch."""
        real = self.transport
        if ahead is not None:
            ahead[0].join()
            replies = ahead[1].get("replies", {})
        else:
            replies = self.prefetch(group, cmds)
        self.transport = _Batch(real, replies)
        try:
            for m in group:
                if "machine" in due:
                    self.poll_machine(m, t)
                if "health" in due:
                    self.poll_health(m, t)
                    self.poll_models(m, t)
        finally:
            self.transport = real

    def polled(self) -> list[dict[str, Any]]:
        """The Macs read this cycle: all of them, or only this Mac when peers have no key (0.13.9)."""
        if self.local_only:
            return [m for m in self.machines if m["name"] == self.source.this]
        if self.source.peers is not None:  # 0.13.10: this Mac and the listed peers only
            keep = {str(self.source.this), *self.source.peers}
            return [m for m in self.machines if str(m["name"]) in keep]
        return list(self.machines)

    def prefetch(self, machines: list[dict[str, Any]], cmds: list[str]) -> dict[tuple[str, str], Reply]:
        """0.13.9: each Mac's replies for this cycle, this Mac first, then the peers one at a time. A Mac whose first
        call fails at the connection level is not asked again this cycle (same reply reused); a Mac still busy after
        ``PEER_BUDGET_S`` is a timeout and the cycle moves on."""
        if not cmds or not machines:
            return {}

        this = str(self.source.this or "")
        order = sorted(machines, key=lambda m: str(m.get("name")) != this)

        def one(m: dict[str, Any], box: dict[str, Any]) -> None:
            out: list[Reply] = []
            try:
                for c in cmds:
                    if out and out[0].status not in ("ok", "error"):
                        out.append(out[0])
                        continue
                    out.append(self.transport.call(m, c))
                box["replies"] = out
            except Exception as exc:  # noqa: BLE001 - one Mac's failure never stops the cycle
                box["error"] = str(exc)[:80]

        res: dict[tuple[str, str], Reply] = {}
        for m in order:
            box: dict[str, Any] = {}
            t = threading.Thread(target=one, args=(m, box), name=f"ops-read-{m.get('name')}", daemon=True)
            t.start()
            t.join(PEER_BUDGET_S)
            if t.is_alive():
                replies = [Reply("timeout", detail="no answer in time")] * len(cmds)
            elif "error" in box:
                replies = [Reply("error", detail=box["error"])] * len(cmds)
            else:
                replies = box["replies"]
            for c, r in zip(cmds, replies, strict=False):
                res[(str(m["name"]), c)] = r
        return res

    def write(self, now: float, ui: bool) -> None:
        apps_summary: dict[str, dict[str, int]] = {}
        for hid, h in self.health.items():
            c = {"ok": 0, "warn": 0, "down": 0, "unknown": 0}
            for p in h.get("apps", []):
                c[p.get("status") if p.get("status") in c else "unknown"] += 1
            apps_summary[hid] = c
        hosts = []
        for m in self.machines:
            e = dict(self.hosts.get(m["name"], {"id": m["name"], "display_name": m.get("display_name", m["name"]),
                                                "status": m.get("status", "active"), "state": "unknown",
                                                "reason": "not polled yet", "sample": None, "failures": 0,
                                                "last_seen": None, "endpoint": None, "checked_at": None}))
            e["apps"] = apps_summary.get(m["name"], {"ok": 0, "warn": 0, "down": 0, "unknown": 0})
            e["health_state"] = self.health.get(m["name"], {}).get("state", "unknown")
            hosts.append(e)
        write_json(self.state / "fleet.json", {
            "schema": FLEET_SCHEMA, "collector": __version__, "updated_at": _iso(now),
            "cadence_s": machine_interval(ui), "ui_open": ui, "hosts": hosts, "grokbot": self.grokbot,
            **({"this_mac": str(self.source.this)} if self.source.this else {})})
        write_json(self.state / "health.json", {"updated_at": _iso(now), "hosts": self.health})
        write_json(self.state / "alerts.json", self.book.to_json(now))

    def journal(self, now: float, host: str, kind: str, text: str) -> None:
        append_capped(self.state / "journal" / "events.jsonl",
                      {"t": _iso(now), "host": host, "kind": kind, "text": text[:120]}, JOURNAL_CAP)

    # ---- actions -----------------------------------------------------------------------------------------------
    def request_action(self, host: str, action: str) -> None:
        """Always refuses in 0.1.0; observe-only machines say so explicitly."""
        status = next((m.get("status") for m in self.machines if m["name"] == host), None)
        if status == "observe-only":
            raise Refused(f"{host} is observe-only: '{action}' and every other change are refused")
        raise Refused(f"'{action}' refused: ops-collector 0.1.0 is read-only (machine actions arrive in a later stage)")

    def run(self, cycles: int = 0, sleep: Callable[[float], None] = time.sleep) -> int:
        n = 0
        try:
            while True:
                self.cycle()
                n += 1
                if cycles and n >= cycles:
                    return 0
                t = self.clock()
                sleep(max(1.0, self.cadence.next_wake(t, self.ui_open(t))))
        finally:
            close = getattr(self.transport, "close", None)
            if callable(close):
                close()


def log_names(machines: list[dict[str, Any]]) -> list[str]:
    """Endpoint names and users the log must never show (a Mac id that doubles as an alias stays readable)."""
    ids = {str(m["name"]).lower() for m in machines}
    names = [ep for m in machines for _, ep in endpoints(m)] + [str(m.get("user") or "") for m in machines]
    return [n for n in names if n and n.lower() not in ids]


def agent_path(cfg: CollectorConfig) -> str:
    """The ops-agent the engine Mac's own reading runs: ``agent`` in collector.toml, else ``~/.local/bin/ops-agent``
    (the path the ops-read forced command runs), else the one beside this collector."""
    import sys
    from pathlib import Path

    if cfg.agent:
        return str(Path(cfg.agent).expanduser())
    linked = Path("~/.local/bin/ops-agent").expanduser()
    if linked.exists():
        return str(linked)
    return str(Path(sys.executable).parent / "ops-agent")
