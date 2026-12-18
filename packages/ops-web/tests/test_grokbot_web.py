"""ops-web 0.10.0 (S19): the Grok Bot window. Status file shown field for field (honest when missing or stale), the
drop box (upload / download, 25 MB, no date-first names, the S18 research folders), open / Page-link commands through a
stub ``open``, wake through a webhook stub with a made-up key (wake off, missing key and the cap refuse without a
call), CSRF + loopback on every verb, planted secrets redacted, and the fleet / Models compaction keeping the DOM."""

from __future__ import annotations

import json
import os
import re
import stat
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest
from test_actions_web import Sess
from test_research_web import KEY, _serve

from ops_web import grokbot, render
from ops_web.compact import CLASS_ALIASES
from ops_web.grokbot import GrokbotBackend, name_problem

GHP = "ghp_" + "Zq7Wx2Kd" * 4 + "Ab3D"  # made up, secret-shaped
ROSTER = [("Brainstorm", "verify S18"), ("Ops Center", "build S19"), ("Nuzehub", "idle"), ("SSHush", "idle"),
          ("Second Brain", "wiki index"), ("Dirlume", "idle")]


class Poster:
    def __init__(self, code: int = 200) -> None:
        self.calls: list[tuple[str, bytes, dict[str, str]]] = []
        self.code = code

    def __call__(self, url: str, body: bytes, headers: Any, timeout: float) -> tuple[int, bytes]:
        self.calls.append((url, body, dict(headers)))
        return self.code, b""


def status_doc(usage: float = 31.5, cap: str = "OK", age_min: int = 20, **extra: Any) -> dict[str, Any]:
    at = (datetime.now(UTC) - timedelta(minutes=age_min)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"schema": "grokbot-status/1", "weekly_usage_pct": usage, "cap_state": cap,
            "thresholds": {"no_new_stages_pct": 44, "hard_stop_pct": 45}, "reset_et": "2026-12-05T05:52:00Z",
            "written_at": at, "stage": "S19 Grok Bot window",
            "bots": [{"name": n, "task": t, "last_activity": "2026-11-29T20:34:00Z"} for n, t in ROSTER],
            "top_bots": [{"name": "Ops Center", "pct": 21.4}, {"name": "Brainstorm", "pct": 9.8}],
            "pages": [{"title": "S18 report", "url": "https://example.org/pages/s18"},
                      {"title": "not https", "url": "http://example.org/x"}], **extra}


def setup_box(tmp: Path, doc: dict[str, Any] | None = None, **over: Any) -> tuple[Path, Path]:
    root = tmp / "exchange"
    for d in ("to-bots/research", "from-bots/research"):
        (root / d).mkdir(parents=True, exist_ok=True)
    if doc is not None:
        (root / "grokbot-status.json").write_text(json.dumps(doc))
    (root / "from-bots" / "research" / "research-heat-pumps-1a2b3c4d.md").write_text("Summary")
    (root / "from-bots" / "s19-checklist.md").write_text("checklist")
    (root / "from-bots" / f"token-{GHP}.txt").write_text("decoy")
    gbin = tmp / "gbin"
    gbin.mkdir(exist_ok=True)
    (gbin / "open").write_text('#!/bin/sh\necho "$*" >> "$(dirname "$0")/open.log"\n'
                               '[ "$1" = "-Ra" ] && [ -f "$(dirname "$0")/missing" ] && exit 1\nexit 0\n')
    (gbin / "open").chmod(0o755)
    dl = tmp / "dl"
    dl.mkdir(exist_ok=True)
    cfg = {"exchange_root": str(root), "journal": str(tmp / "gj"), "settings_file": str(tmp / "gset.json"),
           "download_dir": str(dl), "open_bin": str(gbin / "open"), "webhook_url": "http://127.0.0.1:9/hooks/wake",
           **over}
    p = tmp / "grokbot.json"
    p.write_text(json.dumps(cfg))
    return p, root


