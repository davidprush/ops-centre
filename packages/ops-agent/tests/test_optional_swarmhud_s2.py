"""Unified Ops Centre Stage 2: optional SwarmHUD loopback HTTP health inside ops-agent health --json."""

from __future__ import annotations

import json
import socket
import stat
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from ops_agent import integrations
from ops_agent.config import load_config
from ops_agent.health import collect
from ops_core.health import build_health, health_errors

HOSTS = 'hosts = ["airhub", "alphapro", "airclient"]\n'
SIG = "0" * 64


def swarm_body(mode: str = "swarm", peers: int = 2, engine: str = "running", health: str | None = "HEALTHY",
               alive: list[str] | None = None, missing: list[str] | None = None, self_heal: str = "ready",
               live: bool = True) -> str:
    inner: dict = {"mode": mode, "peers": peers, "boot": "0123456789abcdef",
                   "node": {"host": "airhub", "remote_admin": "read", "log_sharing": False, "engine": engine,
                            "current_model": "m", "default_model": "m", "roles": "Owner", "fit": "not available",
                            "audit_len": 0, "audit_head": "00", "gpu_util_pct": 3.0, "active_requests": 0,
                            "active_flow": None}}
    if live:
        inner["live"] = {"mode": mode, "host": "airhub", "roles": "Owner", "self_heal": self_heal,
                         "missing_roles": missing or [], "health": health or "", "link": "ethernet",
                         "peers_alive": ["alphapro", "airclient"][:peers] if alive is None else alive,
                         "engine_port": 18430, "engine_up": engine == "running", "heals": 0, "last_event": "",
                         "hb_ms": 500, "dead_ms": 3000, "failback_ms": 10000}
    return json.dumps({"swarm_status": inner, "sig": SIG}, separators=(",", ":"))


