"""ops-collector 0.12.0 (S25): the permanent collector ssh fix on a loopback fake fleet (tools/s25fleet.py).

Every alert state, the engine Mac read locally, F1 / S1-style files honoured, generation from SSHush pins, the user's
~/.ssh/config, ~/.ssh/known_hosts, general keys and the ssh agent ignored (poisoned in a throwaway HOME, a live
agent holding an authorized key), and the rotating log carrying no secret, key text or address."""

from __future__ import annotations

import getpass
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from ops_collector import logfile, sshsetup, transport
from ops_collector.alerts import AlertBook
from ops_collector.collector import Collector
from ops_collector.config import CollectorConfig
from ops_collector.notify import RecordingNotifier
from ops_core.sshtrust import build_trust, classify_failure, config_problems, connection_failure, read_known_hosts

TOOLS = Path(__file__).resolve().parents[3] / "tools"
sys.path.insert(0, str(TOOLS))
import s25fleet  # noqa: E402

pytestmark = pytest.mark.skipif(not Path("/usr/sbin/sshd").exists(), reason="needs the system sshd (macOS)")
VENV_BIN = Path(sys.executable).parent
IPV4 = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])")


@pytest.fixture(scope="module")
def fleet() -> Iterator[s25fleet.S25Fleet]:
    base = Path(tempfile.mkdtemp(prefix="s25-", dir=os.environ.get("TMPDIR") or "/tmp"))
    f = s25fleet.start(base / "f", str(VENV_BIN / "ops-agent"))
    s25fleet.route(f, {f.ports["good"]: "alphapro", f.ports["good2"]: "airclient"})
    try:
        yield f
    finally:
        s25fleet.stop(f)
        shutil.rmtree(base, ignore_errors=True)


