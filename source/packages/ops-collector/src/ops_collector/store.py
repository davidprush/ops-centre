"""State files under the collector's ``~/Library/Application Support/ops-centre/``: atomic writes, mode 0600.

``fleet.json``, ``health.json``, ``alerts.json`` (whole-file replace), ``history.jsonl`` and ``journal/events.jsonl``
(append-only, capped: when a file passes its cap the oldest half is dropped).
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

HISTORY_CAP = 2 * 1024 * 1024
JOURNAL_CAP = 1024 * 1024


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    os.chmod(path, 0o700)
    return path


def write_json(path: Path, data: Any) -> None:
    """Write ``data`` to ``path`` atomically (temp file in the same folder, fsync, rename), mode 0600."""
    ensure_dir(path.parent)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, separators=(",", ":"), sort_keys=True)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def append_capped(path: Path, record: Any, cap: int) -> None:
    """Append one JSON line; past ``cap`` bytes keep the newest half (rewritten atomically)."""
    ensure_dir(path.parent)
    line = json.dumps(record, separators=(",", ":"), sort_keys=True) + "\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, line.encode("utf-8"))
    finally:
        os.close(fd)
    os.chmod(path, 0o600)
    if path.stat().st_size > cap:
        data = path.read_bytes()
        keep = data[len(data) - cap // 2:]
        keep = keep[keep.find(b"\n") + 1:]
        fd2, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
        os.fchmod(fd2, 0o600)
        with os.fdopen(fd2, "wb") as fh:
            fh.write(keep)
        os.replace(tmp, path)
