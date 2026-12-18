"""0.13.2: the Minecraft / Dirlume tile sources and the Models-card routes (items 2 and 12). Read-only, nothing invented."""

from __future__ import annotations

import json
import socket
import threading
from pathlib import Path

from ops_collector.tiles_extra import _take_varint, _varint, collect_routes, dirlume_status, minecraft_status


def _server(doc: dict[str, object] | None, seen: list[bytes]) -> int:
    """A tiny Server List Ping answerer on 127.0.0.1 (a closed port when ``doc`` is None)."""
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    port = int(srv.getsockname()[1])
    if doc is None:
        srv.close()
        return port
    srv.listen(1)

    def run() -> None:
        c, _ = srv.accept()
        with c:
            c.settimeout(3)
            seen.append(c.recv(4096))
            body = json.dumps(doc).encode()
            payload = b"\x00" + _varint(len(body)) + body
            c.sendall(_varint(len(payload)) + payload)
        srv.close()

    threading.Thread(target=run, daemon=True).start()
    return port


def test_varint_round_trip() -> None:
    for n in (0, 1, 127, 128, 25565, 2097151):
        assert _take_varint(_varint(n), 0)[0] == n


def test_minecraft_up_reports_version_and_a_player_count_only() -> None:
    seen: list[bytes] = []
    doc = {"version": {"name": "1.21.4", "protocol": 769},
           "players": {"max": 20, "online": 2, "sample": [{"name": "secret-player-name", "id": "x"}]}}
    port = _server(doc, seen)
    st = minecraft_status(f"127.0.0.1:{port}")
    assert st == {"state": "up", "version": "1.21.4", "players": 2}
    assert "secret-player-name" not in json.dumps(st)
    assert seen and seen[0].endswith(b"\x01\x00")  # handshake then the status request, nothing else


def test_minecraft_down_and_bad_specs() -> None:
    assert minecraft_status(f"127.0.0.1:{_server(None, [])}") == {"state": "down"}
    assert minecraft_status("bad host;rm") == {"state": "unknown"}
    assert minecraft_status("127.0.0.1:99999") == {"state": "unknown"}


def test_dirlume_status_keeps_known_keys_of_the_right_type(tmp_path: Path) -> None:
    p = tmp_path / "d.json"
    p.write_text(json.dumps({"state": "idle", "index_age_s": 90, "pending": 3, "plan_approved": True, "undo_journals": 2,
                             "work_ssd": "mounted", "path": "/Users/x/secret", "pending_x": [1]}))
    assert dirlume_status(str(p)) == {"state": "idle", "index_age_s": 90, "pending": 3, "plan_approved": True,
                                      "undo_journals": 2, "work_ssd": "mounted"}
    assert dirlume_status(str(tmp_path / "none.json")) is None and dirlume_status("") is None
    p.write_text("not json")
    assert dirlume_status(str(p)) is None


def test_routes_from_dirlume_settings_and_a_routes_file(tmp_path: Path) -> None:
    s = tmp_path / "settings.json"
    s.write_text(json.dumps({"model_chosen": True, "llm": {"model": "qwen3.5:9b", "rules_only": False}}))
    r = tmp_path / "routes.json"
    r.write_text(json.dumps([{"app": "Notes", "model": "llama3:8b", "from": "alphapro"}, {"app": "x"}]))
    out = collect_routes(str(r), str(s), "airhub")
    assert out == [{"app": "Dirlume", "model": "qwen3.5:9b", "from": "airhub"},
                   {"app": "Notes", "model": "llama3:8b", "from": "alphapro"}]
    s.write_text(json.dumps({"model_chosen": True, "llm": {"model": "q", "rules_only": True}}))
    assert collect_routes("", str(s), "airhub") == []
    assert collect_routes("", "off", "airhub") == []


def test_collector_writes_the_new_tiles_and_routes(state, hostmap_path, clock, ff, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "nohome"))
    port = _server({"version": {"name": "1.21"}, "players": {"online": 0}}, [])
    d = tmp_path / "dl.json"
    d.write_text(json.dumps({"state": "idle", "pending": 0}))
    tr = ff.FakeTransport()
    tr.models_feed = True
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr, minecraft_server=f"127.0.0.1:{port}",
                            dirlume_status_file=str(d), routes_file=str(tmp_path / "r.json"))
    (tmp_path / "r.json").write_text(json.dumps([{"app": "Notes", "model": "llama3:8b"}]))
    col.cycle()
    tiles = json.loads((state / "tiles.json").read_text())
    assert tiles["minecraft"] == {"state": "up", "version": "1.21", "players": 0}
    dl = {k: v for k, v in tiles["dirlume"].items() if k not in ("index", "index_age_s", "work_ssd")}  # 0.13.8
    assert dl == {"state": "idle", "pending": 0}
    models = json.loads((state / "models.json").read_text())
    assert models["routes"] and models["routes"][0]["app"] == "Notes"