@pytest.fixture
def agent_sock(fleet: s25fleet.S25Fleet) -> Iterator[str]:
    """A live ssh agent holding a key that IS authorized on the 'refuse' member (forced command: a marker sample)."""
    sock = str(fleet.root / f"agent-{os.getpid()}.sock")
    proc = subprocess.Popen(["/usr/bin/ssh-agent", "-D", "-a", sock], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    for _ in range(100):
        if Path(sock).exists():
            break
        time.sleep(0.05)
    env = dict(os.environ, SSH_AUTH_SOCK=sock)
    subprocess.run(["/usr/bin/ssh-add", "-q", str(fleet.keys["agentkey"]), str(fleet.keys["general"])], env=env,
                   check=True, capture_output=True)
    try:
        yield sock
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def poisoned_home(tmp_path: Path, fleet: s25fleet.S25Fleet) -> Path:
    """A throwaway HOME whose ~/.ssh would hijack any tool that read it: a config that runs a program and proxies,
    a known_hosts with the wrong key for every member, and an authorized general key as id_ed25519."""
    home = tmp_path / "home"
    ssh = home / ".ssh"
    ssh.mkdir(parents=True, mode=0o700)
    marker = tmp_path / "POISON-RAN"
    (ssh / "config").write_text(f'Host *\n  ProxyCommand /usr/bin/touch {marker}\n  IdentityFile ~/.ssh/id_ed25519\n'
                                f'  StrictHostKeyChecking no\n  Match exec "/usr/bin/touch {marker}"\n')
    t, b = s25fleet.blob(fleet.keys["host_b"].with_suffix(".pub"))
    (ssh / "known_hosts").write_text("".join(f"[127.0.0.1]:{p} {t} {b}\n" for p in fleet.ports.values()))
    shutil.copy(fleet.keys["general"], ssh / "id_ed25519")
    os.chmod(ssh / "id_ed25519", 0o600)
    return home


def recording_ssh(tmp_path: Path) -> tuple[str, Path]:
    log = tmp_path / "ssh-argv.jsonl"
    w = tmp_path / "ssh-rec"
    w.write_text("#!/bin/sh\n/usr/bin/printf '%s\\0' \"$@\" >> " + str(log) + "\n/usr/bin/printf '\\n' >> " + str(log)
                 + '\nexec /usr/bin/ssh "$@"\n')
    os.chmod(w, 0o700)
    return str(w), log


def calls(log: Path) -> list[list[str]]:
    if not log.exists():
        return []
    return [[a for a in line.split("\0") if a] for line in log.read_text().split("\n") if line.strip("\0")]


def real_fleet_toml(f: s25fleet.S25Fleet, path: Path, home: Path, hosts: dict[str, dict[str, Any]]) -> Path:
    lines = ['schema = "ops-real-fleet/1"', 'this = "airhub"', f'read_identity = "{f.keys["ops-read"]}"',
             f'act_identity = "{f.keys["ops-act"]}"', f'known_hosts = "{home / ".ssh" / "known_hosts"}"', ""]
    for name, h in hosts.items():
        lines.append(f"[hosts.{name}]")
        lines.append(f'user = "{f.me}"')
        lines.append(f'home = "{f.homes.get(name, home)}"')
        for k, v in h.items():
            lines.append(f"{k} = {json.dumps(v)}")
        lines.append("")
    path.write_text("\n".join(lines))
    return path


def hostmap(path: Path) -> str:
    ms = [{"name": n, "display_name": n.capitalize(), "model": None, "lan_address": None, "local_name": None,
           "thunderbolt_address": None, "link": "thunderbolt", "ssh_alias": None, "status": st}
          for n, st in (("airhub", "active"), ("alphapro", "active"), ("airclient", "active"),
                        ("botmachine", "active"), ("mediaserver", "observe-only"))]
    path.write_text(json.dumps({"schema": "ops-hostmap/1", "machines": ms}))
    return str(path)


def matrix_hosts(f: s25fleet.S25Fleet) -> dict[str, dict[str, Any]]:
    p = f.ports
    lo = "127.0.0.1"
    return {
        "airhub": {"wifi": lo, "wifi_port": p["good"]},  # this Mac: read locally, never over ssh
        "alphapro": {"thunderbolt": lo, "thunderbolt_port": p["dead"], "wifi": lo, "wifi_port": p["good"]},
        "airclient": {"thunderbolt": lo, "thunderbolt_port": p["sample"]},
        "botmachine": {"thunderbolt": lo, "thunderbolt_port": p["refuse"], "wifi": s25fleet.NODNS,
                       "alias": "s25-other.invalid"},
        "mediaserver": {"thunderbolt": lo, "thunderbolt_port": p["badkey"]},
        "macdns": {"wifi": s25fleet.NODNS},
        "macdead": {"thunderbolt": lo, "thunderbolt_port": p["dead"]},
        "macnopin": {"wifi": lo, "wifi_port": p["good2"]},
    }


def pins(f: s25fleet.S25Fleet, tmp_path: Path) -> Path:
    pub = f.keys["host_a"].with_suffix(".pub")
    return s25fleet.sshush_store(tmp_path / "sshush", {m: pub for m in (
        "alphapro", "airclient", "botmachine", "mediaserver", "macdns", "macdead")})


def make(f: s25fleet.S25Fleet, tmp_path: Path, home: Path, **kw: Any) -> CollectorConfig:
    rf = real_fleet_toml(f, tmp_path / "real-fleet.toml", home, kw.pop("hosts", matrix_hosts(f)))
    return CollectorConfig(hostmap=hostmap(tmp_path / "hostmap.json"), real_fleet=str(rf),
                           state_dir=str(tmp_path / "st"), loopback_only=False, connect_timeout_s=3,
                           command_timeout_s=10, sshush_dir=kw.pop("sshush_dir", str(pins(f, tmp_path))),
                           agent=str(f.wrapper("airhub")), log_file=str(tmp_path / "logs" / "collector.log"),
                           notify=True, **kw)


@pytest.fixture
def matrix(fleet: s25fleet.S25Fleet, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
           agent_sock: str) -> dict[str, Any]:
    home = poisoned_home(tmp_path, fleet)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("SSH_AUTH_SOCK", agent_sock)
    monkeypatch.delenv("SSHUSH_STATE_DIR", raising=False)
    rec, log = recording_ssh(tmp_path)
    monkeypatch.setattr(transport, "SSH", rec)
    monkeypatch.setattr(sshsetup, "SSH", rec)
    cfg = make(fleet, tmp_path, home)
    col = Collector(cfg, notifier=RecordingNotifier())
    t0 = time.monotonic()
    col.cycle()
    elapsed = time.monotonic() - t0
    col.transport.close()  # type: ignore[attr-defined]
    st = Path(cfg.state_dir)
    return {"col": col, "cfg": cfg, "home": home, "state": st, "elapsed": elapsed, "argv": calls(log),
            "fleet": json.loads((st / "fleet.json").read_text()), "alerts": json.loads((st / "alerts.json").read_text()),
            "health": json.loads((st / "health.json").read_text()), "marker": tmp_path / "POISON-RAN",
            "log": Path(cfg.log_file), "tmp": tmp_path}


def test_every_alert_state_and_airhub_local(matrix: dict[str, Any]) -> None:
    by = {h["id"]: h for h in matrix["fleet"]["hosts"]}
    assert matrix["fleet"]["collector"] == "0.13.10"
    assert by["airhub"]["state"] == "ok" and by["airhub"]["endpoint"] == "local"  # AirHub-local cycle
    assert by["alphapro"]["state"] == "ok" and by["alphapro"]["endpoint"] == "wifi"  # tb dead, wifi good
    assert by["airclient"]["state"] == "no-forced-command" and "not ops-agent" in by["airclient"]["reason"]
    assert by["botmachine"]["state"] == "key-refused" and by["botmachine"]["endpoint"] == "thunderbolt"
    assert by["botmachine"]["reason"] == ("thunderbolt: key not accepted; wifi: name does not resolve; "
                                          "alias: name does not resolve")  # the alias never hides the real cause
    assert by["mediaserver"]["state"] == "hostkey-untrusted"
    assert by["macdns"]["state"] == "no-dns" and by["macdead"]["state"] == "unreachable"
    assert by["macnopin"]["state"] == "hostkey-untrusted" and by["macnopin"]["reason"] == "no pinned host key for this Mac"
    keys = {a["key"]: a for a in matrix["alerts"]["alerts"]}
    want = {"airclient": ("no-forced-command", "login worked but the forced command did not run"),
            "botmachine": ("key-refused", "ops-read key not accepted (install it with the ops-read installer"),  # 0.13.8
            "mediaserver": ("hostkey-untrusted", "host key not trusted"), "macdns": ("no-dns", "name does not resolve"),
            "macdead": ("unreachable", "unreachable"), "macnopin": ("hostkey-untrusted", "host key not trusted")}
    for host, (rule, text) in want.items():
        assert keys[f"conn:{host}"]["rule"] == rule and keys[f"conn:{host}"]["text"].startswith(f"{host}: {text}")
    assert keys["conn:mediaserver"]["level"] == "red" and keys["conn:botmachine"]["level"] == "warn"
    assert "conn:airhub" not in keys and "conn:alphapro" not in keys
    blob = json.dumps(matrix["alerts"]) + json.dumps(matrix["health"])
    assert "health reply invalid" not in blob and "invalid-health" not in blob
    assert matrix["health"]["hosts"]["botmachine"]["state"] == "key-refused"
    assert matrix["health"]["hosts"]["airhub"]["state"] == "ok"
    assert matrix["elapsed"] < 60


def test_agent_general_keys_and_dot_ssh_are_ignored(matrix: dict[str, Any]) -> None:
    by = {h["id"]: h for h in matrix["fleet"]["hosts"]}
    # the agent and ~/.ssh/id_ed25519 hold keys authorized on 'refuse'; had either been offered, botmachine would
    # have answered with the marker sample instead of refusing
    assert by["botmachine"]["state"] == "key-refused"
    assert s25fleet.MARKER_HOST not in json.dumps(matrix["fleet"])
    assert not matrix["marker"].exists(), "nothing read the poisoned ~/.ssh/config"
    plan = matrix["col"].transport.ssh.plan
    assert plan.mode == "generated" and plan.config == matrix["state"] / "ssh" / "ssh_config"
    gen = plan.config.read_text()
    assert "Host *" in gen and str(matrix["cfg"].real_fleet) not in gen and "IdentityAgent none" in gen
    kh = read_known_hosts(plan.known_hosts)
    assert set(kh) == {f"ops-{m}" for m in ("alphapro", "airclient", "botmachine", "mediaserver", "macdns", "macdead")}
    argv = [a for a in matrix["argv"] if "-G" not in a and "-O" not in a]  # calls, not config reads / close()
    assert argv, "ssh was called"
    for a in argv:
        assert a[0:2] == ["-F", str(plan.config)]  # argv as ssh got it (no program name)
        for opt in ("IdentitiesOnly=yes", "IdentityAgent=none", "StrictHostKeyChecking=yes",
                    "GlobalKnownHostsFile=/dev/null", f'UserKnownHostsFile="{plan.known_hosts}"',
                    f'IdentityFile="{plan.identity}"'):
            assert opt in a, opt
        alias = [x for x in a if x.startswith("HostKeyAlias=")]
        assert len(alias) == 1 and alias[0].startswith("HostKeyAlias=ops-")
        assert not any(".ssh" in x for x in a)
    macs = {x.split("=", 1)[1] for a in argv for x in a if x.startswith("HostKeyAlias=")}
    assert "ops-airhub" not in macs and "ops-macnopin" not in macs  # local Mac and unpinned Mac: no ssh at all


def test_log_rotates_and_never_holds_addresses_or_secrets(matrix: dict[str, Any], tmp_path: Path) -> None:
    text = matrix["log"].read_text()
    assert "ops-collector 0.13.10 started: fleet from real-fleet.toml" in text
    assert "botmachine: new -> key-refused via thunderbolt" in text and "airhub: new -> ok via local" in text
    assert not IPV4.search(text) and "s25-nohost.invalid" not in text and getpass.getuser() + "@" not in text
    # rotation, with planted addresses, key text and a secret-shaped value in the messages
    p = tmp_path / "rot" / "collector.log"
    log = logfile.setup(str(p), 2048, 2, ["s25-mac.example.lan", "10.9.8.7"])
    pub = s25fleet.blob(Path(matrix["col"].transport.ssh.plan.identity + ".pub"))
    secret = "s" + "k-" + "Zq7Lm2Vt" * 3
    priv = Path(matrix["col"].transport.ssh.plan.identity).read_text()
    for i in range(400):
        log.info("cycle %d: s25-mac.example.lan 10.9.8.7 fe80::1%%en0 2001:db8::5 %s@s25-mac.local %s %s token %s %s",
                 i, getpass.getuser(), pub[0], pub[1], secret, priv if i == 7 else "")
    files = sorted(p.parent.iterdir())
    assert [x.name for x in files] == ["collector.log", "collector.log.1", "collector.log.2"]
    for x in files:
        assert x.stat().st_size <= 2048 + 400 and oct(x.stat().st_mode & 0o777) == "0o600"
        body = x.read_text()
        for bad in ("10.9.8.7", "fe80::1", "2001:db8::5", "s25-mac", pub[1], secret, "PRIVATE KEY",
                    getpass.getuser() + "@"):
            assert bad not in body, bad
        assert not IPV4.search(body)
    assert oct(p.parent.stat().st_mode & 0o777) == "0o700"


def test_f1_and_s1_files_are_honoured(fleet: s25fleet.S25Fleet, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                      agent_sock: str) -> None:
    home = poisoned_home(tmp_path, fleet)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("SSH_AUTH_SOCK", agent_sock)
    c = home / ".config" / "ops-centre"
    c.mkdir(parents=True)
    t, b = s25fleet.blob(fleet.keys["host_a"].with_suffix(".pub"))
    rid = fleet.keys["ops-read"]
    common = ["  IdentitiesOnly yes", "  IdentityAgent none", f'  UserKnownHostsFile "{c / "collector-known_hosts"}"',
              "  StrictHostKeyChecking yes", "  CheckHostIP no", "  BatchMode yes", "  ForwardAgent no",
              "  ConnectTimeout 3"]
    s1 = ["# begin ops-health-self loopback (S1)", "Host s25-airhub-tb s25-airhub-wifi airhub", "  HostName 127.0.0.1",
          "  HostKeyAlias airhub", "# end ops-health-self loopback", ""]
    f1 = ["# Written by the Ops health fix (collector only).",
          "Host s25-alpha-tb s25-alpha-wifi", f"  User {fleet.me}", f'  IdentityFile "{rid}"', *common, "",
          "Host s25-client-tb", f"  User {fleet.me}", f'  IdentityFile "{rid}"', *common, "",
          "Host *", f'  IdentityFile "{rid}"', *common, "",
          "Host s25-alpha-tb", "  HostName 127.0.0.1", f"  Port {fleet.ports['dead']}",
          "Host s25-alpha-wifi", "  HostName 127.0.0.1", f"  Port {fleet.ports['good']}",
          "Host s25-client-tb", "  HostName 127.0.0.1", f"  Port {fleet.ports['good2']}", ""]
    (c / "collector-ssh_config").write_text("\n".join(s1 + f1))
    (c / "collector-known_hosts").write_text("".join(f"{n} {t} {b}\n" for n in (
        "s25-alpha-tb", "s25-alpha-wifi", "s25-client-tb", "s25-airhub-tb", "s25-airhub-wifi", "airhub")))
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in c.iterdir()}
    hosts = {"airhub": {"thunderbolt": "s25-airhub-tb", "wifi": "s25-airhub-wifi"},
             "alphapro": {"thunderbolt": "s25-alpha-tb", "wifi": "s25-alpha-wifi"},
             "airclient": {"thunderbolt": "s25-client-tb"}}
    cfg = make(fleet, tmp_path, home, hosts=hosts, ssh_config="~/.config/ops-centre/collector-ssh_config",
               sshush_dir=str(tmp_path / "no-sshush"))
    col = Collector(cfg, notifier=RecordingNotifier())
    col.cycle()
    col.transport.close()  # type: ignore[attr-defined]
    plan = col.transport.ssh.plan  # type: ignore[attr-defined]
    assert plan.mode == "collector-ssh_config" and plan.config == c / "collector-ssh_config"
    assert plan.trust.source == {"alphapro": "collector-known_hosts", "airclient": "collector-known_hosts"}
    by = {h["id"]: h for h in json.loads((Path(cfg.state_dir) / "fleet.json").read_text())["hosts"]}
    assert by["alphapro"]["state"] == "ok" and by["alphapro"]["endpoint"] == "wifi"
    assert by["airclient"]["state"] == "ok" and by["airclient"]["endpoint"] == "thunderbolt"
    assert by["airhub"]["state"] == "ok" and by["airhub"]["endpoint"] == "local"
    assert read_known_hosts(plan.known_hosts) == {"ops-alphapro": {(t, b)}, "ops-airclient": {(t, b)}}
    assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in c.iterdir()} == before  # read-only
    assert not (tmp_path / "POISON-RAN").exists()


