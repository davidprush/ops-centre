"""ops-web 0.8.0 (S17): the Deploy card over HTTP on the scratch fleet (stub brew / defaults / killall in scratch
HOMEs). Dry-run -> plan -> per-item acknowledgement -> typed approval -> execute (live output) -> Undo, behind the
S15 CSRF + loopback gating; live-fleet plans are preview only; /partial stays inside its budget."""

from __future__ import annotations

import json
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from test_actions_web import Sess
from webhelpers import LIVE_NOW, build_state

from ops_agent.deployfix import make_deploy_fleet
from ops_agent.relocfleet import make_fleet
from ops_web import assets, render
from ops_web.actions import ActionsBackend
from ops_web.deploy_card import DeployBackend
from ops_web.keys_card import KeysBackend
from ops_web.server import NotLoopback, app_for, check_host, serve_in_thread

TOOLS = Path(__file__).resolve().parents[3] / "tools"
sys.path.insert(0, str(TOOLS))
import stubsshush  # noqa: E402

CLOCK = datetime(2026, 11, 29, 18, 0, tzinfo=UTC)
LIMIT = 30 * 1024
HEADROOM = 2048


def _serve(state: Path, hm: Path, **backends: Any) -> tuple[Any, Sess]:
    srv, _ = serve_in_thread(app_for(state, hm, clock=lambda: LIVE_NOW, **backends), "127.0.0.1", 0)
    s = Sess(int(srv.server_address[1]))
    s.open()
    return srv, s


@pytest.fixture
def dweb(fleet: tuple[Path, Path], tmp_path: Path):
    state, hm = fleet
    db = DeployBackend(make_deploy_fleet(tmp_path / "dfleet"), clock=lambda: CLOCK)
    db.refresh()
    srv, s = _serve(state, hm, deploy=db)
    try:
        yield s, db
    finally:
        srv.shutdown()
        srv.server_close()


def cellar(db: DeployBackend, host: str) -> dict[str, dict[str, str]]:
    return json.loads((db.hosts[host].home / ".stub-brew" / "cellar.json").read_text())


def wait_done(db: DeployBackend, aid: str) -> dict[str, Any]:
    for _ in range(600):
        en = db.get(aid)
        assert en is not None
        if en["state"] not in ("running", "approved"):
            return en
        time.sleep(0.05)
    raise AssertionError("apply did not finish")


def test_card_at_rest_detail_and_manual_list(dweb) -> None:
    s, db = dweb
    page = s.open()
    assert '<section class="keys" id="deploy" aria-label="Deploy">' in page
    for name in ("AirHub (fake)", "AlphaPro (fake)", "AirClient (fake)", "MediaServer (fake)"):
        assert name in page
    assert re.search(r'data-drow="fake-airhub" tabindex="0"><td>AirHub \(fake\)</td><td>6 \+ 2</td><td>1</td>', page)
    assert '<tr class="krow muted" data-drow="fake-mediaserver"' in page  # observe-only
    for m in ("Full Disk Access", "Screen Recording", "FileVault", "Firewall", "Login Items"):
        assert m in page
    assert "Manual only (never automated)" in page
    detail = s.open("/?drow=fake-airhub")
    assert 'data-drow="fake-airhub" tabindex="0" aria-selected="true"' in detail
    for verb in ("Make Brewfile", "Diff with", "Install missing", "Cleanup plan", "Settings",
                 "Bring themes to current", "Preview on airhub"):
        assert f">{verb}</button>" in detail
    assert "Missing vs Brewfile.core: ripgrep" in detail
    assert "Dock size <b>48</b>" in detail and "btop theme <b>Default</b>" in detail
    assert "huddy.theme <b>" in detail and "Theme sha256" in detail
    obs = s.open("/?drow=fake-mediaserver")
    assert "Install missing" not in obs.split('id="deploy"')[1]  # observe-only: no write verbs