@pytest.fixture
def gweb(fleet: tuple[Path, Path], tmp_path: Path) -> Iterator[tuple[Sess, GrokbotBackend, Poster, Path]]:
    state, hm = fleet
    cfg, root = setup_box(tmp_path, status_doc())
    post = Poster()
    gb = GrokbotBackend(cfg, key=lambda: KEY, post=post)
    srv, s = _serve(state, hm, grokbot=gb)
    s.open("/grokbot")
    try:
        yield s, gb, post, tmp_path
    finally:
        srv.shutdown()
        srv.server_close()


def gpost(s: Sess, op: str, body: Any = None, raw: bytes | None = None, **hdr: str) -> tuple[int, dict[str, Any]]:
    h = {"Content-Type": "application/json", "Cookie": s.cookie, "X-Ops-CSRF": s.csrf,
         "Origin": f"http://127.0.0.1:{s.port}", **hdr}
    code, _, b = s.req("POST", f"/api/grokbot/{op}", body if raw is None else None, h, raw=raw)
    return code, json.loads(b or b"{}")


def upload(s: Sess, name: str, data: bytes, **hdr: str) -> tuple[int, dict[str, Any]]:
    from urllib.parse import quote

    return gpost(s, "upload", raw=data, **{"Content-Type": "application/octet-stream", "X-Ops-Name": quote(name),
                                           **hdr})


def page(s: Sess, q: str = "") -> str:
    return s.req("GET", "/grokbot/partial" + q)[2].decode()


def test_status_file_shown_field_for_field(gweb) -> None:
    s, gb, _, _ = gweb
    html = page(s)
    assert "31.5%" in html and "Sat Dec 5, 12:52 AM ET" in html and ">OK<" in html and "thresholds 44% / 45%" in html
    for name, task in ROSTER:
        assert f'data-gb="{name}"' in html and f"<td>{task}</td>" in html
    assert html.count("Sun Nov 29, 3:34 PM ET") == 6  # last activity in ET
    assert "Ops Center 21.4% · Brainstorm 9.8%" in html and "S19 Grok Bot window" in html
    assert "S18 report" in html and "not https" not in html and "example.org" not in html  # URLs stay server-side
    assert "20 min old" in html
    sel = page(s, "?gb=Ops%20Center")
    assert re.search(r'<tr class="grow" data-gb="Ops Center" tabindex="0" aria-selected="true">', sel)
    css = (Path(render.__file__).parent / "static" / "ops.css").read_text()
    assert '.grow[aria-selected="true"] td, .grow:focus-visible td { background: var(--accent); color: var(--on-accent); }' in css


@pytest.mark.parametrize("case", ["missing", "stale", "garbage", "secret"])
def test_missing_or_stale_status_is_honest(tmp_path: Path, case: str) -> None:
    doc = None if case == "missing" else status_doc(age_min=300) if case == "stale" else status_doc(stage=GHP)
    cfg, root = setup_box(tmp_path, doc)
    if case == "garbage":
        (root / "grokbot-status.json").write_text("{not json")
    gb = GrokbotBackend(cfg, key=lambda: KEY, post=Poster())
    v = grokbot.grokbot_view(gb)
    html = grokbot.window_body(v, "huddy")
    if case == "stale":
        assert "5 h old · stale" in html and "31.5%" in html and "refused: status file is stale" in html
    else:
        want = {"missing": "unavailable: no status file yet", "garbage": "unavailable: status file unreadable",
                "secret": "unavailable: status file refused (secret-like content)"}[case]
        assert gb.status().reason == want and want in html and "age unknown" in html
        assert 'Weekly usage</span><span class="v">n/a' in html  # OPS-POLISH-1
        assert GHP not in html


def test_upload_lands_in_to_bots_with_restrictive_modes(gweb) -> None:
    s, gb, _, tmp = gweb
    code, out = upload(s, "weekly notes.md", b"notes for the bots\n")
    assert code == 200 and out["ok"] and "uploaded to-bots/weekly notes.md" in out["result"]
    f = tmp / "exchange" / "to-bots" / "weekly notes.md"
    assert f.read_bytes() == b"notes for the bots\n" and stat.S_IMODE(f.stat().st_mode) == 0o640
    assert "weekly notes.md" in page(s)
    code, out = upload(s, "weekly notes.md", b"again")
    assert code == 409 and "already exists" in out["result"]


