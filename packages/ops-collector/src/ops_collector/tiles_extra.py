"""0.13.2 sources for the tiles and the Models-card routes. All read-only; nothing is invented.

* Minecraft: a Server List Ping (the status handshake every game client sends): version name and the player
  COUNT only; player names are never read. Down or unreachable is reported as ``down``.
* Dirlume: a status JSON file if one is configured and exists (``dirlume_status_file``).
* Routes: which model each app is set to use, from Dirlume's own settings file (``llm.model`` when the model was
  chosen) and an optional ``routes_file`` (a JSON list of app/model/from). The page decides the route label.
"""

from __future__ import annotations

import json
import os
import plistlib
import re
import socket
import subprocess
import time
from collections.abc import Callable
from datetime import UTC
from pathlib import Path
from typing import Any

SPEC = re.compile(r"^[A-Za-z0-9.-]{1,64}(:[0-9]{1,5})?$")
DEFAULT_DIRLUME_SETTINGS = "~/.config/dirlume/settings.json"


def _varint(n: int) -> bytes:
    n &= 0xFFFFFFFF
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def _take_varint(buf: bytes, i: int) -> tuple[int, int]:
    n = 0
    for shift in range(0, 35, 7):
        if i >= len(buf):
            raise ValueError("short")
        b = buf[i]
        i += 1
        n |= (b & 0x7F) << shift
        if not b & 0x80:
            return n, i
    raise ValueError("varint too long")


def minecraft_status(spec: str, timeout: float = 3.0) -> dict[str, Any]:
    """``{state, version, players}`` for ``host[:port]`` (default 25565); ``{state: down}`` when it does not answer."""
    if not SPEC.match(spec):
        return {"state": "unknown"}
    host, _, port = spec.partition(":")
    portn = int(port) if port else 25565
    if not 0 < portn < 65536:
        return {"state": "unknown"}
    hb = host.encode()
    hs = b"\x00" + _varint(-1) + _varint(len(hb)) + hb + portn.to_bytes(2, "big") + _varint(1)
    try:
        with socket.create_connection((host, portn), timeout) as s:
            s.settimeout(timeout)
            s.sendall(_varint(len(hs)) + hs + b"\x01\x00")
            buf = b""
            while len(buf) < 65536:
                try:
                    ln, i = _take_varint(buf, 0)
                    if len(buf) >= i + ln:
                        break
                except ValueError:
                    pass
                chunk = s.recv(4096)
                if not chunk:
                    break
                buf += chunk
        ln, i = _take_varint(buf, 0)
        pid, i = _take_varint(buf, i)
        sl, i = _take_varint(buf, i)
        doc = json.loads(buf[i:i + sl].decode("utf-8", "replace"))
        if pid != 0 or not isinstance(doc, dict):
            return {"state": "down"}
    except (OSError, ValueError):
        return {"state": "down"}
    ver = doc.get("version")
    pl = doc.get("players")
    out: dict[str, Any] = {"state": "up"}
    if isinstance(ver, dict) and isinstance(ver.get("name"), str):
        out["version"] = re.sub(r"[^A-Za-z0-9 ._-]", "", ver["name"])[:16]
    if isinstance(pl, dict) and isinstance(pl.get("online"), int) and not isinstance(pl.get("online"), bool):
        out["players"] = max(0, pl["online"])
    return out


def _json(path: str) -> Any:
    try:
        p = Path(path).expanduser()
        if p.is_file() and p.stat().st_size < 262144:
            return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    return None


def dirlume_status(path: str) -> dict[str, Any] | None:
    """The Dirlume tile from a status file; only known keys of the right type are kept."""
    d = _json(path) if path else None
    if not isinstance(d, dict):
        return None
    out: dict[str, Any] = {}
    for k in ("state", "work_ssd", "version"):
        if isinstance(d.get(k), str):
            out[k] = d[k][:16]
    for k in ("index_age_s", "pending", "undo_journals"):
        if isinstance(d.get(k), int) and not isinstance(d.get(k), bool):
            out[k] = max(0, d[k])
    if isinstance(d.get("plan_approved"), bool):
        out["plan_approved"] = d["plan_approved"]
    return out or None


