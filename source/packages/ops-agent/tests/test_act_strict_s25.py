"""ops-agent 0.10.1 (S25): the act engine uses the collector's strict ssh policy: -F /dev/null, the act key only, no
agent, StrictHostKeyChecking=yes against the fleet's own ops-<mac> known_hosts (HostKeyAlias per Mac). A changed,
missing or conflicting host key stops the session honestly. Loopback fixture only; never a real Mac."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from ops_agent.relocact import ActSshDriver
from ops_agent.relocactfix import start_act_fleet, stop_act_fleet
from ops_core.relocate import LinkDown
from ops_core.sshtrust import read_known_hosts

pytestmark = pytest.mark.skipif(not Path("/usr/sbin/sshd").exists(), reason="needs the system sshd (macOS)")


@pytest.fixture
def fx() -> Iterator[tuple[Path, ActSshDriver]]:
    base = Path(tempfile.mkdtemp(prefix="s25a-", dir=os.environ.get("TMPDIR") or "/tmp"))
    root = base / "fx"
    drv = start_act_fleet(root, start_collector=False)
    try:
        yield root, drv
    finally:
        stop_act_fleet(root)
        shutil.rmtree(base, ignore_errors=True)


def test_act_argv_is_strict(fx: tuple[Path, ActSshDriver]) -> None:
    root, drv = fx
    ep = drv._load()["hosts"]["alphapro"]["endpoints"][0]
    argv = drv._ssh("alphapro", ep, "identity")
    assert argv[1:3] == ["-F", "/dev/null"]
    kh = root / "fleet" / "ops-known_hosts"
    for opt in ("IdentitiesOnly=yes", "IdentityAgent=none", "StrictHostKeyChecking=yes", "GlobalKnownHostsFile=/dev/null",
                "HostKeyAlias=ops-alphapro", f'UserKnownHostsFile="{kh.resolve()}"', "BatchMode=yes",
                f'IdentityFile="{root / "keys" / "ops-act"}"', "ProxyCommand=none"):
        assert opt in argv, opt
    assert "-i" not in argv and not any(".ssh" in a for a in argv)
    assert set(read_known_hosts(kh)) == {"ops-alphapro", "ops-airclient"}
    assert drv.trust().source == {"alphapro": "fleet known_hosts", "airclient": "fleet known_hosts"}


def test_act_session_works_with_the_pinned_key_and_ignores_the_agent(fx: tuple[Path, ActSshDriver],
                                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    root, drv = fx
    monkeypatch.setenv("SSH_AUTH_SOCK", str(root / "no-such-agent.sock"))
    r = drv.read_only("alphapro", "sample")
    assert r.returncode == 0 and '"host": "alphapro"' in r.stdout.replace('":"', '": "')


def _restart_with_new_host_key(root: Path, host: str) -> None:
    sd = root / "sshd" / host
    for via in ("tb", "wifi"):
        pid = sd / f"sshd_{via}.pid"
        if pid.exists():
            os.kill(int(pid.read_text().strip()), 15)
    import time

    time.sleep(0.3)
    (sd / "host").unlink()
    (sd / "host.pub").unlink()
    subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(sd / "host")], check=True)
    for via in ("tb", "wifi"):
        subprocess.run(["/usr/sbin/sshd", "-f", str(sd / f"sshd_{via}.conf"), "-E", str(sd / f"sshd_{via}.log")],
                       check=True)
    time.sleep(0.5)


def test_changed_host_key_stops_the_session(fx: tuple[Path, ActSshDriver]) -> None:
    root, drv = fx
    _restart_with_new_host_key(root, "alphapro")
    with pytest.raises(LinkDown, match="host key not trusted"):
        drv.read_only("alphapro", "sample")


def test_missing_or_conflicting_pin_sends_nothing(fx: tuple[Path, ActSshDriver]) -> None:
    root, _ = fx
    kh = root / "known_hosts"
    lines = kh.read_text().splitlines()
    ports = {(root / "sshd" / "alphapro" / f"sshd_{v}.conf").read_text().split("Port ", 1)[1].split()[0]
             for v in ("tb", "wifi")}
    kh.write_text("".join(x + "\n" for x in lines if not any(f":{p} " in x for p in ports)))
    drv = ActSshDriver(root / "fleet", real_fleet=True)
    with pytest.raises(LinkDown, match="no pinned host key"):
        drv.read_only("alphapro", "sample")
    assert drv.sessions == 0
    # the Ops health fix's collector-known_hosts (engine home) comes first; two keys of one type is a conflict
    home = Path(drv._host("airhub")["home"])
    f1 = home / ".config" / "ops-centre" / "collector-known_hosts"
    port = sorted(ports)[0]
    f1.write_text(f"[127.0.0.1]:{port} ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOne\n"
                  f"[127.0.0.1]:{port} ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAITwo\n")
    drv2 = ActSshDriver(root / "fleet", real_fleet=True)
    with pytest.raises(LinkDown, match="conflicting pinned host keys"):
        drv2.read_only("alphapro", "sample")
    assert drv2.sessions == 0 and drv2.trust().source["alphapro"] == "collector-known_hosts"
