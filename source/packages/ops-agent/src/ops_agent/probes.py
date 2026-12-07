"""Small, read-only probes of this Mac. Each one has a short timeout, never raises, and never invents a value:
anything it cannot read comes back as ``None`` (or ``unknown``)."""

from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
import sys
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from . import native

PROBE_TIMEOUT_S = 0.25
CMD_TIMEOUT_S = 1.0
LOOPBACK = ("127.0.0.1", "localhost", "::1")
THEME_SUFFIXES = (".css", ".tcss", ".json", ".conf", ".toml")


def run(argv: list[str], timeout: float = CMD_TIMEOUT_S) -> str | None:
    """stdout of a fixed argv (never a shell), or ``None``."""
    if not Path(argv[0]).exists():
        return None
    try:
        out = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout if out.returncode == 0 else None


def http_ok(url: str, path: str, timeout: float = PROBE_TIMEOUT_S) -> bool:
    """True when a loopback HTTP server answers ``GET path`` with 200; refuses anything that is not loopback."""
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.hostname not in LOOPBACK:
        return False
    import http.client  # lazy: only the models probe needs it

    conn = http.client.HTTPConnection(parts.hostname, parts.port or 80, timeout=timeout)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        resp.read(4096)
        return resp.status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def model_states(models: Mapping[str, Any]) -> dict[str, str]:
    """Ollama first; LM Studio is a quiet fallback (absent is ``not-installed``, never an error)."""
    if models.get("policy") == "rules-only":
        return {"ollama": "disabled", "lmstudio": "disabled"}
    if http_ok(str(models.get("ollama_url")), "/api/version"):
        ollama = "answering"
    else:
        ollama = "not-answering" if (shutil.which("ollama") or Path("/Applications/Ollama.app").exists()) \
            else "not-installed"
    if not models.get("lmstudio_fallback", True):
        lmstudio = "disabled"
    elif http_ok(str(models.get("lmstudio_url")), "/v1/models"):
        lmstudio = "answering"
    else:
        installed = shutil.which("lms") or Path("/Applications/LM Studio.app").exists()
        lmstudio = "not-answering" if installed else "not-installed"
    return {"ollama": ollama, "lmstudio": lmstudio}


_SWAP = re.compile(r"used\s*=\s*([0-9.]+)([KMGT])")
_UNIT = {"K": 1 / 1024, "M": 1.0, "G": 1024.0, "T": 1024.0 * 1024}


def parse_swapusage(text: str) -> float | None:
    m = _SWAP.search(text or "")
    return round(float(m.group(1)) * _UNIT[m.group(2)], 2) if m else None


def sysctl(name: str) -> str | None:
    out = run(["/usr/sbin/sysctl", "-n", name])
    return out.strip() if out else None


def swap_used_mb() -> float | None:
    v = native.swap_used_mb()
    return v if v is not None else swap_used_mb_sysctl()


def swap_used_mb_sysctl() -> float | None:
    return parse_swapusage(sysctl("vm.swapusage") or "")


def ram_mb() -> tuple[float, float] | None:
    v = native.ram_mb()
    return v if v is not None else ram_mb_vmstat()


def ram_mb_vmstat() -> tuple[float, float] | None:
    """(used, total) MB from ``hw.memsize`` and ``vm_stat`` (active + wired + compressed pages)."""
    total = sysctl("hw.memsize")
    stat = run(["/usr/bin/vm_stat"])
    if not total or not stat:
        return None
    m = re.search(r"page size of (\d+) bytes", stat)
    page = int(m.group(1)) if m else 4096
    pages = 0
    for key in ("Pages active", "Pages wired down", "Pages occupied by compressor"):
        k = re.search(rf"{key}:\s+(\d+)", stat)
        pages += int(k.group(1)) if k else 0
    total_mb = int(total) / 1048576
    return round(min(pages * page / 1048576, total_mb), 1), round(total_mb, 1)


_CPU_LAST: dict[str, Any] = {}
CPU_MEMO_MAX_AGE_S = 60.0


def cpu_pct() -> float | None:
    """One-shot CPU % (``ops-agent sample``): a single non-sleeping ``ps`` read."""
    return cpu_pct_ps()


