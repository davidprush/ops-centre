"""The fast ``sample`` path (0.1.1): a private on-disk cache and a direct ``ops-machine/1`` check without jsonschema.

``ops-agent run`` (the LaunchAgent sampler) writes its latest sample atomically to ``sample.json`` (mode 0600, in a
0700 folder owned by this user). ``ops-agent sample`` serves that file when it is fresh, so a collector visit spawns
no probes. Slow-changing readings (power, models, disks, theme hashes) are kept in ``slow.json`` for a short TTL.
A cache that is stale, not ours, group/world readable, a symlink, oversized or not a valid sample is ignored.

Only the standard library is imported here: the hot path never loads ``ops_core`` (whose package import pulls in
jsonschema). ``machine_errors`` from ``ops_core.machine`` stays the contract; the tests check both agree.
"""

from __future__ import annotations

import json
import os
import re
import stat
import time
from pathlib import Path
from typing import Any

CACHE_ENV = "OPS_AGENT_CACHE_DIR"
DEFAULT_CACHE_DIR = "~/Library/Caches/ops-centre/agent"
SAMPLE_FILE = "sample.json"
SLOW_FILE = "slow.json"
FRESH_S = 10.0  # the sampler writes every 5 s: two intervals
SLOW_TTL_S = 30.0
MAX_BYTES = 65536



def _host_ids() -> tuple[str, ...]:
    """F1: the host ids from the host-map config, via ops_core/hostlist.py loaded by file path, so the hot path
    still never runs ops_core/__init__ (which imports jsonschema). ops-core is a declared dependency of ops-agent."""
    import importlib.util
    import sys

    mod = sys.modules.get("ops_core.hostlist")
    if mod is None:
        spec = importlib.util.find_spec("ops_core")
        loc = list(spec.submodule_search_locations or []) if spec else []
        if not loc:
            raise ImportError("ops-agent: ops-core is not installed (ops_core.hostlist holds the host list)")
        sub = importlib.util.spec_from_file_location("ops_core_hostlist_fast", Path(loc[0]) / "hostlist.py")
        if sub is None or sub.loader is None:
            raise ImportError("ops-agent: cannot load ops_core/hostlist.py")
        mod = importlib.util.module_from_spec(sub)
        sub.loader.exec_module(mod)
    ids: tuple[str, ...] = mod.host_ids()
    return ids


HOSTS = _host_ids()
_VOLUME = ("mounted-writable", "mounted-readonly", "not-mounted", "check-failed", "absent")  # absent: agent <= 0.11.2
_LINK = ("up", "down", "unknown")
_MODEL = ("answering", "not-answering", "not-installed", "disabled")
_POWER = ("ac", "battery", "unknown")
_KEYS = {"schema", "host", "sampled_at", "cpu_pct", "load", "ram", "swap_used_mb", "temperature", "disks",
         "volumes", "uptime_s", "power", "network", "models"}
_OPTIONAL = {"apps", "theme_hashes"}
_STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?Z")
_DISK = re.compile(r"[A-Za-z0-9 ._-]{1,40}")
_APP_ID = re.compile(r"[a-z0-9-]+")
_APP_VER = re.compile(r"[0-9]+(\.[0-9]+)*((a|b|rc)[0-9]+)?(\.post[0-9]+)?(\.dev[0-9]+)?")
_THEME = re.compile(r"[a-z0-9._-]{1,64}")
_HEX64 = re.compile(r"[0-9a-f]{64}")
_HOSTNAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}")
_TEMP_SRC = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")


def _num(v: Any, lo: float | None = None, hi: float | None = None) -> bool:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
        return False
    return (lo is None or v >= lo) and (hi is None or v <= hi)


def _address(v: Any) -> bool:
    if v is None:
        return True
    if not isinstance(v, str):
        return False
    import ipaddress  # only reached when an address is configured

    try:
        ipaddress.ip_address(v)
        return True
    except ValueError:
        return _HOSTNAME.fullmatch(v) is not None


def _obj(v: Any, required: set[str], allowed: set[str]) -> bool:
    return isinstance(v, dict) and required <= v.keys() <= allowed