@pytest.mark.parametrize("extra,why", [
    ('Match exec "/usr/bin/touch {marker}"\n', "match is not allowed"),
    ("Host *\n  ProxyCommand /usr/bin/touch {marker}\n", "proxycommand is not allowed"),
    ("Include ~/.ssh/config\n", "include is not allowed"),
    ('Host *\n  IdentityFile "{general}"\n', "offers a key other than ops-read"),
    ("Host *\n  IdentityAgent ~/agent.sock\n", "identityagent is not allowed"),
])
def test_unsafe_or_foreign_collector_config_is_replaced(fleet: s25fleet.S25Fleet, tmp_path: Path,
                                                         monkeypatch: pytest.MonkeyPatch, extra: str, why: str) -> None:
    home = poisoned_home(tmp_path, fleet)
    monkeypatch.setenv("HOME", str(home))
    marker = tmp_path / "CONFIG-RAN"
    cf = tmp_path / "collector-ssh_config"
    cf.write_text(f'Host *\n  IdentityFile "{fleet.keys["ops-read"]}"\n'
                  + extra.format(marker=marker, general=fleet.keys["general"]))
    assert why in config_problems(cf.read_text(), str(fleet.keys["ops-read"]))
    hosts = {"alphapro": {"wifi": "127.0.0.1", "wifi_port": fleet.ports["good"]}}
    cfg = make(fleet, tmp_path, home, hosts=hosts, ssh_config=str(cf))
    col = Collector(cfg, notifier=RecordingNotifier())
    col.cycle()
    col.transport.close()  # type: ignore[attr-defined]
    plan = col.transport.ssh.plan  # type: ignore[attr-defined]
    assert plan.mode == "generated" and any(why in n for n in plan.notes)
    by = {h["id"]: h for h in json.loads((Path(cfg.state_dir) / "fleet.json").read_text())["hosts"]}
    assert by["alphapro"]["state"] == "ok"
    assert not marker.exists()