def test_new_exchange_folders_are_created_0750(tmp_path: Path) -> None:
    cfg, root = setup_box(tmp_path, status_doc())
    import shutil

    shutil.rmtree(root / "to-bots")
    gb = GrokbotBackend(cfg)
    import io

    out = gb.upload("a.md", io.BytesIO(b"x"), 1)
    assert out["ok"] and stat.S_IMODE((root / "to-bots").stat().st_mode) == 0o750


def test_over_25_mb_is_refused_before_copy(gweb) -> None:
    s, gb, _, tmp = gweb
    h = {"Content-Type": "application/octet-stream", "X-Ops-Name": "big.bin", "Cookie": s.cookie,
         "X-Ops-CSRF": s.csrf, "Content-Length": str(25 * 1024 * 1024 + 1)}
    import http.client

    conn = http.client.HTTPConnection("127.0.0.1", s.port, timeout=10)
    conn.putrequest("POST", "/api/grokbot/upload")
    for k, v in h.items():
        conn.putheader(k, v)
    conn.endheaders()  # no body is sent: the answer must come from Content-Length alone
    r = conn.getresponse()
    out = json.loads(r.read())
    conn.close()
    assert r.status == 413 and "refused before copy" in out["result"] and "25 MB" in out["result"]
    assert sorted(p.name for p in (tmp / "exchange" / "to-bots").iterdir()) == ["research"]
    assert gb.check_upload("ok.md", 25 * 1024 * 1024) == ""


@pytest.mark.parametrize("name", ["2026-11-29 notes.md", "20261129-notes.md", "11-29-2026 notes.md", "2026_11 x.md",
                                  ".hidden", "../escape.md", "a/b.md", f"key-{GHP}.txt", "id_ed25519"])
def test_bad_upload_names_are_refused(gweb, name: str) -> None:
    s, _, _, tmp = gweb
    code, out = upload(s, name, b"x")
    assert code == 409 and out["ok"] is False and out["result"].startswith("refused")
    assert GHP not in json.dumps(out)
    assert sorted(p.name for p in (tmp / "exchange" / "to-bots").iterdir()) == ["research"]


def test_date_rule_allows_dates_after_the_subject() -> None:
    assert name_problem("notes 2026-11-29.md") == "" and name_problem("s19-checklist.md") == ""
    assert "date-first" in name_problem("2026-11-29.md")


def test_secret_body_is_refused_and_not_kept(gweb) -> None:
    s, _, _, tmp = gweb
    code, out = upload(s, "config.txt", f"token = {GHP}\n".encode())
    assert code == 409 and "holds a secret" in out["result"]
    assert sorted(p.name for p in (tmp / "exchange" / "to-bots").iterdir()) == ["research"]


def test_download_to_a_chosen_folder_and_refusals(gweb, tmp_path: Path) -> None:
    s, gb, _, tmp = gweb
    html = page(s)
    assert "research/research-heat-pumps-1a2b3c4d.md" in html and "s19-checklist.md" in html
    assert "[redacted name]" in html and GHP not in html
    dest = tmp / "dl"
    code, out = gpost(s, "download", {"file": "research/research-heat-pumps-1a2b3c4d.md", "dest": str(dest)})
    assert code == 200 and out["ok"], out
    got = dest / "research-heat-pumps-1a2b3c4d.md"
    assert got.read_text() == "Summary" and stat.S_IMODE(got.stat().st_mode) == 0o600
    desk = str(Path("~").expanduser() / "Desktop")
    work = str(Path("/Volumes") / "Work")
    for bad, why in ((desk, "not the Desktop"), (work + "/x", "not the Work drive"), ("relative/dir", "absolute"),
                     (str(tmp / "nope"), "does not exist")):
        code, out = gpost(s, "download", {"file": "s19-checklist.md", "dest": bad})
        assert code == 409 and why in out["result"], (bad, out)
    for f in ("../grokbot-status.json", "research/../../x", f"token-{GHP}.txt", "nope.md"):
        code, out = gpost(s, "download", {"file": f, "dest": str(dest)})
        assert code == 409 and out["result"].startswith("refused") and GHP not in json.dumps(out)
    code, out = gpost(s, "download", {"file": "research/research-heat-pumps-1a2b3c4d.md", "dest": str(dest)})
    assert code == 409 and "already in that folder" in out["result"]


