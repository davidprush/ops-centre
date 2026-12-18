"""The HTTP server. Every page route answers ``GET`` / ``HEAD`` only and every other verb there gets ``405``.

**S16 (0.6.0):** the SSHush Keys card's handoffs use the same endpoints: ``plan`` with a ``keys-*`` kind and
``approve`` / ``execute`` / ``cancel`` with a ``gk-`` id go to ``KeysBackend`` (``--keys-sshush``). ``?krow=<key id>``
selects a Keys-card row. **S16.1 (0.7.0):** ``POST /api/keys/retire`` and ``POST /api/keys/copy-public`` with
``{"fingerprint": ...}`` open the same SSHush preview (a ``keys-retire`` / ``keys-copy-public`` plan) behind the same
loopback + CSRF guards; approve and execute go through the ``gk-`` endpoints.

**S18 (0.9.0):** the Research card's plans use the same endpoints: ``plan`` with a ``research-*`` kind and
``approve`` / ``execute`` / ``cancel`` with a ``gr-`` id go to ``ResearchBackend`` (``--research-config``);
``?rrow=<mac>`` selects a Research-card row. Same loopback + CSRF guards; the webhook key never reaches a response.

**S19 (0.10.0):** the Grok Bot window: ``GET /grokbot`` (its own page; Ops.app opens it as a separate native window)
and ``/grokbot/partial`` (its refresh fragment). ``POST /api/grokbot/{download,open,open-page,wake,wake-setting}`` take
JSON and ``POST /api/grokbot/upload`` takes the file bytes (``application/octet-stream``, ``X-Ops-Name``; over 25 MB is
refused from Content-Length before a byte is read); all behind the same loopback + CSRF guards (403 otherwise), all
go to ``GrokbotBackend`` (``--grokbot-config``). The webhook key never reaches a response.

**S15 (0.5.0):** the only mutating endpoints are ``POST /api/actions/{plan,approve,execute,cancel,move-back,finalise}``.
They are loopback only and CSRF-protected: the request must carry the ``ops_s`` session cookie ops-web set on the page
and the matching ``X-Ops-CSRF`` token from that page, a loopback ``Host`` and (when sent) a loopback ``Origin``;
anything else is ``403``. They only create a plan, record a typed approval or ask the engine (``ActionsBackend``) to
execute / cancel / move back / finalise. GET / HEAD never mutate; there is no network API for bots and no remote
approval.

Routes: ``/`` (the page; ``?plan=use|pull|unload&m=<model>&h=<host>`` opens a Models card plan, also at
``/models/plan``; ``?move=<move id>`` picks the recorded dry-run move the Relocation Pipeline card shows), ``/partial``
(the refresh fragment, ETag / 304), ``/api/state`` (the scrubbed view as JSON), ``/healthz``, ``/static/ops.css``,
``/static/ops.js``, ``/static/boot.js``. Binds to loopback only.

**0.13.6 (DNS-rebinding guard):** every request, whatever the verb or path, must carry exactly one ``Host`` header
naming this loopback server: ``127.0.0.1``, ``localhost`` or ``[::1]``, without a port or with the bound port.
Anything else, a missing ``Host`` included, is answered ``421 Misdirected Request`` before any route runs.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import os
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from ops_core.scrub import scrub_obj

from . import DEFAULT_HOST, DEFAULT_PORT, __version__, assets, render
from .deploy_card import deploy_view
from .grokbot import MAX_UPLOAD, grokbot_view, window_body, window_page
from .grokbot import OPS as GROKBOT_OPS
from .keys_card import keys_view
from .layout import Layout, default_layout
from .research_card import research_view
from .state import StateReader
from .view import ALERT_FILTERS, build_view

ALLOW = "GET, HEAD"
ACTION_PREFIX = "/api/actions/"
KEYS_PREFIX = "/api/keys/"  # S16.1: POST /api/keys/{retire,copy-public} {"fingerprint"} -> a keys plan (CSRF-guarded)
KEYS_OPS = ("retire", "copy-public")
GROKBOT_PREFIX = "/api/grokbot/"  # S19: the Grok Bot window's actions (CSRF-guarded)
POST_PREFIXES = (ACTION_PREFIX, KEYS_PREFIX, GROKBOT_PREFIX)
ACTION_OPS: tuple[str, ...] = ("plan", "approve", "execute", "cancel", "move-back", "finalise", "ack", "undo")
DEPLOY_OPS = ("approve", "execute", "cancel", "ack", "undo")  # S17: on a gd- Deploy plan
RESEARCH_OPS = ("approve", "execute", "cancel")  # S18: on a gr- Research plan
MAX_ACTION_BODY = 16384
COOKIE = "ops_s"
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
COMMON_HEADERS = (("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                  ("X-Frame-Options", "DENY"), ("Content-Security-Policy", CSP))


class NotLoopback(ValueError):
    """ops-web binds to loopback only (the message names the running version)."""


def check_host(host: str) -> str:
    if host == "localhost":
        return host
    try:
        ip = ipaddress.ip_address(host)
    except ValueError as exc:
        raise NotLoopback(f"refusing to bind {host!r}: ops-web {__version__} binds to loopback only") from exc
    if not ip.is_loopback:
        raise NotLoopback(f"refusing to bind {host}: ops-web {__version__} binds to loopback only (127.0.0.1 or ::1)")
    return host


class App:
    """Everything the handler needs: the layout, the cache reader and a clock (injectable for tests)."""

    def __init__(self, reader: StateReader, layout: Layout | None = None,
                 clock: Callable[[], datetime] | None = None, actions: Any = None, keys: Any = None,
                 deploy: Any = None, research: Any = None, grokbot: Any = None, models_actions: Any = None,
                 launch_actions: Any = None) -> None:
        self.reader = reader
        self.mirror: Any = None  # 0.13.1: Mirror of AirHub's cache (AlphaPro / AirClient) or None
        self.starting = False  # 0.13.1: live backends still being prepared (/healthz says so)
        self.launch_actions = launch_actions  # 0.13.1: LaunchBackend or None (launcher buttons off)
        self.models_actions = models_actions  # S28: ModelsBackend or None (Pull / Unload off)
        self.grokbot = grokbot  # GrokbotBackend or None (Grok Bot window off)
        self.research = research  # ResearchBackend or None (Research card read-only)
        self.deploy = deploy  # DeployBackend or None (Deploy card observe-off)
        self.keys = keys  # KeysBackend or None (key actions off)
        self.layout = layout or default_layout()
        self.clock = clock or (lambda: datetime.now(UTC))
        self.actions = actions  # ActionsBackend or None (actions off)
        self.secret = os.urandom(32)  # per process: CSRF tokens never outlive the server

    def csrf_for(self, session: str) -> str:
        return hmac.new(self.secret, session.encode(), hashlib.sha256).hexdigest()[:40]

    def view(self, alerts_filter: str = "all", plan: dict[str, str] | None = None, move: str = "",
             action: str = "", select: str = "", krow: str = "", drow: str = "", rrow: str = "") -> dict[str, Any]:
        if rrow:  # S18: one selected tools-band row at a time (keeps /partial within its budget)
            krow = drow = ""
        now = self.clock()
        snap = self.reader.read(now)
        v = build_view(self.layout, snap, now, alerts_filter, plan, move, self.this_mac())
        v["grokbot_window"] = self.grokbot is not None
        a, k = self.actions, self.keys
        pending = a.get(action) if a is not None and action.startswith("ga-") else None
        v["actions"] = {"enabled": a is not None, "machines": a.machines() if a is not None else [],
                        "pending": a.public(pending) if pending else None, "selected": select[:48],
                        "show_dry": bool(getattr(a, "show_dry", False))}
        kp = k.get(action) if k is not None and action.startswith("gk-") else None
        doc = k.doc() if k is not None else snap.keys
        bot = next((str(h.get("state") or "") for h in snap.hosts if h.get("id") == "botmachine"), "")
        kv, _ = scrub_obj(keys_view(doc, krow[:64], k is not None, k.public(kp) if kp else None, bot))
        v["keys"] = kv
        dp = self.deploy.get(action) if self.deploy is not None and action.startswith("gd-") else None
        dv, _ = scrub_obj(deploy_view(self.deploy, drow[:48], self.deploy.public(dp) if dp else None))
        v["deploy"] = dv
        rb = self.research
        rp = rb.get(action) if rb is not None and action.startswith("gr-") else None
        rv, _ = scrub_obj(research_view(snap.models, snap.hosts, rb, rrow[:16], rb.public(rp) if rp else None))
        v["research"] = rv
        mb = self.models_actions
        mp = mb.get(action) if mb is not None and action.startswith("gm-") else None
        if mb is not None:
            from .models_actions import strip

            v["models_live"] = {"strip": strip(snap.models, mb.host), "pending": mb.public(mp) if mp else None}
        lb = self.launch_actions
        lp = lb.get(action) if lb is not None and action.startswith("gl-") else None
        if lb is not None:
            v["launch_live"] = {"host": lb.host, "pending": lb.public(lp) if lp else None}
        return v

    def this_mac(self) -> str:
        """0.14.0: the Mac this ops-web runs on (its launcher / models backend host), or "" when not known."""
        for b in (self.launch_actions, self.models_actions):
            h = str(getattr(b, "host", "") or "") if b is not None else ""
            if h:
                return h
        return ""

    def gview(self, selected: str = "") -> dict[str, Any]:
        return grokbot_view(self.grokbot, selected[:40])


def _one(qs: dict[str, list[str]], key: str, allowed: tuple[str, ...], default: str) -> str:
    v = (qs.get(key) or [default])[0]
    return v if v in allowed else default


ALLOWED_HOSTS = ("127.0.0.1", "localhost", "[::1]")


def host_allowed(value: str | None, port: int) -> bool:
    """0.13.6: ``Host`` is ``127.0.0.1``, ``localhost`` or ``[::1]`` (any case for the name), bare or with ``:port``
    equal to the bound port. Anything else (another name, another port, a userinfo or path, empty) is refused."""
    if not value:
        return False
    v = value.strip().lower()
    for name in ALLOWED_HOSTS:
        if v == name or (port and v == f"{name}:{port}"):
            return True
    return False


class Handler(BaseHTTPRequestHandler):
    server_version = f"ops-web/{__version__}"
    sys_version = ""
    app: App
    quiet = True

    # ---- 0.13.6: the Host allowlist runs before any verb or route ----------------------------------------------
    def parse_request(self) -> bool:
        if not super().parse_request():
            return False
        hosts = self.headers.get_all("Host") or []
        port = int(getattr(self.server, "server_port", 0))
        if len(hosts) == 1 and host_allowed(hosts[0], port):
            return True
        self.misdirected()
        return False

    def misdirected(self) -> None:
        """421: this server answers only for its loopback names (DNS-rebinding guard). Nothing read or changed."""
        self.close_connection = True
        body = json.dumps({"error": "misdirected", "why": "Host must be 127.0.0.1, localhost or [::1] "
                           "(this loopback server)"}, separators=(",", ":")).encode()
        self.send_response(HTTPStatus.MISDIRECTED_REQUEST)
        self.send_header("Connection", "close")
        self._finish(body, "application/json; charset=utf-8", head=self.command == "HEAD", cache="no-store")

    # ---- verbs ---------------------------------------------------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802 - http.server naming
        if urlsplit(self.path).path.startswith((ACTION_PREFIX, GROKBOT_PREFIX)):
            self.refuse()
            return
        self._serve(head=False)

    def do_HEAD(self) -> None:  # noqa: N802 - http.server naming
        if urlsplit(self.path).path.startswith((ACTION_PREFIX, GROKBOT_PREFIX)):
            self.refuse()
            return
        self._serve(head=True)

    def _drain(self) -> None:
        try:  # drain a small request body so the connection closes cleanly; it is never parsed or stored
            length = min(int(self.headers.get("Content-Length") or 0), 65536)
        except ValueError:
            length = 0
        if length > 0:
            self.rfile.read(length)

    def refuse(self) -> None:
        """Any verb other than GET / HEAD on a page route: 405, nothing read, nothing changed."""
        self._drain()
        if urlsplit(self.path).path.startswith((ACTION_PREFIX, GROKBOT_PREFIX)):
            body = b"405 Method Not Allowed: action endpoints take POST with the page's CSRF token only.\n"
            allow = "POST"
        else:
            body = b"405 Method Not Allowed: ops-web is read-only (GET and HEAD only).\n"
            allow = ALLOW
        self.send_response(HTTPStatus.METHOD_NOT_ALLOWED)
        self.send_header("Allow", allow)
        self._finish(body, "text/plain; charset=utf-8", head=False, cache="no-store")

    # ---- S15 action endpoints (POST only, loopback, CSRF) ---------------------------------------------------------
    def do_POST(self) -> None:  # noqa: N802 - http.server naming
        path = urlsplit(self.path).path
        if not path.startswith(POST_PREFIXES):
            self.refuse()
            return
        if path == GROKBOT_PREFIX + "upload":
            self._upload()
            return
        self._action()

    def _session(self) -> str:
        try:
            c = SimpleCookie(self.headers.get("Cookie") or "")
        except CookieError:
            return ""
        m = c.get(COOKIE)
        v = m.value if m is not None else ""
        return v if len(v) == 32 and all(ch in "0123456789abcdef" for ch in v) else ""

    def _loopback_names(self) -> set[str]:
        port = int(getattr(self.server, "server_port", 0))
        return {f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}"}

    def _json(self, status: int, doc: dict[str, Any]) -> None:
        self._send(status, json.dumps(doc, separators=(",", ":")).encode(), "application/json; charset=utf-8", False)

    def _action(self) -> None:
        status, doc = self._action_result()
        if status in (403, 415):
            self._drain()
        self._json(status, doc)

    def _upload(self) -> None:
        """S19: one file into the drop box's to-bots/. Guards first; the size is judged from Content-Length."""
        from urllib.parse import unquote

        bad = self._guard()
        if bad is None and self.app.grokbot is None:
            bad = 503, {"error": "the Grok Bot window is off (start ops-web with --grokbot-config)"}
        if bad is None and not (self.headers.get("Content-Type") or "").startswith("application/octet-stream"):
            bad = 415, {"error": "application/octet-stream only"}
        if bad is not None:
            self.close_connection = True
            self._json(*bad)
            return
        try:
            length = int(self.headers.get("Content-Length") or -1)
        except ValueError:
            length = -1
        name = unquote(self.headers.get("X-Ops-Name") or "")[:200]
        b = self.app.grokbot
        if b.check_upload(name, length):
            self.close_connection = True  # refused before copy: the body is never read
            out = b.upload(name, self.rfile, length)
            self._json(413 if length > MAX_UPLOAD else 409, out)
            return
        out = b.upload(name, self.rfile, length)
        self._json(200 if out["ok"] else 409, out)

    def _guard(self) -> tuple[int, dict[str, Any]] | None:
        names = self._loopback_names()
        if self.headers.get("Host") not in names:
            return 403, {"error": "forbidden", "why": "Host is not this loopback server"}
        origin = self.headers.get("Origin")
        if origin is not None and origin not in {f"http://{n}" for n in names}:
            return 403, {"error": "forbidden", "why": "Origin is not this loopback server"}
        if not ipaddress.ip_address(self.client_address[0]).is_loopback:
            return 403, {"error": "forbidden", "why": "not a loopback client"}
        session = self._session()
        token = self.headers.get("X-Ops-CSRF") or ""
        if not session or not token or not hmac.compare_digest(token, self.app.csrf_for(session)):
            return 403, {"error": "forbidden", "why": "missing or invalid CSRF token"}
        return None

    def _action_result(self) -> tuple[int, dict[str, Any]]:
        bad = self._guard()
        if bad is not None:
            return bad
        if not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return 415, {"error": "application/json only"}
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0 or length > MAX_ACTION_BODY:
            return 403, {"error": "forbidden", "why": "request body too large"}
        try:
            req = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return 400, {"error": "invalid JSON"}
        if not isinstance(req, dict):
            return 400, {"error": "JSON object expected"}
        path = urlsplit(self.path).path
        if path.startswith(GROKBOT_PREFIX):
            gop = path[len(GROKBOT_PREFIX):]
            if gop not in GROKBOT_OPS or gop == "upload":
                return 404, {"error": "no such Grok Bot endpoint"}
            if self.app.grokbot is None:
                return 503, {"error": "the Grok Bot window is off (start ops-web with --grokbot-config)"}
            from .actions import ActionError as GrokbotError

            try:
                gout = self.app.grokbot.act(gop, req)
            except GrokbotError as exc:
                return 409, {"error": str(exc)}
            gclean, _ = scrub_obj(gout)
            return (200 if gclean.get("ok") else 409), gclean
        if path.startswith(KEYS_PREFIX):
            kop = path[len(KEYS_PREFIX):]
            if kop not in KEYS_OPS:
                return 404, {"error": "no such keys endpoint"}
            req = {"kind": f"keys-{kop}", "params": {"fingerprint": str(req.get("fingerprint") or "")[:80]}}
            op = "plan"
        else:
            op = path[len(ACTION_PREFIX):]
        if op not in ACTION_OPS:
            return 404, {"error": "no such action endpoint"}
        rid, kind = str(req.get("id") or ""), str(req.get("kind") or "")
        use_keys = (op == "plan" and kind.startswith("keys-")) or (op in ("approve", "execute", "cancel")
                                                                   and rid.startswith("gk-"))
        use_deploy = (op == "plan" and kind.startswith("deploy-")) or (op in DEPLOY_OPS and rid.startswith("gd-"))
        if (op == "plan" and kind.startswith("launch-")) or (op in RESEARCH_OPS and rid.startswith("gl-")):
            if self.app.launch_actions is None:
                return 503, {"error": "Launchers are off (start ops-web with --launch-agent)"}
            return self._research(op, rid, req, self.app.launch_actions)
        if (op == "plan" and kind.startswith("models-")) or (op in RESEARCH_OPS and rid.startswith("gm-")):
            if self.app.models_actions is None:
                return 503, {"error": "Models actions are off (start ops-web with --models-agent)"}
            return self._research(op, rid, req, self.app.models_actions)
        if (op == "plan" and kind.startswith("research-")) or (op in RESEARCH_OPS and rid.startswith("gr-")):
            if self.app.research is None:
                return 503, {"error": "Research jobs are off (start ops-web with --research-config)"}
            return self._research(op, rid, req)
        if op in ("ack", "undo") and not use_deploy:
            return 404, {"error": "ack and undo are Deploy-plan endpoints"}
        if use_deploy:
            if self.app.deploy is None:
                return 503, {"error": "Deploy is off (start ops-web with --deploy-fleet)"}
            return self._deploy(op, rid, req)
        a = self.app.keys if use_keys else self.app.actions
        if a is None:
            return 503, {"error": "key actions are off (start ops-web with --keys-sshush and --keys-state)" if use_keys
                         else "actions are off (start ops-web with --actions-fleet)"}
        from .actions import ActionError

        try:
            if op == "plan":
                out = a.plan(req)
            elif op == "approve":
                out = a.approve(str(req.get("id") or ""), str(req.get("typed") or ""))
            elif op == "execute":
                out = a.execute(str(req.get("id") or ""))
            elif op == "cancel":
                out = a.cancel(str(req.get("id") or ""))
            elif op == "move-back":
                out = a.move_back(str(req.get("role") or ""), str(req.get("typed") or ""))
            else:
                out = a.finalise(str(req.get("role") or ""), str(req.get("typed") or ""))
        except ActionError as exc:
            return 409, {"error": str(exc)}
        clean, _ = scrub_obj(out)
        return 200, clean

    def _deploy(self, op: str, rid: str, req: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        from .actions import ActionError

        b = self.app.deploy
        try:
            if op == "plan":
                out = b.plan(req)
            elif op == "ack":
                out = b.ack(rid, str(req.get("item") or "")[:120], bool(req.get("on", True)))
            elif op == "approve":
                out = b.approve(rid, str(req.get("typed") or "")[:200])
            elif op == "execute":
                out = b.execute(rid)
            elif op == "cancel":
                out = b.cancel(rid)
            else:
                out = b.undo(rid)
        except ActionError as exc:
            return 409, {"error": str(exc)}
        clean, _ = scrub_obj(out)
        return 200, clean

    def _research(self, op: str, rid: str, req: dict[str, Any], backend: Any = None) -> tuple[int, dict[str, Any]]:
        from .actions import ActionError

        b = backend if backend is not None else self.app.research
        try:
            if op == "plan":
                out = b.plan(req)
            elif op == "approve":
                out = b.approve(rid, str(req.get("typed") or "")[:200])
            elif op == "execute":
                out = b.execute(rid)
            else:
                out = b.cancel(rid)
        except ActionError as exc:
            return 409, {"error": str(exc)}
        clean, _ = scrub_obj(out)
        return 200, clean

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

    def _finish(self, body: bytes, ctype: str, head: bool, cache: str = "no-store", etag: str | None = None,
                cookie: str | None = None) -> None:
        if cookie:
            self.send_header("Set-Cookie", f"{COOKIE}={cookie}; Path=/; HttpOnly; SameSite=Strict")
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
              etag: str | None = None, cookie: str | None = None) -> None:
        self.send_response(status)
        self._finish(body, ctype, head, cache, etag, cookie)

    def _serve(self, head: bool) -> None:
        parts = urlsplit(self.path)
        qs = parse_qs(parts.query)
        path = parts.path
        theme = render.canon_theme(_one(qs, "theme", render.THEME_IDS, "huddy"))
        filt = _one(qs, "alerts", ALERT_FILTERS, "all")
        plan = {k: (qs.get(k) or [""])[0][:96] for k in ("plan", "m", "h")}
        move = (qs.get("move") or [""])[0][:40]
        action = (qs.get("action") or [""])[0][:40]
        select = (qs.get("select") or [""])[0][:48]
        krow = (qs.get("krow") or [""])[0][:64]
        drow = (qs.get("drow") or [""])[0][:48]
        rrow = (qs.get("rrow") or [""])[0][:16]
        gb = (qs.get("gb") or [""])[0][:40]
        html = "text/html; charset=utf-8"
        if path == "/grokbot":  # S19: the Grok Bot window (its own page / native window)
            session = self._session()
            new = "" if session else os.urandom(16).hex()
            csrf = self.app.csrf_for(session or new) if self.app.grokbot is not None else ""
            self._send(200, window_page(self.app.gview(gb), theme, csrf).encode("utf-8"), html, head,
                       cookie=new or None)
        elif path == "/grokbot/partial":
            body = window_body(self.app.gview(gb), theme).encode("utf-8")
            etag = '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
            if self.headers.get("If-None-Match") == etag:
                self.send_response(HTTPStatus.NOT_MODIFIED)
                self.send_header("ETag", etag)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
            self._send(200, body, html, head, etag=etag)
        elif path in ("/", "/index.html", "/models/plan"):
            session = self._session()
            new = "" if session else os.urandom(16).hex()
            on = any(x is not None for x in (self.app.actions, self.app.keys, self.app.deploy, self.app.research,
                                             self.app.grokbot, self.app.models_actions, self.app.launch_actions))
            csrf = self.app.csrf_for(session or new) if on else ""
            page = render.page(self.app.view(filt, plan, move, action, select, krow, drow, rrow), theme, csrf)
            self._send(200, page.encode("utf-8"), html, head, cookie=new or None)
        elif path == "/partial":
            # S24: the refresh fragment is theme-independent, as ops.js fetches it (without ?theme=): its links carry
            # no theme in any theme, so /partial stays within its byte budget whichever theme is on screen.
            view = self.app.view(filt, plan, move, action, select, krow, drow, rrow)
            body = render.body(view, "huddy").encode("utf-8")
            etag = '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
            if self.headers.get("If-None-Match") == etag:
                self.send_response(HTTPStatus.NOT_MODIFIED)
                self.send_header("ETag", etag)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
            self._send(200, body, html, head, etag=etag)
        elif path == "/api/state":
            doc = self.app.view(filt, plan, move, action, select, krow, drow, rrow)
            data = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            self._send(200, data, "application/json; charset=utf-8", head)
        elif path == "/api/cache":  # 0.13.1: the collector cache as JSON (read-only; the mirror on the other Macs)
            from .mirror import export_cache

            data = json.dumps(export_cache(Path(self.app.reader.state), self.app.reader.hostmap),
                              separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            self._send(200, data, "application/json; charset=utf-8", head)
        elif path == "/healthz":
            data = json.dumps({"app": "ops-web", "version": __version__, "read_only": True, "status": "ok",
                               "actions": "csrf-loopback" if self.app.actions is not None else "off",
                               "keys": "csrf-loopback" if self.app.keys is not None else "off",
                               "deploy": "csrf-loopback" if self.app.deploy is not None else "off",
                               "research": "csrf-loopback" if self.app.research is not None else "off",
                               "grokbot": "csrf-loopback" if self.app.grokbot is not None else "off",
                               "models": "csrf-loopback" if self.app.models_actions is not None else "off",
                               "launch": "csrf-loopback" if self.app.launch_actions is not None else "off",
                               "mirror": "on" if self.app.mirror is not None else "off",
                               **({"starting": True} if self.app.starting else {})}).encode()
            self._send(200, data, "application/json; charset=utf-8", head)
        elif path == "/static/ops.css":
            self._send(200, assets.stylesheet(), "text/css; charset=utf-8", head, cache="max-age=300")
        elif path in ("/static/ops.js", "/static/boot.js", "/static/grokbot.js"):
            self._send(200, assets.script(path.rsplit("/", 1)[1]), "text/javascript; charset=utf-8", head,
                       cache="max-age=300")
        else:
            self._send(404, render.not_found().encode("utf-8"), html, head)


class OpsWebServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64  # 0.14.4: the socketserver default of 5 reset connections when a page and its scripts arrive together under load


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
            clock: Callable[[], datetime] | None = None, actions: Any = None, keys: Any = None,
            deploy: Any = None, research: Any = None, grokbot: Any = None) -> App:
    return App(StateReader(state, hostmap, stale_after_s), layout, clock, actions, keys, deploy, research, grokbot)