def collect_routes(routes_file: str, dirlume_settings: str, this: str) -> list[dict[str, str]]:
    """Apps and the model each is set to use (no route is decided here)."""
    out: list[dict[str, str]] = []
    if dirlume_settings != "off":
        d = _json(dirlume_settings or DEFAULT_DIRLUME_SETTINGS)
        llm = d.get("llm") if isinstance(d, dict) else None
        chosen = isinstance(d, dict) and d.get("model_chosen") is True
        if chosen and isinstance(llm, dict) and isinstance(llm.get("model"), str) \
                and llm["model"].strip() and not llm.get("rules_only"):
            out.append({"app": "Dirlume", "model": llm["model"].strip()[:60], "from": this})
    extra = _json(routes_file) if routes_file else None
    rows = extra.get("routes") if isinstance(extra, dict) else extra
    for r in rows if isinstance(rows, list) else []:
        if isinstance(r, dict) and isinstance(r.get("model"), str) and r["model"].strip() and len(out) < 6:
            out.append({"app": str(r.get("app") or "app")[:40], "model": r["model"].strip()[:60],
                        "from": str(r.get("from") or this)[:40]})
    return out


_VERSION = re.compile(r"(?<![0-9.])([0-9]+(?:\.[0-9]+){1,3}(?:-?(?:a|b|rc)[0-9]+)?(?:\.post[0-9]+)?)(?![0-9])")
_TM_STAMP = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})-([0-9]{6})(?:\.backup)?/*$")


def dirlume_index_age(now: float, cache: str = "") -> int | None:
    """0.13.8: seconds since Dirlume's newest index was written: the newest ``indexes/*.sqlite`` in Dirlume's cache
    folder (``cache``, else ``$XDG_CACHE_HOME/dirlume``, else ``~/.cache/dirlume``; Dirlume's own layout). Only file
    times are read, never the index. None when there is no index."""
    import os
    from pathlib import Path

    root = Path(cache).expanduser() if cache else Path(os.environ.get("XDG_CACHE_HOME") or "~/.cache").expanduser() \
        / "dirlume"
    newest: float | None = None
    try:
        for p in (root / "indexes").glob("*.sqlite"):
            try:
                t = p.stat().st_mtime
            except OSError:
                continue
            newest = t if newest is None else max(newest, t)
    except OSError:
        return None
    return None if newest is None else max(0, int(now - newest))


def dirlume_installed(home: str | None = None, run: Callable[..., Any] = subprocess.run) -> str | None:
    """The installed Dirlume version, read only: ``dirlume --version`` from the usual install places, else the
    version in the pipx venv's package metadata (nothing is run for that). None when Dirlume is not found."""
    h = Path(home or "~").expanduser()
    for exe in (h / ".local/bin/dirlume", Path("/opt/homebrew/bin/dirlume"), Path("/usr/local/bin/dirlume")):
        if not (exe.is_file() and os.access(exe, os.X_OK)):
            continue
        try:
            r = run([str(exe), "--version"], capture_output=True, text=True, timeout=8, check=False,
                    stdin=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            continue
        m = _VERSION.search(f"{r.stdout or ''} {r.stderr or ''}") if r.returncode == 0 else None
        if m:
            return m.group(1)
    roots = [Path(os.environ["PIPX_HOME"]).expanduser()] if os.environ.get("PIPX_HOME") else []
    roots += [h / ".local/pipx", h / "Library/Application Support/pipx"]
    for root in roots:
        for meta in sorted((root / "venvs" / "dirlume").glob("lib/python*/site-packages/dirlume-*.dist-info/METADATA")):
            try:
                head = meta.read_text(encoding="utf-8", errors="replace")[:4000]
            except OSError:
                continue
            for line in head.splitlines():
                if line.startswith("Version:"):
                    m = _VERSION.search(line.split(":", 1)[1])
                    if m:
                        return m.group(1)
    return None


_TMUTIL = "/usr/bin/tmutil"
_NO_ACCESS = ("full disk access", "not permitted", "permission", "privilege", "not authorized",
              "requires root", "must be root")


def _tm_no_access(text: str) -> bool:
    low = text.lower()
    return any(m in low for m in _NO_ACCESS)


def _tm_stamp(path: str) -> float | None:
    m = _TM_STAMP.search(path.strip())
    if not m:
        return None
    try:
        return time.mktime((int(m[1]), int(m[2]), int(m[3]), int(m[4][:2]), int(m[4][2:4]), int(m[4][4:]), 0, 0, -1))
    except (ValueError, OverflowError):
        return None


