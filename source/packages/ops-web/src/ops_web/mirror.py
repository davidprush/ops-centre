"""0.13.2: a read-only mirror of AirHub's collector cache for the Macs that have no collector of their own.

0.13.1 fetched AirHub's ops-web over the Mac's own 127.0.0.1:8090. That is wrong: AirHub's ops-web listens on
AirHub's loopback only, so on AlphaPro and AirClient 127.0.0.1:8090 is their own loopback. 0.13.2 reads the cache
over ssh instead: ``ssh -T <user>@<airhub> ops-cache-export`` with a dedicated read-only key. AirHub accepts that
key for ONE forced command (``restrict,command=...``) that prints ``ops-cache-export/1`` (the cache files as JSON) and
nothing else, so AirHub's ops-web stays loopback only and no listener is added there.

Path order: the Thunderbolt Bridge first (AirHub's ``thunderbolt_address`` from the host map, else a neighbour on
``bridge0``), then the LAN name (``airhub.local``). The host key is checked strictly against the one known_hosts
file that came with the key (``HostKeyAlias``), so the address that answered does not matter. Addresses are used,
never printed or stored in ``mirror.json`` (only ``via``: ``thunderbolt`` or ``lan``).

0.13.7: AirClient reaches AirHub through AlphaPro's Thunderbolt Bridge, where AirHub is rarely in AirClient's ``arp``
table and the host map has no Thunderbolt address for AirHub itself. AirHub's own agent reports its bridge0 address in
its sample (``fleet.json``, ops-agent 0.11.2); that address is tried after the host map's and before the ``bridge0``
neighbours. The Thunderbolt paths are always tried before the LAN name (a LAN success no longer sticks); after they
all fail the mirror uses the LAN name and tries Thunderbolt again a minute later (cables reconnected).

Nothing is invented: ``fleet.json`` keeps the collector's own ``updated_at``, so when AirHub or the mirror stops,
the page turns stale and says why. ``mirror.json`` records the last fetch (``ops-mirror/1``).

0.14.2 (item 16): a partial export no longer blanks the cards for a cycle. A cache file missing from one export (or a
Mac's sample missing while the Mac is still online, or a Mac missing from ``fleet.json``) keeps its last good copy for
up to ``KEEP_FETCHES`` fetches in a row; only after that is it treated as really gone. The kept sample keeps its own
``sampled_at`` and ``fleet.json`` its ``updated_at``, so nothing is made fresher than it is.

0.13.3: macOS Local Network privacy can stop a LaunchAgent (this ops-web) from reaching AirHub while a Terminal still
can: every path then fails with ``No route to host`` (EHOSTUNREACH). Under launchd that is recorded as
``local-network-blocked`` in ``mirror.json``, and the page says which System Settings entry to switch on. Nothing is
bypassed: the entry is the user's to grant (System Settings > Privacy & Security > Local Network).

The 0.13.1 loopback HTTP source (``mirror_source``) is kept for tests and for a Mac that really can reach a loopback
ops-web (for example through an ``ssh -L`` tunnel you set up yourself).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ops_core.sshtrust import FAILURE_LABEL, classify_failure, strict_options

from .state import LOCAL_NETWORK, read_json

SOURCE_RE = re.compile(r"^http://(127\.0\.0\.1|localhost):[0-9]{2,5}/?$")
EXPORT_SCHEMA = "ops-cache-export/1"
MIRROR_SCHEMA = "ops-mirror/1"
FILES: tuple[str, ...] = ("fleet.json", "health.json", "alerts.json", "tiles.json", "models.json",
                          "relocation.json", "keys.json", "hostmap.json")
MAX_BYTES = 8 * 1024 * 1024
EVERY_S = 20.0
TIMEOUT_S = 5.0
SSH = "/usr/bin/ssh"
ARP = "/usr/sbin/arp"
SSH_TIMEOUT_S = 12.0
SSH_CONNECT_S = 3
SSH_COMMAND = "ops-cache-export"  # ignored by the forced command; a login without one runs nothing useful
HOST_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]{0,61}[A-Za-z0-9])?$")
USER_RE = re.compile(r"^[A-Za-z0-9._][A-Za-z0-9._-]{0,31}$")
ALIAS_RE = re.compile(r"^ops-[a-z0-9][a-z0-9-]{0,40}$")
NAME_RE = re.compile(r"^[a-z][a-z0-9-]{0,30}$")
LINK_LOCAL_RE = re.compile(r"^169\.254\.[0-9]{1,3}\.[0-9]{1,3}$")
NO_ROUTE = b"no route to host"  # EHOSTUNREACH: what macOS Local Network privacy answers a blocked LaunchAgent
SSH_KEYS = frozenset({"user", "identity", "known_hosts", "lan", "alias", "name", "port"})
KEEP_FETCHES = 3  # 0.14.2: fetches in a row a missing file / sample / Mac keeps its last good copy
ONLINE = ("ok", "undocked")  # the Mac states whose card shows a sample (ops_web.view.ONLINE_STATES)
TB_RETRY_S = 60.0  # 0.13.7: after every Thunderbolt path failed, the LAN name alone until this many seconds pass


def under_launchd(environ: Mapping[str, str] | None = None) -> bool:
    """True when this process is a launchd job (a LaunchAgent such as ops-web), not a Terminal shell or an app.

    launchd sets ``XPC_SERVICE_NAME`` to the job's label; a Terminal shell has ``0`` and an app ``application.*``.
    Local Network privacy (a per-program setting) is what can block a job like this while a Terminal still works.
    """
    name = (os.environ if environ is None else environ).get("XPC_SERVICE_NAME", "")
    return bool(name) and name != "0" and not name.startswith("application.")


class MirrorError(ValueError):
    """A fetch that failed for a reason worth saying (never contains an address)."""


def check_source(url: str) -> str:
    """The source URL, or ``ValueError``: only ``http://127.0.0.1:PORT`` / ``http://localhost:PORT`` is allowed."""
    if not isinstance(url, str) or not SOURCE_RE.match(url):
        raise ValueError("mirror_source must be http://127.0.0.1:PORT (loopback only)")
    return url.rstrip("/")