def test_trust_conflict_and_failure_labels(tmp_path: Path) -> None:
    kh = {"ops-a": {("ssh-ed25519", "AAAA1")}, "[h]:2022": {("ssh-ed25519", "AAAA2")}, "h2": {("ssh-rsa", "AAAA3")}}
    t = build_trust({"a": [["[h]:2022", "h"]], "b": [["h2"]], "c": [["nobody"]]}, tmp_path / "k" / "known_hosts",
                    [("x", kh)])
    assert t.status == {"a": "conflict", "b": "pinned", "c": "missing"}
    assert t.problem("a") == "conflicting pinned host keys" and t.problem("b") is None
    assert read_known_hosts(t.path) == {"ops-b": {("ssh-rsa", "AAAA3")}}
    assert oct(t.path.stat().st_mode & 0o777) == "0o600"
    assert classify_failure(b"Host key verification failed.") == "hostkey"
    assert classify_failure(b"No ED25519 host key is known for ops-x and you have requested strict checking.") == "hostkey"
    assert classify_failure(b"u@x: Permission denied (publickey).") == "auth"
    assert classify_failure(b"ssh: Could not resolve hostname x: nodename nor servname provided") == "dns"
    assert classify_failure(b"ssh: connect to host x port 22: Connection refused") == "unreachable"
    assert connection_failure(b"[invalid usage]: no process id or name or memgraph specified\nUsage: sample <pid>") is None


