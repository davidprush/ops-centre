"""0.13.6: the Host allowlist (DNS-rebinding guard). Only 127.0.0.1, localhost and [::1], bare or with the bound
port; anything else, or no Host at all, is 421 Misdirected Request, before any route, for every verb."""

from __future__ import annotations

import json
import socket
from pathlib import Path

import pytest
from webhelpers import LIVE_NOW

from ops_web.server import app_for, host_allowed, serve_in_thread


@pytest.fixture
def srv(fleet: tuple[Path, Path]):
    state, hm = fleet
    s, _ = serve_in_thread(app_for(state, hm, clock=lambda: LIVE_NOW), "127.0.0.1", 0)
    try:
        yield s, int(s.server_address[1])
    finally:
        s.shutdown()
        s.server_close()


def raw(port: int, request: bytes) -> tuple[int, dict[str, str], bytes]:
    with socket.create_connection(("127.0.0.1", port), timeout=5) as c:
        c.sendall(request)
        data = b""
        while chunk := c.recv(65536):
            data += chunk
    head, _, body = data.partition(b"\r\n\r\n")
    lines = head.decode("latin-1").split("\r\n")
    hdrs = {k.lower(): v.strip() for k, _, v in (x.partition(":") for x in lines[1:])}
    return int(lines[0].split()[1]), hdrs, body


def get(port: int, path: str = "/healthz", host: str | None = "127.0.0.1", method: str = "GET",
        extra: str = "") -> tuple[int, dict[str, str], bytes]:
    h = f"Host: {host}\r\n" if host is not None else ""
    return raw(port, f"{method} {path} HTTP/1.1\r\n{h}{extra}Connection: close\r\n\r\n".encode())


ALLOWED = ["127.0.0.1", "localhost", "[::1]", "LOCALHOST", "127.0.0.1:{p}", "localhost:{p}", "[::1]:{p}"]


@pytest.mark.parametrize("host", ALLOWED)
@pytest.mark.parametrize("path", ["/healthz", "/", "/partial", "/api/state", "/static/ops.css"])
def test_allowed_hosts_are_served(srv, host: str, path: str) -> None:
    _, port = srv
    status, _, _ = get(port, path, host.format(p=port))
    assert status == 200, (host, path)


REJECTED = ["evil.example", "evil.example:{p}", "attacker.test", "127.0.0.1:1", "localhost:{q}", "[::1]:{q}",
            "127.0.0.2", "0.0.0.0", "0.0.0.0:{p}", "localhost.", "localhost.evil.example", "127.0.0.1.nip.io",
            "user@127.0.0.1", "127.0.0.1:{p}/x", "[::2]", "", "   "]


@pytest.mark.parametrize("host", REJECTED)
@pytest.mark.parametrize("path", ["/healthz", "/", "/api/state", "/api/cache", "/nope"])
def test_rejected_hosts_get_421(srv, host: str, path: str) -> None:
    _, port = srv
    status, hdrs, body = get(port, path, host.format(p=port, q=port + 1 if port < 65535 else 1))
    assert status == 421, (host, path)
    doc = json.loads(body)
    assert doc["error"] == "misdirected" and "fleet" not in body.decode()
    assert hdrs["content-type"].startswith("application/json") and hdrs["cache-control"] == "no-store"
    assert hdrs["x-frame-options"] == "DENY"


def test_missing_host_gets_421(srv) -> None:
    _, port = srv
    assert get(port, "/", None)[0] == 421
    assert raw(port, b"GET / HTTP/1.0\r\n\r\n")[0] == 421


def test_two_host_headers_get_421(srv) -> None:
    _, port = srv
    assert get(port, "/", "127.0.0.1", extra="Host: evil.example\r\n")[0] == 421
    assert get(port, "/", "127.0.0.1", extra="Host: 127.0.0.1\r\n")[0] == 421


@pytest.mark.parametrize("method", ["GET", "HEAD", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"])
def test_every_verb_checks_the_host_first(srv, method: str) -> None:
    _, port = srv
    status, _, body = get(port, "/api/actions/plan", "evil.example", method)
    assert status == 421
    if method == "HEAD":
        assert body == b""
    ok = get(port, "/healthz", "localhost", method)[0]
    assert ok == (200 if method in ("GET", "HEAD") else 405)


def test_host_allowed_unit() -> None:
    assert host_allowed("127.0.0.1", 8090) and host_allowed("localhost:8090", 8090) and host_allowed("[::1]:8090", 8090)
    assert not host_allowed("127.0.0.1:8091", 8090) and not host_allowed(None, 8090) and not host_allowed("::1", 8090)
    assert not host_allowed("localhost:0", 0) and host_allowed("localhost", 0)


def test_dns_rebinding_read_is_refused(srv) -> None:
    """The 0.13.5 report: ``curl -H 'Host: evil.example' http://127.0.0.1:<port>/`` returned the whole fleet view."""
    _, port = srv
    status, _, body = get(port, "/", "evil.example")
    assert status == 421 and b"AirHub" not in body and b"<html" not in body.lower()
