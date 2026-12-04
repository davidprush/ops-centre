"""ops-collector 0.13.7: the Time Machine check reads the mount table first (macOS privacy can refuse ismount to a
launchd job), says "check failed" when it cannot tell, and reads the last snapshot from TM settings when unmounted."""

from __future__ import annotations

import plistlib
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from ops_collector.tiles_extra import mount_points, timemachine_status, tm_prefs_last

INFO = plistlib.dumps({"Destinations": [{"ID": "X", "MountPoint": "/Volumes/TM"}]}).decode()


def _run(calls: list[list[str]]) -> Any:
    def run(argv: list[str], **_: Any) -> Any:
        calls.append(argv)
        if argv[1:] == ["destinationinfo", "-X"]:
            return SimpleNamespace(returncode=0, stdout=INFO, stderr="")
        if argv[1] == "latestbackup":
            return SimpleNamespace(returncode=0, stdout="/Volumes/TM/b/2026-12-04-090000.backup\n", stderr="")
        return SimpleNamespace(returncode=1, stdout="", stderr="")
    return run


def test_mount_table_wins_over_a_refused_ismount() -> None:
    calls: list[list[str]] = []
    now = datetime(2026, 12, 4, 15, 0, tzinfo=UTC).timestamp()
    res = timemachine_status(now, _run(calls), is_mounted=lambda p: False, table=lambda: {"/Volumes/TM"})
    assert res is not None and res["check"] is None and res["last_snapshot_age_s"] == 3600  # read: no problem to report
    assert any(c[1] == "latestbackup" for c in calls)


def test_not_mounted_and_check_failed_differ() -> None:
    res = timemachine_status(0.0, _run([]), is_mounted=lambda p: False, table=lambda: set(),
                             prefs_last=lambda: None)
    assert res == {"tool": "Time Machine", "check": "not mounted"}
    res = timemachine_status(0.0, _run([]), is_mounted=lambda p: False, table=lambda: None,
                             prefs_last=lambda: None)
    assert res == {"tool": "Time Machine", "check": "check failed"}


def test_unmounted_disk_uses_the_tm_settings_date(tmp_path: Path) -> None:
    p = tmp_path / "tm.plist"
    when = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
    p.write_bytes(plistlib.dumps({"Destinations": [{"SnapshotDates": [datetime(2026, 12, 3, 13, 0), when]}]}))
    last = tm_prefs_last(str(p))
    assert last is not None and abs(last - when.timestamp()) < 1
    res = timemachine_status(when.timestamp() + 3600, _run([]), is_mounted=lambda p: False, table=lambda: set(),
                             prefs_last=lambda: last)
    assert res is not None and res["check"] == "not mounted" and res["last_snapshot_age_s"] == 3600
    assert res["last_snapshot_source"] == "prefs"
    assert tm_prefs_last(str(tmp_path / "missing.plist")) is None


def test_mount_points_parses_the_table() -> None:
    out = "/dev/disk3s1 on / (apfs, local, journaled)\n//u@srv/Work on /Volumes/Work (smbfs, nodev, nosuid)\n"
    pts = mount_points(lambda *a, **k: SimpleNamespace(returncode=0, stdout=out, stderr=""))
    assert pts == {"/", "/Volumes/Work"}
    assert mount_points(lambda *a, **k: SimpleNamespace(returncode=1, stdout="", stderr="x")) is None
