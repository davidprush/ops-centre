"""0.13.5: with several Time Machine destinations, ``tmutil latestbackup -d <MountPoint>`` for each MOUNTED destination
(never the destination ID), the newest wins; destinationinfo first; never -m; nothing is ever mounted; an unmounted
destination is never asked. Fixture tests: 0 destinations, 1 mounted, 2 mounted (newest wins), 1 mounted + 1 unmounted."""

from __future__ import annotations

import plistlib
import time
from typing import Any

import pytest

from ops_collector.tiles_extra import timemachine_status

TMUTIL = "/usr/bin/tmutil"
INFO = [TMUTIL, "destinationinfo", "-X"]


class _R:
    def __init__(self, rc: int, out: str = "", err: str = "") -> None:
        self.returncode, self.stdout, self.stderr = rc, out, err


class _Tmutil:
    """A fake tmutil keyed by argv: destinationinfo -X answers the plist; latestbackup answers per mount point
    (``-d <MountPoint>``) or for the plain command (key ``""``). Anything else fails the test."""

    def __init__(self, dests: list[dict[str, Any]], latest: dict[str, _R]) -> None:
        self.plist = plistlib.dumps({"Destinations": dests}).decode("utf-8")
        self.latest = latest
        self.seen: list[list[str]] = []

    def __call__(self, argv: list[str], **k: Any) -> _R:
        self.seen.append(list(argv))
        assert k.get("check") is False and "shell" not in k
        if argv == INFO:
            return _R(0, self.plist)
        if argv[:2] == [TMUTIL, "latestbackup"]:
            rest = argv[2:]
            assert rest == [] or (len(rest) == 2 and rest[0] == "-d"), argv
            key = rest[1] if rest else ""
            assert key in self.latest, f"tmutil asked about {key or 'the default destination'}, which the test did not expect"
            return self.latest[key]
        raise AssertionError(f"unexpected tmutil call {argv}")


class _MountTable:
    def __init__(self, *mounted: str) -> None:
        self.mounted = set(mounted)
        self.asked: list[str] = []

    def __call__(self, path: str) -> bool:
        self.asked.append(path)
        return path in self.mounted


def _local(y: int, mo: int, d: int, h: int, mi: int, s: int) -> float:
    return time.mktime((y, mo, d, h, mi, s, 0, 0, -1))


NOW = _local(2026, 12, 2, 21, 0, 0)
DISK_A = {"Name": "TM-A", "ID": "11111111-AAAA-3333-4444-555555555555", "Kind": "Local", "MountPoint": "/Volumes/TM-A"}
DISK_B = {"Name": "TM-B", "ID": "22222222-BBBB-3333-4444-555555555555", "Kind": "Local", "MountPoint": "/Volumes/TM B"}
NAS = {"Name": "NAS", "ID": "33333333-CCCC-3333-4444-555555555555", "Kind": "Network", "MountPoint": "/Volumes/NAS-TM",
       "URL": "smb://nas/tm"}
IDS = [DISK_A["ID"], DISK_B["ID"], NAS["ID"]]


def _never_mounts(tm: _Tmutil) -> None:
    assert tm.seen and tm.seen[0] == INFO  # destinationinfo is always read first
    for argv in tm.seen:
        assert argv[0] == TMUTIL and argv[1] in ("destinationinfo", "latestbackup")
        assert not {"-m", "-t", "mount", "startbackup", "-a"} & set(argv)
        assert not set(IDS) & set(argv)  # a destination ID is never passed


def test_zero_destinations_says_no_destination_and_asks_nothing_else() -> None:
    tm, mt = _Tmutil([], {}), _MountTable()
    assert timemachine_status(NOW, run=tm, is_mounted=mt) == {"tool": "Time Machine", "check": "no destination"}
    assert tm.seen == [INFO] and mt.asked == []
    _never_mounts(tm)


