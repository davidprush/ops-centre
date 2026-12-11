"""ops-web 0.5.0 (S15): drag-and-drop / keyboard / toolbar actions, the approval card and the CSRF-protected,
loopback-only action endpoints. Every action runs Plan -> Approve -> execute on a dry-run fake fleet."""

from __future__ import annotations

import http.client
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from webhelpers import LIVE_NOW

from ops_agent.relocfleet import make_fleet
from ops_web import assets, render
from ops_web.actions import ActionError, ActionsBackend
from ops_web.server import NotLoopback, app_for, check_host, serve_in_thread

CLOCK = datetime(2026, 11, 28, 5, 0, tzinfo=UTC)


class Sess:
    """A loopback browser session: GET / for the cookie + CSRF token, then JSON POSTs."""

    def __init__(self, port: int) -> None:
        self.port = port
        self.cookie = ""
        self.csrf = ""

    def req(self, method: str, path: str, body: Any = None, headers: dict[str, str] | None = None,
            raw: bytes | None = None) -> tuple[int, dict[str, str], bytes]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
            conn.request(method, path, body=data, headers=headers or {})
            r = conn.getresponse()
            return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read()
        finally:
            conn.close()

    def open(self, path: str = "/") -> str:
        s, h, b = self.req("GET", path)
        assert s == 200
        if "set-cookie" in h:
            self.cookie = h["set-cookie"].split(";", 1)[0]
        m = re.search(r'<meta name="ops-csrf" content="([0-9a-f]+)">', b.decode())
        self.csrf = m.group(1) if m else ""
        return b.decode()

    def post(self, op: str, body: dict[str, Any], **hdr: str) -> tuple[int, dict[str, Any]]:
        h = {"Content-Type": "application/json", "Cookie": self.cookie, "X-Ops-CSRF": self.csrf,
             "Origin": f"http://127.0.0.1:{self.port}"}
        h.update(hdr)
        s, _, b = self.req("POST", "/api/actions/" + op, body, {k: v for k, v in h.items() if v is not None})
        return s, json.loads(b or b"{}")


@pytest.fixture
def gui(fleet: tuple[Path, Path], tmp_path: Path):
    state, hm = fleet
    f = make_fleet(tmp_path / "afleet", files=3)
    backend = ActionsBackend(f.root, clock=lambda: CLOCK, probe=lambda a, p: {"ping": True, "ssh": True})
    srv, _ = serve_in_thread(app_for(state, hm, clock=lambda: LIVE_NOW, actions=backend), "127.0.0.1", 0)
    s = Sess(int(srv.server_address[1]))
    s.open()
    try:
        yield s, backend, f
    finally:
        srv.shutdown()
        srv.server_close()


def _steps(f) -> list[dict]:
    p = f.journal_dir / "relocate.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def test_page_issues_cookie_and_csrf_token(gui) -> None:
    s, _, _ = gui
    assert s.cookie.startswith("ops_s=") and len(s.csrf) == 40
    status, h, _ = s.req("GET", "/")
    assert "HttpOnly" in h["set-cookie"] and "SameSite=Strict" in h["set-cookie"]


@pytest.mark.parametrize("case", ["no-token", "bad-token", "no-cookie", "other-cookie", "bad-origin", "bad-host",
                                  "origin-0000"])
def test_csrf_origin_host_checks_answer_403_or_421(gui, case: str) -> None:
    s, backend, f = gui
    hdr: dict[str, Any] = {}
    if case == "no-token":
        hdr["X-Ops-CSRF"] = None
    elif case == "bad-token":
        hdr["X-Ops-CSRF"] = "0" * 40
    elif case == "no-cookie":
        hdr["Cookie"] = None
    elif case == "other-cookie":
        hdr["Cookie"] = "ops_s=" + "a" * 32
    elif case == "bad-origin":
        hdr["Origin"] = "http://evil.example.test"
    elif case == "bad-host":
        hdr["Host"] = "evil.example.test:8090"
    else:
        hdr["Origin"] = f"http://0.0.0.0:{s.port}"
    status, doc = s.post("plan", {"kind": "move", "role": "notes server", "target": "alphapro", "via": "drag-mouse"},
                         **hdr)
    if case == "bad-host":  # 0.13.6: a foreign Host is refused at the door (421) before the action guard runs
        assert status == 421 and doc["error"] == "misdirected"
    else:
        assert status == 403 and doc["error"] == "forbidden"
    assert backend.pending == {} and _steps(f) == []


def test_non_json_body_is_refused(gui) -> None:
    s, backend, _ = gui
    status, _ = s.post("plan", {"kind": "move"}, **{"Content-Type": "text/plain"})
    assert status == 415 and backend.pending == {}