class FakeSwarm:
    def __init__(self, body: str = "", code: int = 200, delay: float = 0.0, redirect: str | None = None) -> None:
        self.body, self.code, self.delay, self.redirect = body, code, delay, redirect
        self.hits = 0
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                outer.hits += 1
                if outer.delay:
                    time.sleep(outer.delay)
                if outer.redirect:
                    self.send_response(302)
                    self.send_header("Location", outer.redirect)
                    self.end_headers()
                    return
                data = outer.body.encode()
                self.send_response(outer.code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                try:
                    self.wfile.write(data)
                except OSError:
                    pass

            def log_message(self, *a: object) -> None:
                pass

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/swarm/status"

    def close(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()


def closed_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def fake_nuzehub(tmp_path: Path) -> Path:
    p = tmp_path / "nuzehub"
    payload = build_health(app="nuzehub", version="1.3.5", host="airhub", summary="web answering (lan), 19 feeds",
                           theme_id="hud", theme_source="nuzehub 1.3.5", swap_used_mb=100.0, rss_mb=None, status="ok")
    p.write_text(f"#!/bin/sh\ncat <<'J'\n{json.dumps(payload)}\nJ\n")
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return p


def write_cfg(tmp_path: Path, host: str, url: str | None, extra: str = "", nuzehub: bool = False,
              service: str | None = 'service = ["com.davidrush.swarmhud.node"]\n') -> Path:
    cfg = tmp_path / "agent.toml"
    text = f'host = "{host}"\n'
    if nuzehub:
        text += (f'\n[apps.nuzehub]\ncommand = ["{fake_nuzehub(tmp_path)}", "health", "--json"]\nversion = "1.3.5"\n'
                 "optional = true\n" + HOSTS)
    if url is not None:
        text += f'\n[apps.swarmhud]\nurl = "{url}"\nversion = "0.1.0"\noptional = true\n' + HOSTS + (service or "") \
            + "timeout_s = 1.5\n" + extra
    cfg.write_text(text)
    return cfg


@pytest.fixture(autouse=True)
def _cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPS_AGENT_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("OPS_AGENT_TEST_LOADED", "1")


def apps(cfg: Path) -> dict[str, dict]:
    return {a["app"]: a for a in collect(load_config(cfg))["apps"]}


def test_config_keeps_url(tmp_path: Path) -> None:
    c = load_config(write_cfg(tmp_path, "airhub", "http://127.0.0.1:18453/swarm/status"))
    assert c.apps["swarmhud"]["url"] == "http://127.0.0.1:18453/swarm/status"
    assert c.apps["swarmhud"]["optional"] is True


def test_healthy_swarm(tmp_path: Path) -> None:
    f = FakeSwarm(swarm_body())
    try:
        got = apps(write_cfg(tmp_path, "airhub", f.url))["swarmhud"]
    finally:
        f.close()
    assert got["status"] == "ok" and got["summary"] == "swarm, engine running, 2 of 2 peers alive"
    assert health_errors(got) == []


def test_healthy_local_mode_without_live(tmp_path: Path) -> None:
    f = FakeSwarm(swarm_body(mode="local", peers=0, live=False))
    try:
        got = apps(write_cfg(tmp_path, "alphapro", f.url))["swarmhud"]
    finally:
        f.close()
    assert got["status"] == "ok" and got["summary"] == "local, engine running"


def test_healed_is_ok(tmp_path: Path) -> None:
    f = FakeSwarm(swarm_body(health="HEALED"))
    try:
        got = apps(write_cfg(tmp_path, "airhub", f.url))["swarmhud"]
    finally:
        f.close()
    assert got["status"] == "ok" and "healed" in got["summary"]


@pytest.mark.parametrize("body,expect", [
    (swarm_body(health="PATCHING"), "swarm, healing engine, 2 of 2 peers alive"),
    (swarm_body(engine="draining"), None),
    (swarm_body(missing=["Doctor"], self_heal="held", alive=["alphapro"]), "swarm, engine running, 1 role missing, 1 of 2 peers alive"),
])
def test_degraded_is_warn(tmp_path: Path, body: str, expect: str | None) -> None:
    f = FakeSwarm(body)
    try:
        got = apps(write_cfg(tmp_path, "airhub", f.url))["swarmhud"]
    finally:
        f.close()
    assert got["status"] == "warn"
    if expect:
        assert got["summary"] == expect
    assert len(got["summary"]) <= 60


@pytest.mark.parametrize("body,expect", [
    (swarm_body(engine="stopped", health=""), "swarm, engine stopped, 2 of 2 peers alive"),
    (swarm_body(engine="running", health="FAULT"), "swarm, engine fault, 2 of 2 peers alive"),
])
def test_engine_down_or_fault_is_down(tmp_path: Path, body: str, expect: str) -> None:
    f = FakeSwarm(body)
    try:
        got = apps(write_cfg(tmp_path, "airclient", f.url))["swarmhud"]
    finally:
        f.close()
    assert got["status"] == "down" and got["summary"] == expect


def test_connection_refused_is_muted_na(tmp_path: Path) -> None:
    got = apps(write_cfg(tmp_path, "airhub", f"http://127.0.0.1:{closed_port()}/swarm/status"))["swarmhud"]
    assert got["status"] == "ok" and got["summary"] == "na"


def test_direct_probe_even_when_launchagent_not_loaded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPS_AGENT_TEST_LOADED", "0")
    f = FakeSwarm(swarm_body())
    try:
        got = apps(write_cfg(tmp_path, "alphapro", f.url, service=None))["swarmhud"]
    finally:
        f.close()
    assert got["status"] == "ok" and got["summary"] == "swarm, engine running, 2 of 2 peers alive" and f.hits == 1


def test_no_default_launchagent_gate_for_swarmhud(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[list[str]] = []
    monkeypatch.delenv("OPS_AGENT_TEST_LOADED")
    monkeypatch.setattr(integrations, "launchctl_loaded", lambda labels: seen.append(list(labels)) or False)
    assert integrations._labels("swarmhud", {}) == []
    f = FakeSwarm(swarm_body(health="PATCHING"))
    try:
        got = apps(write_cfg(tmp_path, "airhub", f.url, service=None))["swarmhud"]
    finally:
        f.close()
    assert seen == [] and got["status"] == "warn" and f.hits == 1


def test_explicit_service_still_gates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPS_AGENT_TEST_LOADED", "0")
    f = FakeSwarm(swarm_body())
    try:
        got = apps(write_cfg(tmp_path, "airhub", f.url))["swarmhud"]
    finally:
        f.close()
    assert got["status"] == "ok" and got["summary"] == "na" and f.hits == 0


def test_manually_started_then_stopped_refused_is_muted_na(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPS_AGENT_TEST_LOADED", "0")
    got = apps(write_cfg(tmp_path, "airclient", f"http://127.0.0.1:{closed_port()}/swarm/status", service=None))["swarmhud"]
    assert got["status"] == "ok" and got["summary"] == "na"


def test_botmachine_excluded(tmp_path: Path) -> None:
    f = FakeSwarm(swarm_body(engine="stopped"))
    try:
        got = apps(write_cfg(tmp_path, "botmachine", f.url, nuzehub=True))
    finally:
        f.close()
    assert got == {} and f.hits == 0


def test_timeout_is_bounded_warns_then_uses_last_good_until_15_min(tmp_path: Path) -> None:
    slow = FakeSwarm(swarm_body(), delay=4.0)
    cfg = write_cfg(tmp_path, "airhub", slow.url)
    try:
        t0 = time.monotonic()
        got = apps(cfg)["swarmhud"]
        assert time.monotonic() - t0 < 2.5
    finally:
        slow.close()
    assert got["status"] == "warn" and got["summary"] == "health check timed out"

    good = FakeSwarm(swarm_body())
    cfg = write_cfg(tmp_path, "airhub", good.url)
    try:
        assert apps(cfg)["swarmhud"]["status"] == "ok"
    finally:
        good.close()
    slow = FakeSwarm(swarm_body(), delay=4.0)
    cfg = write_cfg(tmp_path, "airhub", slow.url)
    try:
        assert apps(cfg)["swarmhud"]["summary"] == "swarm, engine running, 2 of 2 peers alive"
        cache_p = tmp_path / "cache" / integrations.CACHE_NAME
        cache = json.loads(cache_p.read_text())
        for v in cache.values():
            v["at"] -= integrations.LAST_GOOD_MAX_AGE_S + 5
        cache_p.write_text(json.dumps(cache))
        assert apps(cfg)["swarmhud"]["summary"] == "health check timed out"
    finally:
        slow.close()


@pytest.mark.parametrize("body,code", [("not json", 200), ('{"other": 1}', 200), (swarm_body(), 500)])
def test_broken_reply_is_warn_not_invalid(tmp_path: Path, body: str, code: int) -> None:
    f = FakeSwarm(body, code=code)
    try:
        got = apps(write_cfg(tmp_path, "airhub", f.url))["swarmhud"]
    finally:
        f.close()
    assert got["status"] == "warn" and got["summary"] == "health check failed"
    assert health_errors(got) == []


@pytest.mark.parametrize("url", [
    "http://192.0.2.10:18453/swarm/status",
    "http://198.51.100.4:18453/swarm/status",
    "http://localhost:18453/swarm/status",
    "http://airhub.local:18453/swarm/status",
    "https://127.0.0.1:18453/swarm/status",
    "http://127.0.0.1@192.0.2.10:18453/swarm/status",
    "http://[2001:db8::1]:18453/swarm/status",
    "file:///etc/hosts",
])
def test_non_loopback_url_is_rejected_without_connecting(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    calls: list[str] = []
    monkeypatch.setattr(integrations, "_http_get", lambda u, t: calls.append(u) or ("ok", 200, b""))
    got = apps(write_cfg(tmp_path, "airhub", url))["swarmhud"]
    assert calls == []
    assert got["status"] == "warn" and got["summary"] == "health URL not loopback"


def test_loopback_url_validation() -> None:
    assert integrations.loopback_url_ok("http://127.0.0.1:18453/swarm/status")
    assert integrations.loopback_url_ok("http://[::1]:18453/swarm/status")
    assert not integrations.loopback_url_ok("http://127.0.0.2:18453/swarm/status")
    assert not integrations.loopback_url_ok(18453)


def test_redirect_is_not_followed(tmp_path: Path) -> None:
    target = FakeSwarm(swarm_body())
    f = FakeSwarm(redirect=target.url)
    try:
        got = apps(write_cfg(tmp_path, "airhub", f.url))["swarmhud"]
    finally:
        f.close()
        target.close()
    assert target.hits == 0 and got["status"] == "warn"


def test_nuzehub_and_swarmhud_coexist(tmp_path: Path) -> None:
    f = FakeSwarm(swarm_body(health="PATCHING"))
    try:
        got = apps(write_cfg(tmp_path, "airhub", f.url, nuzehub=True))
    finally:
        f.close()
    assert set(got) == {"nuzehub", "swarmhud"}
    assert got["nuzehub"]["status"] == "ok" and got["nuzehub"]["summary"].startswith("web answering")
    assert got["swarmhud"]["status"] == "warn"


def test_nuzehub_only_config_unchanged(tmp_path: Path) -> None:
    got = apps(write_cfg(tmp_path, "airhub", None, nuzehub=True))
    assert set(got) == {"nuzehub"} and got["nuzehub"]["summary"].startswith("web answering")


def test_ipv6_loopback_probe(tmp_path: Path) -> None:
    try:
        s = socket.socket(socket.AF_INET6)
        s.bind(("::1", 0))
        s.close()
    except OSError:
        pytest.skip("no IPv6 loopback")
    got = apps(write_cfg(tmp_path, "airhub", f"http://[::1]:{closed_port()}/swarm/status"))["swarmhud"]
    assert got["summary"] == "na"