def check_ssh(spec: Any) -> dict[str, Any]:
    """A validated ``mirror_ssh`` object (see ``SshSource``), or ``ValueError``."""
    if not isinstance(spec, dict):
        raise ValueError("mirror_ssh must be an object")
    extra = sorted(set(spec) - SSH_KEYS)
    if extra:
        raise ValueError(f"mirror_ssh: unknown key(s) {', '.join(extra)}")
    out: dict[str, Any] = {}
    for key, rx in (("user", USER_RE), ("lan", HOST_RE), ("alias", ALIAS_RE), ("name", NAME_RE)):
        v = spec.get(key, "airhub" if key == "name" else None)
        if not isinstance(v, str) or not rx.match(v):
            raise ValueError(f"mirror_ssh.{key} is missing or not valid")
        out[key] = v
    for key in ("identity", "known_hosts"):
        v = spec.get(key)
        if not isinstance(v, str) or not v or any(c in v for c in '"\n\r\0'):
            raise ValueError(f"mirror_ssh.{key} must be a path")
        out[key] = v
    port = spec.get("port")
    if port is not None:
        if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
            raise ValueError("mirror_ssh.port must be a port number")
        out["port"] = port
    return out


def export_cache(state: Path, hostmap: Path | None) -> dict[str, Any]:
    """``ops-cache-export/1``: the cache files that parse as JSON objects (size-bounded, read-only)."""
    files: dict[str, Any] = {}
    for name in FILES:
        path = hostmap if name == "hostmap.json" else state / name
        data = read_json(path) if path is not None else None
        if isinstance(data, dict):
            files[name] = data
    return {"schema": EXPORT_SCHEMA, "exported_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "files": files}


def _write(path: Path, doc: dict[str, Any]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, separators=(",", ":"))
    os.replace(tmp, path)


def _clean_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if k not in ("SSH_AUTH_SOCK", "SSH_AGENT_PID")}