def test_partial_moves_static_parts_out_and_keeps_the_look(dweb) -> None:
    s, _ = dweb
    page = s.open()
    _, _, part = s.req("GET", "/partial")
    body = part.decode()
    assert 'class="legend"' in page and 'class="legend"' not in body  # static legend lives in the page shell
    assert page.index('id="ops-root"') < page.index('class="legend"')
    js = assets.script("ops.js").decode()
    assert "var FIELDS" in js and "data-kf" in js and "Preview plan" in js
    css = assets.stylesheet().decode()
    assert "#ops-root { display: contents; }" in css
    for text in (page, body, css, js):
        assert "#ffffff" not in text.lower() and "#fff;" not in text.lower()


def test_install_missing_over_http_with_live_output_and_undo(dweb) -> None:
    s, db = dweb
    before = cellar(db, "fake-airhub")
    code, p = s.post("plan", {"kind": "deploy-brew-install", "params": {"host": "fake-airhub",
                                                                         "profile": "Brewfile.core"}})
    assert code == 200 and p["id"].startswith("gd-") and [i["id"] for i in p["items"]] == ["brew:ripgrep"]
    assert p["preview"][0].startswith("\u2192 Formula ripgrep needs to be installed")
    card = s.open(f"/?action={p['id']}")
    assert f"<code>{p['phrase']}</code>" in card and 'id="approve-typed"' in card
    for typed in ("", "APPROVE", p["phrase"].lower()):
        code, out = s.post("approve", {"id": p["id"], "typed": typed})
        assert code == 409 and cellar(db, "fake-airhub") == before
    code, out = s.post("execute", {"id": p["id"]})
    assert code == 409 and "approval card first" in out["error"]
    assert s.post("approve", {"id": p["id"], "typed": p["phrase"]})[1]["state"] == "approved"
    code, out = s.post("execute", {"id": p["id"]})
    assert code == 200 and out["state"] in ("running", "done")
    en = wait_done(db, p["id"])
    assert en["state"] == "done" and "ripgrep" in cellar(db, "fake-airhub")["formulae"]
    _, _, part = s.req("GET", f"/partial?action={p['id']}")
    html = part.decode()
    assert '<pre class="dlive" aria-label="Live output">Installing ripgrep\n' in html
    assert 'data-op="undo"' in html and ">Undo</button>" in html
    code, u = s.post("undo", {"id": p["id"]})
    assert code == 200 and u["phrase"].startswith(f"APPROVE UNDO fake-airhub {p['plan_sha256'][:8]} ")
    assert s.post("approve", {"id": u["id"], "typed": u["phrase"]})[0] == 200
    s.post("execute", {"id": u["id"]})
    assert wait_done(db, u["id"])["state"] == "done"
    assert cellar(db, "fake-airhub") == before
    assert s.post("undo", {"id": p["id"]})[0] == 409  # already undone


def test_make_brewfile_and_diff_over_http(dweb) -> None:
    s, db = dweb
    _, m = s.post("plan", {"kind": "deploy-brew-make", "params": {"host": "fake-alphapro"}})
    assert len(m["items"]) == 14 and m["phrase"].startswith("APPROVE BREWFILE fake-alphapro ")
    s.post("approve", {"id": m["id"], "typed": m["phrase"]})
    s.post("execute", {"id": m["id"]})
    assert wait_done(db, m["id"])["state"] == "done" and "Brewfile.fake-alphapro" in db.profiles()
    _, dd = s.post("plan", {"kind": "deploy-brew-diff", "params": {"host": "fake-alphapro", "other": "fake-airhub"}})
    assert dd["preview"] == ["7 missing on fake-airhub, 1 only on fake-airhub, 0 versions differ"]
    s.post("approve", {"id": dd["id"], "typed": dd["phrase"]})
    s.post("execute", {"id": dd["id"]})
    wait_done(db, dd["id"])
    assert "Brewfile.fake-airhub.missing-from-fake-alphapro" in s.open("/?drow=fake-airhub")


