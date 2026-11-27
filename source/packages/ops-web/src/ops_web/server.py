"""The read-only HTTP server. ``GET`` and ``HEAD`` only; every other verb is answered ``405`` with ``Allow: GET, HEAD``.

Routes: ``/`` (the page; ``?plan=use|pull|unload&m=<model>&h=<host>`` opens a Models card plan, also at
``/models/plan``; ``?move=<move id>`` picks the recorded dry-run move the Relocation Pipeline card shows), ``/partial``
(the refresh fragment, ETag / 304), ``/api/state`` (the scrubbed view as JSON), ``/healthz``, ``/static/ops.css``,
``/static/ops.js``, ``/static/boot.js``. Binds to loopback only.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from . import DEFAULT_HOST, DEFAULT_PORT, __version__, assets, render
from .layout import Layout, default_layout
from .state import StateReader
from .view import ALERT_FILTERS, build_view

ALLOW = "GET, HEAD"
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
COMMON_HEADERS = (("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                  ("X-Frame-Options", "DENY"), ("Content-Security-Policy", CSP))


class NotLoopback(ValueError):
    """ops-web 0.1.0 binds to loopback only."""


def check_host(host: str) -> str:
    if host == "localhost":
        return host
    try:
        ip = ipaddress.ip_address(host)
    except ValueError as exc:
        raise NotLoopback(f"refusing to bind {host!r}: ops-web 0.1.0 binds to loopback only") from exc
    if not ip.is_loopback:
        raise NotLoopback(f"refusing to bind {host}: ops-web 0.1.0 binds to loopback only (127.0.0.1 or ::1)")
    return host


class App:
    """Everything the handler needs: the layout, the cache reader and a clock (injectable for tests)."""

    def __init__(self, reader: StateReader, layout: Layout | None = None,
                 clock: Callable[[], datetime] | None = None) -> None:
        self.reader = reader
        self.layout = layout or default_layout()
        self.clock = clock or (lambda: datetime.now(UTC))

    def view(self, alerts_filter: str = "all", plan: dict[str, str] | None = None, move: str = "") -> dict[str, Any]:
        now = self.clock()
        return build_view(self.layout, self.reader.read(now), now, alerts_filter, plan, move)


def _one(qs: dict[str, list[str]], key: str, allowed: tuple[str, ...], default: str) -> str:
    v = (qs.get(key) or [default])[0]
    return v if v in allowed else default


class Handler(BaseHTTPRequestHandler):
    server_version = f"ops-web/{__version__}"
    sys_version = ""
    app: App
    quiet = True

    # ---- verbs ---------------------------------------------------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802 - http.server naming
        self._serve(head=False)

    def do_HEAD(self) -> None:  # noqa: N802 - http.server naming
        self._serve(head=True)

    def refuse(self) -> None:
        """Any verb other than GET / HEAD: 405, nothing read, nothing changed."""
        try:  # drain a small request body so the connection closes cleanly; it is never parsed or stored
            length = min(int(self.headers.get("Content-Length") or 0), 65536)
        except ValueError:
            length = 0
        if length > 0:
            self.rfile.read(length)
        body = b"405 Method Not Allowed: ops-web is read-only (GET and HEAD only).\n"
        self.send_response(HTTPStatus.METHOD_NOT_ALLOWED)
        self.send_header("Allow", ALLOW)
        self._finish(body, "text/plain; charset=utf-8", head=False, cache="no-store")

    def __getattr__(self, name: str) -> Any:
        # http.server looks up ``do_<VERB>``; every verb we do not define (POST, PUT, DELETE, PATCH, OPTIONS, TRACE,
        # CONNECT, PROPFIND, ...) resolves to ``refuse``.
        if name.startswith("do_"):
            return self.refuse
        raise AttributeError(name)

    # ---- plumbing ------------------------------------------------------------------------------------------------
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - signature from http.server
        if not self.quiet:
            super().log_message(format, *args)

    def _finish(self, body: bytes, ctype: str, head: bool, cache: str = "no-store", etag: str | None = None) -> None:
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        if etag:
            self.send_header("ETag", etag)
        for k, v in COMMON_HEADERS:
            self.send_header(k, v)
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def _send(self, status: int, body: bytes, ctype: str, head: bool, cache: str = "no-store",
              etag: str | None = None) -> None:
        self.send_response(status)
        self._finish(body, ctype, head, cache, etag)

    def _serve(self, head: bool) -> None:
        parts = urlsplit(self.path)
        qs = parse_qs(parts.query)
        path = parts.path
        theme = _one(qs, "theme", render.THEME_IDS, "huddy")
        filt = _one(qs, "alerts", ALERT_FILTERS, "all")
        plan = {k: (qs.get(k) or [""])[0][:96] for k in ("plan", "m", "h")}
        move = (qs.get("move") or [""])[0][:40]
        html = "text/html; charset=utf-8"
        if path in ("/", "/index.html", "/models/plan"):
            self._send(200, render.page(self.app.view(filt, plan, move), theme).encode("utf-8"), html, head)
        elif path == "/partial":
            body = render.body(self.app.view(filt, plan, move), theme).encode("utf-8")
            etag = '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
            if self.headers.get("If-None-Match") == etag:
                self.send_response(HTTPStatus.NOT_MODIFIED)
                self.send_header("ETag", etag)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
            self._send(200, body, html, head, etag=etag)
        elif path == "/api/state":
            doc = self.app.view(filt, plan, move)
            data = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            self._send(200, data, "application/json; charset=utf-8", head)
        elif path == "/healthz":
            data = json.dumps({"app": "ops-web", "version": __version__, "read_only": True, "status": "ok"}).encode()
            self._send(200, data, "application/json; charset=utf-8", head)
        elif path == "/static/ops.css":
            self._send(200, assets.stylesheet(), "text/css; charset=utf-8", head, cache="max-age=300")
        elif path in ("/static/ops.js", "/static/boot.js"):
            self._send(200, assets.script(path.rsplit("/", 1)[1]), "text/javascript; charset=utf-8", head,
                       cache="max-age=300")
        else:
            self._send(404, render.not_found().encode("utf-8"), html, head)


class OpsWebServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_server(app: App, host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, quiet: bool = True) -> OpsWebServer:
    check_host(host)

    class BoundHandler(Handler):
        pass

    BoundHandler.app = app
    BoundHandler.quiet = quiet
    if ":" in host:
        import socket

        class V6(OpsWebServer):
            address_family = socket.AF_INET6

        return V6((host, port), BoundHandler)
    return OpsWebServer((host, port), BoundHandler)


def serve_in_thread(app: App, host: str = DEFAULT_HOST, port: int = 0) -> tuple[OpsWebServer, threading.Thread]:
    """Start a server on a background thread (tests, ``selftest``). ``port=0`` picks a free port."""
    srv = make_server(app, host, port)
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
    t.start()
    return srv, t


def app_for(state: Path, hostmap: Path | None = None, layout: Layout | None = None, stale_after_s: float = 180.0,
            clock: Callable[[], datetime] | None = None) -> App:
    return App(StateReader(state, hostmap, stale_after_s), layout, clock)