class SshSource:
    """Fetch AirHub's ``ops-cache-export/1`` over ssh with the dedicated read-only mirror key."""

    def __init__(self, spec: Mapping[str, Any], dest: Path, runner: Callable[..., Any] | None = None,
                 launchd: Callable[[], bool] | None = None) -> None:
        self.launchd = launchd or under_launchd
        self.spec = check_ssh(dict(spec))
        self.dest = Path(dest)
        self.runner = runner or subprocess.run
        self.last_via: str | None = None
        self._good: tuple[str, str] | None = None
        self._tb_retry_at = 0.0
        self.candidates_tried: list[tuple[str, str]] = []
        self.clock: Callable[[], float] = time.monotonic

    # ---- where to connect (addresses are used, never printed or stored) -----------------------------------------
    def _hostmap_tb(self) -> str | None:
        hm = read_json(self.dest / "hostmap.json")
        for m in hm.get("machines", []) if isinstance(hm, dict) and isinstance(hm.get("machines"), list) else []:
            if isinstance(m, dict) and m.get("name") == self.spec["name"]:
                v = m.get("thunderbolt_address")
                if isinstance(v, str) and (LINK_LOCAL_RE.match(v) or HOST_RE.match(v)):
                    return v
        return None

    def _reported_tb(self) -> str | None:
        """AirHub's own bridge0 address from its sample in the mirrored ``fleet.json`` (never printed)."""
        doc = read_json(self.dest / "fleet.json")
        for h in doc.get("hosts", []) if isinstance(doc, dict) and isinstance(doc.get("hosts"), list) else []:
            if isinstance(h, dict) and h.get("id") == self.spec["name"] and isinstance(h.get("sample"), dict):
                tb = (h["sample"].get("network") or {}).get("thunderbolt") or {}
                v = tb.get("address") if isinstance(tb, dict) else None
                if isinstance(v, str) and (LINK_LOCAL_RE.match(v) or re.fullmatch(r"[0-9]{1,3}(\.[0-9]{1,3}){3}", v)):
                    return v
        return None

    def _bridge_neighbours(self) -> list[str]:
        """Link-local neighbours on bridge0 (``arp -an -i bridge0``): the Thunderbolt Bridge peers, when the host map
        has no address for AirHub yet. At most three."""
        try:
            out = self.runner([ARP, "-an", "-i", "bridge0"], capture_output=True, text=True, timeout=3, check=False)
        except (OSError, subprocess.SubprocessError):
            return []
        found: list[str] = []
        for m in re.finditer(r"\(([0-9.]+)\)", str(getattr(out, "stdout", ""))):
            if LINK_LOCAL_RE.match(m.group(1)) and m.group(1) not in found:
                found.append(m.group(1))
        return found[:3]

    def candidates(self) -> list[tuple[str, str]]:
        order: list[tuple[str, str]] = []
        if self.clock() >= self._tb_retry_at:
            if self._good is not None and self._good[0] == "thunderbolt":
                order.append(self._good)
            known = [a for a in (self._hostmap_tb(), self._reported_tb()) if a]
            for addr in known + [a for a in self._bridge_neighbours() if a not in known]:
                if ("thunderbolt", addr) not in order:
                    order.append(("thunderbolt", addr))
        lan = ("lan", str(self.spec["lan"]))
        if lan not in order:
            order.append(lan)
        return order

    def argv(self, host: str) -> list[str]:
        s = self.spec
        known = str(Path(str(s["known_hosts"])).expanduser())
        ident = str(Path(str(s["identity"])).expanduser())
        argv = [SSH, "-F", "/dev/null", *strict_options(known, str(s["alias"]), ident),
                "-o", f"ConnectTimeout={SSH_CONNECT_S}", "-o", "LogLevel=ERROR", "-T", "-l", str(s["user"])]
        if s.get("port"):
            argv += ["-p", str(s["port"])]
        return [*argv, host, SSH_COMMAND]

    def fetch(self) -> bytes:
        failed: list[str] = []
        kinds: list[str] = []  # per failed path: timeout | noroute | other
        self.candidates_tried = self.candidates()
        for via, host in self.candidates_tried:
            try:
                out = self.runner(self.argv(host), capture_output=True, timeout=SSH_TIMEOUT_S, check=False,
                                  env=_clean_env(), stdin=subprocess.DEVNULL)
            except subprocess.TimeoutExpired:
                failed.append("no answer in time")
                kinds.append("timeout")
                continue
            except OSError:
                raise MirrorError("ssh is not runnable here") from None
            stdout: bytes = out.stdout or b""
            if out.returncode == 255:
                err = out.stderr or b""
                failed.append(FAILURE_LABEL.get(classify_failure(err), "unreachable"))
                low = (err if isinstance(err, bytes) else str(err).encode("utf-8", "replace")).lower()
                kinds.append("noroute" if NO_ROUTE in low else "timeout" if b"timed out" in low else "other")
                continue
            if stdout.lstrip()[:1] != b"{":
                raise MirrorError("AirHub accepted the key but did not run the export (is 0.13.2 set up on AirHub?)")
            if len(stdout) > MAX_BYTES:
                raise MirrorError("too big")
            self._good = (via, host)
            self.last_via = via
            if via == "lan" and any(k == "thunderbolt" for k, _ in self.candidates_tried):
                self._tb_retry_at = self.clock() + TB_RETRY_S
            return stdout
        # the most useful reason wins: a refused key or a changed host key beats "unreachable"
        for label in ("key not accepted", "host key not trusted"):
            if label in failed:
                raise MirrorError(label)
        # 0.13.3: under launchd, "No route to host" on the last path (and nothing worse on the others) is macOS Local
        # Network privacy blocking this program, not a missing route: a Terminal reaches AirHub with the same key
        if kinds and kinds[-1] == "noroute" and all(k in ("noroute", "timeout") for k in kinds) and self.launchd():
            raise MirrorError(LOCAL_NETWORK)
        raise MirrorError(failed[-1] if failed else "no path to AirHub")