def test_cleanup_is_a_separate_plan(dweb) -> None:
    s, db = dweb
    _, ins = s.post("plan", {"kind": "deploy-brew-install", "params": {"host": "fake-airhub"}})
    assert all(not i["id"].startswith("other:") for i in ins["items"]) and "node" not in json.dumps(ins["items"])
    _, cl = s.post("plan", {"kind": "deploy-brew-cleanup", "params": {"host": "fake-airhub"}})
    assert cl["kind"] == "deploy brew-cleanup" and [i["id"] for i in cl["items"]] == ["brew:node"]
    assert s.post("approve", {"id": cl["id"], "typed": ins["phrase"]})[0] == 409
    assert "node" in cellar(db, "fake-airhub")["formulae"]
    s.post("approve", {"id": cl["id"], "typed": cl["phrase"]})
    s.post("execute", {"id": cl["id"]})
    assert wait_done(db, cl["id"])["state"] == "done" and "node" not in cellar(db, "fake-airhub")["formulae"]


def test_settings_need_every_item_acknowledged_every_time(dweb) -> None:
    s, db = dweb
    h = db.hosts["fake-airhub"]
    before = h.settings_current()
    _, p = s.post("plan", {"kind": "deploy-settings", "params": {"host": "fake-airhub"}})
    ids = [i["id"] for i in p["items"]]
    assert p["needs_ack"] and len(ids) >= 8 and "dock.tilesize" not in ids  # unchanged keys are left out
    card = s.open(f"/?action={p['id']}")
    assert card.count('class="dack"') == len(ids) and "Acknowledged 0 of" in card
    code, out = s.post("approve", {"id": p["id"], "typed": p["phrase"]})
    assert code == 409 and "acknowledge every item" in out["error"]
    for i in ids[:-1]:
        assert s.post("ack", {"id": p["id"], "item": i, "on": True})[0] == 200
    assert s.post("approve", {"id": p["id"], "typed": p["phrase"]})[0] == 409
    assert s.post("ack", {"id": p["id"], "item": "firewall", "on": True})[0] == 409  # not in the plan
    s.post("ack", {"id": p["id"], "item": ids[-1], "on": True})
    s.post("ack", {"id": p["id"], "item": ids[0], "on": False})  # un-ticking counts
    assert s.post("approve", {"id": p["id"], "typed": p["phrase"]})[0] == 409
    s.post("ack", {"id": p["id"], "item": ids[0], "on": True})
    assert h.settings_current() == before
    assert s.post("approve", {"id": p["id"], "typed": p["phrase"]})[0] == 200
    s.post("execute", {"id": p["id"]})
    assert wait_done(db, p["id"])["state"] == "done"
    assert h.settings_current()["screenshot.location"] == "~/Pictures/Screenshots"
    _, again = s.post("plan", {"kind": "deploy-settings", "params": {"host": "fake-airclient"}})
    assert again["n_acked"] == 0  # a new plan starts with no acknowledgements
    _, u = s.post("undo", {"id": p["id"]})
    assert u["needs_ack"] and s.post("approve", {"id": u["id"], "typed": u["phrase"]})[0] == 409
    for i in u["items"]:
        s.post("ack", {"id": u["id"], "item": i["id"], "on": True})
    assert s.post("approve", {"id": u["id"], "typed": u["phrase"]})[0] == 200
    s.post("execute", {"id": u["id"]})
    wait_done(db, u["id"])
    assert h.settings_current() == before  # Undo restores every previous value