@pytest.mark.parametrize("method", ["PUT", "DELETE", "PATCH", "OPTIONS", "GET", "HEAD"])
def test_other_verbs_on_action_endpoints_are_405(gui, method: str) -> None:
    s, backend, _ = gui
    status, h, _ = s.req(method, "/api/actions/plan", {"kind": "move"} if method in ("PUT", "PATCH") else None,
                         {"Cookie": s.cookie, "X-Ops-CSRF": s.csrf})
    assert status == 405 and h["allow"] == "POST"
    assert backend.pending == {}


def test_get_routes_stay_405_for_post(gui) -> None:
    s, _, _ = gui
    for path in ("/", "/partial", "/api/state", "/healthz"):
        status, h, _ = s.req("POST", path, {}, {"Cookie": s.cookie, "X-Ops-CSRF": s.csrf})
        assert status == 405 and h["allow"] == "GET, HEAD"


@pytest.mark.parametrize("via", ["drag-mouse", "drag-touch", "keyboard"])
def test_drag_and_keyboard_open_a_plan_and_never_execute(gui, via: str) -> None:
    s, backend, f = gui
    status, doc = s.post("plan", {"kind": "move", "role": "notes server", "role_class": "service", "target": "alphapro",
                                  "via": via})
    assert status == 200 and doc["state"] == "planned" and doc["via"] == via
    assert doc["phrase"].startswith("APPROVE MOVE notes-server fake-alphapro ")
    assert f.placement("notes-server") == "fake-airhub"
    assert not [r for r in _steps(f) if r["kind"] == "step"]
    status, doc2 = s.post("execute", {"id": doc["id"]})
    assert status == 409 and "approval card first" in doc2["error"]
    page = s.open(f"/?action={doc['id']}")
    assert 'id=approval' in page and doc["phrase"] in page and 'class="card tone-' in page
    assert "drag in progress" in page and "drop-target" in page and "ghost" in page


def test_full_move_flow_typed_approval_then_engine(gui) -> None:
    s, backend, f = gui
    _, doc = s.post("plan", {"kind": "move", "role": "feed server", "target": "airclient", "via": "drag-mouse"})
    status, bad = s.post("approve", {"id": doc["id"], "typed": doc["phrase"].lower()})
    assert status == 409 and f.placement("feed-server") == "fake-airhub"
    status, ok = s.post("approve", {"id": doc["id"], "typed": doc["phrase"]})
    assert status == 200 and ok["state"] == "approved"
    status, done = s.post("execute", {"id": doc["id"]})
    assert status == 200 and done["state"] == "moved" and f.placement("feed-server") == "fake-airclient"
    assert [x["n"] for x in done["result"]["steps"]] == list(range(1, 9))
    status, mb = s.post("move-back", {"role": "feed-server", "typed": "APPROVE MOVE-BACK feed-server"})
    assert status == 200 and mb["status"] == "moved-back" and f.placement("feed-server") == "fake-airhub"


def test_pinned_observe_only_locked_and_real_ids_are_refused(gui) -> None:
    s, backend, _ = gui
    st, d = s.post("plan", {"kind": "move", "role": "wiki library", "role_class": "pinned-policy", "target": "alphapro",
                            "via": "drag-mouse"})
    assert st == 409 and "pinned" in d["error"]
    st, d = s.post("plan", {"kind": "move", "role": "notes server", "target": "mediaserver", "via": "drag-touch"})
    assert st == 409 and "observe-only" in d["error"]
    st, d = s.post("plan", {"kind": "move", "role": "NuzeHub server", "target": "alphapro", "via": "keyboard"})
    assert st == 409 and "S23" in d["error"]
    st, d = s.post("plan", {"kind": "move", "role": "notes server", "target": "botmachine", "via": "drag-mouse"})
    assert st == 409 and "real fleet machine" in d["error"]
    assert backend.pending == {}


@pytest.mark.parametrize("kind,machine,payload,verb", [
    ("rename", "airclient", {"new_name": "AirClient2"}, "RENAME"),
    ("change-ip", "alphapro", {"address": "127.0.0.2", "iface": "thunderbolt"}, "CHANGE-IP"),
    ("merge", "airhub", {"into": "alphapro"}, "MERGE"),
    ("remove", "airclient", {}, "REMOVE"),
    ("add", "fake-newmac", {"address": "127.0.0.1"}, "ADD"),
])
def test_toolbar_actions_preview_approve_execute(gui, kind: str, machine: str, payload: dict, verb: str) -> None:
    s, backend, f = gui
    st, doc = s.post("plan", {"kind": kind, "machine": machine, "payload": payload, "via": "toolbar"})
    assert st == 200 and doc["state"] == "planned" and doc["phrase"].startswith(f"APPROVE {verb} ")
    page = s.open(f"/?action={doc['id']}&select={machine}")
    assert 'id=approve-typed' in page and doc["phrase"] in page
    st, _ = s.post("execute", {"id": doc["id"]})
    assert st == 409
    st, a = s.post("approve", {"id": doc["id"], "typed": doc["phrase"]})
    assert st == 200 and a["state"] == "approved"
    st, done = s.post("execute", {"id": doc["id"]})
    assert st == 200 and done["state"] == "done", done
    page = s.open(f"/?action={doc['id']}")
    assert 'data-state=done' in page
    acts = [json.loads(x) for x in (f.journal_dir / "relocate.jsonl").read_text().splitlines()
            if '"kind":"action"' in x]
    assert acts[-1]["status"] == "done"


