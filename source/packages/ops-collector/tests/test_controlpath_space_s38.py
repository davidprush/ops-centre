"""ops-collector 0.13.11: ControlPath is quoted, so a state folder with a space (``~/Library/Application Support``)
is accepted by OpenSSH, and an ssh command-line option error is never reported as ``forced`` (FORCED CMD NOT RUN)."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import pytest

from ops_collector import transport
from ops_collector.transport import CONTROL_PREFIX, SshPlan, SshTransport
from ops_core.sshtrust import UNREACHABLE, Trust, connection_failure

SSH = "/usr/bin/ssh"
CM_ERR = b"command-line line 0: keyword controlpath extra arguments at end of line\r\n"
MAC = {"name": "airhub", "user": "u", "thunderbolt_address": "tb.invalid", "lan_address": "wifi.invalid"}


def _plan(base: Path) -> SshPlan:
    return SshPlan(base / "cfg", base / "kh", str(base / "ops-read"), Trust(base / "kh", {"airhub": "pinned"}))


def _ssh_g(argv: list[str]) -> subprocess.CompletedProcess[str]:
    """Real OpenSSH parsing of the transport's own options (``-G``: config only, no connection)."""
    opts = argv[3:]  # drop the transport's own "-F <config>" (not written here); -F /dev/null stands in for it
    assert argv[1] == "-F"
    return subprocess.run([SSH, "-F", "/dev/null", *opts, "-G", "localhost"], capture_output=True, text=True,
                          check=False, timeout=5)


def test_base_quotes_control_path_with_application_support_space(tmp_path: Path) -> None:
    cdir = tmp_path / "Library" / "Application Support" / "ops-centre" / "cm"
    tr = SshTransport(_plan(tmp_path), cdir, loopback_only=False)
    argv = tr.base("airhub")
    paths = [a for a in argv if a.startswith("ControlPath=")]
    assert paths == [f'ControlPath="{cdir}/{CONTROL_PREFIX}%C"']
    # the old, unquoted form is rejected by OpenSSH before any connection (the 0.13.10 bug)
    old = [a if not a.startswith("ControlPath=") else f"ControlPath={cdir}/{CONTROL_PREFIX}%C" for a in argv]
    bad = _ssh_g(old)
    assert bad.returncode != 0 and "extra arguments at end of line" in bad.stderr
    good = _ssh_g(argv)
    assert good.returncode == 0 and good.stderr == ""
    line = [x for x in good.stdout.splitlines() if x.startswith("controlpath ")]
    assert len(line) == 1 and line[0].startswith(f"controlpath {cdir}/{CONTROL_PREFIX}")  # %C expanded to its hash


def test_base_without_space_still_parses(tmp_path: Path) -> None:
    tr = SshTransport(_plan(tmp_path), tmp_path / "cm", loopback_only=False)
    good = _ssh_g(tr.base("airhub"))
    assert good.returncode == 0 and good.stderr == ""


def test_sweep_quotes_socket_path_with_space() -> None:
    root = Path(tempfile.mkdtemp(prefix="s38 ", dir="/tmp"))  # short, with a space
    cdir = root / "Application Support"
    cdir.mkdir()
    sock = cdir / f"{CONTROL_PREFIX}abc"
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        srv.bind(str(sock))
        srv.listen(1)
        seen: list[list[str]] = []
        real = subprocess.run

        def spy(argv: list[str], **kw: Any) -> subprocess.CompletedProcess[Any]:
            seen.append(list(argv))
            return real(argv, **kw)

        tr = SshTransport(_plan(root), cdir, loopback_only=False)
        orig = transport.subprocess.run
        transport.subprocess.run = spy  # type: ignore[assignment]
        try:
            tr.close_legacy()
            tr.close()
        finally:
            transport.subprocess.run = orig  # type: ignore[assignment]
        assert seen and all(f'ControlPath="{sock}"' in a for a in seen)
        for a in seen:  # the quoted option parses; ssh then fails only because no master is listening
            out = real([SSH, "-F", "/dev/null", "-o", *[x for x in a if x.startswith("ControlPath=")], "-G", "localhost"],
                       capture_output=True, text=True, check=False, timeout=5)
            assert out.returncode == 0 and "end of line" not in out.stderr
    finally:
        srv.close()
        shutil.rmtree(root, ignore_errors=True)


def test_ssh_command_line_errors_are_connection_failures() -> None:
    assert connection_failure(CM_ERR) == UNREACHABLE
    assert connection_failure(b"command-line line 0: garbage at end of line\n") == UNREACHABLE
    assert connection_failure(b"[invalid usage]: no process id or name or memgraph specified\nUsage: sample <pid>") is None


class _Run:
    def __init__(self, results: list[subprocess.CompletedProcess[bytes]]) -> None:
        self.results = results
        self.argv: list[list[str]] = []

    def __call__(self, argv: list[str], **kw: Any) -> subprocess.CompletedProcess[bytes]:
        self.argv.append(list(argv))
        return self.results[min(len(self.argv) - 1, len(self.results) - 1)]


def test_call_does_not_report_command_line_error_as_forced(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run = _Run([subprocess.CompletedProcess([], 255, b"", CM_ERR)])
    monkeypatch.setattr(transport.subprocess, "run", run)
    tr = SshTransport(_plan(tmp_path), tmp_path / "Library" / "Application Support" / "ops-centre" / "cm",
                      loopback_only=False)
    reply = tr.call(MAC, "sample --json")
    assert reply.status != "forced" and reply.status == UNREACHABLE
    assert len(run.argv) == 2  # the next endpoint is tried, as for any connection-level failure


def test_application_support_state_uses_short_tmp_control_dir() -> None:
    """0.13.12: ~/Library/Application Support/ops-centre/cm leaves no room for ssh's 17-byte temp suffix, so the
    short private /tmp folder is used instead."""
    from ops_collector.transport import control_dir_for
    state = Path("/Users/david/Library/Application Support/ops-centre")
    cdir = control_dir_for(state)
    assert cdir == Path(f"/tmp/ops-centre-{os.getuid()}") and cdir != state / "cm"
    assert len(str(cdir)) + len("/s25-") + 40 + 17 < 104