def mount_points(run: Callable[..., Any] = subprocess.run) -> set[str] | None:
    """0.13.7: mount points from the system mount table (``/sbin/mount``, read only); None when it cannot be read.
    ``os.path.ismount`` alone can be refused by macOS privacy to a launchd job (removable and network volumes)."""
    try:
        r = run(["/sbin/mount"], capture_output=True, text=True, timeout=5, check=False, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0 or not (r.stdout or "").strip():
        return None
    out: set[str] = set()
    for line in (r.stdout or "").splitlines():
        m = re.match(r"^.+? on (/.*?) \([^()]*\)\s*$", line)
        if m:
            out.add(m.group(1))
    return out


_TM_PREFS = "/Library/Preferences/com.apple.TimeMachine.plist"


def tm_prefs_last(path: str = _TM_PREFS) -> float | None:
    """0.13.7: the newest snapshot date Time Machine keeps in its settings (``Destinations[].SnapshotDates``), read
    only, when that file is readable; None otherwise. Used only when the backup disk is not mounted."""
    try:
        with open(path, "rb") as f:
            doc = plistlib.load(f)
    except (OSError, ValueError, plistlib.InvalidFileException):
        return None
    best: float | None = None
    for d in (doc.get("Destinations") if isinstance(doc, dict) else None) or []:
        for s in (d.get("SnapshotDates") if isinstance(d, dict) else None) or []:
            if hasattr(s, "timestamp"):
                try:
                    ts = float(s.replace(tzinfo=s.tzinfo or UTC).timestamp())
                except (ValueError, OverflowError, OSError):
                    continue
                best = ts if best is None or ts > best else best
    return best


def timemachine_status(now: float, run: Callable[..., Any] = subprocess.run,
                       is_mounted: Callable[[str], bool] = os.path.ismount,
                       table: Callable[[], set[str] | None] | None = None,
                       prefs_last: Callable[[], float | None] | None = None) -> dict[str, Any] | None:
    """The Backups tile, read only and never mounting anything. First ``tmutil destinationinfo -X`` (it lists the
    destinations and their mount points without mounting). Only when a destination is already mounted is
    ``tmutil latestbackup`` asked (never with -m, which would mount); with nothing mounted the Check row says
    ``not mounted``. When destinationinfo lists several destinations, each MOUNTED one is asked by its mount point
    (``latestbackup -d <MountPoint>``; ``-d`` takes a mount point, never the destination ID) and the newest answer
    wins; a destination that is not mounted is never asked. Without Full Disk Access it says ``no access``. None when
    tmutil is not there."""
    def tm(*args: str) -> Any:
        return run([_TMUTIL, *args], capture_output=True, text=True, timeout=15, check=False, stdin=subprocess.DEVNULL)

    try:
        info = tm("destinationinfo", "-X")
    except (OSError, subprocess.SubprocessError):
        return None
    err = f"{info.stdout or ''} {info.stderr or ''}"
    if info.returncode != 0:
        if _tm_no_access(err):
            return {"tool": "Time Machine", "check": "no access"}
        return {"tool": "Time Machine", "check": "no destination" if "no destination" in err.lower() else "no backup"}
    try:
        doc = plistlib.loads((info.stdout or "").encode("utf-8"))
    except (ValueError, plistlib.InvalidFileException, UnicodeError):
        return {"tool": "Time Machine", "check": "no backup"}
    dests = [d for d in (doc.get("Destinations") if isinstance(doc, dict) else None) or [] if isinstance(d, dict)]
    if not dests:
        return {"tool": "Time Machine", "check": "no destination"}
    # 0.13.7: the mount table decides first (like ops-agent 0.11.2); ismount is the fallback; neither readable ->
    # "check failed", which is not the same as "not mounted"
    tbl = (table or mount_points)()

    def _on(p: str) -> bool:
        if tbl is not None and p in tbl:
            return True
        try:
            return bool(is_mounted(p))
        except OSError:
            return False

    mounted = [d for d in dests if isinstance(d.get("MountPoint"), str) and d["MountPoint"].startswith("/")
               and _on(d["MountPoint"])][:4]
    if not mounted:
        res: dict[str, Any] = {"tool": "Time Machine", "check": "check failed" if tbl is None else "not mounted"}
        last = (prefs_last or tm_prefs_last)()
        if last is not None and last <= now:
            res["last_snapshot_age_s"] = int(now - last)
            res["last_snapshot_source"] = "prefs"
        return res
    stamps: list[float] = []
    denied = False
    several = len(dests) > 1  # one destination: the plain command; several: each mounted one by its mount point
    for d in mounted:
        pin = ["-d", d["MountPoint"]] if several else []
        try:
            r = tm("latestbackup", *pin)
        except (OSError, subprocess.SubprocessError):
            return None
        out = f"{r.stdout or ''} {r.stderr or ''}"
        lines = [x for x in (r.stdout or "").strip().splitlines() if x.strip()]
        if r.returncode != 0:
            denied = denied or _tm_no_access(out)
            continue
        s = _tm_stamp(lines[-1]) if lines else None
        if s is not None:
            stamps.append(s)
        elif not lines and "mount" in out.lower():  # the destination went away between the two commands
            return {"tool": "Time Machine", "check": "not mounted"}
    if stamps:
        return {"last_snapshot_age_s": max(0, int(now - max(stamps))), "tool": "Time Machine", "check": None}
    return {"tool": "Time Machine", "check": "no access" if denied else "no backup"}