def test_cancel_drops_the_plan(gui) -> None:
    s, backend, f = gui
    _, doc = s.post("plan", {"kind": "rename", "machine": "airclient", "payload": {"new_name": "Zed"}, "via": "toolbar"})
    st, c = s.post("cancel", {"id": doc["id"]})
    assert st == 200 and c["state"] == "cancelled"
    st, _ = s.post("approve", {"id": doc["id"], "typed": doc["phrase"]})
    assert st == 409


def test_actions_off_without_a_fleet(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    srv, _ = serve_in_thread(app_for(state, hm, clock=lambda: LIVE_NOW), "127.0.0.1", 0)
    try:
        s = Sess(int(srv.server_address[1]))
        page = s.open()
        assert s.csrf == "" and "Actions are off" in page and "<form" not in page
        st, d = s.post("plan", {"kind": "move"})
        assert st == 403
    finally:
        srv.shutdown()
        srv.server_close()


def test_bind_refusal_reports_the_current_version() -> None:
    for bad in ("0.0.0.0", "::", "192.0.2.10"):
        with pytest.raises(NotLoopback) as ei:
            check_host(bad)
        msg = str(ei.value)
        assert "ops-web 0.14.5" in msg and all(old not in msg for old in ("0.14.4", "0.14.3", "0.14.2", "0.13.11", "0.1.0", "0.7.0", "0.8.0", "0.9.0", "0.11.0", "0.12.0", "0.12.1", "0.12.2", "0.13.6", "0.13.7", "0.13.8", "0.13.9"))


def test_partial_budget_and_no_white_with_actions(gui) -> None:
    s, backend, _ = gui
    _, doc = s.post("plan", {"kind": "move", "role": "notes server", "target": "alphapro", "via": "drag-mouse"})
    for path in ("/partial", f"/partial?action={doc['id']}&select=airhub", f"/?action={doc['id']}&theme=github-dark"):
        st, _, b = s.req("GET", path)
        assert st == 200 and len(b) < 30 * 1024, (path, len(b))
        assert not re.search(rb"#fff(fff)?\b", b, re.I)
    css = assets.stylesheet().decode()
    assert ".mrow[aria-selected=\"true\"]" in css and "color: var(--on-accent)" in css
    assert ".act:focus-visible" in css


def test_js_uses_pointer_events_keyboard_and_csrf_posts_only_to_actions() -> None:
    js = assets.script("ops.js").decode()
    for needle in ("pointerdown", "pointermove", "pointerup", "pointercancel", "pointerType", "'drag-touch'",
                   "'drag-mouse'", "'keyboard'", "ev.key === 'm'", "X-Ops-CSRF", "credentials: 'same-origin'"):
        assert needle in js, needle
    assert re.findall(r"fetch\('([^']+)'", js) == ["/api/actions/", "/partial"]
    assert "XMLHttpRequest" not in js and "sendBeacon" not in js and "draggable" not in js


def test_render_marks_pinned_observe_and_movable() -> None:
    html = render.card({"id": "airhub", "tone": "ok", "observe_only": False, "badge": "Online", "addresses": [],
                        "metrics": [], "drives": [], "apps": [], "tb_peers": [], "reason": "", "state": "online",
                        "name": "AirHub", "glyph": "AH", "model": "m", "link_tone": "ok", "link": "TB", "uptime": "1d",
                        "roles": [{"name": "ops collector", "class": "service", "glyph": "S", "pinned": False,
                                   "tone": "ok"},
                                  {"name": "remote-access hub", "class": "pinned-policy", "glyph": "P",
                                   "pinned": True, "tone": "ok"}]}, {}, "airhub")
    assert 'data-role="ops-collector" data-movable="true"' in html
    assert 'data-pinned="true"' in html and 'aria-selected="true"' in html and 'data-drop="true"' in html


def test_backend_maps_cards_to_stand_ins(tmp_path: Path) -> None:
    f = make_fleet(tmp_path / "f", files=2)
    b = ActionsBackend(f.root, clock=lambda: CLOCK)
    assert b.host_for("alphapro") == "fake-alphapro" and b.host_for("fake-airhub") == "fake-airhub"
    with pytest.raises(ActionError):
        b.host_for("botmachine")
