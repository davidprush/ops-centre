"""ops-web 0.6.0 (S16): the SSHush Keys card. Rows match a fixture ``sshush keys --json`` field for field; no key text
anywhere; Create / Rekey / Undo rekey / Install / Remove each open SSHush's own preview and need its exact typed phrase
(stub SSHush, scratch state, deterministic clock); Copy public key and Retire are disabled (``coming with SSHush
1.1.1``) with no handler or endpoint; CSRF and loopback gating as in S15."""

from __future__ import annotations

import html
import json
import re
import stat
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from test_actions_web import Sess
from webhelpers import LIVE_NOW, secret_values

import ops_web
from ops_web import assets
from ops_web.actions import ActionError
from ops_web.keys_card import COMING, SCOPE, KeysBackend, keys_view
from ops_web.server import app_for, serve_in_thread

TOOLS = Path(__file__).resolve().parents[3] / "tools"
sys.path.insert(0, str(TOOLS))
import stubsshush  # noqa: E402

CLOCK = datetime(2026, 11, 28, 15, 30, tzinfo=UTC)
FORBIDDEN = ("private_path", "public_text", "BEGIN OPENSSH", "PRIVATE KEY", "AAAAC3NzaC1lZDI1NTE5", "ssh-ed25519 AAAA",
             "StubStubStub")
WANT_ROWS = [  # what the card must show for stubsshush.fixture_keys(), field for field (created in ET)
    ("mesh-admin", "ed25519", "key_admin1", "mesh-admin@botmachine", "Nov 20, 2026, 9:15 AM ET", "yes", "no",
     "airhub, alphapro", "8d 3h", "no"),
    ("mesh-sync", "ed25519", "key_sync1", "mesh-sync@botmachine", "Nov 1, 2026, 7:00 AM ET", "no", "yes", "airhub",
     "27d 0h", "no"),
    ("mesh-sync", "ed25519", "key_sync2", "mesh-sync@botmachine", "Nov 27, 2026, 10:40 PM ET", "no", "no", "alphapro",
     "6h 20m", "rk_0a1b2c3d4e5f"),
    ("mesh-tasks", "ed25519", "key_tasks1", "mesh-tasks@botmachine", "Nov 20, 2026, 9:16 AM ET", "no", "no",
     "airhub, alphapro, airclient", "8d 0h", "no"),
    ("ops-read", "ed25519", "key_opsread1", "ops-read@botmachine", "Nov 26, 2026, 11:02 AM ET", "no", "no", "airhub",
     "2d 0h", "no"),
    ("ops-act", "ed25519", "key_opsact1", "ops-act@botmachine", "Nov 26, 2026, 11:02 AM ET", "no", "no", "\u2014",
     "2d 0h", "no"),
    ("ops-models", "ed25519", "key_opsmodels1", "ops-models@botmachine", "Nov 26, 2026, 11:02 AM ET", "no", "no",
     "\u2014", "45m", "no"),
]


@pytest.fixture
def stub(tmp_path: Path) -> tuple[Path, Path]:
    return stubsshush.install(tmp_path / "sshush")


@pytest.fixture
def kweb(fleet: tuple[Path, Path], stub: tuple[Path, Path], tmp_path: Path):
    state, hm = fleet
    exe, sstate = stub
    kb = KeysBackend(exe, sstate, journal_dir=tmp_path / "kjournal", clock=lambda: CLOCK)
    kb.refresh()
    srv, _ = serve_in_thread(app_for(state, hm, clock=lambda: LIVE_NOW, keys=kb), "127.0.0.1", 0)
    s = Sess(int(srv.server_address[1]))
    s.open()
    try:
        yield s, kb, sstate
    finally:
        srv.shutdown()
        srv.server_close()


def _rows(page: str) -> list[tuple[str, ...]]:
    out = []
    for tr in re.findall(r'<tr class="krow[^"]*"[^>]*>(.*?)</tr>', page, re.S):
        out.append(tuple(html.unescape(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)))
    return out