def fast_errors(s: Any) -> list[str]:
    """Problems with ``s`` as ``ops-machine/1`` (agent side: temperature cannot be read). Empty means valid."""
    if not isinstance(s, dict):
        return ["(top): not an object"]
    e: list[str] = []
    keys = set(s)
    if not _KEYS <= keys or not keys <= _KEYS | _OPTIONAL:
        e.append("(top): keys")
        return e
    if s["schema"] != "ops-machine/1":
        e.append("schema")
    if s["host"] not in HOSTS:
        e.append("host")
    if not (isinstance(s["sampled_at"], str) and _STAMP.fullmatch(s["sampled_at"])):
        e.append("sampled_at")
    if not _num(s["cpu_pct"], 0, 100):
        e.append("cpu_pct")
    load = s["load"]
    if not (isinstance(load, list) and len(load) == 3 and all(_num(x, 0) for x in load)):
        e.append("load")
    ram = s["ram"]
    if not (_obj(ram, {"used_mb", "total_mb"}, {"used_mb", "total_mb"}) and _num(ram["used_mb"], 0)
            and _num(ram["total_mb"], 1) and ram["used_mb"] <= ram["total_mb"]):
        e.append("ram")
    if not _num(s["swap_used_mb"], 0):
        e.append("swap_used_mb")
    if s["temperature"] != {"state": "unknown"}:  # never read without root on these Macs
        e.append("temperature")
    disks = s["disks"]
    if not (isinstance(disks, list) and len(disks) <= 16 and all(
            _obj(d, {"volume", "free_gb"}, {"volume", "free_gb"}) and isinstance(d["volume"], str)
            and _DISK.fullmatch(d["volume"]) and _num(d["free_gb"], 0) for d in disks)):
        e.append("disks")
    vol = s["volumes"]
    if not (_obj(vol, {"work", "models"}, {"work", "models"}) and vol["work"] in _VOLUME
            and vol["models"] in _VOLUME):
        e.append("volumes")
    up = s["uptime_s"]
    if not (isinstance(up, int) and not isinstance(up, bool) and up >= 0):
        e.append("uptime_s")
    pw = s["power"]
    if not (_obj(pw, {"source"}, {"source", "battery_pct"}) and pw["source"] in _POWER and (
            pw.get("battery_pct") is None or (isinstance(pw["battery_pct"], int)
                                             and not isinstance(pw["battery_pct"], bool)
                                             and 0 <= pw["battery_pct"] <= 100))):
        e.append("power")
    net = s["network"]
    if not (_obj(net, {"lan", "thunderbolt"}, {"lan", "thunderbolt"}) and all(
            _obj(net[k], {"link"}, {"link", "address"}) and net[k]["link"] in _LINK
            and _address(net[k].get("address")) for k in ("lan", "thunderbolt"))):
        e.append("network")
    mod = s["models"]
    if not (_obj(mod, {"ollama", "lmstudio"}, {"ollama", "lmstudio"}) and mod["ollama"] in _MODEL
            and mod["lmstudio"] in _MODEL):
        e.append("models")
    apps = s.get("apps", {})
    if not (isinstance(apps, dict) and len(apps) <= 32 and all(
            isinstance(k, str) and _APP_ID.fullmatch(k) and isinstance(v, str) and len(v) <= 40
            and _APP_VER.fullmatch(v) for k, v in apps.items())):
        e.append("apps")
    th = s.get("theme_hashes", {})
    if not (isinstance(th, dict) and len(th) <= 32 and all(
            isinstance(k, str) and _THEME.fullmatch(k) and isinstance(v, str) and _HEX64.fullmatch(v)
            for k, v in th.items())):
        e.append("theme_hashes")
    return e


def cache_dir(create: bool = False) -> Path | None:
    """The private cache folder (0700, ours, not a symlink), or ``None`` when it is missing or unsafe."""
    p = Path(os.environ.get(CACHE_ENV) or DEFAULT_CACHE_DIR).expanduser()
    try:
        if create and not p.exists():
            p.mkdir(parents=True, mode=0o700)
        st = os.lstat(p)
    except OSError:
        return None
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        return None
    return p


def read_fresh(path: Path, max_age: float, now: float | None = None) -> dict[str, Any] | None:
    """The JSON object in ``path`` when it is a private (0600, ours, regular) file no older than ``max_age``."""
    t = time.time() if now is None else now
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        return None
    try:
        st = os.fstat(fd)
        if (not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o177
                or st.st_size > MAX_BYTES or not -2.0 <= t - st.st_mtime <= max_age):
            return None
        data = json.loads(os.read(fd, MAX_BYTES + 1))
    except (OSError, ValueError):
        return None
    finally:
        os.close(fd)
    return data if isinstance(data, dict) else None


def write_private(path: Path, data: dict[str, Any]) -> bool:
    """Atomic write (temp file 0600 in the same folder, then rename). Never raises."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            os.write(fd, json.dumps(data, separators=(",", ":")).encode("utf-8"))
        finally:
            os.close(fd)
        os.replace(tmp, path)
        return True
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        return False


def cached_sample(host: str, now: float | None = None) -> dict[str, Any] | None:
    """A fresh sampler sample for ``host``, or ``None`` (then the caller takes the cold path)."""
    d = cache_dir()
    if d is None:
        return None
    s = read_fresh(d / SAMPLE_FILE, FRESH_S, now)
    if s is None or s.get("host") != host or fast_errors(s):
        return None
    return s


def store_sample(sample: dict[str, Any]) -> bool:
    d = cache_dir(create=True)
    return d is not None and not fast_errors(sample) and write_private(d / SAMPLE_FILE, sample)
