"""Strictly read-only: GET / HEAD only, 405 on every other verb, loopback bind, no write to the cache."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest
from webhelpers import Client, start

import ops_web
from ops_web import assets
from ops_web.cli import parser
from ops_web.server import NotLoopback, check_host

ROUTES = ["/", "/index.html", "/models/plan", "/partial", "/api/state", "/healthz", "/static/ops.css", "/static/ops.js",
          "/static/boot.js", "/no-such-page"]
MUTATING = ["POST", "PUT", "DELETE", "PATCH", "OPTIONS", "TRACE", "PROPFIND", "MKCOL", "LOCK"]


def tree(state: Path) -> dict[str, str]:
    return {str(p.relative_to(state)): hashlib.sha256(p.read_bytes()).hexdigest() + str(p.stat().st_mtime_ns)
            for p in sorted(state.rglob("*")) if p.is_file()}


@pytest.mark.parametrize("method", MUTATING)
def test_every_mutating_verb_is_405_on_every_route(client: Client, method: str) -> None:
    for path in ROUTES:
        status, headers, body = client.req(method, path, body=b"{}" if method in ("POST", "PUT", "PATCH") else None)
        assert status == 405, (method, path, status)
        assert headers["allow"] == "GET, HEAD"
        assert b"read-only" in body


def test_get_and_head_answer(client: Client) -> None:
    for path in ROUTES[:-1]:
        s_get, h_get, b_get = client.req("GET", path)
        s_head, h_head, b_head = client.req("HEAD", path)
        assert s_get == 200 and s_head == 200, path
        assert b_head == b""
        assert h_head["content-type"] == h_get["content-type"]
    assert client.req("GET", "/no-such-page")[0] == 404


def test_requests_never_write_to_the_cache(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    before = tree(state)
    srv, c = start(state, hm)
    try:
        for path in ROUTES:
            for method in ["GET", "HEAD", *MUTATING]:
                c.req(method, path)
    finally:
        srv.shutdown()
        srv.server_close()
    assert tree(state) == before


def test_security_headers(client: Client) -> None:
    _, h, _ = client.req("GET", "/")
    assert "form-action 'none'" in h["content-security-policy"]
    assert h["x-content-type-options"] == "nosniff"
    assert h["x-frame-options"] == "DENY"
    assert h["cache-control"] == "no-store"


def test_page_has_no_actions(client: Client) -> None:
    """S15: with actions off (no --actions-fleet) the page has no controls; the only mutating requests the script can
    make are CSRF-carrying POSTs to /api/actions/* (tested in test_actions_web)."""
    html = client.get("/")
    for bad in ("<form", "<button", "draggable", "<input", "<select", "<textarea", "ondrop", "method=", "ops-csrf"):
        assert bad not in html.lower(), bad
    js = assets.script("ops.js").decode() + assets.script("boot.js").decode()
    assert not re.search(r"method:\s*'(PUT|DELETE|PATCH)'", js)
    assert js.count("method: 'POST'") == 1 and "fetch('/api/actions/' + op" in js
    assert "XMLHttpRequest" not in js and "sendBeacon" not in js


def test_loopback_only() -> None:
    assert ops_web.DEFAULT_HOST == "127.0.0.1" and ops_web.DEFAULT_PORT == 8090
    for ok in ("127.0.0.1", "::1", "localhost"):
        assert check_host(ok) == ok
    for bad in ("0.0.0.0", "::", "192.0.2.10", "host-a.example.test", ""):
        with pytest.raises(NotLoopback):
            check_host(bad)
    ns = parser().parse_args(["serve"])
    assert (ns.host, ns.port) == ("127.0.0.1", 8090)


def test_ipv6_loopback_bind(fleet: tuple[Path, Path]) -> None:
    from ops_web.server import app_for, serve_in_thread

    srv, _ = serve_in_thread(app_for(fleet[0], fleet[1]), "::1", 0)
    try:
        assert srv.server_address[0] == "::1"
    finally:
        srv.shutdown()
        srv.server_close()
