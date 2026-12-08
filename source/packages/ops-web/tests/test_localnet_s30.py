"""0.13.3: macOS Local Network privacy.

On AirClient the mirror failed under launchd while a Terminal reached AirHub with the same key: every address answered
``No route to host`` (EHOSTUNREACH). That is the Local Network setting for the background program. These tests simulate
that answer (no real network) and check the honest label, the page text and that nothing leaks an address.
"""

from __future__ import annotations

import json
import re
import stat
import subprocess
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from webhelpers import LIVE_NOW, build_state, start

from ops_web import mirror
from ops_web.mirror import Mirror, MirrorError, SshSource, under_launchd
from ops_web.server import app_for
from ops_web.state import LOCAL_NETWORK, LOCAL_NETWORK_HELP, StateReader

SPEC = {"user": "someone", "identity": "~/k/id", "known_hosts": "~/k/kh", "lan": "airhub.local",
        "alias": "ops-mirror-airhub"}
NOROUTE = (255, b"", b"ssh: connect to host airhub.local port 22: No route to host\r\n")
TIMEOUT = (255, b"", b"ssh: connect to host 169.254.77.1 port 22: Operation timed out")
DENIED = (255, b"", b"someone@airhub.local: Permission denied (publickey).")


class Runner:
    def __init__(self, plan: dict[str, Any], arp: str = "") -> None:
        self.plan, self.arp, self.calls = plan, arp, []

    def __call__(self, argv: list[str], **kw: Any) -> Any:
        self.calls.append(argv)
        if argv[0].endswith("arp"):
            return SimpleNamespace(stdout=self.arp, returncode=0)
        r = self.plan.get(argv[-2], NOROUTE)
        if isinstance(r, Exception):
            raise r
        return SimpleNamespace(returncode=r[0], stdout=r[1], stderr=r[2])


def launchd_src(dest: Path, plan: dict[str, Any], arp: str = "", on: bool = True) -> SshSource:
    return SshSource(SPEC, dest, Runner(plan, arp), launchd=lambda: on)


def hostmap(dest: Path, tb: str | None) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "hostmap.json").write_text(json.dumps({"machines": [{"name": "airhub", "thunderbolt_address": tb}]}))


# ---- under launchd or not ---------------------------------------------------------------------------------------
def test_under_launchd_reads_the_job_label_not_a_terminal() -> None:
    assert under_launchd({"XPC_SERVICE_NAME": "net.secondbrain.ops-web"}) is True
    for env in ({}, {"XPC_SERVICE_NAME": ""}, {"XPC_SERVICE_NAME": "0"},
                {"XPC_SERVICE_NAME": "application.com.apple.Terminal.1234.5678"}):
        assert under_launchd(env) is False


def test_the_default_check_follows_the_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    src = SshSource(SPEC, tmp_path, Runner({}))
    monkeypatch.setenv("XPC_SERVICE_NAME", "net.secondbrain.ops-web")
    with pytest.raises(MirrorError) as launchd:
        src.fetch()
    monkeypatch.setenv("XPC_SERVICE_NAME", "0")
    with pytest.raises(MirrorError) as terminal:
        src.fetch()
    assert str(launchd.value) == LOCAL_NETWORK and str(terminal.value) == "unreachable"


# ---- EHOSTUNREACH under launchd ---------------------------------------------------------------------------------
def test_every_path_no_route_under_launchd_is_local_network_blocked(tmp_path: Path) -> None:
    """David's AirClient: five addresses behind airhub.local, every one EHOSTUNREACH, one ssh run on the name."""
    with pytest.raises(MirrorError) as e:
        launchd_src(tmp_path, {}).fetch()
    assert str(e.value) == "local-network-blocked"


def test_the_same_failure_outside_launchd_stays_unreachable(tmp_path: Path) -> None:
    with pytest.raises(MirrorError) as e:
        launchd_src(tmp_path, {}, on=False).fetch()
    assert str(e.value) == "unreachable"


