"""0.13.1: ``GET /api/cache`` (ops-cache-export/1) on AirHub and the read-only mirror on the Macs with no collector."""

from __future__ import annotations

import argparse
import json
import urllib.request
from datetime import timedelta
from pathlib import Path

import pytest
from webhelpers import LIVE_NOW, build_state

from ops_web import cli
from ops_web.mirror import FILES, Mirror, check_source
from ops_web.server import app_for, serve_in_thread
from ops_web.state import StateReader


def source_server(tmp_path: Path):
    (tmp_path / "src").mkdir()
    state, hm = build_state(tmp_path / "src")
    app = app_for(state, hm, clock=lambda: LIVE_NOW)
    srv, _ = serve_in_thread(app, "127.0.0.1", 0)
    return srv, state, hm


def url_of(srv) -> str:
    return f"http://127.0.0.1:{srv.server_address[1]}"


def test_the_source_must_be_loopback():
    assert check_source("http://127.0.0.1:8090") == "http://127.0.0.1:8090"
    assert check_source("http://localhost:8090/") == "http://localhost:8090"
    for bad in ("http://example.test:8090", "https://127.0.0.1:8090", "http://127.0.0.1", "file:///etc/passwd", ""):
        with pytest.raises(ValueError, match="loopback"):
            check_source(bad)


def test_api_cache_exports_the_collector_files(tmp_path):
    srv, state, _ = source_server(tmp_path)
    try:
        doc = json.loads(urllib.request.urlopen(url_of(srv) + "/api/cache", timeout=5).read())
    finally:
        srv.shutdown()
    assert doc["schema"] == "ops-cache-export/1"
    assert "fleet.json" in doc["files"] and "hostmap.json" in doc["files"]
    assert set(doc["files"]) <= set(FILES)
    assert doc["files"]["fleet.json"] == json.loads((state / "fleet.json").read_text())


def test_the_mirror_copies_the_cache_and_the_page_has_data(tmp_path):
    srv, state, _ = source_server(tmp_path)
    dest = tmp_path / "dst"
    try:
        m = Mirror(url_of(srv), dest)
        assert m.fetch_once() is True
    finally:
        srv.shutdown()
    note = json.loads((dest / "mirror.json").read_text())
    assert note["schema"] == "ops-mirror/1" and note["ok"] is True and note["last_ok"]
    src_hosts = StateReader(state, None).read(LIVE_NOW).hosts
    snap = StateReader(dest, dest / "hostmap.json").read(LIVE_NOW)
    assert snap.status == "live" and len(snap.hosts) == len(src_hosts) > 0
    assert (dest / "fleet.json").stat().st_mode & 0o077 == 0  # private files


def test_when_airhub_stops_answering_the_page_turns_stale_and_says_why(tmp_path):
    srv, _, _ = source_server(tmp_path)
    dest = tmp_path / "dst"
    m = Mirror(url_of(srv), dest)
    assert m.fetch_once() is True
    srv.shutdown()
    srv.server_close()
    assert m.fetch_once() is False
    assert json.loads((dest / "mirror.json").read_text())["ok"] is False
    assert (dest / "fleet.json").exists()  # the last good copy stays, never invented
    snap = StateReader(dest, None).read(LIVE_NOW + timedelta(seconds=3600))
    assert snap.status == "stale" and snap.reason == "collector has not updated its cache"  # 0.14.3: no mirror note


def test_a_mirror_that_never_got_data_says_offline_with_the_mirror_note(tmp_path):
    dest = tmp_path / "dst"
    m = Mirror("http://127.0.0.1:19", dest)  # nothing listens on 19
    assert m.fetch_once() is False
    snap = StateReader(dest, None).read(LIVE_NOW)
    assert snap.status == "offline" and snap.reason == "no collector cache"  # 0.14.3: no mirror note


def test_a_source_that_is_not_an_export_is_refused(tmp_path):
    dest = tmp_path / "dst"
    m = Mirror("http://127.0.0.1:19", dest, fetch=lambda url: b'{"schema": "something-else/1"}')
    assert m.fetch_once() is False and "ops-cache-export/1" in (m.error or "")
    assert not (dest / "fleet.json").exists()


def test_live_config_takes_a_loopback_mirror_source_only(tmp_path):
    cfg = tmp_path / "live.json"
    cfg.write_text(json.dumps({"schema": "ops-web-live/1", "mirror_source": "http://127.0.0.1:8090",
                               "state_dir": str(tmp_path / "m")}))
    ns = argparse.Namespace(live_config=str(cfg), mirror_source=None, state_dir=None)
    cli.apply_live_config(ns)
    assert ns.mirror_source == "http://127.0.0.1:8090" and ns.state_dir == str(tmp_path / "m")
    cfg.write_text(json.dumps({"schema": "ops-web-live/1", "mirror_source": "http://example.test:8090"}))
    with pytest.raises(SystemExit, match="loopback"):
        cli.apply_live_config(argparse.Namespace(live_config=str(cfg), mirror_source=None))


def test_healthz_and_the_startup_line_name_the_mirror(tmp_path):
    (tmp_path / "s").mkdir()
    state, hm = build_state(tmp_path / "s")
    app = app_for(state, hm)
    app.mirror = Mirror("http://127.0.0.1:8090", tmp_path / "d")
    assert any("mirror" in p for p in cli.live_parts(app))
    srv, _ = serve_in_thread(app, "127.0.0.1", 0)
    try:
        hz = json.loads(urllib.request.urlopen(url_of(srv) + "/healthz", timeout=5).read())
    finally:
        srv.shutdown()
    assert hz["mirror"] == "on"
