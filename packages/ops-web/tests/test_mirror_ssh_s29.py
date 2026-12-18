"""0.13.2: the mirror reads AirHub's cache over ssh (never the Mac's own 127.0.0.1:8090), with honest reasons."""

from __future__ import annotations

import argparse
import json
import subprocess
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from ops_web import mirror, render
from ops_web.cli import apply_live_config
from ops_web.mirror import Mirror, MirrorError, SshSource, check_ssh, export_cache, export_main
from ops_web.state import StateReader

SPEC = {"user": "someone", "identity": "~/k/id", "known_hosts": "~/k/kh", "lan": "airhub.local",
        "alias": "ops-mirror-airhub"}
EXPORT = {"schema": "ops-cache-export/1", "exported_at": "2026-12-02T21:00:00Z",
          "files": {"fleet.json": {"updated_at": "2026-12-02T21:00:00Z", "hosts": []}}}


class Runner:
    """A stand-in for subprocess.run: ``plan`` maps a host to a result; records every argv."""

    def __init__(self, plan: dict[str, Any], arp: str = "") -> None:
        self.plan, self.arp, self.calls = plan, arp, []

    def __call__(self, argv: list[str], **kw: Any) -> Any:
        self.calls.append(argv)
        if argv[0].endswith("arp"):
            return SimpleNamespace(stdout=self.arp, returncode=0)
        host = argv[-2]
        r = self.plan.get(host, (255, b"", b"ssh: connect to host x port 22: Operation timed out"))
        if isinstance(r, Exception):
            raise r
        return SimpleNamespace(returncode=r[0], stdout=r[1], stderr=r[2])


def good() -> tuple[int, bytes, bytes]:
    return 0, json.dumps(EXPORT).encode(), b""


def write_hostmap(dest: Path, tb: str | None) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "hostmap.json").write_text(json.dumps({"machines": [{"name": "airhub", "thunderbolt_address": tb}]}))


def test_check_ssh_accepts_a_good_spec_and_refuses_the_rest() -> None:
    assert check_ssh(dict(SPEC))["name"] == "airhub"
    assert check_ssh({**SPEC, "port": 22871})["port"] == 22871
    for bad in ({**SPEC, "lan": "a b"}, {**SPEC, "user": "x;rm"}, {**SPEC, "alias": "airhub"}, {**SPEC, "extra": 1},
                {**SPEC, "port": 0}, {**SPEC, "identity": 'a"b'}, {**SPEC, "port": True}, "nope"):
        with pytest.raises(ValueError):
            check_ssh(bad)


def test_candidates_thunderbolt_from_the_host_map_first_then_the_lan_name(tmp_path: Path) -> None:
    write_hostmap(tmp_path, "169.254.77.1")
    src = SshSource(SPEC, tmp_path, Runner({}))
    assert src.candidates() == [("thunderbolt", "169.254.77.1"), ("lan", "airhub.local")]


def test_candidates_discover_the_bridge_when_the_host_map_has_no_address(tmp_path: Path) -> None:
    arp = "? (169.254.77.9) at aa:bb on bridge0 ifscope\n? (192.168.5.5) at cc:dd on en0\n"
    src = SshSource(SPEC, tmp_path, Runner({}, arp))
    assert src.candidates() == [("thunderbolt", "169.254.77.9"), ("lan", "airhub.local")]  # only link-local on bridge0


def test_argv_is_strict_and_runs_the_one_export_command(tmp_path: Path) -> None:
    argv = SshSource(SPEC, tmp_path, Runner({})).argv("airhub.local")
    joined = " ".join(argv)
    assert argv[-2:] == ["airhub.local", "ops-cache-export"] and "-l someone" in joined
    for must in ("StrictHostKeyChecking=yes", "HostKeyAlias=ops-mirror-airhub", "IdentitiesOnly=yes", "BatchMode=yes",
                 "IdentityAgent=none", "ClearAllForwardings=yes", "GlobalKnownHostsFile=/dev/null"):
        assert must in joined


def test_fetch_falls_back_to_the_lan_name_then_prefers_what_worked(tmp_path: Path) -> None:
    write_hostmap(tmp_path, "169.254.77.1")
    run = Runner({"airhub.local": good()})
    src = SshSource(SPEC, tmp_path, run)
    assert json.loads(src.fetch())["schema"] == "ops-cache-export/1" and src.last_via == "lan"
    run.calls.clear()
    src.fetch()
    assert run.calls[0][-2] == "airhub.local" and len(run.calls) == 1  # the path that worked is tried first