def test_themes_bring_to_current_and_live_preview_only(dweb) -> None:
    s, db = dweb
    _, t = s.post("plan", {"kind": "deploy-themes", "params": {"host": "fake-airclient"}})
    assert len(t["items"]) == 6 and t["preview"][0].startswith("6 file(s) would change")
    _, pv = s.post("plan", {"kind": "deploy-themes", "params": {"host": "fake-airclient", "live": "1"}})
    assert pv["preview_only"] and pv["machine"] == "airclient" and pv["phrase"] == ""
    card = s.open(f"/?action={pv['id']}")
    assert "preview only" in card and 'id="approve-typed"' not in card.split('id="deploy"')[1]
    code, out = s.post("approve", {"id": pv["id"], "typed": db.get(pv["id"])["plan"]["phrase"]})  # type: ignore[index]
    assert code == 409 and "preview only" in out["error"]
    assert "10." not in json.dumps(pv) and ".local" not in json.dumps(pv)
    code, out = s.post("plan", {"kind": "deploy-themes", "params": {"host": "airclient"}})
    assert code == 409 and "live Macs are preview only" in out["error"]
    code, out = s.post("plan", {"kind": "deploy-themes", "params": {"host": "fake-mediaserver"}})
    assert code == 409 and "observe-only" in out["error"]
    s.post("approve", {"id": t["id"], "typed": t["phrase"]})
    s.post("execute", {"id": t["id"]})
    assert wait_done(db, t["id"])["state"] == "done"
    assert "6/6" in s.open()


@pytest.mark.parametrize("op", ["plan", "ack", "approve", "execute", "cancel", "undo"])
def test_deploy_verbs_are_csrf_and_loopback_gated(dweb, op: str) -> None:
    s, db = dweb
    _, p = s.post("plan", {"kind": "deploy-themes", "params": {"host": "fake-airhub"}})
    body = {"kind": "deploy-themes", "params": {"host": "fake-airhub"}, "id": p["id"], "item": "x", "typed": "x"}
    assert s.post(op, body, **{"X-Ops-CSRF": ""})[0] == 403
    assert s.post(op, body, **{"X-Ops-CSRF": "0" * 40})[0] == 403
    assert s.post(op, body, Origin="http://evil.example")[0] == 403
    assert s.post(op, body, Host="evil.example:8090")[0] == 421  # 0.13.6: refused at the door (Host allowlist)
    assert s.post(op, body, Cookie="")[0] == 403
    assert s.req("GET", f"/api/actions/{op}")[0] == 405
    assert db.get(p["id"])["state"] == "planned"  # type: ignore[index]


