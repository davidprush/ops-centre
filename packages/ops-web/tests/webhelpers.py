"""Shared helpers for the ops-web tests (imported by conftest and the test modules)."""

from __future__ import annotations

import http.client
import json
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any

TOOLS = Path(__file__).resolve().parents[3] / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import fakefleet  # noqa: E402
import fleetfixtures  # noqa: E402

FIXED = fleetfixtures.fixed_now()
LIVE_NOW = FIXED + timedelta(seconds=30)


def build_state(root: Path, behaviour: dict[str, Any] | None = None, usage: float = 88.0) -> tuple[Path, Path]:
    """A real ops-collector 0.1.0 cache from the in-process fake fleet (online, timeout, invalid JSON, undocked,
    MediaServer observe-only) at a fixed clock, plus its placeholder host map."""
    state = root / "state"
    hm = root / "hostmap.json"
    hm.write_text(json.dumps(fleetfixtures.hostmap()), encoding="utf-8")
    u = root / "usage.json"
    u.write_text(json.dumps({"weekly_pct": usage}), encoding="utf-8")
    tr = fleetfixtures.FakeTransport(behaviour)
    col = fleetfixtures.make_collector(str(state), str(hm), lambda: FIXED.timestamp(), transport=tr, usage_file=str(u))
    col.cfg.notify = False
    col.cycle()
    (state / "ui-open").unlink(missing_ok=True)
    return state, hm


def secret_values() -> dict[str, str]:
    """Secret-shaped values built at run time (so no source file carries one)."""
    return {
        "api-key": fakefleet.planted_secret(),
        "private-key": "-----BEGIN OPENSSH " + "PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjEAAAAA" + "Qm9ndXNCb2d1cw\n"
                       "-----END OPENSSH " + "PRIVATE KEY-----",
        "key-url": "https://feeds.example.test/v1/items?" + "key=" + "Zq7Lm2Vt" * 3,
        "token": "gh" + "p_" + "A1b2C3d4E5f6G7h8I9j0" * 2,
        "password": "pass" + "word=" + "Hunter2Hunter2xx",
    }


def fragments(values: dict[str, str]) -> list[str]:
    """Distinctive pieces of each planted value that must never appear in output."""
    return ["Zq7Lm2VtZq7Lm2Vt", "b3BlbnNzaC1rZXktdjEAAAAA", "BEGIN OPENSSH PRIVATE KEY", "A1b2C3d4E5f6G7h8I9j0",
            "Hunter2Hunter2xx"]


class Client:
    def __init__(self, port: int) -> None:
        self.port = port

    def req(self, method: str, path: str, headers: dict[str, str] | None = None,
            body: bytes | None = None) -> tuple[int, dict[str, str], bytes]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            r = conn.getresponse()
            data = r.read()
            return r.status, {k.lower(): v for k, v in r.getheaders()}, data
        finally:
            conn.close()

    def get(self, path: str, **kw: Any) -> str:
        status, _, data = self.req("GET", path, **kw)
        assert status == 200, (path, status)
        return data.decode("utf-8")


def start(state: Path, hostmap: Path | None = None, now: Any = LIVE_NOW) -> tuple[Any, Client]:
    from ops_web.server import app_for, serve_in_thread

    app = app_for(state, hostmap, clock=lambda: now)
    srv, _ = serve_in_thread(app, "127.0.0.1", 0)
    return srv, Client(int(srv.server_address[1]))
