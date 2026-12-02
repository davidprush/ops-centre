"""S26 (0.13.0): ``--live-config`` (ops-web-live/1) and the ops-web LaunchAgent plist (127.0.0.1 only)."""

from __future__ import annotations

import json
import plistlib

import pytest

from ops_web import cli


def ns_for(tmp_path, data):
    p = tmp_path / "live.json"
    p.write_text(json.dumps(data))
    return cli.parser().parse_args(["serve", "--live-config", str(p)])


def test_live_config_fills_unset_backends(tmp_path):
    ns = ns_for(tmp_path, {"schema": "ops-web-live/1", "research_config": "~/r.json", "deploy_fleet": ""})
    cli.apply_live_config(ns)
    assert ns.research_config.endswith("/r.json") and not ns.research_config.startswith("~")
    assert ns.deploy_fleet is None


def test_flags_win_over_the_file(tmp_path):
    p = tmp_path / "live.json"
    p.write_text(json.dumps({"schema": "ops-web-live/1", "research_config": "/a"}))
    ns = cli.parser().parse_args(["serve", "--live-config", str(p), "--research-config", "/b"])
    cli.apply_live_config(ns)
    assert ns.research_config == "/b"


@pytest.mark.parametrize("data", [{"schema": "x"}, {"schema": "ops-web-live/1", "host": "0.0.0.0"},
                                  {"schema": "ops-web-live/1", "port": "80"}, {"schema": "ops-web-live/1", "deploy_fleet": 3}])
def test_bad_live_configs_are_refused(tmp_path, data):
    with pytest.raises(SystemExit):
        cli.apply_live_config(ns_for(tmp_path, data))


def test_missing_live_config_is_refused(tmp_path):
    ns = cli.parser().parse_args(["serve", "--live-config", str(tmp_path / "nope.json")])
    with pytest.raises(SystemExit):
        cli.apply_live_config(ns)


def test_plist_is_loopback_and_passes_the_live_config():
    d = plistlib.loads(cli.plist_text("~/.config/ops-centre/ops-web-live.json", "/x/bin/ops-web").encode())
    argv = d["ProgramArguments"]
    assert d["Label"] == "net.secondbrain.ops-web" and argv[:2] == ["/x/bin/ops-web", "serve"]
    assert argv[argv.index("--host") + 1] == "127.0.0.1" and "--live-config" in argv
    assert "0.0.0.0" not in cli.plist_text() and d["EnvironmentVariables"]["OPS_WEB_HOST"] == "127.0.0.1"


def test_plist_cli(capsys):
    assert cli.main(["plist", "--live-config", "/c/live.json"]) == 0
    assert "/c/live.json" in capsys.readouterr().out


def test_plist_port_for_alphapro_and_airclient(capsys):
    assert cli.main(["plist", "--port", "8091"]) == 0
    d = plistlib.loads(capsys.readouterr().out.encode())
    assert d["ProgramArguments"][-1] == "8091" and d["EnvironmentVariables"]["OPS_WEB_PORT"] == "8091"
    with pytest.raises(SystemExit):
        cli.plist_text(port=80)


class FakeServer:
    """Stands in for the socket: records the app's state when it "starts listening", then waits for the live parts."""

    server_address = ("127.0.0.1", 18099)

    def __init__(self, app, seen):
        self.app, self.seen = app, seen
        seen["starting_at_listen"] = app.starting

    def serve_forever(self, poll_interval=0.5):
        import time

        for _ in range(100):
            if not self.app.starting:
                break
            time.sleep(0.05)
        self.seen["starting_at_end"] = self.app.starting

    def server_close(self):
        pass


def test_a_bad_live_backend_falls_back_to_read_only(tmp_path, monkeypatch, capsys):
    live = tmp_path / "live.json"
    live.write_text(json.dumps({"schema": "ops-web-live/1", "deploy_fleet": str(tmp_path / "missing.json")}))
    seen: dict = {}
    built = []

    def fake_make(app, host, port, quiet=True):
        built.append(app)
        return FakeServer(app, seen)

    monkeypatch.setattr(cli, "make_server", fake_make)
    code = cli.main(["serve", "--live-config", str(live), "--state-dir", str(tmp_path), "--port", "18099"])
    cap = capsys.readouterr()
    assert code == 0 and built[0].deploy is None and seen["starting_at_end"] is False
    assert "serving read-only" in cap.err and "live parts ready" in cap.out and "none (all backends off)" in cap.out


def test_live_parts_are_prepared_after_the_socket_is_listening(tmp_path, monkeypatch, capsys):
    live = tmp_path / "live.json"
    live.write_text(json.dumps({"schema": "ops-web-live/1", "deploy_fleet": "x"}))
    seen: dict = {}

    def slow_backends(ns):
        import time

        time.sleep(0.3)  # a slow Ollama / sshush probe must not delay /healthz
        return {"deploy": object(), "models_actions": object()}

    monkeypatch.setattr(cli, "build_backends", slow_backends)
    monkeypatch.setattr(cli, "make_server", lambda app, host, port, quiet=True: FakeServer(app, seen))
    assert cli.main(["serve", "--live-config", str(live), "--state-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out.splitlines()
    assert seen["starting_at_listen"] is True and seen["starting_at_end"] is False
    listening = next(i for i, ln in enumerate(out) if "listening on" in ln)
    ready = next(i for i, ln in enumerate(out) if "live parts ready" in ln)
    assert listening < ready and "read-only" not in out[listening] and "deploy, models" in out[ready]


def test_healthz_says_starting_until_the_live_parts_are_ready(tmp_path):
    from test_actions_web import Sess
    from webhelpers import LIVE_NOW, build_state

    from ops_web.server import app_for, serve_in_thread

    state, hm = build_state(tmp_path)
    app = app_for(state, hm, clock=lambda: LIVE_NOW)
    app.starting = True
    srv, _ = serve_in_thread(app, "127.0.0.1", 0)
    try:
        s = Sess(int(srv.server_address[1]))
        assert json.loads(s.req("GET", "/healthz")[2]).get("starting") is True
        app.starting = False
        assert "starting" not in json.loads(s.req("GET", "/healthz")[2])
    finally:
        srv.shutdown()
        srv.server_close()
