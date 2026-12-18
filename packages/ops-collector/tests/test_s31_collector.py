"""Ops Centre 0.14.0 (ops-collector 0.13.8): defects 1, 3, 4, 5 and 9 on the collector side.

The BotMachine replies are real: ``fixtures/s31/botmachine-*.json`` were captured from BotMachine's installed
ops-agent 0.11.3 through its forced command (``ops-agent read-only`` with SSH_ORIGINAL_COMMAND), Dec 5 2026. The ssh
tests use the real /usr/bin/ssh, /usr/sbin/sshd and /usr/bin/ssh-keyscan against scratch sshd members on 127.0.0.1
(tools/s25fleet.py) with the real ops-agent behind the same forced command as BotMachine's ops-read line.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from ops_collector import cli, hostpin
from ops_collector.alerts import AlertBook
from ops_collector.collector import STICKY_S, Collector
from ops_collector.config import CollectorConfig
from ops_collector.fleetsrc import load_fleet
from ops_collector.tiles_extra import dirlume_index_age
from ops_collector.transport import Reply

FIX = Path(__file__).resolve().parent / "fixtures" / "s31"
TOOLS = Path(__file__).resolve().parents[3] / "tools"
sys.path.insert(0, str(TOOLS))
import s25fleet  # noqa: E402

VENV_BIN = Path(sys.executable).parent


def real(name: str) -> bytes:
    return (FIX / name).read_bytes()


def hostmap(path: Path, link_bm: str = "unknown") -> str:
    ms = [{"name": n, "display_name": d, "model": None, "lan_address": None, "local_name": None,
           "thunderbolt_address": None, "link": lk, "ssh_alias": None, "status": st}
          for n, d, lk, st in (("airhub", "AirHub", "thunderbolt", "active"),
                               ("alphapro", "AlphaPro", "thunderbolt", "active"),
                               ("botmachine", "BotMachine", link_bm, "active"))]
    path.write_text(json.dumps({"schema": "ops-hostmap/1", "machines": ms}))
    return str(path)


class Replay:
    """Answers each Mac's command with a reply from a table (BotMachine's are the real captured ones)."""

    def __init__(self, table: dict[tuple[str, str], Reply]) -> None:
        self.table = table
        self.calls: list[tuple[str, str]] = []

    def call(self, machine: Any, command: str) -> Reply:
        self.calls.append((machine["name"], command))
        return self.table.get((machine["name"], command.split()[0]), Reply("unreachable", detail="wifi: unreachable"))


def bm_ok() -> dict[tuple[str, str], Reply]:
    return {("botmachine", "sample"): Reply("ok", real("botmachine-sample.json"), "wifi"),
            ("botmachine", "health"): Reply("ok", real("botmachine-health.json"), "wifi"),
            ("botmachine", "models"): Reply("ok", real("botmachine-models.json"), "wifi")}


# ---- defect 1: the collector's path to BotMachine ------------------------------------------------------------------
def test_botmachine_is_read_as_its_ops_read_account(tmp_path: Path) -> None:
    hm = hostmap(tmp_path / "hm.json")
    rf = tmp_path / "real-fleet.toml"
    rf.write_text('schema = "ops-real-fleet/1"\nthis = "airhub"\nread_identity = "/x/ops-read"\n\n'
                  '[hosts.alphapro]\nuser = "david"\nwifi = "alphapro.example"\n')
    src = load_fleet(hm, str(rf), True)
    bm = next(m for m in src.machines if m["name"] == "botmachine")
    assert bm["user"] == "grokbot" and bm["lan_address"] == "botmachine.local" and not src.notes
    alpha = next(m for m in src.machines if m["name"] == "alphapro")
    assert alpha["user"] == "david"
    rf.write_text(rf.read_text() + '\n[hosts.botmachine]\nuser = "david"\nwifi = "bm.example"\n')
    src = load_fleet(hm, str(rf), True)
    bm = next(m for m in src.machines if m["name"] == "botmachine")
    assert bm["user"] == "grokbot" and bm["lan_address"] == "bm.example"
    assert src.notes == ["botmachine: read with its ops-read account (real-fleet.toml named another user)"]
    assert all("david" not in n and "example" not in n for n in src.notes)


def seed_stale(state: Path) -> None:
    """The cache David has: BotMachine on key-refused since Dec 3, 7:31 PM ET, plus an alert of a Mac long gone."""
    state.mkdir(parents=True)
    stale = "2026-12-04T00:31:00Z"
    (state / "alerts.json").write_text(json.dumps({"updated_at": stale, "alerts": [
        {"key": "conn:botmachine", "level": "warn", "rule": "key-refused", "host": "botmachine",
         "text": "botmachine: ops-read key not installed there (SSHush \u203a Install on host)", "first_seen": stale,
         "last_seen": stale, "first_seen_et": "Dec 3, 7:31 PM ET", "acked": False},
        {"key": "silent:oldmac", "level": "warn", "rule": "silent", "host": "oldmac", "text": "oldmac silent",
         "first_seen": stale, "last_seen": stale, "first_seen_et": "Dec 3, 7:31 PM ET", "acked": False}]}))
    (state / "fleet.json").write_text(json.dumps({"schema": "ops-fleet/0", "hosts": [
        {"id": "botmachine", "state": "key-refused", "endpoint": "wifi", "failures": 40,
         "reason": "wifi: key not accepted", "sample": None}]}))


def test_stale_key_alert_clears_after_a_fresh_success(tmp_path: Path) -> None:
    state = tmp_path / "st"
    seed_stale(state)
    cfg = CollectorConfig(hostmap=hostmap(tmp_path / "hm.json"), state_dir=str(state), notify=False)
    tr = Replay(bm_ok())
    col = Collector(cfg, transport=tr)
    assert "silent:oldmac" not in col.book.active  # dropped at start: not in the fleet
    assert "conn:botmachine" in col.book.active  # kept until a fresh check says otherwise
    col.cycle(1_796_000_000.0)
    alerts = json.loads((state / "alerts.json").read_text())["alerts"]
    fleet = {h["id"]: h for h in json.loads((state / "fleet.json").read_text())["hosts"]}
    assert not [a for a in alerts if a["host"] == "botmachine"], alerts
    bm = fleet["botmachine"]
    assert bm["state"] == "ok" and bm["failures"] == 0 and bm["endpoint"] == "wifi"
    s = bm["sample"]
    assert s["host"] == "botmachine" and s["swap_used_mb"] == 0.0 and s["ram"]["total_mb"] > 0 and \
        isinstance(s["cpu_pct"], (int, float))


def test_old_refusal_does_not_pin_the_state(tmp_path: Path) -> None:
    """0.13.7 kept "Key not installed" forever once sshd's penalty close followed a refusal. 0.13.8 keeps it for
    10 minutes after the last real refusal; an old cache entry (no refusal time) shows the honest state."""
    state = tmp_path / "st"
    seed_stale(state)
    closed = Reply("unreachable", endpoint="wifi", detail="wifi: unreachable (the Mac closed the connection)")
    cfg = CollectorConfig(hostmap=hostmap(tmp_path / "hm.json"), state_dir=str(state), notify=False)
    col = Collector(cfg, transport=Replay({("botmachine", "sample"): closed}))
    m = next(x for x in col.machines if x["name"] == "botmachine")
    col.poll_machine(m, 1_796_000_000.0)
    assert col.hosts["botmachine"]["state"] == "unreachable"


def test_sticky_refusal_expires_after_ten_minutes(tmp_path: Path) -> None:
    seq = [Reply("auth", endpoint="wifi", detail="wifi: key not accepted")]
    closed = Reply("unreachable", endpoint="wifi", detail="wifi: unreachable (the Mac closed the connection)")

    class T:
        def call(self, machine: Any, command: str) -> Reply:
            return seq[0]

    cfg = CollectorConfig(hostmap=hostmap(tmp_path / "hm.json"), state_dir=str(tmp_path / "st"), notify=False)
    col = Collector(cfg, transport=T())
    m = next(x for x in col.machines if x["name"] == "alphapro")
    col.poll_machine(m, 1000.0)
    seq[0] = closed
    col.poll_machine(m, 1001.0)
    assert col.hosts["alphapro"]["state"] == "key-refused"
    col.poll_machine(m, 1000.0 + STICKY_S + 5)
    assert col.hosts["alphapro"]["state"] == "unreachable"


def test_botmachine_key_alert_points_to_the_ops_read_installer() -> None:
    b = AlertBook()
    b.connection("botmachine", "key-refused", "", 1.0)
    b.connection("alphapro", "key-refused", "", 1.0)
    assert "ops-read installer" in b.active["conn:botmachine"].text and "SSHush" in b.active["conn:botmachine"].text
    assert "never SSHush" in b.active["conn:botmachine"].text
    assert b.active["conn:alphapro"].text == "alphapro: ops-read key not installed there (SSHush \u203a Install on host)"


# ---- defects 4 and 5 -------------------------------------------------------------------------------------------------
def sample(host: str, tb: str = "up", swap: float = 0.0) -> dict[str, Any]:
    s: dict[str, Any] = json.loads(real("botmachine-sample.json"))
    s["host"] = host
    s["network"]["thunderbolt"]["link"] = tb
    s["swap_used_mb"] = swap
    return s


def test_link_alert_is_the_link_state_now() -> None:
    b = AlertBook()
    b.machine("alphapro", sample("alphapro", "up"), 0, 1.0)
    assert "link:alphapro" not in b.active
    b.machine("alphapro", sample("alphapro", "down"), 0, 2.0)
    assert b.active["link:alphapro"].text == "alphapro undocked (Thunderbolt link down)"
    b.machine("alphapro", sample("alphapro", "up"), 0, 3.0)
    assert "link:alphapro" not in b.active  # 0.13.7 kept "docked (down -> up)" for ever
    b.machine("botmachine", sample("botmachine", "down"), 0, 4.0, tb_host=False)
    assert "link:botmachine" not in b.active


def test_ethernet_hosts_are_never_undocked(tmp_path: Path) -> None:
    s = sample("botmachine", "down")
    table = dict(bm_ok())
    table[("botmachine", "sample")] = Reply("ok", json.dumps(s).encode(), "wifi")
    cfg = CollectorConfig(hostmap=hostmap(tmp_path / "hm.json"), state_dir=str(tmp_path / "st"), notify=False)
    col = Collector(cfg, transport=Replay(table))
    m = next(x for x in col.machines if x["name"] == "botmachine")
    col.poll_machine(m, 1_796_000_000.0)
    assert col.hosts["botmachine"]["state"] == "ok" and "link:botmachine" not in col.book.active


@pytest.mark.parametrize(("mb", "level", "text"), [
    (900.0, None, None),
    (1126.4, "warn", "alphapro swap 1.10 GB (amber from 1.00 GB)"),
    (4300.0, "red", "alphapro swap 4.20 GB (red from 4.00 GB)")])
def test_swap_alerts_use_the_one_threshold_source(mb: float, level: str | None, text: str | None) -> None:
    b = AlertBook()
    cfg = CollectorConfig()
    b.machine("alphapro", sample("alphapro", swap=mb), 0, 1.0, cfg.swap_warn_mb, cfg.swap_stop_mb)
    a = b.active.get("swap:alphapro")
    assert (a.level if a else None) == level and (a.text if a else None) == text


# ---- defect 9: Dirlume ----------------------------------------------------------------------------------------------
def test_dirlume_index_age_and_work_ssd(tmp_path: Path) -> None:
    cache = tmp_path / "dl"
    assert dirlume_index_age(1000.0, str(cache)) is None
    (cache / "indexes").mkdir(parents=True)
    (cache / "indexes" / "last-root.txt").write_text("/Volumes/Work\n")
    idx = cache / "indexes" / ("a" * 64 + ".sqlite")
    idx.write_bytes(b"")
    now = time.time()
    os.utime(idx, (now - 3600, now - 3600))
    assert 3590 <= (dirlume_index_age(now, str(cache)) or 0) <= 3610
    cfg = CollectorConfig(hostmap=hostmap(tmp_path / "hm.json"), state_dir=str(tmp_path / "st"), notify=False)
    col = Collector(cfg, transport=Replay({}))
    real_bm = json.loads(real("botmachine-sample.json"))
    col.hosts["botmachine"] = {"sample": real_bm}
    assert col.work_ssd("botmachine") == "not mounted"  # BotMachine's real reading: no Work volume
    mounted = dict(real_bm, volumes={"work": "mounted-writable", "models": "not-mounted"},
                   disks=[{"volume": "root", "free_gb": 757.9}, {"volume": "Work", "free_gb": 599.2}])
    col.hosts["airhub"] = {"sample": mounted}
    assert col.work_ssd("airhub") == "mounted \u00b7 599 GB free"


# ---- real ssh: Wi-Fi fallback on a timeout (3), check (1), host key pin (1) -----------------------------------------
@pytest.fixture(scope="module")
def fleet() -> Iterator[s25fleet.S25Fleet]:
    if not Path(s25fleet.SSHD).exists():
        pytest.skip("needs /usr/sbin/sshd")
    base = Path(tempfile.mkdtemp(prefix="s31-", dir=os.environ.get("TMPDIR") or "/tmp"))
    f = s25fleet.start(base / "f", str(VENV_BIN / "ops-agent"))
    s25fleet.route(f, {f.ports["good"]: "botmachine", f.ports["good2"]: "alphapro"})
    try:
        yield f
    finally:
        s25fleet.stop(f)
        shutil.rmtree(base, ignore_errors=True)


@pytest.fixture
def hang() -> Iterator[int]:
    """A port that accepts a connection and then says nothing (a Thunderbolt Bridge that stopped passing traffic)."""
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(8)
    held: list[socket.socket] = []
    stop = threading.Event()

    def run() -> None:
        srv.settimeout(0.2)
        while not stop.is_set():
            try:
                c, _ = srv.accept()
                held.append(c)
            except OSError:
                continue

    t = threading.Thread(target=run, daemon=True)
    t.start()
    try:
        yield int(srv.getsockname()[1])
    finally:
        stop.set()
        t.join(2)
        for c in held:
            c.close()
        srv.close()


def scratch_cfg(f: s25fleet.S25Fleet, tmp: Path, hosts: dict[str, dict[str, Any]], **kw: Any) -> CollectorConfig:
    lines = ['schema = "ops-real-fleet/1"', 'this = "airhub"', f'read_identity = "{f.keys["ops-read"]}"', ""]
    for name, h in hosts.items():
        lines.append(f"[hosts.{name}]")
        lines.append(f'user = "{f.me}"')
        lines += [f"{k} = {json.dumps(v)}" for k, v in h.items()] + [""]
    (tmp / "real-fleet.toml").write_text("\n".join(lines))
    store = s25fleet.sshush_store(tmp / "sshush", {m: f.keys["host_a"].with_suffix(".pub")
                                                   for m in ("alphapro", "botmachine")})
    return CollectorConfig(hostmap=hostmap(tmp / "hm.json"), real_fleet=str(tmp / "real-fleet.toml"),
                           state_dir=str(tmp / "st"), loopback_only=False, sshush_dir=str(store), notify=False,
                           log_file="", **kw)


def test_thunderbolt_timeout_falls_back_to_wifi(fleet: s25fleet.S25Fleet, hang: int, tmp_path: Path,
                                                monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    lo = "127.0.0.1"
    cfg = scratch_cfg(fleet, tmp_path, {"alphapro": {"thunderbolt": lo, "thunderbolt_port": hang, "wifi": lo,
                                                     "wifi_port": fleet.ports["good2"]}},
                      connect_timeout_s=20.0, command_timeout_s=6.0)
    col = Collector(cfg, transport=None)
    try:
        m = next(x for x in col.machines if x["name"] == "alphapro")
        col.poll_machine(m, time.time())
    finally:
        col.transport.close()  # type: ignore[attr-defined]
    h = col.hosts["alphapro"]
    assert h["state"] == "ok" and h["endpoint"] == "wifi", h  # 0.13.7 said Timeout here


def test_check_reaches_botmachine_as_grokbot_through_the_forced_command(fleet: s25fleet.S25Fleet, tmp_path: Path,
                                                                         monkeypatch: pytest.MonkeyPatch,
                                                                         capsys: pytest.CaptureFixture[str]) -> None:
    """``ops-collector check botmachine``: the same account (grokbot), key, strict options and pinned host key as
    the collector, through a forced ``ops-agent read-only`` like BotMachine's ops-read line."""
    if fleet.me != "grokbot":
        pytest.skip("BotMachine's ops-read account is grokbot: run on BotMachine as grokbot")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    cfg = scratch_cfg(fleet, tmp_path, {"alphapro": {"wifi": "127.0.0.1", "wifi_port": fleet.ports["good2"]}})
    rf = Path(cfg.real_fleet)
    rf.write_text(rf.read_text() + f'\n[hosts.botmachine]\nwifi = "127.0.0.1"\nwifi_port = {fleet.ports["good"]}\n')
    toml = tmp_path / "collector.toml"
    toml.write_text("\n".join(f'{k} = {json.dumps(getattr(cfg, k))}' for k in (
        "hostmap", "real_fleet", "state_dir", "sshush_dir", "notify", "log_file")) + "\nloopback_only = false\n")
    code = cli.main(["--config", str(toml), "check", "botmachine", "--real-fleet"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "BotMachine: host key " in out and "; account grokbot" in out and "ops-read key SHA256:" in out
    assert "BotMachine: ok via wifi (ops-agent answered health and sample; CPU, RAM, swap present)" in out
    assert "127.0.0.1" not in out and "ssh-ed25519" not in out
    assert not (tmp_path / "st").exists()  # the collector's own cache is not touched


def test_hostpin_pins_only_the_expected_key(fleet: s25fleet.S25Fleet, tmp_path: Path,
                                            capsys: pytest.CaptureFixture[str]) -> None:
    pub = fleet.keys["host_a"].with_suffix(".pub")
    fp = subprocess.run(["/usr/bin/ssh-keygen", "-lf", str(pub)], capture_output=True, text=True,
                        check=True).stdout.split()[1]
    other = subprocess.run(["/usr/bin/ssh-keygen", "-lf", str(fleet.keys["host_b"].with_suffix(".pub"))],
                           capture_output=True, text=True, check=True).stdout.split()[1]
    kh = tmp_path / "conf" / "collector-known_hosts"
    args = ["--mac", "botmachine", "--host", "127.0.0.1", "--port", str(fleet.ports["good"]), "--known-hosts", str(kh),
            "--backup-dir", str(tmp_path / "bk")]
    assert hostpin.main([*args, "--fingerprint", other]) == 5 and not kh.exists()
    assert hostpin.main([*args, "--fingerprint", fp]) == 0
    line = kh.read_text().strip()
    assert line.startswith("ops-botmachine ssh-ed25519 ") and hostpin.fingerprint(line.split()[2]) == fp
    assert (tmp_path / "bk" / "collector-known_hosts.created").exists()
    assert hostpin.main([*args, "--fingerprint", fp]) == 0 and kh.read_text().count("ops-botmachine") == 1
    out = capsys.readouterr().out
    assert "already pinned" in out and "AAAA" not in out and "127.0.0.1" not in out
    kh.write_text("ops-botmachine " + " ".join(s25fleet.blob(fleet.keys["host_b"].with_suffix(".pub"))) + "\n")
    assert hostpin.main([*args, "--fingerprint", fp]) == 3