def test_research_folders_visible_and_the_s18_writer_still_works(gweb) -> None:
    from ops_agent.research import write_request
    from ops_core import research as r

    s, gb, _, tmp = gweb
    plan = r.plan_online("Heat pumps below freezing?", [], gb.status(), wake=False, machine="alphapro")
    write_request(plan, plan["phrase"], root=tmp / "exchange", status=gb.status())
    assert (tmp / "exchange" / "to-bots" / "research" / plan["request"]).is_file()
    html = page(s)
    assert f"research/{plan['request']}" in html and "research/research-heat-pumps-1a2b3c4d.md" in html


def test_open_grok_bot_and_page_links_fire_the_documented_command(gweb) -> None:
    s, gb, _, tmp = gweb
    code, out = gpost(s, "open", {})
    assert code == 200 and out["result"] == "opened Grok Bot"
    code, out = gpost(s, "open-page", {"i": 0})
    assert code == 200 and out["result"] == "opened Page: S18 report"
    code, out = gpost(s, "open-page", {"i": 1})  # the http:// link was dropped by the loader
    assert code == 409 and "no such Page link" in out["result"]
    log = (tmp / "gbin" / "open.log").read_text().splitlines()
    assert log == ["-Ra Grok Bot", "-a Grok Bot", "https://example.org/pages/s18"]
    (tmp / "gbin" / "missing").write_text("")
    code, out = gpost(s, "open", {})
    assert code == 409 and out["result"] == "the Grok Bot desktop app is not installed on this Mac"
    assert (tmp / "gbin" / "open.log").read_text().splitlines()[-1] == "-Ra Grok Bot"  # no launch attempt


def test_wake_hits_the_stub_with_the_test_key_and_never_leaks_it(gweb) -> None:
    s, gb, post, tmp = gweb
    assert 'data-gact="wake">Wake</button>' in page(s)  # on by default, enabled under the cap
    code, out = gpost(s, "wake", {})
    assert code == 200 and out["result"] == "woken: HTTP 200 (a run started; it has not finished)"
    (url, body, headers), = post.calls
    assert url == "http://127.0.0.1:9/hooks/wake" and headers["Authorization"] == f"Bearer {KEY}"
    assert json.loads(body) == {"event": "wake", "source": "ops-centre-grokbot-window"}
    blobs = [json.dumps(out), page(s), s.req("GET", "/grokbot")[2].decode(), s.req("GET", "/partial")[2].decode(),
             s.req("GET", "/api/state")[2].decode(), (tmp / "gj" / "grokbot.jsonl").read_text()]
    assert all(KEY not in b and KEY[4:] not in b for b in blobs)
    assert stat.S_IMODE((tmp / "gj" / "grokbot.jsonl").stat().st_mode) == 0o600
    assert stat.S_IMODE((tmp / "gj").stat().st_mode) == 0o700
    post.code = 500
    code, out = gpost(s, "wake", {})
    assert code == 409 and "HTTP 500" in out["result"]


def test_wake_off_and_missing_key_make_no_call(gweb, tmp_path: Path) -> None:
    s, gb, post, tmp = gweb
    code, out = gpost(s, "wake-setting", {"on": False})
    assert code == 200 and out["result"] == "wake turned off"
    assert stat.S_IMODE((tmp / "gset.json").stat().st_mode) == 0o600
    assert 'data-gact="wake" disabled>' in page(s) and "wake refused: wake is off" in page(s)
    code, out = gpost(s, "wake", {})
    assert code == 409 and out["result"] == "not sent: wake is off" and post.calls == []
    gpost(s, "wake-setting", {"on": True})
    gb.key = lambda: None
    code, out = gpost(s, "wake", {})
    assert code == 409 and out["result"] == "not sent: no webhook key in the Keychain" and post.calls == []


