"""The real fake fleet: five scratch sshd members on 127.0.0.1, the collector over ssh with ControlMaster, the
restricted ``ops-read`` / ``ops-act`` keys, and the TUI reading the same cache."""

from __future__ import annotations

import json
import socket
import subprocess
import time

import pytest

from ops_collector.collector import Collector
from ops_collector.config import CollectorConfig
from ops_collector.notify import RecordingNotifier

SSH = "/usr/bin/ssh"


def ssh(fleet, *args: str, timeout: float = 10) -> subprocess.CompletedProcess[str]:
    return subprocess.run([SSH, "-F", fleet.ssh_config, "-o", "BatchMode=yes", *args], capture_output=True, text=True,
                          timeout=timeout, check=False)


def test_members_listen_on_loopback_only(real_fleet):
    for port in real_fleet.ports.values():
        with socket.socket() as s:
            assert s.connect_ex(("127.0.0.1", port)) == 0
    out = subprocess.run(["/usr/sbin/lsof", "-nP", "-iTCP", "-sTCP:LISTEN"], capture_output=True, text=True).stdout
    for port in real_fleet.ports.values():
        lines = [x for x in out.splitlines() if f":{port} " in x]
        assert lines and all("127.0.0.1:" in x for x in lines)


def test_read_key_runs_only_sample_and_health(real_fleet):
    host = "host-a.example.test"
    t = time.monotonic()
    r = ssh(real_fleet, host, "sample --json")
    latency = time.monotonic() - t
    assert r.returncode == 0 and json.loads(r.stdout)["host"] == "airhub"
    assert latency < 3.0
    assert ssh(real_fleet, host, "health --json").returncode == 0
    act = ssh(real_fleet, host, "act --plan " + "0" * 64 + " --step 1")
    assert act.returncode == 3 and "refused" in act.stderr
    shell = ssh(real_fleet, host, "/bin/sh -c id")
    assert shell.returncode == 3 and "uid=" not in shell.stdout
    empty = ssh(real_fleet, host)
    assert empty.returncode == 3 and "uid=" not in empty.stdout
    pty = ssh(real_fleet, "-tt", host, "sample --json")
    assert "uid=" not in pty.stdout
    fwd = ssh(real_fleet, "-W", f"127.0.0.1:{real_fleet.ports['airhub']}", host, timeout=10)
    assert fwd.returncode != 0 and "SSH-2.0" not in fwd.stdout  # stdio forwarding is refused


def test_act_key_cannot_get_a_shell_or_sample(real_fleet):
    host = "act.host-a.example.test"
    for cmd in ("sample --json", "/bin/sh -c id", ""):
        r = ssh(real_fleet, host, *( [cmd] if cmd else []))
        assert r.returncode == 3 and "uid=" not in r.stdout and "refused" in r.stderr


@pytest.fixture(scope="module")
def ssh_cache(real_fleet, tmp_path_factory):
    state = tmp_path_factory.mktemp("collector-home") / "Library" / "Application Support" / "ops-centre"
    cfg = CollectorConfig(hostmap=real_fleet.hostmap, ssh_config=real_fleet.ssh_config, state_dir=str(state),
                          connect_timeout_s=2, command_timeout_s=3, notify=True)
    col = Collector(cfg, notifier=RecordingNotifier())
    t = time.monotonic()
    col.cycle()
    elapsed = time.monotonic() - t
    cdir = col.transport.control_dir  # type: ignore[attr-defined]
    cm = sorted(p.name for p in cdir.iterdir() if p.name.startswith("s25-"))
    col.transport.close()  # type: ignore[attr-defined]
    time.sleep(0.5)
    left = sorted(p.name for p in cdir.iterdir() if p.name.startswith("s25-"))
    if cdir.name.startswith("ops-centre-") and not any(cdir.iterdir()):
        cdir.rmdir()
    return state, elapsed, cm, left


def test_fleet_matrix_over_ssh(ssh_cache):
    state, elapsed, cm, left = ssh_cache
    by = {h["id"]: h for h in json.loads((state / "fleet.json").read_text())["hosts"]}
    assert by["airhub"]["state"] == "ok" and by["airhub"]["endpoint"] == "thunderbolt"
    assert by["alphapro"]["state"] == "timeout"
    assert by["airclient"]["state"] == "unknown" and by["airclient"]["reason"] == "invalid-health"
    assert by["botmachine"]["state"] == "undocked" and by["botmachine"]["endpoint"] == "wifi"
    assert by["mediaserver"]["state"] == "ok" and by["mediaserver"]["status"] == "observe-only"
    assert cm, "ControlMaster sockets were opened"
    assert left == [], "close() ended every master"
    assert elapsed < 30


def test_planted_secret_never_written(ssh_cache, real_fleet):
    import fakefleet

    state, *_ = ssh_cache
    text = "\n".join(p.read_text(errors="replace") for p in state.rglob("*") if p.is_file())
    assert fakefleet.planted_secret() not in text


def test_tui_and_cache_agree(ssh_cache):
    from ops_tui.data import load

    state, *_ = ssh_cache
    cache = {h["id"]: h["state"] for h in json.loads((state / "fleet.json").read_text())["hosts"]}
    view = {h["id"]: h["state"] for h in load(state).hosts}
    assert view == cache and set(view) == {"airhub", "alphapro", "airclient", "botmachine", "mediaserver"}
