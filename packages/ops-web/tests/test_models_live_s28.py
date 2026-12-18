"""S28 (0.13.0): live Models actions on this Mac (Pull / Unload: plan -> typed phrase -> run; swap guard on pulls),
over HTTP behind the S15 CSRF + loopback gate. Simulated: a fake ``ops-agent`` runner stands in for the Mac's agent."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from test_actions_web import Sess
from webhelpers import LIVE_NOW, build_state

from ops_web.actions import ActionError
from ops_web.models_actions import ModelsBackend, strip
from ops_web.server import app_for, serve_in_thread


class FakeAgent:
    def __init__(self, swap_ok: bool = True) -> None:
        self.swap_ok = swap_ok
        self.calls: list[list[str]] = []

    def __call__(self, argv: list[str]) -> tuple[int, str]:
        self.calls.append(argv)
        words = argv[1:]
        if words == ["models", "--json"]:
            return 0, json.dumps({"schema": "ops-models/1", "host": "airhub"})
        if words[:2] == ["models", "pull"] and "--approve" not in words:
            m = words[words.index("--model") + 1]
            check = {"ok": self.swap_ok, "reason": "" if self.swap_ok else "swap 1.56M above the guard"}
            return 0, json.dumps({"action": "pull", "check": check,
                                  "approval": f"pull {m} on airhub" if self.swap_ok else None})
        if words[:2] == ["models", "pull"]:
            return 0, json.dumps({"status": "pulled"})
        if words[:2] == ["models", "unload"]:
            return 0, json.dumps({"status": "unloaded"})
        return 3, "refused"


def test_pull_needs_the_exact_phrase_then_runs():
    fa = FakeAgent()
    b = ModelsBackend("/x/ops-agent", runner=fa)
    p = b.plan({"kind": "models-pull", "params": {"model": "qwen3:8b", "size_gb": "5.2"}})
    assert p["ok"] and p["phrase"] == "pull qwen3:8b on airhub" and p["id"].startswith("gm-")
    for typed in ("", "APPROVE", p["phrase"].upper()):
        with pytest.raises(ActionError):
            b.approve(p["id"], typed)
    with pytest.raises(ActionError, match="approval card first"):
        b.execute(p["id"])
    assert not any("--approve" in c for c in fa.calls)
    b.approve(p["id"], p["phrase"])
    assert b.execute(p["id"], wait=True)["state"] == "done"
    assert fa.calls[-1][-2:] == ["--approve", "pull qwen3:8b on airhub"]


def test_swap_guard_refuses_the_pull_plan():
    b = ModelsBackend("/x/ops-agent", runner=FakeAgent(swap_ok=False))
    p = b.plan({"kind": "models-pull", "params": {"model": "qwen3:8b", "size_gb": "5"}})
    assert p["ok"] is False and "swap" in p["checks"][0]["detail"]
    with pytest.raises(ActionError):
        b.approve(p["id"], p["phrase"])


def test_unload_phrase_and_run():
    b = ModelsBackend("/x/ops-agent", runner=FakeAgent())
    p = b.plan({"kind": "models-unload", "params": {"model": "qwen3:8b"}})
    assert p["phrase"] == "unload qwen3:8b on airhub"
    b.approve(p["id"], p["phrase"])
    assert b.execute(p["id"], wait=True)["state"] == "done"


@pytest.mark.parametrize("req", [
    {"kind": "models-pull", "params": {"model": "x; rm -rf ~", "size_gb": "1"}},
    {"kind": "models-pull", "params": {"model": "qwen3:8b"}},
    {"kind": "models-pull", "params": {"model": "qwen3:8b", "size_gb": "9999"}},
    {"kind": "models-unload", "params": {"model": "qwen3:8b", "host": "alphapro"}},
    {"kind": "models-delete", "params": {"model": "qwen3:8b"}}])
def test_bad_requests_are_refused(req):
    with pytest.raises(ActionError):
        ModelsBackend("/x/ops-agent", runner=FakeAgent()).plan(req)


def test_backend_needs_an_answering_agent():
    with pytest.raises(ActionError):
        ModelsBackend("/x/ops-agent", runner=lambda argv: (1, ""))


def test_strip_buttons():
    doc: dict[str, Any] = {"hosts": [{"host": "airhub", "ollama": {"models": [{"name": "a:1", "loaded": True},
                                                                           {"name": "b:2", "loaded": False}]}}],
                           "catalog": [{"name": "c:3", "size_gb": 2.5}, {"name": "a:1", "size_gb": 1}]}
    html = strip(doc, "airhub")
    assert 'data-mact="models-unload" data-mp-model="a:1"' in html and "Unload b:2" not in html
    assert 'data-mact="models-pull" data-mp-model="c:3" data-mp-size="2.5"' in html and "Pull a:1" not in html
    assert strip({}, "airhub") == ""


def test_models_actions_over_http(tmp_path: Path):
    state, hm = build_state(tmp_path)
    app = app_for(state, hm, clock=lambda: LIVE_NOW)
    srv, _ = serve_in_thread(app, "127.0.0.1", 0)
    try:
        s = Sess(int(srv.server_address[1]))
        assert json.loads(s.req("GET", "/healthz")[2])["models"] == "off"
        app.models_actions = ModelsBackend("/x/ops-agent", runner=FakeAgent())
        s.open()
        code, p = s.post("plan", {"kind": "models-unload", "params": {"model": "qwen3:8b"}})
        assert code == 200 and p["id"].startswith("gm-")
        card = s.open(f"/?action={p['id']}")
        assert "<code>unload qwen3:8b on airhub</code>" in card and 'id="approve-typed"' in card
        assert s.post("approve", {"id": p["id"], "typed": "nope"})[0] == 409
        assert s.post("approve", {"id": p["id"], "typed": p["phrase"]})[0] == 200
        assert s.post("execute", {"id": p["id"]})[0] == 200
        code, _ = s.post("plan", {"kind": "models-unload", "params": {"model": "q"}}, **{"X-Ops-CSRF": "bad"})
        assert code in (403, 409)
    finally:
        srv.shutdown()
        srv.server_close()
