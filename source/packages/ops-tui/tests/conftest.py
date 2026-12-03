from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[3] / "tools"
sys.path.insert(0, str(TOOLS))

import fleetfixtures  # noqa: E402

FIXED = fleetfixtures.fixed_now()


def build_state(root: Path) -> Path:
    """A collector cache from the in-process fake fleet at a fixed clock (usage 88% -> a warn alert)."""
    state = root / "state"
    hm = root / "hostmap.json"
    hm.write_text(json.dumps(fleetfixtures.hostmap()), encoding="utf-8")
    usage = root / "usage.json"
    usage.write_text(json.dumps({"weekly_pct": 88.0}), encoding="utf-8")
    tr = fleetfixtures.FakeTransport()
    tr.samples["airhub"] = fleetfixtures.fake_sample("airhub", swap=0.0, ram_used=9100.0)
    col = fleetfixtures.make_collector(str(state), str(hm), lambda: FIXED.timestamp(), transport=tr,
                                       usage_file=str(usage))
    col.cfg.notify = False
    col.cycle()
    for junk in ("ui-open",):
        (state / junk).unlink(missing_ok=True)
    return state


@pytest.fixture
def state(tmp_path) -> Path:
    return build_state(tmp_path)


@pytest.fixture
def snap_env(tmp_path, monkeypatch):
    """Snapshots read a relative ``state`` folder so the Settings tab shows no machine path, and a fixed colour env."""
    build_state(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("COLORTERM", raising=False)
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.delenv("OPS_STATE_DIR", raising=False)
    yield tmp_path
    shutil.rmtree(tmp_path / "state", ignore_errors=True)


@pytest.fixture
def make_app():
    from ops_tui.app import OpsApp

    def make(state: Path | str, **kw):
        kw.setdefault("now", FIXED)
        kw.setdefault("live", False)
        kw.setdefault("color_system", "truecolor")
        kw.setdefault("local_sample", lambda: None)
        kw.setdefault("ascii_mode", False)
        return OpsApp(state=str(state), **kw)

    return make


# 0.13.6: Library tab data for the tests and snapshots (Backups not mounted, Dirlume, drives in the AirHub sample)
DIRLUME = {"version": "2.0.0-a4", "state": "paused", "index_age_s": 600, "pending": 3, "plan_approved": True,
           "undo_journals": 2, "work_ssd": "mounted"}


def write_full_tiles(state: Path) -> None:
    """The Library tab data for the snapshots: Backups (not mounted), Dirlume, and drives in the AirHub sample."""
    (state / "tiles.json").write_text(json.dumps({
        "library": {"primary": {"host": "airhub", "age_s": 7200, "checksum": "abcdef0123456789", "notes": 1204},
                    "replicas": [{"host": "alphapro", "age_s": 7300, "checksum": "abcdef0123456789"}]},
        "backups": {"tool": "Time Machine", "check": "not mounted", "last_snapshot_age_s": None},
        "dirlume": DIRLUME}), encoding="utf-8")
    fleet = json.loads((state / "fleet.json").read_text(encoding="utf-8"))
    for h in fleet["hosts"]:
        if h.get("id") == "airhub" and isinstance(h.get("sample"), dict):
            h["sample"]["volumes"] = {"work": "mounted-writable", "models": "mounted-writable"}
            h["sample"]["disks"] = [{"volume": "Work", "free_gb": 412.0}, {"volume": "Models", "free_gb": 880.0}]
    (state / "fleet.json").write_text(json.dumps(fleet), encoding="utf-8")


@pytest.fixture
def full_tiles():
    return write_full_tiles