def test_fetch_names_the_reason_without_an_address(tmp_path: Path) -> None:
    write_hostmap(tmp_path, "169.254.77.1")
    denied = (255, b"", b"someone@169.254.77.1: Permission denied (publickey).")
    with pytest.raises(MirrorError, match="key not accepted") as e1:
        SshSource(SPEC, tmp_path, Runner({"169.254.77.1": denied, "airhub.local": denied})).fetch()
    assert "169.254" not in str(e1.value)
    hk = (255, b"", b"Host key verification failed.")
    with pytest.raises(MirrorError, match="host key not trusted"):
        SshSource(SPEC, tmp_path, Runner({"169.254.77.1": hk, "airhub.local": hk})).fetch()
    with pytest.raises(MirrorError):
        SshSource(SPEC, tmp_path, Runner({})).fetch()
    with pytest.raises(MirrorError, match="did not run the export"):
        SshSource(SPEC, tmp_path, Runner({"airhub.local": (0, b"Last login: x", b"")})).fetch()
    with pytest.raises(MirrorError, match="no answer in time"):
        SshSource(SPEC, tmp_path, Runner({"airhub.local": subprocess.TimeoutExpired("ssh", 1)})).fetch()


def test_mirror_over_ssh_never_touches_its_own_loopback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """AlphaPro must never read its own 127.0.0.1:8090 (the 0.13.1 design error)."""

    def boom(*a: Any, **k: Any) -> Any:
        raise AssertionError("the ssh mirror opened an HTTP connection")

    monkeypatch.setattr(urllib.request, "build_opener", boom)
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    dest = tmp_path / "m"
    write_hostmap(dest, "169.254.77.1")
    m = Mirror("ssh", dest, ssh=SshSource(SPEC, dest, Runner({"169.254.77.1": good()})))
    assert m.fetch_once() is True
    note = json.loads((dest / "mirror.json").read_text())
    assert note["source"] == "ssh" and note["via"] == "thunderbolt" and note["ok"] is True
    assert "169.254" not in (dest / "mirror.json").read_text() and "8090" not in (dest / "mirror.json").read_text()
    assert (dest / "fleet.json").is_file()


def test_a_failed_ssh_fetch_is_honest_in_mirror_json_and_on_the_page(tmp_path: Path) -> None:
    dest = tmp_path / "m"
    m = Mirror("ssh", dest, ssh=SshSource(SPEC, dest, Runner({})))
    assert m.fetch_once() is False
    note = json.loads((dest / "mirror.json").read_text())
    assert note["ok"] is False and note["error"] and note["via"] is None
    reader = StateReader(dest, None, 90.0)
    assert "AirHub did not answer over ssh" in reader._mirror_note()


def test_export_round_trip_through_the_forced_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    state = tmp_path / "state"
    state.mkdir()
    (state / "fleet.json").write_text(json.dumps({"updated_at": "2026-12-02T21:00:00Z", "hosts": []}))
    (state / "keys.json").write_text("not json")
    hm = tmp_path / "hm.json"
    hm.write_text(json.dumps({"machines": []}))
    live = tmp_path / "live.json"
    live.write_text(json.dumps({"schema": "ops-web-live/1", "state_dir": str(state), "hostmap": str(hm)}))
    assert export_main(["--live", str(live)]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["schema"] == "ops-cache-export/1" and set(doc["files"]) == {"fleet.json", "hostmap.json"}
    assert doc["files"] == export_cache(state, hm)["files"]
    assert export_main([]) == 2 and export_main(["--live", str(tmp_path / "missing.json")]) == 1


def live_ns(tmp_path: Path, extra: dict[str, Any]) -> argparse.Namespace:
    p = tmp_path / "live.json"
    p.write_text(json.dumps({"schema": "ops-web-live/1", **extra}))
    return argparse.Namespace(live_config=str(p), mirror_source=None)


def test_live_config_takes_mirror_ssh_and_refuses_both_sources(tmp_path: Path) -> None:
    ns = live_ns(tmp_path, {"mirror_ssh": SPEC})
    apply_live_config(ns)
    assert ns.mirror_ssh["lan"] == "airhub.local"
    with pytest.raises(SystemExit, match="not both"):
        apply_live_config(live_ns(tmp_path, {"mirror_ssh": SPEC, "mirror_source": "http://127.0.0.1:8090"}))
    with pytest.raises(SystemExit, match="mirror_ssh"):
        apply_live_config(live_ns(tmp_path, {"mirror_ssh": {**SPEC, "lan": "bad host"}}))


def test_uptime_span_is_absent_without_an_uptime() -> None:
    assert render.uptime_span("\u2014") == "" and render.uptime_span("") == ""
    assert render.uptime_span("4d 2h") == '<span class="uptime">4d 2h</span>'


def test_css_keeps_the_name_and_the_path_row_whole() -> None:
    css = (Path(mirror.__file__).parent / "static" / "ops.css").read_text()
    tail = css[css.index("0.13.2"):]
    assert ".pathrow, .pth { flex-wrap: nowrap; }" in tail and "overflow-wrap: anywhere" in tail
    assert ".chip { white-space: nowrap; }" in tail