@pytest.mark.parametrize(("usage", "cap", "thresholds", "why"), [
    (44.0, "OK", None, "at or above the no-new-stages threshold (44%)"),
    (31.5, "no new stages", None, "cap state is no new stages"),
    (45.0, "hard stop", None, "cap state is hard stop"),
    (45.2, "OK", None, "at or above the hard stop (45%)"),
    (31.0, "OK", {"no_new_stages": 30, "hard_stop": 35}, "at or above the no-new-stages threshold (30%)"),
])
def test_wake_is_refused_under_the_cap(tmp_path: Path, usage: float, cap: str, thresholds: Any, why: str) -> None:
    over = {"thresholds": thresholds} if thresholds else {}
    cfg, _ = setup_box(tmp_path, status_doc(usage=usage, cap=cap), **over)
    post = Poster()
    gb = GrokbotBackend(cfg, key=lambda: KEY, post=post)
    out = gb.wake()
    assert out["ok"] is False and why in out["result"] and post.calls == []
    assert why in grokbot.window_body(grokbot.grokbot_view(gb), "huddy")


@pytest.mark.parametrize("op", ["upload", "download", "open", "open-page", "wake", "wake-setting"])
def test_grokbot_verbs_are_csrf_and_loopback_gated(gweb, op: str) -> None:
    s, _, post, tmp = gweb
    ctype = "application/octet-stream" if op == "upload" else "application/json"
    for hdr in ({"X-Ops-CSRF": "0" * 40}, {"Cookie": ""}, {"Origin": "http://evil.example"},
                {"Host": "evil.example"}):
        code, out = gpost(s, op, raw=b"{}", **{"Content-Type": ctype, **hdr})
        if "Host" in hdr:  # 0.13.6: refused at the door (421) before the action guard
            assert code == 421 and out["error"] == "misdirected", (op, hdr)
        else:
            assert code == 403 and out["error"] == "forbidden", (op, hdr)
    assert s.req("GET", f"/api/grokbot/{op}")[0] == 405 and s.req("HEAD", f"/api/grokbot/{op}")[0] == 405
    assert post.calls == [] and not (tmp / "gbin" / "open.log").exists()
    assert sorted(p.name for p in (tmp / "exchange" / "to-bots").iterdir()) == ["research"]


