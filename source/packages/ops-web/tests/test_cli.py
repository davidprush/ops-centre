from __future__ import annotations

import plistlib
from pathlib import Path

import pytest

from ops_web import __version__
from ops_web.cli import main, plist_text


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as e:
        main(["--version"])
    assert e.value.code == 0
    assert capsys.readouterr().out.strip() == "ops-web 0.14.3" == f"ops-web {__version__}"


def test_selftest_offline(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["selftest", "--state-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "selftest: 16 passed, 0 failed" in out and "FAIL" not in out


def test_render_prints_page(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["render", "--theme", "github-dark", "--state-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out  # 0.14.0: an old github-dark opens Slate
    assert out.startswith("<!DOCTYPE html>") and 'data-theme="slate"' in out and "Collector offline" in out


def test_serve_refuses_non_loopback(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--host", "0.0.0.0", "--state-dir", str(tmp_path)]) == 2
    assert "loopback only" in capsys.readouterr().err


def test_plist_is_loopback_and_not_installed() -> None:
    data = plistlib.loads(plist_text().encode())
    assert data["Label"] == "net.secondbrain.ops-web"
    assert data["EnvironmentVariables"] == {"OPS_WEB_HOST": "127.0.0.1", "OPS_WEB_PORT": "8090"}
    assert "0.0.0.0" not in plist_text()