def test_one_mounted_destination_alone_is_read() -> None:
    tm = _Tmutil([DISK_A], {"": _R(0, "/Volumes/TM-A/2026-12-02-200000.backup\n")})
    mt = _MountTable("/Volumes/TM-A")
    assert timemachine_status(NOW, run=tm, is_mounted=mt) == {"last_snapshot_age_s": 3600, "tool": "Time Machine",
                                                               "check": None}
    assert tm.seen == [INFO, [TMUTIL, "latestbackup"]]
    _never_mounts(tm)


@pytest.mark.parametrize("order", ["a-first", "b-first"])
def test_two_mounted_destinations_each_by_mount_point_newest_wins(order: str) -> None:
    dests = [DISK_A, DISK_B] if order == "a-first" else [DISK_B, DISK_A]
    tm = _Tmutil(dests, {"/Volumes/TM-A": _R(0, "/Volumes/TM-A/2026-12-01-090000.backup\n"),
                         "/Volumes/TM B": _R(0, "/Volumes/TM B/2026-12-02-203000.backup\n")})
    mt = _MountTable("/Volumes/TM-A", "/Volumes/TM B")
    out = timemachine_status(NOW, run=tm, is_mounted=mt)
    assert out == {"last_snapshot_age_s": 1800, "tool": "Time Machine", "check": None}  # the newest of the two
    asked = [a for a in tm.seen if a[1] == "latestbackup"]
    assert sorted(asked) == sorted([[TMUTIL, "latestbackup", "-d", "/Volumes/TM-A"],
                                    [TMUTIL, "latestbackup", "-d", "/Volumes/TM B"]])  # one argv each, spaces kept
    _never_mounts(tm)


def test_two_mounted_one_without_a_backup_yet_the_other_still_counts() -> None:
    tm = _Tmutil([DISK_A, DISK_B], {"/Volumes/TM-A": _R(0, ""), "/Volumes/TM B": _R(0, "/Volumes/TM B/2026-12-02-200000.backup\n")})
    out = timemachine_status(NOW, run=tm, is_mounted=_MountTable("/Volumes/TM-A", "/Volumes/TM B"))
    assert out == {"last_snapshot_age_s": 3600, "tool": "Time Machine", "check": None}
    _never_mounts(tm)


def test_one_mounted_and_one_unmounted_the_unmounted_one_is_never_queried() -> None:
    tm = _Tmutil([NAS, DISK_A], {"/Volumes/TM-A": _R(0, "/Volumes/TM-A/2026-12-02-190000.backup\n")})
    mt = _MountTable("/Volumes/TM-A")
    out = timemachine_status(NOW, run=tm, is_mounted=mt)
    assert out == {"last_snapshot_age_s": 7200, "tool": "Time Machine", "check": None}
    assert tm.seen == [INFO, [TMUTIL, "latestbackup", "-d", "/Volumes/TM-A"]]  # pinned: the plain command could pick the NAS
    assert all("/Volumes/NAS-TM" not in a and "smb://nas/tm" not in a for a in tm.seen)
    _never_mounts(tm)


def test_several_listed_none_mounted_is_not_mounted_and_latestbackup_is_never_called() -> None:
    tm = _Tmutil([NAS, DISK_A, DISK_B], {})
    assert timemachine_status(NOW, run=tm, is_mounted=_MountTable()) == {"tool": "Time Machine", "check": "not mounted"}
    assert tm.seen == [INFO]
    _never_mounts(tm)


def test_several_mounted_without_access_says_no_access_and_invents_no_age() -> None:
    deny = _R(1, "", "tmutil: latestbackup requires Full Disk Access privileges.")
    tm = _Tmutil([DISK_A, DISK_B], {"/Volumes/TM-A": deny, "/Volumes/TM B": deny})
    assert timemachine_status(NOW, run=tm, is_mounted=_MountTable("/Volumes/TM-A", "/Volumes/TM B")) == \
        {"tool": "Time Machine", "check": "no access"}
    _never_mounts(tm)
