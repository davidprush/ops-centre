"""0.13.3: the read-only status writers for the Dirlume tile (installed version) and the Backups tile (Time Machine)."""

from __future__ import annotations

import json
import os
import plistlib
import subprocess
import time
from pathlib import Path
from typing import Any

import pytest

from ops_collector import tiles_extra
from ops_collector.tiles_extra import dirlume_installed, timemachine_status

DL = ("index", "index_age_s", "work_ssd")  # 0.13.8 adds the index age and the Work SSD line (defect 9)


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


def _plist(*dests: dict[str, Any]) -> str:
    return plistlib.dumps({"Destinations": list(dests)}).decode("utf-8")


class _Tm:
    """A fake tmutil: records every argv, answers destinationinfo and latestbackup from what the test gives it."""

    def __init__(self, info: _R, latest: list[_R] | None = None) -> None:
        self.info, self.latest, self.seen = info, list(latest or []), []

    def __call__(self, argv: list[str], **k: Any) -> _R:
        self.seen.append(argv)
        if argv[1:] == ["destinationinfo", "-X"]:
            return self.info
        if argv[1] == "latestbackup":
            return self.latest.pop(0) if self.latest else _R(0, "")
        raise AssertionError(f"unexpected tmutil call {argv}")


MOUNTED = {"Name": "TM", "ID": "11111111-2222-3333-4444-555555555555", "Kind": "Local", "MountPoint": "/Volumes/TM"}
AWAY = {"Name": "NAS", "ID": "AAAAAAAA-2222-3333-4444-555555555555", "Kind": "Network", "URL": "smb://nas/tm"}


def _yes(_p: str) -> bool:
    return True


def _no(_p: str) -> bool:
    return False


def test_timemachine_age_from_latestbackup_when_the_destination_is_mounted() -> None:
    now = _local(2026, 12, 2, 12, 0, 0)
    tm = _Tm(_R(0, _plist(MOUNTED)), [_R(0, "/Volumes/TM/Backups.backupdb/AirHub/2026-12-02-103000\n")])
    assert timemachine_status(now, run=tm, is_mounted=_yes) == {"last_snapshot_age_s": 5400, "tool": "Time Machine", "check": None}
    assert tm.seen == [["/usr/bin/tmutil", "destinationinfo", "-X"], ["/usr/bin/tmutil", "latestbackup"]]  # two reads, nothing else


def test_timemachine_apfs_backup_name() -> None:
    now = _local(2026, 12, 2, 12, 0, 0)
    tm = _Tm(_R(0, _plist(MOUNTED)), [_R(0, "/Volumes/TM/2026-12-02-110000.backup\n")])
    out = timemachine_status(now, run=tm, is_mounted=_yes)
    assert out is not None and out["last_snapshot_age_s"] == 3600


def test_latestbackup_is_never_called_when_nothing_is_mounted() -> None:
    # no MountPoint key at all (a network destination that is not attached) ...
    tm = _Tm(_R(0, _plist(AWAY)))
    assert timemachine_status(1.0, run=tm, is_mounted=_yes) == {"tool": "Time Machine", "check": "not mounted"}
    assert tm.seen == [["/usr/bin/tmutil", "destinationinfo", "-X"]]
    # ... and a MountPoint that the mount table does not know (stale)
    tm2 = _Tm(_R(0, _plist(MOUNTED, AWAY)))
    assert timemachine_status(1.0, run=tm2, is_mounted=_no) == {"tool": "Time Machine", "check": "not mounted"}
    assert tm2.seen == [["/usr/bin/tmutil", "destinationinfo", "-X"]]


@pytest.mark.parametrize("dests", [[MOUNTED], [MOUNTED, {**AWAY, "MountPoint": "/Volumes/NAS"}], [AWAY], []])
def test_no_tmutil_call_ever_mounts(dests: list[dict[str, Any]]) -> None:
    tm = _Tm(_R(0, _plist(*dests)), [_R(0, "/Volumes/TM/2026-12-02-110000.backup\n")] * 2)
    timemachine_status(_local(2026, 12, 2, 12, 0, 0), run=tm, is_mounted=_yes)
    for argv in tm.seen:
        assert argv[0] == "/usr/bin/tmutil" and argv[1] in ("destinationinfo", "latestbackup")
        assert "-m" not in argv and "-t" not in argv and "startbackup" not in argv and "mount" not in argv


def test_two_mounted_destinations_ask_each_by_mount_point_and_report_the_newest() -> None:
    other = {"Name": "B", "ID": "BBBBBBBB-2222-3333-4444-555555555555", "MountPoint": "/Volumes/B"}
    now = _local(2026, 12, 2, 12, 0, 0)
    tm = _Tm(_R(0, _plist(MOUNTED, other)), [_R(0, "/Volumes/TM/2026-12-01-100000.backup\n"),
                                             _R(0, "/Volumes/B/2026-12-02-110000.backup\n")])
    out = timemachine_status(now, run=tm, is_mounted=_yes)
    assert out is not None and out["last_snapshot_age_s"] == 3600
    assert tm.seen[1] == ["/usr/bin/tmutil", "latestbackup", "-d", "/Volumes/TM"]
    assert tm.seen[2] == ["/usr/bin/tmutil", "latestbackup", "-d", "/Volumes/B"]


