"""0.13.1: a read-only mirror of AirHub's collector cache for the Macs that have no collector of their own.

AirHub's ops-web answers ``GET /api/cache`` (``ops-cache-export/1``: the collector's own cache files, as JSON). On
AlphaPro and AirClient the existing loopback route to AirHub's ops-web (127.0.0.1:8090) is fetched every ~20 s by a
thread inside the local ops-web (no second LaunchAgent, no new key, no new listener, no ssh, loopback only) and
written, file by file, into the local cache folder that ops-web reads like any other collector cache. Nothing is
invented: ``fleet.json`` keeps the collector's own ``updated_at``, so when the mirror (or AirHub) stops, the page turns
stale and then says so. ``mirror.json`` records the last fetch (``ops-mirror/1``). Only the named cache files are
written, only inside the cache folder, only from a loopback source.
"""

from __future__ import annotations

import json
import os
import re
import threading
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .state import read_json

SOURCE_RE = re.compile(r"^http://(127\.0\.0\.1|localhost):[0-9]{2,5}/?$")
EXPORT_SCHEMA = "ops-cache-export/1"
MIRROR_SCHEMA = "ops-mirror/1"
FILES: tuple[str, ...] = ("fleet.json", "health.json", "alerts.json", "tiles.json", "models.json",
                          "relocation.json", "keys.json", "hostmap.json")
MAX_BYTES = 8 * 1024 * 1024
EVERY_S = 20.0
TIMEOUT_S = 5.0


def check_source(url: str) -> str:
    """The source URL, or ``ValueError``: only ``http://127.0.0.1:PORT`` / ``http://localhost:PORT`` is allowed."""
    if not isinstance(url, str) or not SOURCE_RE.match(url):
        raise ValueError("mirror_source must be http://127.0.0.1:PORT (loopback only)")
    return url.rstrip("/")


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


class Mirror:
    def __init__(self, source: str, dest: Path, every_s: float = EVERY_S,
                 fetch: Callable[[str], bytes] | None = None) -> None:
        self.source = check_source(source)
        self.dest = Path(dest)
        self.every_s = every_s
        self._fetch = fetch or self._http
        self._stop = threading.Event()
        self.last_ok: str | None = None
        self.error: str | None = None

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
        try:
            _write(self.dest / "mirror.json", doc)
        except OSError:
            pass

    def fetch_once(self) -> bool:
        """One fetch: True when the source's export was valid and its files were written."""
        try:
            self.dest.mkdir(parents=True, exist_ok=True, mode=0o700)
            data = json.loads(self._fetch(self.source + "/api/cache"))
            if (not isinstance(data, dict) or data.get("schema") != EXPORT_SCHEMA
                    or not isinstance(data.get("files"), dict)):
                raise ValueError("not an ops-cache-export/1 document (is AirHub on ops-web 0.13.1?)")
            files: dict[str, Any] = data["files"]
            for name in FILES:
                doc = files.get(name)
                if isinstance(doc, dict):
                    _write(self.dest / name, doc)
                elif name != "fleet.json":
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
