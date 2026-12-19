"""Unified Ops Centre Stage 1: optional NuzeHub health inside ops-agent health --json."""

from __future__ import annotations

import json
import os
import stat
import time
from pathlib import Path

import pytest

from ops_agent import integrations
from ops_agent.config import load_config
from ops_agent.health import collect
from ops_core.health import build_health, health_errors

HOSTS = 'hosts = ["airhub", "alphapro", "airclient"]\n'


def fake_nuzehub(tmp_path: Path, status: str = "ok", sleep: float = 0.0, exit_code: int = 0, garbage: bool = False) -> Path:
    p = tmp_path / "nuzehub"
    payload = build_health(app="nuzehub", version="1.3.5", host="airhub", summary=f"web {status}", theme_id="hud",
                           theme_source="nuzehub 1.3.5", swap_used_mb=100.0, rss_mb=None, status=status)
    body = "not json" if garbage else json.dumps(payload)
    p.write_text(f"#!/bin/sh\nsleep {sleep}\ncat <<'J'\n{body}\nJ\nexit {exit_code}\n")
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return p


def write_cfg(tmp_path: Path, host: str, cmd: str | None, extra: str = "") -> Path:
    cfg = tmp_path / "agent.toml"
    text = f'host = "{host}"\n'
    if cmd is not None:
        text += f'\n[apps.nuzehub]\ncommand = ["{cmd}", "health", "--json"]\nversion = "1.3.5"\noptional = true\n' + HOSTS + extra
    cfg.write_text(text)
    return cfg


@pytest.fixture(autouse=True)
def _cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPS_AGENT_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("OPS_AGENT_TEST_LOADED", raising=False)


def apps(cfg: Path) -> list[dict]:
    return collect(load_config(cfg))["apps"]


def test_a_loaded_and_healthy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPS_AGENT_TEST_LOADED", "1")
    got = apps(write_cfg(tmp_path, "airhub", str(fake_nuzehub(tmp_path, "ok"))))
    assert len(got) == 1 and got[0]["status"] == "ok" and got[0]["summary"] != "na"
    assert health_errors(got[0]) == []


@pytest.mark.parametrize("status", ["down", "warn"])
def test_b_loaded_and_down_or_warn_passes_through(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, status: str) -> None:
    monkeypatch.setenv("OPS_AGENT_TEST_LOADED", "1")
    got = apps(write_cfg(tmp_path, "airhub", str(fake_nuzehub(tmp_path, status))))
    assert got[0]["status"] == status


def test_c_unloaded_is_muted_na(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPS_AGENT_TEST_LOADED", "0")
    got = apps(write_cfg(tmp_path, "alphapro", str(fake_nuzehub(tmp_path, "down"))))
    assert got[0]["status"] == "ok" and got[0]["summary"] == "na"
    assert health_errors(got[0]) == []


def test_d_absent_is_muted_na(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPS_AGENT_TEST_LOADED", "1")
    got = apps(write_cfg(tmp_path, "airclient", str(tmp_path / "missing-nuzehub")))
    assert got[0]["status"] == "ok" and got[0]["summary"] == "na"


def test_d_botmachine_excluded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPS_AGENT_TEST_LOADED", "1")
    assert apps(write_cfg(tmp_path, "botmachine", str(fake_nuzehub(tmp_path, "down")))) == []


def test_timeout_is_bounded_and_warns_without_last_good(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPS_AGENT_TEST_LOADED", "1")
    cfg = write_cfg(tmp_path, "airhub", str(fake_nuzehub(tmp_path, "ok", sleep=5)))
    t0 = time.monotonic()
    got = apps(cfg)
    assert time.monotonic() - t0 < 2.5
    assert got[0]["status"] == "warn" and got[0]["summary"] == "health check timed out"
    assert health_errors(got[0]) == []


def test_timeout_uses_last_good_then_expires(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPS_AGENT_TEST_LOADED", "1")
    good = fake_nuzehub(tmp_path, "ok")
    cfg = write_cfg(tmp_path, "airhub", str(good))
    assert apps(cfg)[0]["summary"] == "web ok"
    slow = tmp_path / "nuzehub"
    slow.write_text("#!/bin/sh\nsleep 5\n")
    assert apps(cfg)[0]["summary"] == "web ok"  # last good, still fresh
    cache = json.loads((tmp_path / "cache" / integrations.CACHE_NAME).read_text())
    for v in cache.values():
        v["at"] -= integrations.LAST_GOOD_MAX_AGE_S + 5
    (tmp_path / "cache" / integrations.CACHE_NAME).write_text(json.dumps(cache))
    assert apps(cfg)[0]["summary"] == "health check timed out"


@pytest.mark.parametrize("kind", ["exit2", "garbage"])
def test_loaded_but_broken_reply_is_warn_not_invalid(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    monkeypatch.setenv("OPS_AGENT_TEST_LOADED", "1")
    exe = fake_nuzehub(tmp_path, "ok", exit_code=2 if kind == "exit2" else 0, garbage=(kind == "garbage"))
    got = apps(write_cfg(tmp_path, "airhub", str(exe)))
    assert got[0]["status"] == "warn" and got[0]["summary"] == "health check failed"


def test_non_optional_apps_unchanged(tmp_path: Path) -> None:
    cfg = tmp_path / "agent.toml"
    cfg.write_text(f'host = "airhub"\n\n[apps.nuzehub]\ncommand = ["{tmp_path / "missing"}", "health", "--json"]\n')
    got = apps(cfg)
    assert got[0]["summary"] == "invalid-health"  # exactly the old behaviour for ordinary apps


def test_config_keeps_optional_keys(tmp_path: Path) -> None:
    c = load_config(write_cfg(tmp_path, "airhub", "/bin/true", "timeout_s = 1.0\n"))
    assert c.apps["nuzehub"]["optional"] is True and c.apps["nuzehub"]["timeout_s"] == 1.0
    c2 = load_config(write_cfg(tmp_path, "airhub", "/bin/true"))
    assert "optional" not in load_config(write_cfg(tmp_path, "airhub", None)).apps
    assert c2.apps["nuzehub"]["hosts"] == ["airhub", "alphapro", "airclient"]


def test_launchctl_real_check_never_raises() -> None:
    assert isinstance(integrations.launchctl_loaded(["com.example.definitely-not-loaded"]), bool)
    assert os.getuid() >= 0
