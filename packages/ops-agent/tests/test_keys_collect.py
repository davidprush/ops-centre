"""ops-agent 0.6.0 (S16): read-only ``sshush keys --json`` collection into the collector cache (stub SSHush, scratch
state), ``invalid-keys`` for bad output, the real-state refusal and the unchanged ``ops-read`` command set."""

from __future__ import annotations

import json
import stat
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

from ops_agent import cli
from ops_agent.keys import SshushCli, collect, real_home
from ops_core.keys import FIELDS, KeysRefused

TOOLS = Path(__file__).resolve().parents[3] / "tools"
sys.path.insert(0, str(TOOLS))
import stubsshush  # noqa: E402

NOW = datetime(2026, 11, 28, 15, 0, tzinfo=UTC)


def test_collect_writes_a_0600_validated_record(tmp_path: Path) -> None:
    exe, state = stubsshush.install(tmp_path / "sshush")
    out = tmp_path / "cache" / "keys.json"
    doc = collect(SshushCli(exe, state), out, NOW)
    assert doc["state"] == "ok" and doc["n_keys"] == 7
    assert stat.S_IMODE(out.stat().st_mode) == 0o600
    cached = json.loads(out.read_text())
    assert cached == doc
    for got, want in zip(cached["keys"], stubsshush.fixture_keys(), strict=True):
        assert got == {f: want[f] for f in FIELDS}
    assert stubsshush.calls(state) == ["keys --json"]  # read-only: nothing else ran
    assert not list(out.parent.glob(".tmp-*"))


@pytest.mark.parametrize("raw", [
    "{not json",
    json.dumps({"schema": "sshush-keys/1", "app": "sshush", "version": "1.1.0", "checked_at": "x",
                "keys": [dict(stubsshush.fixture_keys()[0], public_text=stubsshush.FAKE_PUB)]}),
    json.dumps({"schema": "sshush-keys/1", "app": "sshush", "version": "1.1.0", "checked_at": "x",
                "keys": [dict(stubsshush.fixture_keys()[0],
                              comment="-----BEGIN OPENSSH " + "PRIVATE KEY-----\nQUFBQQ\n-----END OPENSSH "
                              + "PRIVATE KEY-----")]}),
])
def test_bad_output_is_stored_as_invalid_keys_never_raw(tmp_path: Path, raw: str) -> None:
    exe, state = stubsshush.install(tmp_path / "sshush", raw=raw)
    out = tmp_path / "cache" / "keys.json"
    doc = collect(SshushCli(exe, state), out, NOW)
    text = out.read_text()
    assert doc["state"] == "invalid-keys" and doc["keys"] == []
    for frag in ("AAAAC3NzaC1lZDI1NTE5", "BEGIN OPENSSH", "PRIVATE KEY", "QUFBQQ", "{not json"):
        assert frag not in text


def test_missing_sshush_is_invalid_not_a_crash(tmp_path: Path) -> None:
    state = tmp_path / "state"
    state.mkdir()
    doc = SshushCli(tmp_path / "nope" / "sshush", state).keys_json(NOW)
    assert doc["state"] == "invalid-keys" and "127" in doc["reason"]


def test_real_sshush_state_is_refused(tmp_path: Path) -> None:
    with pytest.raises(KeysRefused, match="real HOME"):
        SshushCli(tmp_path / "sshush", Path(real_home()) / "Library" / "Application Support" / "SSHush")


def test_cli_keys_prints_and_writes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exe, state = stubsshush.install(tmp_path / "sshush")
    out = tmp_path / "cache" / "keys.json"
    assert cli.main(["keys", "--sshush", str(exe), "--sshush-state", str(state), "--out", str(out)]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["n_keys"] == 7 and out.exists()
    assert "public_text" not in out.read_text() and "private_path" not in out.read_text()
    real = str(Path(real_home()) / "Library" / "Application Support" / "SSHush")
    assert cli.main(["keys", "--sshush", str(exe), "--sshush-state", real]) == cli.EXIT_REFUSED


def test_ops_read_still_runs_only_sample_and_health() -> None:
    # S26 (0.13.0) adds exactly one read-only verb: models --json (the models.json feed); keys stay refused
    assert cli.ALLOWED == {("sample",), ("sample", "--json"), ("health",), ("health", "--json"), ("models", "--json")}
    code, text = cli.read_only("ops-agent keys --json")
    assert code == cli.EXIT_REFUSED and "only 'sample', 'health' and 'models --json'" in text