def test_ack_and_undo_need_a_deploy_plan_and_deploy_off_is_503(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    srv, s = _serve(state, hm)
    try:
        assert s.csrf == ""
    finally:
        srv.shutdown()
        srv.server_close()
    f = make_fleet(state.parent / "afleet", files=3)
    srv, s = _serve(state, hm, actions=ActionsBackend(f.root, clock=lambda: CLOCK,
                                                      probe=lambda a, p: {"ping": True, "ssh": True}))
    try:
        assert s.post("ack", {"id": "ga-0000000000", "item": "x"})[0] == 404
        assert s.post("undo", {"id": "ga-0000000000"})[0] == 404
        assert s.post("plan", {"kind": "deploy-themes", "params": {"host": "fake-airhub"}})[0] == 503
        page = s.open()
        assert "Deploy is off (start ops-web with --deploy-fleet)" in page and "Manual only" in page
    finally:
        srv.shutdown()
        srv.server_close()


def test_collector_writes_do_not_expire_a_pending_deploy_approval(dweb, fleet: tuple[Path, Path]) -> None:
    s, db = dweb
    state, _ = fleet
    _, p = s.post("plan", {"kind": "deploy-settings", "params": {"host": "fake-airclient"}})
    for i in p["items"]:
        s.post("ack", {"id": p["id"], "item": i["id"], "on": True})
    for _ in range(3):  # three collector cycles rewrite the cache while the plan waits
        build_state(state.parent, usage=91.0)
        assert s.req("GET", "/partial")[0] == 200
    assert db.get(p["id"])["state"] == "planned"  # type: ignore[index]
    assert s.post("approve", {"id": p["id"], "typed": p["phrase"]})[0] == 200


def test_bind_refusal_reports_080() -> None:
    with pytest.raises(NotLoopback, match=r"ops-web 0\.13\.11 binds to loopback only"):  # S19: the current version
        check_host("0.0.0.0")


def test_planted_secret_in_a_scratch_cellar_never_reaches_page_or_journal(fleet: tuple[Path, Path],
                                                                         tmp_path: Path) -> None:
    state, hm = fleet
    cfg = make_deploy_fleet(tmp_path / "dfleet")
    planted = "AKIA" + "Z" * 16
    c = tmp_path / "dfleet" / "homes" / "fake-airclient" / ".stub-brew" / "cellar.json"
    doc = json.loads(c.read_text())
    doc["formulae"]["git"] = planted
    c.write_text(json.dumps(doc))
    db = DeployBackend(cfg, clock=lambda: CLOCK)
    db.refresh()
    srv, s = _serve(state, hm, deploy=db)
    try:
        page = s.open("/?drow=fake-airclient")
        part = s.req("GET", "/partial?drow=fake-airclient")[2].decode()
        api = s.req("GET", "/api/state")[2].decode()
        assert "inventory refused" in page
        code, _ = s.post("plan", {"kind": "deploy-themes", "params": {"host": "fake-airclient"}})
        assert code == 409
    finally:
        srv.shutdown()
        srv.server_close()
    for text in (page, part, api):
        assert planted not in text
    for j in (tmp_path / "dfleet" / "journal").rglob("*.jsonl"):
        assert planted not in j.read_text()


def test_partial_budget_with_every_card_and_a_deploy_plan(fleet: tuple[Path, Path], tmp_path: Path) -> None:
    state, hm = fleet
    f = make_fleet(tmp_path / "afleet", files=3)
    ab = ActionsBackend(f.root, clock=lambda: CLOCK, probe=lambda a, p: {"ping": True, "ssh": True})
    exe, sstate = stubsshush.install(tmp_path / "sshush")
    clip = tmp_path / "clip"
    clip.mkdir(mode=0o700)
    (clip / "pbcopy").write_text('#!/bin/sh\n/bin/cat > /dev/null\n')
    (clip / "pbcopy").chmod(0o700)
    kb = KeysBackend(exe, sstate, journal_dir=tmp_path / "kj", clock=lambda: CLOCK, clipboard_dir=clip)
    kb.refresh()
    db = DeployBackend(make_deploy_fleet(tmp_path / "dfleet"), clock=lambda: CLOCK)
    db.refresh()
    srv, s = _serve(state, hm, actions=ab, keys=kb, deploy=db)
    try:
        _, st = s.post("plan", {"kind": "deploy-settings", "params": {"host": "fake-airhub"}})
        _, th = s.post("plan", {"kind": "deploy-themes", "params": {"host": "fake-airclient"}})
        sizes = {}
        for path in ("/partial", "/partial?drow=fake-airhub", f"/partial?action={st['id']}",
                     f"/partial?action={th['id']}", f"/partial?drow=fake-airhub&action={st['id']}"):
            code, _, body = s.req("GET", path)
            sizes[path.split("?")[-1][:28]] = len(body)
            assert code == 200 and len(body) <= LIMIT - HEADROOM, (path, len(body))
    finally:
        srv.shutdown()
        srv.server_close()
    print("S17-partial-sizes", json.dumps(sizes))


def test_page_render_without_backends_keeps_the_card_honest() -> None:
    from ops_web.deploy_card import deploy_view
    from ops_web.deploy_card import render as drender

    html = drender(deploy_view(None))
    assert "Deploy is off" in html and "<table" not in html
    assert render.legend().startswith('<footer class="legend">') and "ops-web 0.13.11" in render.legend()