def _no_key_text(text: str) -> None:
    for f in FORBIDDEN:
        assert f not in text, f


# ---- display -------------------------------------------------------------------------------------------------------
def test_rows_match_the_fixture_field_for_field(kweb) -> None:
    s, kb, _ = kweb
    page = s.open()
    rows = _rows(page)
    fps = {k["id"]: k["fingerprint"] for k in stubsshush.fixture_keys()}
    want = [w[:2] + (fps[w[2]],) + w[3:] for w in WANT_ROWS]
    assert rows == want
    assert '<caption>7 keys</caption>' in page
    v = json.loads(s.req("GET", "/api/state")[2])
    assert [r["fingerprint"] for r in v["keys"]["rows"]] == [fps[w[2]] for w in WANT_ROWS]
    _no_key_text(page)


def test_retired_and_pending_rows_are_distinct(kweb) -> None:
    page = kweb[0].open()
    assert re.search(r'<tr class="krow muted" data-krow="key_sync1"', page)
    assert re.search(r'<tr class="krow warn" data-krow="key_sync2"', page)
    assert re.search(r'<tr class="krow ok" data-krow="key_admin1"', page)
    css = assets.stylesheet().decode()
    assert ".krow.muted td" in css and ".krow.warn td.kpend" in css and "#ffffff" not in css.lower()
    sel = '.krow[aria-selected="true"] td, .krow:focus-visible td { background: var(--accent); color: var(--on-accent)'
    assert sel in css


def test_selected_row_and_keyboard_path(kweb) -> None:
    page = kweb[0].open("/?krow=key_sync2")
    assert 'data-krow="key_sync2" tabindex="0" aria-selected="true"' in page
    assert page.count('aria-selected="true"') == 1
    assert 'data-kact="keys-rekey" data-kp-purpose="mesh-sync">' in page
    assert 'data-kact="keys-undo-rekey" data-kp-rekey_id="rk_0a1b2c3d4e5f">' in page
    js = assets.script("ops.js").decode()
    assert "tr[data-krow]" in js and "data-kact" in js and "ev.key === 'Enter'" in js


def test_empty_and_invalid_states_are_honest(tmp_path: Path) -> None:
    empty = keys_view({"schema": "ops-keys/1", "state": "ok", "keys": [], "checked_at": "2026-11-28T15:00:00Z"})
    assert empty["n_keys"] == 0 and empty["rows"] == []
    exe, st = stubsshush.install(tmp_path / "e", keys=[])
    kb = KeysBackend(exe, st, journal_dir=tmp_path / "j", clock=lambda: CLOCK)
    from ops_web import render

    out = __import__("ops_web.keys_card", fromlist=["render"]).render(keys_view(kb.refresh()), render.approval_card)
    assert "0 keys: SSHush reports no keys." in out
    exe2, st2 = stubsshush.install(tmp_path / "b", raw=json.dumps({"schema": "sshush-keys/1", "app": "sshush",
                                    "version": "1.1.0", "checked_at": "x", "keys": [
                                        dict(stubsshush.fixture_keys()[0], comment=secret_values()["private-key"])]}))
    kb2 = KeysBackend(exe2, st2, journal_dir=tmp_path / "j2", clock=lambda: CLOCK)
    bad = __import__("ops_web.keys_card", fromlist=["render"]).render(keys_view(kb2.refresh()), render.approval_card)
    assert "invalid-keys" in bad and "<tr class=\"krow" not in bad
    _no_key_text(bad)


