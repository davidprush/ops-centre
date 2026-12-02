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


def test_a_bad_live_backend_falls_back_to_read_only(tmp_path, monkeypatch, capsys):
    live = tmp_path / "live.json"
    live.write_text(json.dumps({"schema": "ops-web-live/1", "deploy_fleet": str(tmp_path / "missing.json")}))
    built = []

    def no_listen(app, host, port, quiet=True):
        built.append(app)
        raise OSError("test: no socket")

    monkeypatch.setattr(cli, "make_server", no_listen)
    code = cli.main(["serve", "--live-config", str(live), "--state-dir", str(tmp_path), "--port", "18099"])
    err = capsys.readouterr().err
    assert code == 1 and "serving read-only" in err and built and built[0].deploy is None
