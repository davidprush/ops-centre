"""0.13.1: machine-card launcher buttons (btop / ops in Ghostty, this Mac only, through ``ops-agent launch``): plan is a
dry-run, typed phrase, CSRF-gated POST; the startup line names the live parts. A fake agent stands in for the Mac."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_actions_web import Sess
from webhelpers import LIVE_NOW, build_state

from ops_web import __version__, cli
from ops_web.actions import ActionError
from ops_web.launch_actions import LaunchBackend, card_row
from ops_web.server import app_for, serve_in_thread


class FakeAgent:
    def __init__(self, host: str = "airhub") -> None:
        self.host = host
        self.calls: list[list[str]] = []

    def __call__(self, argv: list[str]) -> tuple[int, str]:
        self.calls.append(argv)
        words = argv[1:]
        if words == ["models", "--json"]:
            return 0, json.dumps({"schema": "ops-models/1", "host": self.host})
        if words[:1] == ["launch"]:
            mac, tool = words[words.index("--mac") + 1], words[words.index("--tool") + 1]
            cmd = ["/usr/bin/open", "-na", "Ghostty", "--args", "--theme=HUDdy", "-e", tool]
            return 0, json.dumps({"argv": cmd, "dry_run": "--dry-run" in words, "mac": mac})
        return 3, "refused"


def launches(fa: FakeAgent) -> list[list[str]]:
    return [c for c in fa.calls if c[1:2] == ["launch"]]


def test_plan_is_a_dry_run_and_nothing_starts_until_the_phrase():
    fa = FakeAgent()
    b = LaunchBackend("/x/ops-agent", runner=fa)
    p = b.plan({"kind": "launch-btop", "via": "launch-row", "params": {"host": "airhub"}})
    assert p["ok"] and p["id"].startswith("gl-") and p["phrase"] == "open btop on airhub"
    assert any("command: /usr/bin/open -na Ghostty" in line for line in p["preview"])
    assert [c[-1] for c in launches(fa)] == ["--dry-run"]  # the plan only asked the agent for its argv
    with pytest.raises(ActionError, match="approval card first"):
        b.execute(p["id"])
    for typed in ("", "open btop", "OPEN BTOP ON AIRHUB", "open ops on airhub"):
        with pytest.raises(ActionError):
            b.approve(p["id"], typed)
    assert len(launches(fa)) == 1
    b.approve(p["id"], p["phrase"])
    assert b.execute(p["id"])["state"] == "done"
    assert launches(fa)[-1][1:] == ["launch", "--mac", "airhub", "--tool", "btop"]  # real run: no --dry-run


def test_ops_tool_and_cancel():
    b = LaunchBackend("/x/ops-agent", runner=FakeAgent())
    p = b.plan({"kind": "launch-ops", "params": {}})
    assert p["phrase"] == "open ops on airhub"
    assert b.cancel(p["id"])["state"] == "cancelled"
    with pytest.raises(ActionError):
        b.approve(p["id"], p["phrase"])


@pytest.mark.parametrize("req", [
    {"kind": "launch-btop", "params": {"host": "alphapro"}},
    {"kind": "launch-shell", "params": {}},
    {"kind": "models-pull", "params": {}}])
def test_other_macs_and_tools_are_refused(req):
    with pytest.raises(ActionError):
        LaunchBackend("/x/ops-agent", runner=FakeAgent()).plan(req)


def test_backend_only_on_the_three_macs():
    with pytest.raises(ActionError, match="AirHub, AlphaPro or AirClient"):
        LaunchBackend("/x/ops-agent", runner=FakeAgent(host="botmachine"))
    with pytest.raises(ActionError):
        LaunchBackend("/x/ops-agent", runner=lambda argv: (1, ""))


def test_a_refused_dry_run_blocks_approval():
    class Refusing(FakeAgent):
        def __call__(self, argv: list[str]) -> tuple[int, str]:
            if argv[1:2] == ["launch"]:
                return 4, "refused"
            return super().__call__(argv)

    b = LaunchBackend("/x/ops-agent", runner=Refusing())
    p = b.plan({"kind": "launch-btop", "params": {}})
    assert p["ok"] is False
    with pytest.raises(ActionError):
        b.approve(p["id"], p["phrase"])


def test_card_row_enabled_only_on_this_mac():
    mine, other = card_row("airhub", "airhub"), card_row("alphapro", "airhub")
    assert 'data-lact="launch-btop"' in mine and 'data-lact="launch-ops"' in mine and "disabled" not in mine
    assert other == ""  # 0.14.0: the other Macs' cards show no launcher
    assert card_row("mediaserver", "airhub") == ""


def test_launchers_over_http_and_on_the_cards(tmp_path: Path):
    state, hm = build_state(tmp_path)
    app = app_for(state, hm, clock=lambda: LIVE_NOW)
    srv, _ = serve_in_thread(app, "127.0.0.1", 0)
    try:
        s = Sess(int(srv.server_address[1]))
        assert json.loads(s.req("GET", "/healthz")[2])["launch"] == "off"
        assert s.post("plan", {"kind": "launch-btop", "params": {}})[0] in (403, 409, 503)
        fa = FakeAgent()
        app.launch_actions = LaunchBackend("/x/ops-agent", runner=fa)
        assert json.loads(s.req("GET", "/healthz")[2])["launch"] == "csrf-loopback"
        page = s.open()
        assert "data-lact=launch-btop data-lp-host=airhub>" in page  # the page is compacted: safe attribute quotes drop
        assert "data-lp-host=alphapro" not in page  # 0.14.0: no launcher on the other Macs' cards
        code, p = s.post("plan", {"kind": "launch-btop", "params": {"host": "airhub"}})
        assert code == 200 and p["id"].startswith("gl-")
        card = s.open(f"/?action={p['id']}")
        assert "<code>open btop on airhub</code>" in card and 'id="approve-typed"' in card
        assert s.post("approve", {"id": p["id"], "typed": "nope"})[0] == 409
        assert s.post("approve", {"id": p["id"], "typed": p["phrase"]})[0] == 200
        assert s.post("execute", {"id": p["id"]})[0] == 200
        assert s.post("plan", {"kind": "launch-btop", "params": {"host": "alphapro"}})[0] == 409
        code, _ = s.post("plan", {"kind": "launch-ops", "params": {}}, **{"X-Ops-CSRF": "bad"})
        assert code in (403, 409)
    finally:
        srv.shutdown()
        srv.server_close()


def test_startup_line_names_the_live_parts(tmp_path: Path):
    state, hm = build_state(tmp_path)
    app = app_for(state, hm, clock=lambda: LIVE_NOW)
    assert cli.startup_line(app, "127.0.0.1", 8090) == \
        f"ops-web {__version__}: read-only, listening on http://127.0.0.1:8090/ (GET/HEAD only; Ctrl-C stops)"
    app.models_actions = LaunchBackend("/x/ops-agent", runner=FakeAgent())  # any non-None backend
    app.launch_actions = app.models_actions
    app.deploy = object()
    line = cli.startup_line(app, "127.0.0.1", 8090)
    assert "read-only" not in line and "GET/HEAD only" not in line
    assert "live: deploy, models, launchers;" in line and "loopback only" in line and "typed phrase" in line


def test_live_config_accepts_launch_agent(tmp_path: Path):
    live = tmp_path / "live.json"
    live.write_text(json.dumps({"schema": "ops-web-live/1", "launch_agent": "/x/ops-agent"}))
    ns = cli.parser().parse_args(["serve", "--live-config", str(live), "--state-dir", str(tmp_path)])
    cli.apply_live_config(ns)
    assert ns.launch_agent == "/x/ops-agent"


def test_library_tile_shows_the_note_count_and_muted_no_data():
    from ops_web.view import tiles_view

    rows = tiles_view({"library": {"primary": {"host": "airhub", "age_s": 7200, "checksum": "abcdef012345", "notes": 42}}}, {})
    lib = {r["k"]: r["v"] for r in rows["library"]}  # 0.14.0: one fact per row, nothing wraps unevenly
    assert [r["k"] for r in rows["library"]] == ["Primary", "Last change", "Notes", "Checksum"]
    assert lib["Primary"] == "airhub" and lib["Notes"] == "42" and lib["Checksum"] == "abcdef012345"
    assert tiles_view({}, {})["library"] == [{"k": "Status", "v": "no data yet", "tone": "muted"}]


def test_second_backend_reuses_the_host_and_makes_no_probe():
    fa = FakeAgent()
    b = LaunchBackend("/x/ops-agent", runner=fa, host="airhub")
    assert b.host == "airhub" and fa.calls == []
    with pytest.raises(ActionError):
        LaunchBackend("/x/ops-agent", runner=fa, host="botmachine")


def test_start_up_probe_is_bounded(monkeypatch):
    from ops_web import models_actions

    seen: list[float] = []

    def fake_run(argv, timeout=3600):
        seen.append(timeout)
        return 0, json.dumps({"host": "airhub"})

    monkeypatch.setattr(models_actions, "_run", fake_run)
    assert models_actions.ModelsBackend("/x/ops-agent").host == "airhub"
    assert seen == [models_actions.PROBE_TIMEOUT_S] and models_actions.PROBE_TIMEOUT_S <= 30