def cpu_pct_sampler() -> float | None:
    """Background-sampler CPU %: libSystem tick deltas since the previous cycle (no sleep, no subprocess). The first
    cycle, a stale memo or unavailable counters fall back to the one-shot ``ps`` read."""
    now = native.cpu_ticks()
    if now is None:
        return cpu_pct_ps()
    prev, at = _CPU_LAST.get("ticks"), float(_CPU_LAST.get("at", 0.0))
    fresh = prev is not None and 0 < time.monotonic() - at <= CPU_MEMO_MAX_AGE_S
    _CPU_LAST.update(ticks=now, at=time.monotonic())
    pct = native.cpu_pct_between(prev, now) if fresh else None
    return pct if pct is not None else cpu_pct_ps()


def cpu_pct_ps() -> float | None:
    """Sum of per-process %CPU over the core count, clamped to 0..100."""
    out = run(["/bin/ps", "-A", "-o", "%cpu="])
    if out is None:
        return None
    total = 0.0
    for line in out.split():
        try:
            total += float(line.replace(",", "."))
        except ValueError:
            continue
    return round(max(0.0, min(100.0, total / (os.cpu_count() or 1))), 1)


def uptime_s(now: float) -> int | None:
    boot = native.boot_time()
    return max(0, int(now - boot)) if boot is not None else uptime_s_sysctl(now)


def uptime_s_sysctl(now: float) -> int | None:
    m = re.search(r"sec = (\d+)", sysctl("kern.boottime") or "")
    return max(0, int(now - int(m.group(1)))) if m else None


def power() -> dict[str, Any]:
    out = run(["/usr/bin/pmset", "-g", "batt"])
    if not out:
        return {"source": "unknown", "battery_pct": None}
    source = "ac" if "AC Power" in out else "battery" if "Battery Power" in out else "unknown"
    m = re.search(r"(\d{1,3})%", out)
    return {"source": source, "battery_pct": int(m.group(1)) if m else None}


def interfaces() -> set[str]:
    try:
        return {name for _, name in socket.if_nameindex()}
    except OSError:
        return set()


def volume_state(path: str | None) -> str:
    """``mounted-writable`` / ``mounted-readonly`` / ``not-mounted`` / ``check-failed``. Never lists the contents,
    never writes.

    0.11.2: the system mount table decides first. ``os.path.ismount`` lstat()s ``<path>/..`` and ``os.access`` asks
    for the volume itself, and macOS privacy (removable / network volumes) can refuse both to an agent run by launchd
    or over ssh, which read as ``absent`` while the drive was mounted and Second Brain was reading it.
    0.11.3 (Ops Centre 0.13.11): ``absent`` is split. ``not-mounted`` means the mount table was read and the drive is
    not in it; ``check-failed`` means the table could not be read and the fallback could not prove a mount, so the
    agent does not know. A configured path inside a mounted ``/Volumes/<name>`` (a folder on the drive, a trailing
    slash) counts as that volume. The root and the system data volume never stand in for a drive."""
    table = mount_table()
    if table is None:
        try:
            if path and os.path.ismount(path):
                return "mounted-writable" if os.access(path, os.W_OK) else "mounted-readonly"
        except OSError:
            pass
        return "check-failed"
    if not path:
        return "not-mounted"
    m = mount_point_of(path, table)
    if m is not None:
        opts = table[m]
        return "mounted-readonly" if "read-only" in opts or "rdonly" in opts else "mounted-writable"
    try:
        if os.path.normpath(path) in mounted_paths() or os.path.ismount(path):
            return "mounted-writable" if os.access(path, os.W_OK) else "mounted-readonly"
    except OSError:
        return "check-failed"
    return "not-mounted"


def mount_point_of(path: str, table: Mapping[str, Any] | list[str]) -> str | None:
    """The mount point that holds ``path``: the path itself when it is in the table, else the longest mounted
    ``/Volumes/<name>`` it lies inside (0.11.3). Never ``/`` or ``/System/Volumes/...``."""
    p = os.path.normpath(os.path.expanduser(path))
    if p in table:
        return p
    best: str | None = None
    for m in table:
        if m.startswith("/Volumes/") and p.startswith(m.rstrip("/") + "/") and (best is None or len(m) > len(best)):
            best = m
    return best