def test_connection_alert_replaces_silent_and_clears(tmp_path: Path) -> None:
    b = AlertBook()
    for i in range(3):
        b.connection("m", "key-refused", "thunderbolt: key not accepted", 1000.0 + i)
        b.machine("m", None, i + 1, 1000.0 + i)
    assert set(b.active) == {"conn:m"} and b.active["conn:m"].text == "m: ops-read key not installed there (SSHush \u203a Install on host)"
    b.connection("m", "hostkey-untrusted", "", 1010.0)
    assert b.active["conn:m"].rule == "hostkey-untrusted" and b.active["conn:m"].level == "red"
    b.connection("m", "ok", "", 1020.0)
    assert "conn:m" not in b.active


def test_cli_run_logs_to_library_logs_by_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from ops_collector import cli

    cfgf = tmp_path / "collector.toml"
    cfgf.write_text(f'hostmap = "{tmp_path / "hm.json"}"\nstate_dir = "{tmp_path / "st"}"\nnotify = false\n')
    seen: dict[str, Any] = {}

    class Fake:
        def __init__(self, cfg: Any, notifier: Any) -> None:
            seen["log_file"] = cfg.log_file

        def run(self, cycles: int = 0) -> None:
            seen["cycles"] = cycles

    import ops_collector.collector as col

    monkeypatch.setattr(col, "Collector", Fake)
    assert cli.main(["--config", str(cfgf), "run", "--once"]) == 0
    assert seen == {"log_file": "~/Library/Logs/ops-centre/collector.log", "cycles": 1}
    cfgf.write_text(cfgf.read_text() + 'log_file = ""\n')
    assert cli.main(["--config", str(cfgf), "run", "--once"]) == 0 and seen["log_file"] == ""


