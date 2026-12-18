"""ops-agent 0.11.3 (Ops Centre 0.13.11): drive states are mounted-writable / mounted-readonly / not-mounted /
check-failed. Scratch values only; nothing is mounted, listed or written."""

from __future__ import annotations

import subprocess
from typing import Any

import pytest

from ops_agent import probes

MOUNT = ("/dev/disk3s1s1 on / (apfs, sealed, local, read-only, journaled)\n"
         "/dev/disk3s5 on /System/Volumes/Data (apfs, local, journaled, nobrowse)\n"
         "/dev/disk5s1 on /Volumes/Work (apfs, local, nodev, nosuid, journaled, noowners)\n"
         "//u@nas/Models on /Volumes/Models (smbfs, nodev, nosuid, read-only, mounted by u)\n")


class _R:
    def __init__(self, out: str, rc: int = 0) -> None:
        self.stdout, self.returncode, self.stderr = out, rc, ""


def _run(out: str, rc: int = 0) -> Any:
    return lambda *a, **k: _R(out, rc)


def test_mounted_and_readonly_from_the_table(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(probes.subprocess, "run", _run(MOUNT))
    monkeypatch.setattr(probes.os.path, "ismount", lambda p: False)  # what macOS privacy can make it say
    assert probes.volume_state("/Volumes/Work") == "mounted-writable"
    assert probes.volume_state("/Volumes/Work/") == "mounted-writable"  # a trailing slash in the config
    assert probes.volume_state("/Volumes/Work/Projects") == "mounted-writable"  # a folder on the drive
    assert probes.volume_state("/Volumes/Models") == "mounted-readonly"


def test_not_mounted_when_the_table_was_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(probes.subprocess, "run", _run(MOUNT))
    monkeypatch.setattr(probes.os.path, "ismount", lambda p: False)
    monkeypatch.setattr(probes, "mounted_paths", lambda: ["/", "/Volumes/Work"])
    assert probes.volume_state("/Volumes/Gone") == "not-mounted"
    assert probes.volume_state(None) == "not-mounted" and probes.volume_state("") == "not-mounted"
    assert probes.volume_state("/Users/someone/Work") == "not-mounted"  # the root volume never stands in
    assert probes.volume_state("/System/Volumes/Data/Work") == "not-mounted"


@pytest.mark.parametrize("how", ["raise", "rc", "empty"])
def test_check_failed_when_the_table_cannot_be_read(monkeypatch: pytest.MonkeyPatch, how: str) -> None:
    def broken(*a: Any, **k: Any) -> Any:
        if how == "raise":
            raise OSError("refused")
        return _R("", 1 if how == "rc" else 0)
    monkeypatch.setattr(probes.subprocess, "run", broken)
    monkeypatch.setattr(probes.os.path, "ismount", lambda p: False)
    assert probes.mount_table() is None
    assert probes.volume_state("/Volumes/Work") == "check-failed"
    assert probes.volume_state(None) == "check-failed"


def test_check_failed_table_but_ismount_proves_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(probes.subprocess, "run", _run("", 1))
    monkeypatch.setattr(probes.os.path, "ismount", lambda p: p == "/Volumes/Work")
    monkeypatch.setattr(probes.os, "access", lambda p, m: True)
    assert probes.volume_state("/Volumes/Work") == "mounted-writable"


def test_schema_and_fast_path_accept_the_new_words() -> None:
    import json
    from importlib.resources import files

    from ops_agent import fastpath

    doc = json.loads((files("ops_core") / "schemas" / "ops-machine-1.json").read_text(encoding="utf-8"))
    enum = doc["properties"]["volumes"]["properties"]["work"]["enum"]
    for w in ("mounted-writable", "mounted-readonly", "not-mounted", "check-failed"):
        assert w in enum and w in fastpath._VOLUME


def test_real_mount_table_reads_on_this_mac() -> None:
    if subprocess.run(["/sbin/mount"], capture_output=True, check=False).returncode != 0:
        pytest.skip("no /sbin/mount here")
    t = probes.mount_table()
    assert t is not None and "/" in t


def test_a_probe_error_is_check_failed_and_never_crashes(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    def boom(*a: Any, **k: Any) -> Any:
        raise OSError("injected")
    monkeypatch.setattr(probes, "mount_options", boom)
    monkeypatch.setattr(probes, "mounted_paths", boom)
    folder = tmp_path / "Work"
    folder.mkdir()
    assert probes.volume_state(str(folder)) == "check-failed"
    assert probes.volume_path("Work", None) in (None, "/Volumes/Work")
    assert probes.volume_disks({"Work": str(folder), "Models": None}) == []