def test_thunderbolt_and_lan_both_no_route_under_launchd(tmp_path: Path) -> None:
    hostmap(tmp_path, "169.254.77.1")
    run = Runner({})
    with pytest.raises(MirrorError, match="local-network-blocked") as e:
        SshSource(SPEC, tmp_path, run, launchd=lambda: True).fetch()
    assert len([c for c in run.calls if c[0].endswith("ssh")]) == 2
    assert "169.254" not in str(e.value)


def test_a_timeout_before_the_no_route_still_counts_but_a_timeout_last_does_not(tmp_path: Path) -> None:
    hostmap(tmp_path, "169.254.77.1")
    with pytest.raises(MirrorError, match="local-network-blocked"):
        launchd_src(tmp_path, {"169.254.77.1": TIMEOUT}).fetch()
    with pytest.raises(MirrorError, match="unreachable"):
        launchd_src(tmp_path, {"169.254.77.1": NOROUTE, "airhub.local": TIMEOUT}).fetch()
    with pytest.raises(MirrorError, match="no answer in time"):
        launchd_src(tmp_path, {"airhub.local": subprocess.TimeoutExpired("ssh", 1)}).fetch()


def test_worse_reasons_still_win_over_the_local_network_label(tmp_path: Path) -> None:
    hostmap(tmp_path, "169.254.77.1")
    with pytest.raises(MirrorError, match="key not accepted"):
        launchd_src(tmp_path, {"169.254.77.1": NOROUTE, "airhub.local": DENIED}).fetch()
    hk = (255, b"", b"Host key verification failed.")
    with pytest.raises(MirrorError, match="host key not trusted"):
        launchd_src(tmp_path, {"169.254.77.1": NOROUTE, "airhub.local": hk}).fetch()
    other = (255, b"", b"ssh: Could not resolve hostname airhub.local: nodename nor servname provided")
    with pytest.raises(MirrorError, match="name does not resolve"):
        launchd_src(tmp_path, {"airhub.local": other}).fetch()


def test_a_path_that_works_is_not_blocked(tmp_path: Path) -> None:
    ok = (0, json.dumps({"schema": "ops-cache-export/1", "files": {}}).encode(), b"")
    src = launchd_src(tmp_path, {"airhub.local": ok})
    assert json.loads(src.fetch())["schema"] == "ops-cache-export/1" and src.last_via == "lan"


def test_a_str_stderr_is_read_too(tmp_path: Path) -> None:
    text = (255, b"", "ssh: connect to host x port 22: No route to host")  # type: ignore[arg-type]
    with pytest.raises(MirrorError, match="local-network-blocked"):
        launchd_src(tmp_path, {"airhub.local": text}).fetch()


def test_a_real_subprocess_with_the_ssh_answer_under_a_launchd_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """No stub runner: a fake ssh program answers exactly what macOS answers a blocked job; XPC_SERVICE_NAME says launchd."""
    fake = tmp_path / "ssh"
    fake.write_text("#!/bin/sh\necho 'ssh: connect to host airhub.local port 22: No route to host' >&2\nexit 255\n")
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setattr(mirror, "SSH", str(fake))
    monkeypatch.setattr(mirror, "ARP", str(fake))
    monkeypatch.setenv("XPC_SERVICE_NAME", "net.secondbrain.ops-web")
    dest = tmp_path / "m"
    m = Mirror("ssh", dest, ssh=SshSource(SPEC, dest))
    assert m.fetch_once() is False
    note = json.loads((dest / "mirror.json").read_text())
    assert note["ok"] is False and note["error"] == "local-network-blocked" and note["via"] is None
    assert "169.254" not in json.dumps(note) and "airhub" not in json.dumps(note)


