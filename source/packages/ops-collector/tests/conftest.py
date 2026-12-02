from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[3] / "tools"
sys.path.insert(0, str(TOOLS))

import fakefleet  # noqa: E402
import fleetfixtures  # noqa: E402


class Clock:
    def __init__(self, t: float = 1_795_000_000.0) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t

    def tick(self, s: float) -> float:
        self.t += s
        return self.t


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def hostmap_path(tmp_path) -> str:
    p = tmp_path / "hostmap.json"
    p.write_text(json.dumps(fleetfixtures.hostmap()), encoding="utf-8")
    return str(p)


@pytest.fixture
def state(tmp_path) -> Path:
    return tmp_path / "home" / "Library" / "Application Support" / "ops-centre"


@pytest.fixture
def ff():
    return fleetfixtures


@pytest.fixture(scope="session")
def real_fleet(tmp_path_factory):
    """Five scratch sshd members on 127.0.0.1 (stopped and deleted at the end of the session)."""
    venv_bin = Path(sys.executable).parent
    if not Path(fakefleet.SSHD).exists() or not (venv_bin / "ops-agent").exists():
        pytest.skip("needs /usr/sbin/sshd and the installed ops-agent")
    root = tmp_path_factory.mktemp("fleet")
    fleet = fakefleet.start(root, venv_bin)
    yield fleet
    fakefleet.stop(root)
    shutil.rmtree(root, ignore_errors=True)


@pytest.fixture(autouse=True)
def _inert_status_probes(monkeypatch):
    """0.13.3: the Time Machine and Dirlume probes read this host; tests that want them patch their own."""
    from ops_collector import tiles_extra

    monkeypatch.setattr(tiles_extra, "timemachine_status", lambda now, run=None: None)
    monkeypatch.setattr(tiles_extra, "dirlume_installed", lambda home=None, run=None: None)
