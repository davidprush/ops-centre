"""ops-web 0.3.0 Relocation Pipeline card (S13, Spec 2.1 §6.3): recorded dry-run moves from the fake fleet rendered
read-only: plan hash, 6-stage strip with timings and status, rollback trace, red recovery card, frozen-source badge,
journal summary. GET / HEAD only, 405 otherwise, /partial under 30 KB, zero #ffffff, both themes."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from test_budgets import REFRESH_LIMIT, busy
from webhelpers import Client, build_state, start

from ops_agent.relocate_cli import build_view as reloc_view
from ops_agent.relocfleet import make_fleet
from ops_core.relocate import Relocator
from ops_web.relocation_card import STAGES

WHITE = re.compile(r"#fff(?:fff)?\b|(?<![\w-])white(?![\w-])|rgb\(\s*255\s*,\s*255\s*,\s*255", re.I)
TGT = "fake-alphapro"


def _save(fl, res) -> None:
    out = fl.journal_dir / "results" / f"{res.move_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res.as_dict()))


def recorded(tmp_path: Path, secret: str = "") -> tuple[tuple[Path, Path], dict[str, str]]:
    """A collector cache plus relocation.json with three recorded moves: moved, rolled back, needs attention."""
    planted = {".env": f"value = {secret}\n", "api_token.txt": secret} if secret else None
    fl = make_fleet(tmp_path / "fleet", ready_timeout_s=2.0, planted=planted)
    r = Relocator(fl, fl.journal_dir)
    ids = {}
    for role, fault in (("feed-server", (4, "link-drop")), ("chat-server", (5, "fail")), ("notes-server", None)):
        if fault:
            fl.inject(fault[0], fault[1], target=TGT, role=role)
        p = r.plan(role, TGT)
        res = r.execute(p, r.approve(p, p["approval_phrase"]))
        _save(fl, res)
        ids[res.status] = res.move_id
        fl.fault = None
        fl.set_link(TGT, True)
    (tmp_path / "web").mkdir()
    state, hm = build_state(tmp_path / "web")
    (state / "relocation.json").write_text(json.dumps(reloc_view(fl.root)))
    return (state, hm), ids


@pytest.fixture
def moves(tmp_path: Path):
    fleet, ids = recorded(tmp_path)
    srv, c = start(*fleet)
    yield c, ids
    srv.shutdown()
    srv.server_close()


def card(html: str) -> str:
    m = re.search(r'<section class="pipeline reloc" id="reloc">.*?</section>', html, re.S)
    assert m, "relocation card missing"
    return m.group(0)


def test_success_state_shows_plan_strip_frozen_badge_and_journal(moves) -> None:
    c, ids = moves
    html = card(c.get(f"/?move={ids['moved']}"))
    assert "Relocation pipeline \u00b7 dry-run" in html and ">Moved<" in html
    assert len(re.findall(r'<div class="rs ok">', html)) == len(STAGES) == 6
    assert re.search(r"plan [0-9a-f]{8}", html) and "checksum match" in html and "downtime " in html
    assert "Source frozen 7 days" in html and "fake-airhub" in html and " ET" in html and "Move back available" in html
    assert re.search(r"relocate\.jsonl \u00b7 mode 600 \u00b7 \d+ events \u00b7 lock free", html)
    for t, _, _ in STAGES:
        assert t in html
    assert html.count('class="rh ') == 3 and 'aria-current="true"' in html


def test_rolled_back_state_shows_trace_and_failed_stage(moves) -> None:
    c, ids = moves
    html = card(c.get(f"/?theme=github-dark&move={ids['rolled-back']}"))
    assert ">Rolled back<" in html and 'class="rs rb"' in html and "failed \u00b7 rolled back" in html
    assert "stop target service" in html and "start source service" in html and "discard target staging" in html
    assert "Source frozen" not in html and 'role="alert"' not in html
    assert 'class="rs idle"' in html  # Switch clients never ran


def test_needs_attention_state_is_a_red_recovery_card(moves) -> None:
    c, ids = moves
    html = card(c.get(f"/?move={ids['needs-attention']}"))
    assert ">Needs attention<" in html and 'class="rs na"' in html
    assert '<div class="recovery" role="alert">' in html and "manual recovery" in html
    assert "Source fake-airhub is running feed-server" in html and "On fake-alphapro:" in html


def test_idle_card_without_relocation_file(client: Client) -> None:
    html = card(client.get("/"))
    assert "Relocation pipeline \u00b7 idle" in html and html.count('class="rs idle"') == 6


def test_read_only_verbs_and_loopback(moves) -> None:
    c, ids = moves
    for m in ("POST", "PUT", "DELETE", "PATCH", "OPTIONS"):
        status, h, _ = c.req(m, f"/?move={ids['moved']}", body=b"x=1")
        assert status == 405 and h["allow"] == "GET, HEAD"
    status, _, body = c.req("HEAD", f"/partial?move={ids['moved']}")
    assert status == 200 and body == b""
    from ops_web.server import NotLoopback, check_host

    with pytest.raises(NotLoopback):
        check_host("0.0.0.0")


def test_partial_under_30kb_with_busy_alerts_and_relocation(tmp_path: Path) -> None:
    (state, hm), ids = recorded(tmp_path)
    busy(state)
    srv, c = start(state, hm)
    try:
        sizes = {p: len(c.req("GET", p)[2]) for p in ("/partial", f"/partial?move={ids['needs-attention']}",
                                                         f"/partial?theme=github-dark&move={ids['rolled-back']}")}
    finally:
        srv.shutdown()
        srv.server_close()
    for p, n in sizes.items():
        assert n < REFRESH_LIMIT, (p, n)
    print(f"relocation refresh payload bytes: {sizes}")


@pytest.mark.parametrize("theme", ["huddy", "github-dark"])
def test_zero_white_in_every_state(moves, theme: str) -> None:
    c, ids = moves
    for mid in ids.values():
        assert not WHITE.search(c.get(f"/?theme={theme}&move={mid}"))


def test_planted_secrets_never_reach_the_page_or_api(tmp_path: Path) -> None:
    value = "sk-" + "Hy6Np3" * 4
    fleet, ids = recorded(tmp_path, secret=value)
    srv, c = start(*fleet)
    try:
        blobs = [c.get(f"/?move={m}") for m in ids.values()] + [c.get("/api/state"), c.get("/partial")]
    finally:
        srv.shutdown()
        srv.server_close()
    for b in blobs:
        assert "Hy6Np3Hy6Np3" not in b and "/Volumes" not in b
