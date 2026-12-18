"""0.13.3: the Drives card reports real drives (state word, kind, free space) and the Dirlume / Backups tiles show the
new read-only sources (installed version, Time Machine)."""

from __future__ import annotations

from ops_web.layout import default_layout, parse
from ops_web.view import drive_rows, drive_states, tiles_view


def _machine(layout, mid):
    return next(m for m in layout.machines if m.id == mid)


def test_airhub_work_and_models_and_alphapro_smb_work_are_in_the_layout() -> None:
    lay = default_layout()
    assert [(d.name, d.volume, d.kind) for d in _machine(lay, "airhub").drives] == [
        ("Work", "work", "SSD"), ("Models", "models", "SSD")]
    assert [(d.name, d.volume, d.kind) for d in _machine(lay, "alphapro").drives] == [("Work", "work", "SMB")]
    assert _machine(lay, "airclient").drives == ()


def test_drive_rows_use_true_state_words_and_free_space() -> None:
    lay = default_layout()
    sample = {"volumes": {"work": "mounted-writable", "models": "absent"},
              "disks": [{"volume": "root", "free_gb": 50.0}, {"volume": "Work", "free_gb": 812.4},
                        {"volume": "Models", "free_gb": 99.0}]}
    rows = drive_states(_machine(lay, "airhub"), sample)
    assert [{k: r[k] for k in ("name", "state", "kind", "free")} for r in rows] == [
        {"name": "Work", "state": "mounted-writable", "kind": "SSD", "free": "812 GB free"},
        {"name": "Models", "state": "not-mounted", "kind": "SSD", "free": ""}]  # 0.13.11: absent is not-mounted
    smb = drive_states(_machine(lay, "alphapro"), {"volumes": {"work": "mounted-readonly", "models": "absent"}, "disks": []})
    assert [{k: r[k] for k in ("name", "state", "kind", "free")} for r in smb] == [
        {"name": "Work", "state": "mounted-readonly", "kind": "SMB", "free": ""}]
    assert drive_states(_machine(lay, "airhub"), None)[0]["state"] == "check-failed"  # 0.13.11: no sample, not checked


def test_layout_kind_is_optional_and_bounded() -> None:
    data = {"schema": "ops-web-layout/1", "machines": [
        {"id": "a", "name": "A", "glyph": "AA", "link": "thunderbolt", "roles": [],
         "drives": [{"name": "Work", "volume": "work"}, {"name": "X", "volume": "models", "kind": "networkdrive"}]}],
        "thunderbolt": [], "lan": []}
    m = parse(data).machines[0]
    assert [d.kind for d in m.drives] == ["SSD", "NETWOR"]


def test_dirlume_tile_shows_the_installed_version() -> None:
    rows = tiles_view({"dirlume": {"state": "installed", "version": "0.4.2"}}, {})["dirlume"]
    assert rows[0] == {"k": "Version", "v": "0.4.2", "tone": ""}
    assert rows[1]["v"] == "installed"
    plain = tiles_view({"dirlume": {"state": "idle", "pending": 0}}, {})["dirlume"]
    assert plain[0]["k"] == "State"  # no version, no extra row


def test_backups_tile_for_time_machine_and_for_no_access() -> None:
    ok = tiles_view({"backups": {"last_snapshot_age_s": 5400, "tool": "Time Machine", "check": None}}, {})["backups"]
    assert ok[0]["k"] == "Last snapshot" and ok[0]["v"] != "no data yet" and ok[2]["v"] == "Time Machine"
    blocked = tiles_view({"backups": {"tool": "Time Machine", "check": "no access"}}, {})["backups"]
    assert blocked[1] == {"k": "Check", "v": "no access", "tone": "warn"}
    assert tiles_view({}, {})["backups"][0]["v"] == "no data yet"


def test_drive_rows_keeps_the_0_13_10_words_for_the_paused_tui() -> None:
    lay = default_layout()
    sample = {"volumes": {"work": "mounted-writable", "models": "absent"}, "disks": [{"volume": "Work", "free_gb": 812.4}]}
    assert drive_rows(_machine(lay, "airhub"), sample) == [
        {"name": "Work", "state": "mounted", "kind": "SSD", "free": "812 GB free"},
        {"name": "Models", "state": "absent", "kind": "SSD", "free": ""}]
    assert {r["state"] for r in drive_rows(_machine(lay, "airhub"), None)} == {"unknown"}
