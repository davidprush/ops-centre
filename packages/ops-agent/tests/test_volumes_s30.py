"""0.11.1: the sample finds the Work and Models volumes when the config names none (the Drives card's real drives)."""

from __future__ import annotations

import subprocess
from typing import Any

import pytest

from ops_agent import probes
from ops_agent.config import load_config
from ops_agent.sample import collect
from ops_core.machine import machine_errors

MOUNT = ("/dev/disk3s1s1 on / (apfs, sealed, local, read-only, journaled)\n"
         "//david@airhub._smb._tcp.local/Work on /Volumes/Work-1 (smbfs, nodev, nosuid, mounted by david)\n"
         "/dev/disk5s1 on /Volumes/Models (apfs, local, nodev, nosuid, journaled, noowners)\n"
         "map auto_home on /System/Volumes/Data/home (autofs, automounted, nobrowse)\n")


class _R:
    stdout = MOUNT


def test_mounted_paths_parses_the_mount_table(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[Any] = []

    def run(argv: list[str], **k: Any) -> _R:
        seen.append(argv)
        return _R()

    monkeypatch.setattr(subprocess, "run", run)
    assert probes.mounted_paths() == ["/", "/Volumes/Work-1", "/Volumes/Models", "/System/Volumes/Data/home"]
    assert seen == [["/sbin/mount"]]  # one read-only command


def test_mounted_paths_empty_when_mount_cannot_run(monkeypatch: pytest.MonkeyPatch) -> None:
    def run(argv: list[str], **k: Any) -> Any:
        raise OSError("no")

    monkeypatch.setattr(subprocess, "run", run)
    assert probes.mounted_paths() == []


def test_volume_path_configured_wins_then_default_then_suffix_then_none(monkeypatch: pytest.MonkeyPatch) -> None:
    mounts = {"/Volumes/Models", "/Volumes/Work-1"}
    monkeypatch.setattr(probes.os.path, "ismount", lambda p: p in mounts)
    monkeypatch.setattr(probes, "mounted_paths", lambda: ["/", "/Volumes/Work-1", "/Volumes/Models"])
    assert probes.volume_path("Work", "/somewhere/else") == "/somewhere/else"
    assert probes.volume_path("Models", None) == "/Volumes/Models"  # the plain name
    assert probes.volume_path("Work", None) == "/Volumes/Work-1"  # macOS suffix for a second mount (an smb share)
    mounts.clear()
    monkeypatch.setattr(probes, "mounted_paths", lambda: ["/"])  # 0.11.2: the mount table decides first
    assert probes.volume_path("Work", None) is None
    assert probes.volume_path("Work", "") is None


def test_a_lookalike_volume_is_not_taken(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(probes.os.path, "ismount", lambda p: True)
    monkeypatch.setattr(probes, "mounted_paths", lambda: ["/Volumes/Work Backup", "/Volumes/Workshop", "/Volumes/Work-x"])
    assert probes.volume_path("Work", None) == "/Volumes/Work"  # the exact /Volumes/Work is taken first
    monkeypatch.setattr(probes.os.path, "ismount", lambda p: p != "/Volumes/Work")
    assert probes.volume_path("Work", None) is None


def test_volume_disks_rows_only_for_mounted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(probes.os.path, "ismount", lambda p: p == "/Volumes/Work-1")
    monkeypatch.setattr(probes.shutil, "disk_usage", lambda p: type("U", (), {"free": 5_000_000_000})())
    rows = probes.volume_disks({"Work": "/Volumes/Work-1", "Models": None})
    assert [r["volume"] for r in rows] == ["Work"] and rows[0]["free_gb"] == 5.0


def test_sample_reports_found_drives_without_any_config(cfg_file, monkeypatch: pytest.MonkeyPatch) -> None:
    mounts = {"/Volumes/Models", "/Volumes/Work-1"}
    monkeypatch.setattr(probes.os.path, "ismount", lambda p: p in mounts or p == "/")
    monkeypatch.setattr(probes, "mounted_paths", lambda: ["/Volumes/Work-1", "/Volumes/Models"])
    monkeypatch.setattr(probes.shutil, "disk_usage", lambda p: type("U", (), {"free": 123_000_000_000})())
    s = collect(load_config(cfg_file()))
    assert machine_errors(s, temperature_readable=False) == []
    assert s["volumes"]["work"] in ("mounted-writable", "mounted-readonly") and s["volumes"]["models"] not in ("not-mounted", "check-failed")
    labels = {d["volume"]: d["free_gb"] for d in s["disks"]}
    assert labels["Work"] == 123.0 and labels["Models"] == 123.0


def test_nothing_mounted_is_still_absent(cfg_file, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(probes.os.path, "ismount", lambda p: p == "/")
    monkeypatch.setattr(probes, "mounted_paths", lambda: ["/"])
    s = collect(load_config(cfg_file()))
    assert s["volumes"] == {"work": "not-mounted", "models": "not-mounted"}
    assert all(d["volume"] not in ("Work", "Models") for d in s["disks"])