class Mirror:
    def __init__(self, source: str, dest: Path, every_s: float = EVERY_S,
                 fetch: Callable[[str], bytes] | None = None, ssh: SshSource | None = None) -> None:
        self.ssh = ssh
        self.source = "ssh" if ssh is not None else check_source(source)
        self.dest = Path(dest)
        self.every_s = every_s
        self._fetch = fetch or self._http
        self._stop = threading.Event()
        self.last_ok: str | None = None
        self.error: str | None = None
        self._missing: dict[str, int] = {}  # 0.14.2: "file" or "host:<id>" -> fetches in a row it was missing

    def _held(self, key: str, missing: bool) -> bool:
        """0.14.2: True while a missing piece still keeps its last good copy (fewer than KEEP_FETCHES in a row)."""
        if not missing:
            self._missing.pop(key, None)
            return False
        self._missing[key] = self._missing.get(key, 0) + 1
        return self._missing[key] < KEEP_FETCHES

    def _steady(self, doc: dict[str, Any]) -> dict[str, Any]:
        """0.14.2: ``fleet.json`` with each Mac's last good entry / sample kept through a partial export."""
        old = read_json(self.dest / "fleet.json")
        prev = {str(h.get("id")): h for h in old.get("hosts", []) if isinstance(h, dict)} \
            if isinstance(old, dict) and isinstance(old.get("hosts"), list) else {}
        hosts = doc.get("hosts") if isinstance(doc.get("hosts"), list) else None
        if hosts is None or not prev:
            return doc
        out: list[Any] = []
        seen: set[str] = set()
        for h in hosts:
            if not isinstance(h, dict):
                out.append(h)
                continue
            hid = str(h.get("id"))
            seen.add(hid)
            p = prev.get(hid) or {}
            gap = (str(h.get("state") or "") in ONLINE and not isinstance(h.get("sample"), dict)
                   and isinstance(p.get("sample"), dict))
            out.append({**h, "sample": p["sample"]} if self._held("sample:" + hid, gap) else h)
        for hid, p in prev.items():
            if hid not in seen and self._held("host:" + hid, True):
                out.append(p)
        for key in [k for k in self._missing if k.startswith("host:") and k[5:] in seen]:
            self._missing.pop(key, None)
        return {**doc, "hosts": out}

    @staticmethod
    def _http(url: str) -> bytes:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url, timeout=TIMEOUT_S) as resp:  # noqa: S310 - loopback only (check_source)
            body: bytes = resp.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError("too big")
        return body

    def _note(self, ok: bool) -> None:
        doc = {"schema": MIRROR_SCHEMA, "source": self.source, "ok": ok, "error": self.error,
               "last_ok": self.last_ok, "checked_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}
        if self.ssh is not None:
            doc["via"] = self.ssh.last_via
        try:
            _write(self.dest / "mirror.json", doc)
        except OSError:
            pass

    def fetch_once(self) -> bool:
        """One fetch: True when the source's export was valid and its files were written."""
        try:
            self.dest.mkdir(parents=True, exist_ok=True, mode=0o700)
            raw = self.ssh.fetch() if self.ssh is not None else self._fetch(self.source + "/api/cache")
            data = json.loads(raw)
            if (not isinstance(data, dict) or data.get("schema") != EXPORT_SCHEMA
                    or not isinstance(data.get("files"), dict)):
                raise ValueError("not an ops-cache-export/1 document (is AirHub on ops-web 0.13.4?)")
            files: dict[str, Any] = data["files"]
            for name in FILES:
                doc = files.get(name)
                if isinstance(doc, dict):
                    self._held(name, False)
                    _write(self.dest / name, self._steady(doc) if name == "fleet.json" else doc)
                elif name != "fleet.json" and not self._held(name, (self.dest / name).exists()):
                    (self.dest / name).unlink(missing_ok=True)
            self.last_ok = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            self.error = None
            self._note(True)
            return True
        except (OSError, ValueError, urllib.error.URLError) as exc:
            self.error = type(exc).__name__ if not isinstance(exc, ValueError) else str(exc)[:120]
            self._note(False)
            return False

    def run(self) -> None:
        while not self._stop.is_set():
            self.fetch_once()
            self._stop.wait(self.every_s)

    def start(self) -> None:
        threading.Thread(target=self.run, name="ops-web-mirror", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()


def export_main(argv: list[str]) -> int:
    """``python -m ops_web.mirror export --live ops-web-live.json``: print ``ops-cache-export/1`` for AirHub's cache
    (the forced command behind the mirror key). Reads two folders' JSON files; writes nothing; takes no other input."""
    if len(argv) != 2 or argv[0] != "--live":
        print("usage: python -m ops_web.mirror export --live <ops-web-live.json>", file=sys.stderr)
        return 2
    live = read_json(Path(argv[1]).expanduser())
    if not isinstance(live, dict):
        print("ops-cache-export: the live config is not readable", file=sys.stderr)
        return 1
    state = Path(str(live.get("state_dir") or "~/Library/Application Support/ops-centre")).expanduser()
    hm = live.get("hostmap")
    hostmap = Path(str(hm)).expanduser() if hm else None
    sys.stdout.write(json.dumps(export_cache(state, hostmap), separators=(",", ":")))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(export_main(sys.argv[2:]) if sys.argv[1:2] == ["export"] else 2)
