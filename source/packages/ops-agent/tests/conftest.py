from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest


@pytest.fixture
def agent_bin() -> str:
    exe = Path(sys.executable).parent / "ops-agent"
    found = str(exe) if exe.exists() else shutil.which("ops-agent")
    assert found, "ops-agent console script not installed"
    return found


@pytest.fixture
def cfg_file(tmp_path):
    health = tmp_path / "health"
    health.mkdir()

    def make(extra: str = "", link: str = "docked") -> Path:
        p = tmp_path / "agent.toml"
        p.write_text(f'host = "botmachine"\nlink = "{link}"\ndisks = ["/"]\nhealth_fixtures = "{health}"\n{extra}',
                     encoding="utf-8")
        return p

    make.health = health  # type: ignore[attr-defined]
    return make


@pytest.fixture(autouse=True)
def private_cache(tmp_path, monkeypatch):
    """Every test gets its own sample cache folder (never the real ~/Library/Caches) and an empty slow memo."""
    from ops_agent import sample

    folder = tmp_path / "agent-cache"
    monkeypatch.setenv("OPS_AGENT_CACHE_DIR", str(folder))
    sample._SLOW_MEMO.clear()
    yield folder
    sample._SLOW_MEMO.clear()