# ---- mirror.json, the page, the offline view ---------------------------------------------------------------------
def blocked_dest(tmp_path: Path, with_cache: bool) -> Path:
    dest = tmp_path / "m"
    if with_cache:
        (tmp_path / "src").mkdir()
        state, _ = build_state(tmp_path / "src")
        dest.mkdir(parents=True)
        for name in ("fleet.json", "health.json", "alerts.json"):
            (dest / name).write_text((state / name).read_text())
    m = Mirror("ssh", dest, ssh=launchd_src(dest, {}))
    assert m.fetch_once() is False
    return dest


def test_mirror_json_records_the_code_and_the_reader_flags_it(tmp_path: Path) -> None:
    dest = blocked_dest(tmp_path, False)
    note = json.loads((dest / "mirror.json").read_text())
    assert note["error"] == LOCAL_NETWORK and note["source"] == "ssh" and note["ok"] is False
    snap = StateReader(dest, None).read(LIVE_NOW)
    assert snap.status == "offline" and snap.mirror_blocked is True
    assert "mirror" not in snap.reason and "169.254" not in snap.reason  # 0.14.3: the banner title says it (no mirror note)


def banner_of(dest: Path, now: Any) -> dict[str, str] | None:
    b: dict[str, str] | None = app_for(dest, None, clock=lambda: now).view()["banner"]
    return b


def test_the_page_says_what_to_switch_on_when_offline(tmp_path: Path) -> None:
    dest = blocked_dest(tmp_path, False)
    b = banner_of(dest, LIVE_NOW)
    assert b is not None and b["kind"] == "offline" and b["title"] == "Local Network is off for ops-web"
    assert "System Settings > Privacy & Security > Local Network" in b["text"] and "Ops Web" in b["text"]
    srv, c = start(dest, None)
    try:
        html = c.get("/")
        doc = json.loads(c.get("/api/state"))
    finally:
        srv.shutdown()
    assert "Local Network is off for ops-web" in html and "Privacy &amp; Security &gt; Local Network" in html
    assert doc["banner"]["title"] == "Local Network is off for ops-web" and doc["status"] == "offline"
    assert "169.254" not in html and "169.254" not in json.dumps(doc)


def test_the_page_says_it_when_stale_too_and_keeps_the_last_known_values(tmp_path: Path) -> None:
    dest = blocked_dest(tmp_path, True)
    later = LIVE_NOW + timedelta(seconds=7200)
    snap = StateReader(dest, None).read(later)
    assert snap.status == "stale" and snap.mirror_blocked is True and snap.hosts
    b = banner_of(dest, later)
    assert b is not None and b["kind"] == "stale" and "Local Network" in b["text"]
    assert "showing last-known values" in b["text"]


def test_a_live_page_shows_no_banner_even_if_a_blocked_note_is_left_over(tmp_path: Path) -> None:
    dest = blocked_dest(tmp_path, True)
    snap = StateReader(dest, None).read(LIVE_NOW)
    assert snap.status == "live" and snap.mirror_blocked is False
    assert banner_of(dest, LIVE_NOW) is None


def test_other_mirror_errors_keep_the_old_collector_banner(tmp_path: Path) -> None:
    dest = tmp_path / "m"
    m = Mirror("ssh", dest, ssh=launchd_src(dest, {}, on=False))
    assert m.fetch_once() is False
    snap = StateReader(dest, None).read(LIVE_NOW)
    assert snap.mirror_blocked is False
    b = banner_of(dest, LIVE_NOW)
    assert b is not None and b["title"] == "Collector offline"
    assert "mirror" not in snap.reason and "did not answer" not in snap.reason  # 0.14.3


def test_the_help_names_the_setting_and_no_address() -> None:
    for must in ("System Settings", "Privacy & Security", "Local Network", "restart ops-web"):
        assert must in LOCAL_NETWORK_HELP
    assert not re.search(r"[0-9]+[.][0-9]+[.][0-9]+[.][0-9]+", LOCAL_NETWORK_HELP)
    assert "/Users" not in LOCAL_NETWORK_HELP