def test_penalty_close_after_refusal_keeps_the_real_cause(tmp_path: Path) -> None:
    from ops_collector.transport import Reply

    seq = [Reply("auth", endpoint="thunderbolt", detail="thunderbolt: key not accepted"),
           Reply("unreachable", endpoint="thunderbolt",
                 detail="thunderbolt: unreachable (the Mac closed the connection)"),
           Reply("unreachable", endpoint="thunderbolt", detail="thunderbolt: unreachable")]

    class T:
        def call(self, machine: Any, command: str) -> Reply:
            return seq[0] if machine["name"] == "alphapro" else Reply("ok", b"{}", "local")

    cfg = CollectorConfig(hostmap=hostmap(tmp_path / "hm.json"), state_dir=str(tmp_path / "st"), notify=False)
    col = Collector(cfg, transport=T())
    m = next(x for x in col.machines if x["name"] == "alphapro")
    states = []
    for i in range(3):
        col.poll_machine(m, 1000.0 + i)
        states.append((col.hosts["alphapro"]["state"], col.hosts["alphapro"]["reason"]))
        seq.pop(0)
    assert states == [("key-refused", "thunderbolt: key not accepted"),
                      ("key-refused", "thunderbolt: key not accepted [repeat attempts paused by sshd]"),
                      ("unreachable", "thunderbolt: unreachable")]
