"""ops-web 0.4.0 (S14): the Relocation Pipeline card and Library tile rendered from a real live drill.

One module fixture runs ``ops-agent relocate drill-all`` (both drills on one scratch loopback fleet: two sshd on
127.0.0.1 with fake HOMEs under tmp_path, all stopped and removed afterwards) and exports ``relocation.json`` into a web
state folder. The page stays GET / HEAD only on 127.0.0.1, /partial under 30 KB, zero #ffffff, both themes.
"""

from __future__ import annotations

import json
import re
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from webhelpers import Client, build_state, start

from ops_agent import cli
from ops_agent.relocdrill import FRAGMENTS
from ops_web.relocation_card import relocation_view, replica_rows

WHITE = re.compile(r"#fff(?:fff)?\b|(?<![\w-])white(?![\w-])|rgb\(\s*255\s*,\s*255\s*,\s*255", re.I)

pytestmark = pytest.mark.skipif(not (Path("/usr/sbin/sshd").exists() and shutil.which("rsync")),
                                reason="needs the system sshd and rsync (macOS)")


@pytest.fixture(scope="module")
def drilled(tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[Client, dict[str, Any]]]:
    base = tmp_path_factory.mktemp("s14web")
    (base / "web").mkdir()
    state, hm = build_state(base / "web")
    fleet = base / "fleet"
    code = cli.main(["relocate", "drill-all", "--workdir", str(fleet), "--export", str(state / "relocation.json"),
                     "--yes-phrase"])
    assert code == 0
    assert not fleet.exists()  # the scratch fleet (sshd, fake HOMEs) is gone
    data = json.loads((state / "relocation.json").read_text())
    srv, c = start(state, hm)
    try:
        yield c, data
    finally:
        srv.shutdown()
        srv.server_close()


def card(html: str) -> str:
    m = re.search(r'<section class="pipeline reloc" id="reloc">.*?</section>', html, re.S)
    assert m, "relocation card missing"
    return m.group(0)


def test_view_file_is_the_live_drill(drilled: tuple[Client, dict[str, Any]]) -> None:
    _, data = drilled
    assert data["live"] is True and data["transport"] == "ssh" and data["dry_run"] is False
    assert [m["status"] for m in data["moves"]][:2] == ["moved-back", "moved"]
    assert data["replicas"] == [] and [h["status"] for h in data["replica_history"]] == ["added", "removed"]
    assert data["journal"]["mode"] == "600"
    text = json.dumps(data)
    assert not any(f in text for f in FRAGMENTS)


@pytest.mark.parametrize("theme", ["huddy", "github-dark"])
def test_card_shows_round_trip_downtime_backup_and_window(drilled: tuple[Client, dict[str, Any]], theme: str) -> None:
    c, data = drilled
    q = "" if theme == "huddy" else "?theme=github-dark"
    html = c.get("/" + q)
    rc = card(html)
    assert "Relocation pipeline \u00b7 live drill \u00b7 ssh" in rc
    assert "Moved back" in rc and "Round trip \u00b7 forward downtime " in rc and "back downtime " in rc
    assert re.search(r"forward downtime \d+(\.\d+)? (ms|s)", rc)
    assert "Backup \u2713" in rc and "on fake-airhub" in rc
    assert "Frozen 7-day window (until " in rc and " ET)" in rc and "source live again" in rc
    assert "ops-collector \u00b7 fake-alphapro \u203a fake-airhub" in rc
    assert not WHITE.search(html)
    lib = re.search(r'<section class="tile" id="tile-library">.*?</section>', html, re.S)
    assert lib and "Replica" in lib.group(0) and "removed \u00b7 set aside" in lib.group(0)


def test_forward_leg_selected_by_move_link(drilled: tuple[Client, dict[str, Any]]) -> None:
    c, data = drilled
    fwd = next(m for m in data["moves"] if m["status"] == "moved")
    rc = card(c.get(f"/?move={fwd['move_id']}"))
    assert ">Moved<" in rc and "Backup \u2713" in rc
    assert f"downtime {fwd['downtime_ms'] / 1000:.2f} s" in rc or f"downtime {fwd['downtime_ms']:.0f} ms" in rc


def test_partial_budget_and_read_only(drilled: tuple[Client, dict[str, Any]]) -> None:
    c, _ = drilled
    st, _, body = c.req("GET", "/partial")
    assert st == 200 and len(body) < 30 * 1024
    for verb in ("POST", "PUT", "DELETE", "PATCH", "OPTIONS"):
        status, h, _ = c.req(verb, "/", body=b"x=1")
        assert status == 405 and h["allow"] == "GET, HEAD"
    assert c.req("HEAD", "/")[:1] == (200,)
    from ops_web.server import NotLoopback, check_host

    with pytest.raises(NotLoopback):
        check_host("0.0.0.0")


def test_replica_rows_added_then_removed() -> None:
    names = {"fake-alphapro": "Fake AlphaPro"}
    added = {"replicas": [{"role": "wikipedia-replica", "host": "fake-alphapro", "checksum": "844d5d298b30"}],
             "replica_history": [{"host": "fake-alphapro", "status": "added"}]}
    assert replica_rows(added, names) == [{"k": "Replica \u00b7 Fake AlphaPro",
                                           "v": "added \u00b7 844d5d29 \u00b7 checksum ok", "tone": "ok"}]
    removed = {"replicas": [], "replica_history": [{"host": "fake-alphapro", "status": "added"},
                                                   {"host": "fake-alphapro", "status": "removed"}]}
    assert replica_rows(removed, names)[0]["v"] == "removed \u00b7 set aside"
    assert replica_rows({}, names) == []


def test_s13_dry_run_views_are_unchanged_in_shape() -> None:
    m = {"move_id": "mv-1", "role": "notes-server", "source": "fake-airhub", "target": "fake-alphapro",
         "status": "moved", "downtime_s": 1.5, "steps": [], "plan_sha256": "ab" * 32}
    rv = relocation_view({"moves": [m], "frozen": []}, "", False)
    assert rv["mode"] == "dry-run" and rv["downtime"] == "1.50 s" and rv["backup"] is None and rv["trip"] is None