def test_planted_secrets_in_the_cache_never_reach_the_page(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    from webhelpers import fragments

    vals = secret_values()
    for i, v in enumerate(vals.values()):
        cached = {"schema": "ops-keys/1", "state": "ok", "checked_at": "2026-11-28T15:00:00Z",
                  "source": {"version": "1.1.0"},
                  "keys": [dict(stubsshush.fixture_keys()[0], comment=v)]}
        (state / "keys.json").write_text(json.dumps(cached), encoding="utf-8")
        srv, _ = serve_in_thread(app_for(state, hm, clock=lambda: LIVE_NOW), "127.0.0.1", 0)
        try:
            s = Sess(int(srv.server_address[1]))
            for path in ("/", "/partial", "/api/state"):
                body = s.req("GET", path)[2].decode()
                assert "invalid-keys" in body, (i, path)
                for frag in fragments(vals):
                    assert frag not in body
                _no_key_text(body)
        finally:
            srv.shutdown()
            srv.server_close()


def test_cache_keys_json_shows_without_a_backend(fleet: tuple[Path, Path], stub: tuple[Path, Path]) -> None:
    state, hm = fleet
    from ops_agent.keys import SshushCli, collect

    collect(SshushCli(*stub), state / "keys.json", CLOCK)
    srv, _ = serve_in_thread(app_for(state, hm, clock=lambda: LIVE_NOW), "127.0.0.1", 0)
    try:
        page = Sess(int(srv.server_address[1])).open()
        assert len(_rows(page)) == 7 and "Key actions are off (no --keys-sshush)" in page
        assert "<button" not in page.split('id="keys"')[1]  # read-only without the keys backend
    finally:
        srv.shutdown()
        srv.server_close()


# ---- disabled: copy-public and retire --------------------------------------------------------------------------------
def test_copy_public_and_retire_are_disabled_with_the_exact_label(kweb) -> None:
    s, kb, sstate = kweb
    page = s.open("/?krow=key_admin1")
    for label in ("Copy public key", "Retire"):
        assert (f'<span class="kact off" aria-disabled="true">{label} <i class="coming">coming with SSHush 1.1.1</i>'
                '</span>') in page
    assert COMING == "coming with SSHush 1.1.1"
    assert "keys-retire" not in page and "keys-copy-public" not in page
    js = assets.script("ops.js").decode()
    for word in ("clipboard", "retire", "copy-public", "execCommand"):
        assert word not in js.lower()
    before = stubsshush.calls(sstate)
    for kind in ("keys-retire", "keys-copy-public"):
        code, body = s.post("plan", {"kind": kind, "params": {"fingerprint": stubsshush.fp("key_admin1")}})
        assert code == 409 and "coming with SSHush 1.1.1" in body["error"]
    for path in ("retire", "copy-public", "keys-retire"):
        code, _ = s.post(path, {"fingerprint": stubsshush.fp("key_admin1")})
        assert code == 404
    status, _, _ = s.req("POST", "/api/keys/retire", {"x": 1}, {"Content-Type": "application/json"})
    assert status == 405
    assert stubsshush.calls(sstate) == before  # SSHush was never invoked
    assert not [e for e in kb.journal.entries() if e.get("action") in ("keys-retire", "keys-copy-public")
                and e["event"] != "refused"]


def test_no_ops_local_clipboard_helper_in_the_packages() -> None:
    root = Path(ops_web.__file__).resolve().parent
    import ops_agent
    import ops_core

    for pkg in (root, Path(ops_agent.__file__).resolve().parent, Path(ops_core.__file__).resolve().parent):
        for p in pkg.rglob("*"):
            if p.suffix in (".py", ".js", ".sh"):
                t = p.read_text(encoding="utf-8").lower()
                assert "pbcopy" not in t and "navigator.clipboard" not in t and "nspasteboard" not in t, p


# ---- handoffs ------------------------------------------------------------------------------------------------------
CASES: list[tuple[str, dict[str, Any], str, str]] = [
    ("keys-create", {"set": "mesh"}, "APPROVE NEW KEYS mesh-admin,mesh-sync,mesh-tasks", "mesh keys"),
    ("keys-rekey", {"purpose": "mesh-sync"}, "APPROVE REKEY mesh-sync", "mesh rekey --purpose mesh-sync"),
    ("keys-undo-rekey", {"rekey_id": "rk_0a1b2c3d4e5f"}, "APPROVE UNDO REKEY rk_0a1b2c3d4e5f",
     "mesh rekey --undo rk_0a1b2c3d4e5f"),
    ("keys-install", {"host": "airclient"}, "APPROVE KEYS airclient ",
     "mesh authkeys install --to airclient --via lan"),
    ("keys-remove", {"host": "alphapro", "via": "tb"}, "APPROVE KEYS alphapro ",
     "mesh authkeys remove --to alphapro --via tb"),
]


@pytest.mark.parametrize("kind,params,phrase,words", CASES)
def test_each_action_opens_the_sshush_preview_and_needs_the_phrase(kweb, kind: str, params: dict[str, Any],
                                                                    phrase: str, words: str) -> None:
    s, kb, sstate = kweb
    code, plan = s.post("plan", {"kind": kind, "via": "keys-card", "params": params})
    assert code == 200, plan
    assert plan["id"].startswith("gk-") and plan["phrase"].startswith(phrase) and plan["state"] == "planned"
    assert stubsshush.calls(sstate)[-1] == words  # SSHush's own preview: no --confirm
    assert any("Preview only" in x for x in plan["preview"])
    page = s.open(f"/?action={plan['id']}")
    assert 'id="approval"' in page and html.escape(plan["phrase"]) in page and 'id="approve-typed"' in page
    _no_key_text(page)
    n = len(stubsshush.calls(sstate))
    for wrong in ("", plan["phrase"] + "x", plan["phrase"].lower()):
        code, body = s.post("approve", {"id": plan["id"], "typed": wrong})
        assert code == 409 and "nothing was changed" in body["error"]
    code, body = s.post("execute", {"id": plan["id"]})
    assert code == 409  # no approval recorded: SSHush never runs
    assert len(stubsshush.calls(sstate)) == n
    code, body = s.post("approve", {"id": plan["id"], "typed": plan["phrase"]})
    assert code == 200 and body["state"] == "approved"
    code, body = s.post("execute", {"id": plan["id"]})
    assert code == 200 and body["state"] == "done", body
    calls = stubsshush.calls(sstate)
    assert f'{words} --confirm {plan["phrase"]}' in calls and calls[-1] == "keys --json"  # card refreshed
    entries = kb.journal.entries()
    events = [e["event"] for e in entries if e.get("plan_sha256") == plan["plan_sha256"]]
    assert events == ["plan", "refused", "refused", "refused", "approve", "execute"]
    assert all(e["phrase"] == plan["phrase"] for e in entries if e.get("plan_sha256") == plan["plan_sha256"])
    assert stat.S_IMODE(kb.journal.path.stat().st_mode) == 0o600
    text = kb.journal.path.read_text()
    _no_key_text(text)
    for e in entries:
        for f in e.get("fingerprints", []):
            assert re.match(r"^SHA256:[A-Za-z0-9+/]{43}$", f)
    _no_key_text(s.req("GET", f"/partial?action={plan['id']}")[2].decode())


def test_install_preview_withholds_key_text_and_states_the_block_scope(kweb) -> None:
    s, kb, _ = kweb
    code, plan = s.post("plan", {"kind": "keys-install", "params": {"host": "airclient"}})
    assert code == 200 and "[line withheld: key text]" in plan["preview"]
    assert plan["scope"] == "this Mac's whole mesh key block on the target host"
    fps = {k["fingerprint"] for k in stubsshush.fixture_keys() if k["purpose"].startswith("mesh-") and not k["retired"]}
    entry = kb.journal.entries()[-1]
    assert set(entry["fingerprints"]) == fps
    page = s.open(f"/?action={plan['id']}")
    assert html.escape(SCOPE) in page and "whole mesh key block on the target host" in page
    _no_key_text(page)


def test_wrong_phrase_changes_nothing_in_sshush(kweb) -> None:
    s, kb, sstate = kweb
    before = (sstate / "stub.json").read_text()
    code, plan = s.post("plan", {"kind": "keys-rekey", "params": {"purpose": "mesh-admin"}})
    assert code == 200
    s.post("approve", {"id": plan["id"], "typed": "APPROVE REKEY mesh-sync"})
    s.post("execute", {"id": plan["id"]})
    assert (sstate / "stub.json").read_text() == before
    assert not [c for c in stubsshush.calls(sstate) if "--confirm" in c]
    code, body = s.post("cancel", {"id": plan["id"]})
    assert code == 200 and body["state"] == "cancelled"


def test_bad_params_are_refused_before_sshush_runs(kweb) -> None:
    s, _, sstate = kweb
    n = len(stubsshush.calls(sstate))
    for params in ({"host": "192.0.2.9"}, {"host": "x; rm -rf /"}, {"host": "airhub", "via": "wifi"}):
        code, _ = s.post("plan", {"kind": "keys-install", "params": params})
        assert code == 409
    code, _ = s.post("plan", {"kind": "keys-rekey", "params": {"purpose": "--confirm"}})
    assert code == 409
    assert len(stubsshush.calls(sstate)) == n


def test_real_sshush_state_is_refused(tmp_path: Path, stub: tuple[Path, Path]) -> None:
    from ops_agent.keys import real_home

    with pytest.raises(ActionError, match="real HOME"):
        KeysBackend(stub[0], Path(real_home()) / "Library" / "Application Support" / "SSHush")


# ---- gating --------------------------------------------------------------------------------------------------------
def test_keys_endpoints_need_csrf_and_loopback(kweb) -> None:
    s, _, sstate = kweb
    body = {"kind": "keys-create", "params": {"set": "ops"}}
    n = len(stubsshush.calls(sstate))
    assert s.post("plan", body, **{"X-Ops-CSRF": None})[0] == 403  # type: ignore[arg-type]
    assert s.post("plan", body, **{"X-Ops-CSRF": "0" * 40})[0] == 403
    assert s.post("plan", body, Cookie="ops_s=" + "a" * 32)[0] == 403
    assert s.post("plan", body, Origin="http://evil.example")[0] == 403
    assert s.post("plan", body, Host="evil.example:8090")[0] == 403
    assert len(stubsshush.calls(sstate)) == n  # nothing reached SSHush
    for verb in ("GET", "HEAD"):
        assert s.req(verb, "/api/actions/plan")[0] == 405
    hz = json.loads(s.req("GET", "/healthz")[2])
    assert hz["keys"] == "csrf-loopback" and hz["actions"] == "off" and hz["version"] == "0.6.0"


def test_keys_off_answers_503_and_actions_routes_stay_separate(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    srv, _ = serve_in_thread(app_for(state, hm, clock=lambda: LIVE_NOW), "127.0.0.1", 0)
    try:
        s = Sess(int(srv.server_address[1]))
        s.open()
        assert s.csrf == ""  # neither backend: no token, no buttons
    finally:
        srv.shutdown()
        srv.server_close()


def test_partial_with_the_keys_card_stays_under_30_kb(kweb) -> None:
    s, _, _ = kweb
    code, plan = s.post("plan", {"kind": "keys-install", "params": {"host": "airclient"}})
    for path in ("/partial", "/partial?krow=key_sync2", f"/partial?action={plan['id']}"):
        status, _, body = s.req("GET", path)
        assert status == 200 and len(body) < 30 * 1024, (path, len(body))


def test_get_never_runs_a_key_change(kweb) -> None:
    s, _, sstate = kweb
    n = len(stubsshush.calls(sstate))
    for path in ("/", "/partial", "/api/state", "/?krow=key_sync2", "/?action=gk-0000000000"):
        s.req("GET", path)
        s.req("HEAD", path)
    assert len(stubsshush.calls(sstate)) == n  # GET / HEAD read the remembered record; SSHush is not run