def test_grokbot_off_is_503_and_window_says_so(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    srv, s = _serve(state, hm)
    try:
        html = s.open("/grokbot")
        assert "The Grok Bot window is off" in html and 'name="ops-csrf"' not in html
        assert json.loads(s.req("GET", "/healthz")[2])["grokbot"] == "off"
    finally:
        srv.shutdown()
        srv.server_close()


def test_window_page_shell_theme_and_entry(gweb) -> None:
    s, *_ = gweb
    full = s.req("GET", "/grokbot?theme=github-dark")[2].decode()
    assert 'data-theme="slate"' in full and 'data-partial="/grokbot/partial"' in full
    assert '<script src="/static/grokbot.js" defer></script>' in full and "#ffffff" not in full.lower()
    assert s.req("GET", "/static/grokbot.js")[0] == 200
    main = s.req("GET", "/")[2].decode()
    part = s.req("GET", "/partial")[2].decode()  # 0.14.0: the button sits in the header's tool row (refreshed too)
    assert main.count(render.GROKBOT_ENTRY) == 1 and part.count(render.GROKBOT_ENTRY) == 1
    assert grokbot.WEBVIEW_NOTE in full and "not clean" in grokbot.WEBVIEW_NOTE  # the web-view result, recorded
    for tag in ('tabindex="0" role="button"', 'data-gact="open"', 'id="gdest"', 'class="grow"'):
        assert tag in full  # keyboard path: focusable rows, drop zone, buttons, folder field


def test_no_private_addresses_or_personal_paths_in_window_sources() -> None:
    pkg = Path(render.__file__).parent
    blob = "".join((pkg / n).read_text() for n in ("grokbot.py", "compact.py", "static/grokbot.js"))
    assert not re.search(r"\b(?:10\.\d+|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\b|\.local\b|/Volumes/Work|~/Desktop",
                         blob)


class _Tree(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ev: list[Any] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        keep = []
        for k, v in attrs:
            if k in ("scope", "data-from", "data-to"):
                continue
            if k == "class" and v:
                v = " ".join(CLASS_ALIASES.get(t, t) for t in v.split())
            if k == "href" and v:
                v = v.replace("%3A", ":")
            keep.append((k, v))
        self.ev.append(("span" if tag == "i" else tag, sorted(keep)))

    def handle_data(self, data: str) -> None:
        self.ev.append(data)


def _tree(html: str) -> list[Any]:
    t = _Tree()
    t.feed(html)
    return t.ev


def test_compaction_keeps_the_same_elements_text_and_attributes(fleet: tuple[Path, Path],
                                                                monkeypatch: pytest.MonkeyPatch) -> None:
    """compact() only respells the fleet and Models markup: the same start tags, attributes (aliased classes) and
    text in the same order as the uncompacted 0.9.0-style markup, at rest and with a fleet card selected."""
    import modelsfixtures

    state, hm = fleet
    (state / "models.json").write_text(json.dumps(modelsfixtures.fleet_models("demo")))
    srv, s = _serve(state, hm)
    try:
        for q in ("", "?select=airhub"):
            small = s.req("GET", "/partial" + q)[2].decode()
            monkeypatch.setattr(render, "compact", lambda h, **_: h)
            big = s.req("GET", "/partial" + q)[2].decode()
            monkeypatch.undo()
            assert len(small) < len(big) - 2500 and "id=models" in small and 'title="LM Studio"' in small
            assert _tree(small) == _tree(big)
    finally:
        srv.shutdown()
        srv.server_close()


def test_partial_budget_2048_headroom_with_the_model_list_and_every_card(fleet: tuple[Path, Path],
                                                                          tmp_path: Path) -> None:
    """Brainstorm's S19 condition: every card on WITH the demo model list, the Grok Bot window on, each tools-band row
    open in turn: /partial <= 30,720 - 2,048 B."""
    import stubsshush
    from test_research_web import make_config

    import modelsfixtures
    from ops_agent.deployfix import make_deploy_fleet
    from ops_agent.relocfleet import make_fleet
    from ops_web.actions import ActionsBackend
    from ops_web.deploy_card import DeployBackend
    from ops_web.keys_card import KeysBackend
    from ops_web.research_card import ResearchBackend

    state, hm = fleet
    (state / "models.json").write_text(json.dumps(modelsfixtures.fleet_models("demo")))
    clock = datetime(2026, 11, 29, 18, 0, tzinfo=UTC)
    ab = ActionsBackend(make_fleet(tmp_path / "afleet", files=3).root, clock=lambda: clock,
                        probe=lambda a, p: {"ping": True, "ssh": True})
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
    cfg, _ = setup_box(tmp_path / "g", status_doc())
    gb = GrokbotBackend(cfg, key=lambda: KEY, post=Poster())
    srv, s = _serve(state, hm, actions=ab, keys=kb, deploy=db, research=rb, grokbot=gb)
    try:
        _, st = s.post("plan", {"kind": "deploy-settings", "params": {"host": "fake-airhub"}})
        _, op = s.post("plan", {"kind": "research-online", "params": {"host": "alphapro", "question": "W" * 400}})
        s.open("/grokbot")
        upload(s, "notes.md", b"x")
        sizes = {}
        for path in ("/partial", "/partial?drow=fake-airhub", f"/partial?drow=fake-airhub&action={st['id']}",
                     "/partial?rrow=alphapro", f"/partial?rrow=alphapro&action={op['id']}", "/grokbot/partial",
                     "/grokbot/partial?gb=Ops%20Center"):
            code, _, body = s.req("GET", path)
            sizes[path] = len(body)
            assert code == 200 and len(body) <= 30720 - 2048, (path, len(body))
    finally:
        srv.shutdown()
        srv.server_close()
    print("S19-partial-sizes", json.dumps(sizes))
    assert os.environ.get("OPS_LIVE") is None
