"""ops-collector 0.12.1 (S25 fix round 2): own ControlMaster sockets, legacy ``cm-*`` masters closed at start-up and
never reused, own ``s25-*`` masters closed on a normal stop (SIGTERM), and a ``forced`` reply never falls back."""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from ops_collector import transport
from ops_collector.collector import Collector
from ops_collector.config import CollectorConfig
from ops_collector.notify import RecordingNotifier
from ops_collector.transport import CONTROL_PREFIX, LEGACY_PREFIX, SshPlan, SshTransport, control_dir_for
from ops_core.sshtrust import Trust

TOOLS = Path(__file__).resolve().parents[3] / "tools"
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import s25fleet  # noqa: E402
from test_collector_ssh_s25 import hostmap, pins, poisoned_home, real_fleet_toml  # noqa: E402

needs_sshd = pytest.mark.skipif(not Path("/usr/sbin/sshd").exists(), reason="needs the system sshd (macOS)")
VENV_BIN = Path(sys.executable).parent


def test_own_control_path_prefix_fits_the_socket_limit(tmp_path: Path) -> None:
    assert CONTROL_PREFIX == "s25-" and LEGACY_PREFIX == "cm-"
    trust = Trust(tmp_path / "kh", {"alphapro": "pinned"})
    tr = SshTransport(SshPlan(tmp_path / "cfg", tmp_path / "kh", str(tmp_path / "ops-read"), trust), tmp_path / "cm")
    argv = tr.base("alphapro")
    paths = [a for a in argv if a.startswith("ControlPath=")]
    assert paths == [f'ControlPath="{tmp_path / "cm"}/s25-%C"'] and not any("/cm-%C" in a for a in argv)
    short = Path(tempfile.mkdtemp(prefix="s25c-", dir="/tmp"))
    try:
        cdir = control_dir_for(short)
        assert cdir == short / "cm" and len(f"{cdir}/s25-") + 40 < transport.SOCKET_PATH_MAX
        deep = short / ("d" * 60)
        far = control_dir_for(deep)  # too long for a socket path: the short private folder in /tmp
        assert far == Path(f"/tmp/ops-centre-{os.getuid()}") and len(f"{far}/s25-") + 40 < transport.SOCKET_PATH_MAX
    finally:
        shutil.rmtree(short, ignore_errors=True)


class _Run:
    """Stand-in for subprocess.run inside the transport: one canned result per call, argv recorded."""

    def __init__(self, results: list[subprocess.CompletedProcess[bytes]]) -> None:
        self.results = results
        self.argv: list[list[str]] = []

    def __call__(self, argv: list[str], **kw: Any) -> subprocess.CompletedProcess[bytes]:
        self.argv.append(list(argv))
        return self.results[len(self.argv) - 1]


def _tr(tmp_path: Path) -> SshTransport:
    trust = Trust(tmp_path / "kh", {"alphapro": "pinned"})
    return SshTransport(SshPlan(tmp_path / "cfg", tmp_path / "kh", str(tmp_path / "ops-read"), trust), None,
                        loopback_only=False)


MAC = {"name": "alphapro", "user": "u", "thunderbolt_address": "tb.invalid", "lan_address": "wifi.invalid",
       "ssh_alias": "alias.invalid"}


@pytest.mark.parametrize("result", [
    subprocess.CompletedProcess([], 255, b"", b"sample: usage\n"),  # /usr/bin/sample ran and exited 255
    subprocess.CompletedProcess([], 0, b"not json at all\n", b""),  # something answered, not ops-agent
    subprocess.CompletedProcess([], 1, b"Last login: today\n", b""),  # a login shell banner
])
def test_forced_reply_never_falls_back_to_wifi_or_alias(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                        result: subprocess.CompletedProcess[bytes]) -> None:
    run = _Run([result, subprocess.CompletedProcess([], 0, b'{"ok": true}', b"")])
    monkeypatch.setattr(transport.subprocess, "run", run)
    reply = _tr(tmp_path).call(MAC, "sample --json")
    assert reply.status == "forced" and reply.endpoint == "thunderbolt" and reply.detail == transport.FORCED_DETAIL
    assert len(run.argv) == 1 and run.argv[0][-2] == "tb.invalid"
    assert not any("wifi.invalid" in a or "alias.invalid" in a for argv in run.argv for a in argv)


def test_unreachable_still_tries_the_next_endpoint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    refused = b"ssh: connect to host tb.invalid port 22: Connection refused\r\n"
    run = _Run([subprocess.CompletedProcess([], 255, b"", refused),
                subprocess.CompletedProcess([], 0, b'{"ok": true}', b"")])
    monkeypatch.setattr(transport.subprocess, "run", run)
    reply = _tr(tmp_path).call(MAC, "sample --json")
    assert reply.status == "ok" and reply.endpoint == "wifi"
    assert [a[-2] for a in run.argv] == ["tb.invalid", "wifi.invalid"]