def mount_table() -> dict[str, list[str]] | None:
    """Mount point -> its options from ``/sbin/mount`` (read only); ``None`` when the table cannot be read (0.11.3:
    that is ``check-failed``, not ``not-mounted``)."""
    try:
        r = subprocess.run(["/sbin/mount"], capture_output=True, text=True, timeout=5, check=False,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    if getattr(r, "returncode", 0) not in (0, None) or not isinstance(r.stdout, str):
        return None
    out: dict[str, list[str]] = {}
    for line in r.stdout.splitlines():
        m = re.match(r"^.+? on (/.*?) \(([^()]*)\)\s*$", line)
        if m:
            out[m.group(1)] = [o.strip() for o in m.group(2).split(",")]
    return out if out else None


def mount_options() -> dict[str, list[str]]:
    """Mount point -> its options from ``/sbin/mount`` (read only); empty when it cannot be read."""
    return mount_table() or {}


BRIDGE = "bridge0"
PEER_PORT = 22  # Remote Login: every fleet Mac answers it (a refusal is an answer too)
PEER_TIMEOUT_S = 0.7
MAX_PEERS = 4
_IFACE = re.compile(r"^([A-Za-z0-9]+): flags=")
_ARP = re.compile(r"\((\d{1,3}(?:\.\d{1,3}){3})\) at [0-9a-fA-F]{1,2}(?::[0-9a-fA-F]{1,2}){5} on bridge0\b")


def parse_ifconfig(text: str) -> dict[str, dict[str, Any]]:
    """0.11.4: ``ifconfig`` output -> ``{iface: {"status": "active" | "inactive" | None, "members": [...]}}``."""
    out: dict[str, dict[str, Any]] = {}
    cur: dict[str, Any] | None = None
    for line in text.splitlines():
        m = _IFACE.match(line)
        if m:
            cur = out.setdefault(m.group(1), {"status": None, "members": []})
            continue
        s = line.strip()
        if cur is None:
            continue
        if s.startswith("member: ") and len(s.split()) > 1:
            cur["members"].append(s.split()[1])
        elif s.startswith("status: "):
            cur["status"] = s.split(":", 1)[1].strip()
    return out


def bridge_neighbours(arp_text: str, own: str | None = None) -> list[str]:
    """Complete ARP entries on bridge0 (``arp -an -i bridge0``), without this Mac's own address. Used only to probe;
    never reported or printed."""
    seen: list[str] = []
    for line in arp_text.splitlines():
        m = _ARP.search(line)
        if m and m.group(1) != own and m.group(1) not in seen and "permanent" not in line:
            seen.append(m.group(1))
    return seen[:MAX_PEERS]


def peer_answers(addrs: list[str], port: int = PEER_PORT, timeout: float = PEER_TIMEOUT_S) -> bool:
    """True when one bridge neighbour answers within ``timeout`` (a connect or a refusal); False when all time out."""
    for a in addrs:
        try:
            with socket.create_connection((a, port), timeout=timeout):
                return True
        except ConnectionRefusedError:
            return True
        except OSError:
            continue
    return False


def bridge_link_from(ifconfig_text: str | None, arp_text: str | None, answer: Any = peer_answers,
                     own: str | None = None) -> str:
    """0.11.4 (Ops Centre 0.14.1): the Thunderbolt Bridge link from live evidence only.

    ``down``: no bridge0, or none of its member ports (en*) is ``status: active`` (the cable is out; bridge0 itself
    and its self-assigned address outlive the cable), or every known bridge neighbour timed out. ``up``: a member
    port is active and a neighbour answered (or none is known yet: a fresh cable). ``unknown``: ifconfig failed."""
    if ifconfig_text is None:
        return "unknown"
    ifs = parse_ifconfig(ifconfig_text)
    br = ifs.get(BRIDGE)
    if br is None:
        return "down"
    if not any((ifs.get(m) or {}).get("status") == "active" for m in br["members"]):
        return "down"
    peers = bridge_neighbours(arp_text or "", own)
    if not peers:
        return "up"
    return "up" if answer(peers) else "down"


def bridge_link() -> str:
    """Live: ``/sbin/ifconfig`` (members and their status), then ``/usr/sbin/arp -an -i bridge0`` (read only)."""
    text = run(["/sbin/ifconfig"])
    if text is None:
        return "unknown"
    ifs = parse_ifconfig(text)
    br = ifs.get(BRIDGE)
    if br is None or not any((ifs.get(m) or {}).get("status") == "active" for m in br["members"]):
        return "down"
    return bridge_link_from(text, run(["/usr/sbin/arp", "-an", "-i", BRIDGE]), peer_answers, bridge_address())


def bridge_address() -> str | None:
    """This Mac's own Thunderbolt Bridge (``bridge0``) IPv4 address, from ``ipconfig getifaddr bridge0`` (read only).

    0.11.2: reported in the sample's ``network.thunderbolt.address`` when the config names none, so the collector and
    the AirHub mirror can try the Thunderbolt route to a Mac that is reached through another Mac's bridge (AirClient
    through AlphaPro). Used for connecting, never printed by the install."""
    out = run(["/usr/sbin/ipconfig", "getifaddr", "bridge0"])
    value = (out or "").strip()
    return value if re.fullmatch(r"[0-9]{1,3}(\.[0-9]{1,3}){3}", value) else None


def mounted_paths() -> list[str]:
    """Mount points from the system mount table (``/sbin/mount``, read only). Empty when it cannot be read."""
    try:
        r = subprocess.run(["/sbin/mount"], capture_output=True, text=True, timeout=5, check=False,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return []
    out = []
    for line in r.stdout.splitlines():
        m = re.match(r"^.+? on (/.*?) \([a-z0-9_]+[,)]", line)
        if m:
            out.append(m.group(1))
    return out


def volume_path(name: str, configured: str | None) -> str | None:
    """The mount path for the Work / Models drive: the configured path when there is one, else the volume that macOS
    mounts under /Volumes (``Work``, or ``Work-1`` when a second mount took the name; a network share counts)."""
    if configured:
        return configured
    base = f"/Volumes/{name}"
    try:
        table = mounted_paths()  # 0.11.2: the mount table first (macOS privacy can make ismount() say no)
    except OSError:
        table = []  # 0.11.3: volume_state reports check-failed; finding the drive must not crash the sample
    if base in table or os.path.ismount(base):
        return base
    pat = re.compile(rf"/Volumes/{re.escape(name)}(-[0-9]+)?", re.IGNORECASE)
    for p in table:
        if pat.fullmatch(p):
            return p
    return None


def volume_disks(paths: dict[str, str | None]) -> list[dict[str, Any]]:
    """Free space of the mounted Work / Models volumes as ``disks`` rows labelled ``Work`` / ``Models``."""
    out = []
    try:
        table = mounted_paths()
    except OSError:
        table = []  # 0.11.3: no free-space row is invented; the state says check-failed
    for label, path in paths.items():
        if not path or not (mount_point_of(path, table) is not None or os.path.ismount(path)):
            continue
        try:
            free = shutil.disk_usage(path).free
        except OSError:
            continue
        out.append({"volume": label, "free_gb": round(free / 1e9, 1)})
    return out


def disk_label(mount: str) -> str:
    name = "root" if mount == "/" else Path(mount).name
    label = re.sub(r"[^A-Za-z0-9 ._-]", "-", name)[:40]
    return label or "volume"


def disks(mounts: list[str]) -> list[dict[str, Any]]:
    out = []
    for m in mounts[:16]:
        try:
            free = shutil.disk_usage(m).free
        except OSError:
            continue
        out.append({"volume": disk_label(m), "free_gb": round(free / 1e9, 1)})
    return out


def theme_hashes(folder: str | None) -> dict[str, str]:
    if not folder or not Path(folder).expanduser().is_dir():
        return {}
    import hashlib

    out: dict[str, str] = {}
    for p in sorted(Path(folder).expanduser().iterdir()):
        name = p.name.lower()
        if p.is_file() and p.suffix in THEME_SUFFIXES and re.fullmatch(r"[a-z0-9._-]+", name) and len(out) < 32:
            out[name] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def is_darwin() -> bool:
    return sys.platform == "darwin"