def test_timemachine_without_access_says_so_and_invents_nothing() -> None:
    fda_info = timemachine_status(1.0, run=_Tm(_R(1, "", "tmutil: requires Full Disk Access privileges.")), is_mounted=_yes)
    assert fda_info == {"tool": "Time Machine", "check": "no access"}
    tm = _Tm(_R(0, _plist(MOUNTED)), [_R(1, "", "tmutil: latestbackup requires Full Disk Access privileges.")])
    fda = timemachine_status(1.0, run=tm, is_mounted=_yes)
    assert fda == {"tool": "Time Machine", "check": "no access"} and "last_snapshot_age_s" not in fda
    perm = _Tm(_R(0, _plist(MOUNTED)), [_R(1, "", "Operation not permitted")])
    assert timemachine_status(1.0, run=perm, is_mounted=_yes) == {"tool": "Time Machine", "check": "no access"}


def test_timemachine_other_answers() -> None:
    none = _Tm(_R(0, _plist(MOUNTED)), [_R(0, "")])
    assert timemachine_status(1.0, run=none, is_mounted=_yes) == {"tool": "Time Machine", "check": "no backup"}
    odd = _Tm(_R(0, _plist(MOUNTED)), [_R(0, "not a backup path")])
    assert timemachine_status(1.0, run=odd, is_mounted=_yes) == {"tool": "Time Machine", "check": "no backup"}
    gone = _Tm(_R(0, _plist(MOUNTED)), [_R(0, "", "Failed to mount backup destination, error: x")])
    assert timemachine_status(1.0, run=gone, is_mounted=_yes) == {"tool": "Time Machine", "check": "not mounted"}
    empty = _Tm(_R(0, _plist()))
    assert timemachine_status(1.0, run=empty, is_mounted=_yes) == {"tool": "Time Machine", "check": "no destination"}
    nod = _Tm(_R(1, "", "tmutil: No destinations configured."))
    assert timemachine_status(1.0, run=nod, is_mounted=_yes) == {"tool": "Time Machine", "check": "no destination"}
    junk = _Tm(_R(0, "this is not a plist"))
    assert timemachine_status(1.0, run=junk, is_mounted=_yes) == {"tool": "Time Machine", "check": "no backup"}
    assert len(junk.seen) == 1


def test_timemachine_missing_tmutil_is_none() -> None:
    def run(a: list[str], **k: Any) -> Any:
        raise FileNotFoundError(a[0])

    assert timemachine_status(1.0, run=run) is None
    assert timemachine_status(1.0, run=lambda a, **k: (_ for _ in ()).throw(subprocess.TimeoutExpired(a, 1))) is None
    late = _Tm(_R(0, _plist(MOUNTED)))

    def second_fails(a: list[str], **k: Any) -> Any:
        if a[1] == "latestbackup":
            raise subprocess.TimeoutExpired(a, 1)
        return late(a, **k)

    assert timemachine_status(1.0, run=second_fails, is_mounted=_yes) is None


@pytest.mark.parametrize("banner, want", [
    ("dirlume 2.0.0-a4", "2.0.0-a4"), ("dirlume 2.0.0a4", "2.0.0a4"),
    ("dirlume 2.0.0-b1", "2.0.0-b1"), ("dirlume 2.0.0b1", "2.0.0b1"),
    ("dirlume 2.0.0-rc2", "2.0.0-rc2"), ("dirlume 2.0.0rc2", "2.0.0rc2"),
    ("dirlume 2.0.0", "2.0.0"), ("dirlume 0.4.2", "0.4.2"), ("dirlume 1.2.3.post4", "1.2.3.post4"),
    ("dirlume 2.0.0-a4 (build none)", "2.0.0-a4"), ("dirlume 2.0.0-a4\n", "2.0.0-a4"),
])
def test_dirlume_version_keeps_the_prerelease_suffix(tmp_path: Path, banner: str, want: str) -> None:
    _exe(tmp_path, f"echo '{banner}'")
    assert dirlume_installed(str(tmp_path)) == want


@pytest.mark.parametrize("meta, want", [("2.0.0a4", "2.0.0a4"), ("2.0.0-a4", "2.0.0-a4"), ("2.0.0rc1", "2.0.0rc1"), ("2.0.0", "2.0.0")])
def test_dirlume_pipx_metadata_keeps_the_prerelease_suffix(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, meta: str, want: str) -> None:
    monkeypatch.delenv("PIPX_HOME", raising=False)
    di = tmp_path / ".local/pipx/venvs/dirlume/lib/python3.13/site-packages/dirlume-x.dist-info"
    di.mkdir(parents=True)
    (di / "METADATA").write_text(f"Name: dirlume\nVersion: {meta}\n", encoding="utf-8")
    assert dirlume_installed(str(tmp_path)) == want


def test_the_tile_text_fits_for_the_real_version() -> None:
    assert len("2.0.0-a4") <= 16  # tile fields are cut at 16 characters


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
    assert {k: v for k, v in tiles["dirlume"].items() if k not in DL} == {"state": "installed", "version": "0.4.2"}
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
    assert {k: v for k, v in tiles["dirlume"].items() if k not in DL} == {"state": "paused", "pending": 2, "version": "0.4.2"}


def test_both_probes_can_be_turned_off(state, hostmap_path, clock, ff, tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "nohome"))
    monkeypatch.setattr(tiles_extra, "timemachine_status", lambda now, run=None: pytest.fail("off"))
    monkeypatch.setattr(tiles_extra, "dirlume_installed", lambda home=None, run=None: pytest.fail("off"))
    col = ff.make_collector(str(state), hostmap_path, clock, transport=ff.FakeTransport(), library_dir="off",
                            timemachine="off", dirlume_probe="off")
    col.cycle()
    assert not (state / "tiles.json").exists()