# ---- live: a loopback fake fleet ------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def cmfleet() -> Iterator[s25fleet.S25Fleet]:
    base = Path(tempfile.mkdtemp(prefix="s25cm-", dir=os.environ.get("TMPDIR") or "/tmp"))
    f = s25fleet.start(base / "f", str(VENV_BIN / "ops-agent"))
    s25fleet.route(f, {f.ports["good"]: "alphapro"})
    try:
        yield f
    finally:
        s25fleet.stop(f)
        shutil.rmtree(base, ignore_errors=True)


@pytest.fixture
def short_state() -> Iterator[Path]:
    """A state folder short enough that the control folder is <state>/cm (never the shared /tmp/ops-centre-<uid>)."""
    d = Path(tempfile.mkdtemp(prefix="s25st-", dir="/tmp"))
    try:
        yield d
    finally:
        for sock in (d / "cm").glob("*") if (d / "cm").is_dir() else []:
            subprocess.run(["/usr/bin/ssh", "-F", "/dev/null", "-o", f"ControlPath={sock}", "-O", "exit", "x"],
                           capture_output=True, timeout=5, check=False)
        shutil.rmtree(d, ignore_errors=True)


def _cfg(f: s25fleet.S25Fleet, tmp_path: Path, home: Path, state: Path) -> CollectorConfig:
    hosts = {"airhub": {"wifi": "127.0.0.1", "wifi_port": f.ports["good"]},
             "alphapro": {"thunderbolt": "127.0.0.1", "thunderbolt_port": f.ports["good"]}}
    rf = real_fleet_toml(f, tmp_path / "real-fleet.toml", home, hosts)
    return CollectorConfig(hostmap=hostmap(tmp_path / "hostmap.json"), real_fleet=str(rf), state_dir=str(state),
                           loopback_only=False, connect_timeout_s=3, command_timeout_s=10,
                           sshush_dir=str(pins(f, tmp_path)), agent=str(f.wrapper("airhub")),
                           log_file=str(tmp_path / "logs" / "collector.log"), notify=False)


def _check(sock: Path) -> bool:
    return subprocess.run(["/usr/bin/ssh", "-F", "/dev/null", "-o", f"ControlPath={sock}", "-O", "check", "x"],
                          capture_output=True, timeout=5, check=False).returncode == 0


def _plant_legacy(f: s25fleet.S25Fleet, tmp_path: Path, cdir: Path) -> Path:
    """An 0.12.0-style master for alphapro's Thunderbolt route, opened with a general key and NO forced command."""
    cdir.mkdir(parents=True, exist_ok=True, mode=0o700)
    env = dict(os.environ, HOME=str(tmp_path))
    env.pop("SSH_AUTH_SOCK", None)
    base = ["/usr/bin/ssh", "-F", "/dev/null", "-o", f"ControlPath={cdir}/{LEGACY_PREFIX}%C", "-l", f.me,
            "-p", str(f.ports["good"])]
    subprocess.run(base + ["-o", "IdentitiesOnly=yes", "-o", "IdentityAgent=none", "-i", str(f.keys["general"]),
                           "-o", "BatchMode=yes", "-o", f"UserKnownHostsFile={tmp_path / 'plant_kh'}",
                           "-o", "StrictHostKeyChecking=no", "-o", "ControlMaster=yes", "-o", "ControlPersist=60",
                           "-N", "-f", "127.0.0.1"], env=env, capture_output=True, timeout=15, check=True)
    out = subprocess.run(base + ["-G", "127.0.0.1"], env=env, capture_output=True, text=True, check=True).stdout
    sock = Path(next(x.split(" ", 1)[1] for x in out.splitlines() if x.startswith("controlpath ")))
    assert sock.name.startswith(LEGACY_PREFIX) and _check(sock)
    # the planted master really is unforced: through it, a plain command runs instead of ops-agent
    r = subprocess.run(base + ["-o", "ControlMaster=no", "-o", "BatchMode=yes", "127.0.0.1", "echo", "unforced"],
                       env=env, capture_output=True, text=True, timeout=10, check=False)
    assert r.stdout.strip() == "unforced"
    return sock


@pytest.fixture
def unforced_general(cmfleet: s25fleet.S25Fleet) -> Iterator[None]:
    auth = cmfleet.root / "sshd" / "good" / "authorized"
    orig = auth.read_text()
    auth.write_text(orig + f"{cmfleet.keys['general'].with_suffix('.pub').read_text().strip()} s25:general-unforced\n")
    try:
        yield
    finally:
        auth.write_text(orig)


