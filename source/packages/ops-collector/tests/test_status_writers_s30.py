"""0.13.3: the read-only status writers for the Dirlume tile (installed version) and the Backups tile (Time Machine)."""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

import pytest

from ops_collector import tiles_extra
from ops_collector.tiles_extra import dirlume_installed, timemachine_status


def _exe(home: Path, body: str) -> None:
    p = home / ".local" / "bin"
    p.mkdir(parents=True)
    f = p / "dirlume"
    f.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    f.chmod(0o755)


def test_dirlume_version_from_the_command(tmp_path: Path) -> None:
    _exe(tmp_path, 'echo "dirlume 0.4.2"')
    assert dirlume_installed(str(tmp_path)) == "0.4.2"


def test_dirlume_command_that_fails_falls_back_to_the_pipx_venv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PIPX_HOME", raising=False)
    _exe(tmp_path, "exit 3")
    di = tmp_path / ".local/pipx/venvs/dirlume/lib/python3.13/site-packages/dirlume-0.5.1.dist-info"
    di.mkdir(parents=True)
    (di / "METADATA").write_text("Metadata-Version: 2.1\nName: dirlume\nVersion: 0.5.1\n", encoding="utf-8")
    assert dirlume_installed(str(tmp_path)) == "0.5.1"


def test_dirlume_pipx_metadata_alone_runs_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PIPX_HOME", raising=False)
    di = tmp_path / "Library/Application Support/pipx/venvs/dirlume/lib/python3.12/site-packages/dirlume-1.0.dist-info"
    di.mkdir(parents=True)
    (di / "METADATA").write_text("Name: dirlume\nVersion: 1.0\n", encoding="utf-8")

    def boom(*a: Any, **k: Any) -> Any:
        raise AssertionError("nothing may run for the metadata read")

    assert dirlume_installed(str(tmp_path), run=boom) == "1.0"


def test_dirlume_not_installed_is_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PIPX_HOME", raising=False)
    assert dirlume_installed(str(tmp_path)) is None


class _R:
    def __init__(self, rc: int, out: str = "", err: str = "") -> None:
        self.returncode, self.stdout, self.stderr = rc, out, err


def _local(y: int, mo: int, d: int, h: int, mi: int, s: int) -> float:
    return time.mktime((y, mo, d, h, mi, s, 0, 0, -1))


def test_timemachine_age_from_latestbackup() -> None:
    now = _local(2026, 12, 2, 12, 0, 0)
    seen: list[list[str]] = []

    def run(argv: list[str], **k: Any) -> _R:
        seen.append(argv)
        return _R(0, "/Volumes/TM/Backups.backupdb/AirHub/2026-12-02-103000\n")

    assert timemachine_status(now, run=run) == {"last_snapshot_age_s": 5400, "tool": "Time Machine", "check": None}
    assert seen == [["/usr/bin/tmutil", "latestbackup"]]  # one read-only command, nothing else


def test_timemachine_apfs_backup_name() -> None:
    now = _local(2026, 12, 2, 12, 0, 0)
    out = timemachine_status(now, run=lambda a, **k: _R(0, "/Volumes/TM/2026-12-02-110000.backup\n"))
    assert out is not None and out["last_snapshot_age_s"] == 3600


def test_timemachine_without_access_or_backups_says_so_and_invents_nothing() -> None:
    fda = timemachine_status(1.0, run=lambda a, **k: _R(1, "", "tmutil: latestbackup requires Full Disk Access privileges."))
    assert fda == {"tool": "Time Machine", "check": "no access"}
    none = timemachine_status(1.0, run=lambda a, **k: _R(0, ""))
    assert none == {"tool": "Time Machine", "check": "no backup"}
    off = timemachine_status(1.0, run=lambda a, **k: _R(0, "", "Failed to mount backup destination, error: x"))
    assert off == {"tool": "Time Machine", "check": "not mounted"}  # the real tmutil answer when the disk is away
    odd = timemachine_status(1.0, run=lambda a, **k: _R(0, "not a backup path"))
    assert odd == {"tool": "Time Machine", "check": "no backup"}
    assert "last_snapshot_age_s" not in fda


def test_timemachine_missing_tmutil_is_none() -> None:
    def run(a: list[str], **k: Any) -> Any:
        raise FileNotFoundError(a[0])

    assert timemachine_status(1.0, run=run) is None
    assert timemachine_status(1.0, run=lambda a, **k: (_ for _ in ()).throw(subprocess.TimeoutExpired(a, 1))) is None


def test_collector_writes_both_tiles_and_caches_the_probes(state, hostmap_path, clock, ff, tmp_path,
                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "nohome"))
    calls = {"tm": 0, "dl": 0}

    def tm(now: float, run: Any = None) -> dict[str, Any]:
        calls["tm"] += 1
        return {"last_snapshot_age_s": 600, "tool": "Time Machine", "check": None}

    def dl(home: Any = None, run: Any = None) -> str:
        calls["dl"] += 1
        return "0.4.2"

    monkeypatch.setattr(tiles_extra, "timemachine_status", tm)
    monkeypatch.setattr(tiles_extra, "dirlume_installed", dl)
    col = ff.make_collector(str(state), hostmap_path, clock, transport=ff.FakeTransport(), timemachine="", dirlume_probe="")
    col.cycle()
    tiles = json.loads((state / "tiles.json").read_text())
    assert tiles["backups"] == {"last_snapshot_age_s": 600, "tool": "Time Machine", "check": None}
    assert tiles["dirlume"] == {"state": "installed", "version": "0.4.2"}
    first = dict(calls)
    clock.tick(30)
    col.cycle()
    assert calls == first  # slow probes are cached (300 s and 600 s), not run every cycle
    clock.tick(700)
    col.cycle()
    assert calls["tm"] == first["tm"] + 1 and calls["dl"] == first["dl"] + 1
    assert oct(os.stat(state / "tiles.json").st_mode & 0o777) == "0o600"


def test_status_file_wins_for_backups_and_dirlume_keeps_its_file_state(state, hostmap_path, clock, ff, tmp_path,
                                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "nohome"))
    monkeypatch.setattr(tiles_extra, "timemachine_status", lambda now, run=None: pytest.fail("status file wins"))
    monkeypatch.setattr(tiles_extra, "dirlume_installed", lambda home=None, run=None: "0.4.2")
    b = tmp_path / "b.json"
    b.write_text(json.dumps({"last_snapshot_at": "2026-11-30T00:00:00Z", "check": "ok"}))
    d = tmp_path / "d.json"
    d.write_text(json.dumps({"state": "paused", "pending": 2}))
    col = ff.make_collector(str(state), hostmap_path, clock, transport=ff.FakeTransport(),
                            backup_status_file=str(b), dirlume_status_file=str(d), timemachine="", dirlume_probe="")
    col.cycle()
    tiles = json.loads((state / "tiles.json").read_text())
    assert tiles["backups"]["tool"] == "restic"
    assert tiles["dirlume"] == {"state": "paused", "pending": 2, "version": "0.4.2"}


def test_both_probes_can_be_turned_off(state, hostmap_path, clock, ff, tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "nohome"))
    monkeypatch.setattr(tiles_extra, "timemachine_status", lambda now, run=None: pytest.fail("off"))
    monkeypatch.setattr(tiles_extra, "dirlume_installed", lambda home=None, run=None: pytest.fail("off"))
    col = ff.make_collector(str(state), hostmap_path, clock, transport=ff.FakeTransport(), library_dir="off",
                            timemachine="off", dirlume_probe="off")
    col.cycle()
    assert not (state / "tiles.json").exists()
