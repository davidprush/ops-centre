"""ops-web 0.9.0 (S18): the Research card. Observe (suitability per Mac, usage / cap state, defaults), then role,
local and online plans over the same CSRF + loopback-gated endpoints, with a stub Ollama, a stub Second Brain CLI, a
decoy vault, a scratch exchange root and a webhook stub on its own loopback port. /partial stays within budget."""

from __future__ import annotations

import json
import re
import sys
import threading
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
from test_actions_web import Sess
from webhelpers import LIVE_NOW, TOOLS, build_state

from ops_web import assets, render
from ops_web.actions import ActionError
from ops_web.research_card import ResearchBackend, research_view
from ops_web.server import NotLoopback, app_for, check_host, serve_in_thread

sys.path.insert(0, str(TOOLS))
import modelsfixtures  # noqa: E402

KEY = "whk_" + "Lp4Rt8Vn" * 4  # made up; must never reach a page, an API answer or a journal
LIMIT = 30 * 1024
HEADROOM = 2048
LIVE_PORTS = (11434, 1234, 8090)


class Stub:
    def __init__(self, kind: str) -> None:
        self.kind, self.seen = kind, []  # type: ignore[var-annotated]
        stub = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a: Any) -> None:
                pass

            def do_POST(self) -> None:  # noqa: N802
                n = int(self.headers.get("Content-Length") or 0)
                stub.seen.append((self.path, json.loads(self.rfile.read(n) or b"null"), dict(self.headers)))
                out = {"response": "A heat pump moves heat [1]."} if stub.kind == "ollama" else {"ok": True}
                body = json.dumps(out).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = int(self.srv.server_address[1])
        assert self.port not in LIVE_PORTS
        self.url = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def close(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()


def write_status(root: Path, usage: float = 31.5, cap: str = "OK", **extra: Any) -> None:
    root.mkdir(parents=True, exist_ok=True)
    doc = {"schema": "grokbot-status/1", "weekly_usage_pct": usage, "cap_state": cap,
           "reset_et": "2026-12-05T05:52:00Z",
           "written_at": (datetime.now(UTC) - timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ"), **extra}
    (root / "grokbot-status.json").write_text(json.dumps(doc))


def make_config(tmp: Path, ollama: str, hook: str, **over: Any) -> Path:
    vault = tmp / "decoy-vault"
    vault.mkdir(parents=True, exist_ok=True)
    brain = tmp / "bin" / "brain"
    brain.parent.mkdir(exist_ok=True)
    brain.write_text('#!/bin/zsh\nprint -r -- \'[{"wid": 1, "title": "Heat pump", '
                     '"url": "https://en.wikipedia.org/wiki/Heat_pump", "snip": "moves heat"}]\'\n')
    brain.chmod(0o755)
    attach = tmp / "attach"
    attach.mkdir(exist_ok=True)
    (attach / "brief.md").write_text("context")
    fleet = tmp / "ops-models.json"
    fleet.write_text(json.dumps(modelsfixtures.fleet_models("demo")))
    root = tmp / "exchange"
    write_status(root)
    cfg = {"exchange_root": str(root), "journal": str(tmp / "rj"), "role_file": str(tmp / "role.json"),
           "fleet": str(fleet), "model": "qwen3:8b", "models": {"lmstudio_fallback": False},
           "ollama_url": ollama, "vault": str(vault), "brain": str(brain), "attach_dir": str(attach),
           "webhook_url": hook + "/hook", **over}
    p = tmp / "research.json"
    p.write_text(json.dumps(cfg))
    return p


def _serve(state: Path, hm: Path, **backends: Any) -> tuple[Any, Sess]:
    srv, _ = serve_in_thread(app_for(state, hm, clock=lambda: LIVE_NOW, **backends), "127.0.0.1", 0)
    s = Sess(int(srv.server_address[1]))
    s.open()
    return srv, s


@pytest.fixture
def rweb(fleet: tuple[Path, Path], tmp_path: Path) -> Iterator[tuple[Sess, ResearchBackend, dict[str, Any]]]:
    state, hm = fleet
    (state / "models.json").write_text(json.dumps(modelsfixtures.fleet_models("demo")))
    ol, hk = Stub("ollama"), Stub("webhook")
    rb = ResearchBackend(make_config(tmp_path, ol.url, hk.url), key=lambda: KEY)
    srv, s = _serve(state, hm, research=rb)
    try:
        yield s, rb, {"ollama": ol, "hook": hk, "tmp": tmp_path, "state": state}
    finally:
        srv.shutdown()
        srv.server_close()
        ol.close()
        hk.close()


def card(html: str) -> str:
    i = html.index('<section class="keys" id="research"')
    return html[i:]


def wait(rb: ResearchBackend, aid: str) -> dict[str, Any]:
    for _ in range(400):
        en = rb.get(aid)
        assert en is not None
        if en["state"] not in ("running", "approved"):
            return en
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_card_at_rest_shows_suitability_usage_and_defaults(rweb) -> None:
    s, _, _ = rweb
    page = s.open()
    c = card(page)
    assert page.index('id="deploy"') < page.index('id="research"') if 'id="deploy"' in page else True
    assert "local model first · AlphaPro default" in c
    assert re.search(r'data-rrow="alphapro" tabindex="0"><td>AlphaPro ★</td><td>23 GB</td><td>0 MB</td>'
                     r'<td>3 models</td><td>up</td>', c)
    assert re.search(r'data-rrow="airhub" tabindex="0"><td>AirHub</td><td>14.5 GB</td><td>0 MB</td><td>2 models</td>'
                     r'<td>n/a</td>', c)  # LM Studio absent: a muted dash
    assert "Grok Bot usage <b>31.5%</b> · cap <b>OK</b> · resets Sat Dec 5, 12:52 AM ET · status 20 min old" in c
    assert "botmachine" not in c.lower() and "mediaserver" not in c.lower()
    assert 'id="approval"' not in c and "data-ract" not in c  # nothing selected yet


def test_selected_row_and_local_preview_on_a_live_mac_is_preview_only(rweb) -> None:
    s, rb, env = rweb
    c = card(s.open("/?rrow=alphapro"))
    assert 'data-rrow="alphapro" tabindex="0" aria-selected="true"' in c
    for label in ("Local preview", "Grok Bot online preview", "Assign research role"):
        assert f'data-rp-host="alphapro">{label}</button>' in c
    code, p = s.post("plan", {"kind": "research-local", "params": {"host": "alphapro", "question": "Heat pumps?"}})
    assert code == 200 and p["id"].startswith("gr-") and p["preview_only"] and p["phrase"] == ""
    view = card(s.open(f"/?rrow=alphapro&action={p['id']}"))
    assert 'data-rrow="alphapro" tabindex="0" aria-selected="true"' in view  # the table stays visible
    assert "preview only" in view and "qwen3:8b" in view and 'data-op="approve"' not in view
    assert s.post("approve", {"id": p["id"], "typed": "CONFIRM LOCAL RESEARCH " + p["plan_sha256"][:8]})[0] == 409
    assert env["ollama"].seen == []


def test_local_job_on_a_scratch_mac_writes_a_note_after_the_phrase(rweb) -> None:
    s, rb, env = rweb
    _, p = s.post("plan", {"kind": "research-local", "params": {"host": "fake-alphapro", "question": "Heat pumps?"}})
    assert p["ok"] and p["phrase"].startswith("CONFIRM LOCAL RESEARCH ")
    view = card(s.open(f"/?action={p['id']}"))
    assert "Approval needed" in view and f"<code>{p['phrase']}</code>" in view
    assert s.post("approve", {"id": p["id"], "typed": "wrong"})[0] == 409
    assert s.post("execute", {"id": p["id"]})[0] == 409
    assert s.post("approve", {"id": p["id"], "typed": p["phrase"]})[0] == 200
    assert s.post("execute", {"id": p["id"]})[0] == 200
    en = wait(rb, p["id"])
    assert en["state"] == "done", en
    notes = list((env["tmp"] / "decoy-vault" / "Research").glob("research-heat-pumps-*.md"))
    assert len(notes) == 1 and "leaves_macs: false" in notes[0].read_text()
    (path, body, _), = env["ollama"].seen
    assert path == "/api/generate" and body["keep_alive"] == 0
    assert "done" in card(s.open(f"/?action={p['id']}"))
    assert env["hook"].seen == []  # local research never rings anything


def test_online_job_lands_in_the_test_root_and_rings_the_stub(rweb) -> None:
    s, rb, env = rweb
    _, p = s.post("plan", {"kind": "research-online", "params": {"host": "alphapro", "question": "Rebates 2027?",
                                                                   "attach": "brief.md", "wake": "1"}})
    assert p["ok"] and p["phrase"].startswith("APPROVE ONLINE RESEARCH ")
    view = card(s.open(f"/?action={p['id']}"))
    assert "weekly usage 31.5% · cap OK" in view and "brief.md" in view
    assert s.post("approve", {"id": p["id"], "typed": p["phrase"]})[0] == 200
    s.post("execute", {"id": p["id"]})
    en = wait(rb, p["id"])
    assert en["state"] == "done" and "rang: HTTP 200 (a run started" in en["result"]["detail"]
    to = env["tmp"] / "exchange" / "to-bots" / "research"
    (req,) = list(to.glob("research-*.json"))
    assert json.loads(req.read_text())["attachments"] == ["brief.md"] and (to / req.stem / "brief.md").is_file()
    (path, body, hdr), = env["hook"].seen
    assert path == "/hook" and body["request"] == req.name and hdr["Authorization"] == f"Bearer {KEY}"
    after = [s.open(f"/?action={p['id']}"), s.req("GET", f"/partial?action={p['id']}")[2].decode(),
             s.req("GET", "/api/state")[2].decode(), (env["tmp"] / "rj" / "research.jsonl").read_text()]
    for text in after:
        assert KEY not in text


@pytest.mark.parametrize(("usage", "cap"), [(44.0, "OK"), (45.0, "OK"), (20.0, "no new stages"), (20.0, "hard stop")])
def test_online_cap_refusal_fixtures(rweb, usage: float, cap: str) -> None:
    s, rb, env = rweb
    write_status(env["tmp"] / "exchange", usage, cap)
    c = card(s.open())
    assert "online refused" in c and f"cap <b class=\"warn\">{cap}</b>" in c
    _, p = s.post("plan", {"kind": "research-online", "params": {"host": "alphapro", "question": "Rebates 2027?"}})
    assert not p["ok"]
    view = card(s.open(f"/?action={p['id']}"))
    assert "refused" in view and 'data-op="approve"' not in view
    assert s.post("approve", {"id": p["id"], "typed": p["phrase"]})[0] == 409
    assert not (env["tmp"] / "exchange" / "to-bots").exists() and env["hook"].seen == []


def test_configurable_threshold_and_unavailable_status(fleet: tuple[Path, Path], tmp_path: Path) -> None:
    state, hm = fleet
    cfgp = make_config(tmp_path, "http://127.0.0.1:9", "http://127.0.0.1:9",
                       thresholds={"no_new_stages_pct": 30, "hard_stop_pct": 35})
    rb = ResearchBackend(cfgp, key=lambda: KEY)
    v = research_view({}, [], rb)
    assert v["usage"]["online_ok"] is False and "30%" in v["usage"]["verdict"]
    (tmp_path / "exchange" / "grokbot-status.json").unlink()
    html = __import__("ops_web.research_card", fromlist=["render"]).render(research_view({}, [], rb))
    assert "Grok Bot usage <b>n/a</b> · unavailable: no status file yet · online research off" in html
    srv, s = _serve(state, hm, research=rb)
    try:
        _, p = s.post("plan", {"kind": "research-online", "params": {"question": "Rebates 2027?"}})
        assert not p["ok"] and p["machine"] == "alphapro"  # default machine
    finally:
        srv.shutdown()
        srv.server_close()


def test_role_plan_approve_journal_and_live_preview(rweb) -> None:
    s, rb, env = rweb
    _, live = s.post("plan", {"kind": "research-role", "params": {"host": "alphapro"}})
    assert live["preview_only"] and "preview only" in card(s.open(f"/?action={live['id']}"))
    _, p = s.post("plan", {"kind": "research-role", "params": {"host": "fake-alphapro"}})
    assert p["phrase"] == f"APPROVE RESEARCH ROLE fake-alphapro {p['plan_sha256'][:8]}"
    assert s.post("approve", {"id": p["id"], "typed": p["phrase"][:-1]})[0] == 409
    assert not (env["tmp"] / "role.json").exists()
    assert s.post("approve", {"id": p["id"], "typed": p["phrase"]})[0] == 200
    s.post("execute", {"id": p["id"]})
    assert wait(rb, p["id"])["state"] == "done"
    role = env["tmp"] / "role.json"
    assert json.loads(role.read_text())["machine"] == "fake-alphapro" and oct(role.stat().st_mode)[-3:] == "600"
    j = env["tmp"] / "rj" / "research.jsonl"
    assert oct(j.stat().st_mode)[-3:] == "600" and oct(j.parent.stat().st_mode)[-3:] == "700"
    events = [json.loads(x)["event"] for x in j.read_text().splitlines()]
    assert events[-3:] == ["approve", "role-assigned", "refused"] or "role-assigned" in events
    for bad in ("botmachine", "evil.example", "../x"):
        assert s.post("plan", {"kind": "research-role", "params": {"host": bad}})[0] == 409


def test_collector_writes_do_not_expire_a_pending_role_approval(rweb) -> None:
    s, rb, env = rweb
    _, p = s.post("plan", {"kind": "research-role", "params": {"host": "fake-airhub"}})
    assert s.post("approve", {"id": p["id"], "typed": p["phrase"]})[0] == 200
    for _ in range(3):  # three collector cycles rewrite the cache while the approval waits
        build_state(env["state"].parent, usage=91.0)
        (env["state"] / "models.json").write_text(json.dumps(modelsfixtures.fleet_models("swap")))
        write_status(env["tmp"] / "exchange", 33.0)
        assert s.req("GET", "/partial")[0] == 200
    s.post("execute", {"id": p["id"]})
    assert wait(rb, p["id"])["state"] == "done"


@pytest.mark.parametrize("op", ["plan", "approve", "execute", "cancel"])
def test_research_verbs_are_csrf_and_loopback_gated(rweb, op: str) -> None:
    s, rb, _ = rweb
    _, p = s.post("plan", {"kind": "research-role", "params": {"host": "fake-airclient"}})
    body = {"kind": "research-role", "params": {"host": "fake-airclient"}, "id": p["id"], "typed": p["phrase"]}
    assert s.post(op, body, **{"X-Ops-CSRF": ""})[0] == 403
    assert s.post(op, body, **{"X-Ops-CSRF": "0" * 40})[0] == 403
    assert s.post(op, body, Origin="http://evil.example")[0] == 403
    assert s.post(op, body, Host="evil.example:8090")[0] == 421  # 0.13.6: refused at the door (Host allowlist)
    assert s.post(op, body, Cookie="")[0] == 403
    assert s.req("GET", f"/api/actions/{op}")[0] == 405
    assert rb.get(p["id"])["state"] == "planned"  # type: ignore[index]


def test_research_off_is_503_and_read_only_card(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    (state / "models.json").write_text(json.dumps(modelsfixtures.fleet_models("demo")))
    from ops_agent.relocfleet import make_fleet
    from ops_web.actions import ActionsBackend

    f = make_fleet(state.parent / "afleet", files=3)
    ab = ActionsBackend(f.root, probe=lambda a, p: {"ping": True, "ssh": True})
    srv, s = _serve(state, hm, actions=ab)
    try:
        assert s.post("plan", {"kind": "research-local", "params": {"question": "x y z"}})[0] == 503
        assert s.post("approve", {"id": "gr-0000000000", "typed": "x"})[0] == 503
        c = card(s.open("/?rrow=alphapro"))
        assert "Read-only: start ops-web with --research-config" in c and "data-ract" not in c
        assert "AlphaPro ★" in c
    finally:
        srv.shutdown()
        srv.server_close()


def test_bind_refusal_reports_090() -> None:
    with pytest.raises(NotLoopback, match=r"ops-web 0\.14\.6 binds to loopback only"):
        check_host("0.0.0.0")
    assert "ops-web 0.14.6" in render.legend()


def test_bad_config_and_bad_params_are_refused(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("[1]")
    with pytest.raises(ActionError):
        ResearchBackend(bad)
    rb = ResearchBackend(make_config(tmp_path, "http://127.0.0.1:9", "http://127.0.0.1:9"), key=lambda: KEY)
    for req in ({"kind": "research-nope"}, {"kind": "research-online", "params": {"question": "q"}},
                {"kind": "research-online", "params": {"question": "long enough", "attach": "../etc/passwd"}},
                {"kind": "research-online", "params": {"question": "long enough", "attach": "missing.pdf"}},
                {"kind": "research-local", "params": {"question": "key sk-ant-" + "x" * 40}}):
        with pytest.raises(ActionError):
            rb.plan(req)
    assert KEY not in (tmp_path / "rj" / "research.jsonl").read_text()
    assert "sk-ant-" + "x" * 40 not in (tmp_path / "rj" / "research.jsonl").read_text()


def test_partial_budget_at_rest_and_with_a_research_plan_open(rweb) -> None:
    """Populated Models card (the 0.8.0 page was already 29,215 B here): under the 30 KB hard limit, and the Research
    card adds at most 1,100 B at rest / 2,600 B with a plan open. The 2,048 B headroom is checked in the S17 budget
    condition by test_partial_budget_with_every_card_and_plans_open."""
    s, rb, _ = rweb
    _, lp = s.post("plan", {"kind": "research-local", "params": {"host": "alphapro", "question": "Q" * 400}})
    _, op = s.post("plan", {"kind": "research-online", "params": {"host": "alphapro", "question": "W" * 1900,
                                                                    "attach": "brief.md"}})
    sizes = {}
    for path in ("/partial", "/partial?rrow=alphapro", f"/partial?rrow=alphapro&action={lp['id']}",
                 f"/partial?action={op['id']}"):
        code, _, body = s.req("GET", path)
        sizes[path] = len(body)
        text = body.decode()
        rc = len(text[text.index('id="research"'):].encode())
        assert code == 200 and len(body) < LIMIT, (path, len(body))
        assert rc <= (1100 if path == "/partial" else 2600), (path, rc)
    print("S18-partial-sizes", json.dumps(sizes))


def test_zero_white_and_keyboard_path(rweb) -> None:
    s, _, _ = rweb
    js = assets.script("ops.js").decode()
    css = assets.stylesheet().decode()
    assert "tr[data-rrow]" in js and "data-ract" in js and ".rfld" in js
    page = s.open("/?rrow=airhub")
    for text in (page, css, js):
        assert "#ffffff" not in text.lower() and "#fff;" not in text.lower()
    assert 'data-rrow="airhub" tabindex="0"' in page


def test_partial_budget_with_every_card_and_plans_open(fleet: tuple[Path, Path], tmp_path: Path) -> None:
    """Actions, Keys, Deploy and Research all on (the S17 budget condition: no model inventory), with a Deploy row, a
    Deploy plan or a Research plan open; the Research card itself stays small."""
    import stubsshush

    from ops_agent.deployfix import make_deploy_fleet
    from ops_agent.relocfleet import make_fleet
    from ops_web.actions import ActionsBackend
    from ops_web.deploy_card import DeployBackend
    from ops_web.keys_card import KeysBackend

    state, hm = fleet
    clock = datetime(2026, 11, 29, 18, 0, tzinfo=UTC)
    f = make_fleet(tmp_path / "afleet", files=3)
    ab = ActionsBackend(f.root, clock=lambda: clock, probe=lambda a, p: {"ping": True, "ssh": True})
    exe, sstate = stubsshush.install(tmp_path / "sshush")
    clip = tmp_path / "clip"
    clip.mkdir(mode=0o700)
    (clip / "pbcopy").write_text('#!/bin/sh\n/bin/cat > /dev/null\n')
    (clip / "pbcopy").chmod(0o700)
    kb = KeysBackend(exe, sstate, journal_dir=tmp_path / "kj", clock=lambda: clock, clipboard_dir=clip)
    kb.refresh()
    db = DeployBackend(make_deploy_fleet(tmp_path / "dfleet"), clock=lambda: clock)
    db.refresh()
    rb = ResearchBackend(make_config(tmp_path / "r", "http://127.0.0.1:9", "http://127.0.0.1:9"), key=lambda: KEY)
    srv, s = _serve(state, hm, actions=ab, keys=kb, deploy=db, research=rb)
    try:
        _, st = s.post("plan", {"kind": "deploy-settings", "params": {"host": "fake-airhub"}})
        _, lp = s.post("plan", {"kind": "research-local", "params": {"host": "alphapro", "question": "Q" * 400}})
        _, op = s.post("plan", {"kind": "research-online", "params": {"host": "alphapro", "question": "W" * 1900,
                                                                        "attach": "brief.md"}})
        sizes = {}
        for path in ("/partial", "/partial?drow=fake-airhub", f"/partial?drow=fake-airhub&action={st['id']}",
                     "/partial?rrow=alphapro", f"/partial?rrow=alphapro&action={lp['id']}",
                     f"/partial?action={op['id']}", "/partial?drow=fake-airhub&rrow=alphapro"):
            code, _, body = s.req("GET", path)
            sizes[path.split("?")[-1][:40]] = len(body)
            text = body.decode()
            sizes["research-card " + path.split("?")[-1][:40]] = len(text[text.index('id="research"'):].encode())
            assert code == 200 and len(body) <= LIMIT - HEADROOM, (path, len(body))
        assert max(v for k, v in sizes.items() if k == "research-card /partial") <= 1100
        assert max(v for k, v in sizes.items() if k.startswith("research-card")) <= 2600
    finally:
        srv.shutdown()
        srv.server_close()
    print("S18-partial-sizes-all", json.dumps(sizes))