@needs_sshd
def test_legacy_unforced_master_is_closed_at_start_and_never_reused(
        cmfleet: s25fleet.S25Fleet, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, short_state: Path,
        unforced_general: None) -> None:
    home = poisoned_home(tmp_path, cmfleet)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("SSH_AUTH_SOCK", raising=False)
    cfg = _cfg(cmfleet, tmp_path, home, short_state)
    cdir = control_dir_for(short_state)
    legacy = _plant_legacy(cmfleet, tmp_path, cdir)
    col = Collector(cfg, notifier=RecordingNotifier())
    assert not _check(legacy), "the legacy master was told to exit at start-up"
    col.cycle()
    by = {h["id"]: h for h in json.loads((short_state / "fleet.json").read_text())["hosts"]}
    assert by["alphapro"]["state"] == "ok" and by["alphapro"]["endpoint"] == "thunderbolt", by["alphapro"]
    own = sorted(p.name for p in cdir.iterdir() if p.name.startswith(CONTROL_PREFIX))
    assert own, "0.12.1 opened its own s25-* master"
    assert all(not p.name.startswith(LEGACY_PREFIX) or not _check(p) for p in cdir.iterdir())
    log = Path(cfg.log_file).read_text()
    assert "ssh: closed 1 stale connection(s) left by an older collector (legacy cm-* sockets)" in log
    assert "127.0.0.1" not in log
    assert col.transport.close() >= 1  # type: ignore[attr-defined]
    assert not any(_check(p) for p in cdir.iterdir())


@needs_sshd
def test_legacy_master_is_not_reused_even_if_left_open(
        cmfleet: s25fleet.S25Fleet, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, short_state: Path,
        unforced_general: None) -> None:
    home = poisoned_home(tmp_path, cmfleet)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("SSH_AUTH_SOCK", raising=False)
    monkeypatch.setattr(SshTransport, "close_legacy", lambda self: 0)  # start-up close switched off
    cfg = _cfg(cmfleet, tmp_path, home, short_state)
    legacy = _plant_legacy(cmfleet, tmp_path, control_dir_for(short_state))
    col = Collector(cfg, notifier=RecordingNotifier())
    col.cycle()
    by = {h["id"]: h for h in json.loads((short_state / "fleet.json").read_text())["hosts"]}
    assert by["alphapro"]["state"] == "ok", "the unforced legacy master was not used"
    assert _check(legacy)
    col.transport.close()  # type: ignore[attr-defined]
    assert not _check(legacy), "close() also ends legacy masters"


@needs_sshd
def test_start_with_no_sockets_is_harmless(cmfleet: s25fleet.S25Fleet, tmp_path: Path,
                                           monkeypatch: pytest.MonkeyPatch, short_state: Path) -> None:
    home = poisoned_home(tmp_path, cmfleet)
    monkeypatch.setenv("HOME", str(home))
    cfg = _cfg(cmfleet, tmp_path, home, short_state)
    cdir = control_dir_for(short_state)
    cdir.mkdir(mode=0o700)
    (cdir / "cm-not-a-socket").write_text("left alone\n")
    col = Collector(cfg, notifier=RecordingNotifier())
    assert (cdir / "cm-not-a-socket").read_text() == "left alone\n"
    assert "stale connection" not in Path(cfg.log_file).read_text()
    assert col.transport.close_legacy() == 0  # type: ignore[attr-defined]
    empty = Path(tempfile.mkdtemp(prefix="s25e-", dir="/tmp"))
    try:
        cfg2 = _cfg(cmfleet, tmp_path, home, empty / "st")  # no control folder at all yet
        Collector(cfg2, notifier=RecordingNotifier())
        assert (empty / "st" / "cm").is_dir() and list((empty / "st" / "cm").iterdir()) == []
    finally:
        shutil.rmtree(empty, ignore_errors=True)


@needs_sshd
def test_sigterm_closes_own_masters(cmfleet: s25fleet.S25Fleet, tmp_path: Path, short_state: Path) -> None:
    home = poisoned_home(tmp_path, cmfleet)
    cfg = _cfg(cmfleet, tmp_path, home, short_state)
    toml = tmp_path / "collector.toml"
    keys = ("hostmap", "real_fleet", "state_dir", "sshush_dir", "agent", "log_file")
    toml.write_text("".join(f'{k} = "{getattr(cfg, k)}"\n' for k in keys)
                    + "loopback_only = false\nnotify = false\nconnect_timeout_s = 3\ncommand_timeout_s = 10\n")
    env = {k: v for k, v in os.environ.items() if k != "SSH_AUTH_SOCK"}
    env["HOME"] = str(home)
    proc = subprocess.Popen([str(VENV_BIN / "ops-collector"), "--config", str(toml), "run", "--real-fleet"], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    cdir = control_dir_for(short_state)
    try:
        own: list[Path] = []
        for _ in range(300):
            own = list(cdir.glob(f"{CONTROL_PREFIX}*")) if cdir.is_dir() else []
            if own and (short_state / "fleet.json").exists():
                break
            time.sleep(0.1)
        assert own and all(_check(p) for p in own), "the running collector holds its own s25-* master"
        proc.send_signal(signal.SIGTERM)
        assert proc.wait(timeout=20) == 0
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
    time.sleep(0.5)
    assert not any(_check(p) for p in own), "SIGTERM ended the collector's own masters"
