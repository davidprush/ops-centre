"""S26 (0.13.0): ``models --json`` over the ops-read key, the ops-web LaunchAgent label and ``keys --allow-real-read``."""

from __future__ import annotations

import json

import pytest

from ops_agent import cli
from ops_agent.launchd import LABELS, WEB_LABEL, Launchctl


def test_read_only_key_now_answers_models_json(monkeypatch):
    from ops_agent import broker

    monkeypatch.setattr(broker, "inventory", lambda cfg, s: {"schema": "ops-models/1", "host": "airhub"})
    code, text = cli.read_only("ops-agent models --json")
    assert code == 0 and json.loads(text)["schema"] == "ops-models/1"


@pytest.mark.parametrize("cmd", ["models", "models pull --model x --size-gb 1", "models unload --model x", "keys"])
def test_read_only_key_still_refuses_everything_else(cmd):
    code, _ = cli.read_only(cmd)
    assert code == cli.EXIT_REFUSED


def test_web_label_is_managed_but_not_in_the_kill_pair():
    assert Launchctl.check_label(WEB_LABEL) == "com.opscentre.web"
    assert WEB_LABEL not in LABELS
    with pytest.raises(ValueError):
        Launchctl.check_label("net.secondbrain.ops-webx")


def test_launchd_web_write_needs_a_plist(tmp_path, capsys):
    code = cli.main(["launchd", "write", "--which", "web", "--dry-run", "--plist-dir", str(tmp_path)])
    assert code == cli.EXIT_REFUSED and "ops-web plist" in capsys.readouterr().err


def test_launchd_all_dry_run_names_three_labels(tmp_path, capsys):
    code = cli.main(["launchd", "load", "--which", "all", "--dry-run", "--plist-dir", str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 0 and all(lb in out for lb in ("com.opscentre.agent", "com.opscentre.collector", "com.opscentre.web"))


def test_keys_parser_has_the_read_only_opt_in():
    ns = cli.parser().parse_args(["keys", "--sshush", "s", "--sshush-state", "d", "--allow-real-read"])
    assert ns.allow_real_read is True


def test_s30_launch_dry_run_prints_the_argv(tmp_path, capsys):
    code = cli.main(["launch", "--mac", "alphapro", "--tool", "btop", "--dry-run", "--hostmap", str(tmp_path / "x")])
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and out["dry_run"] is True and out["argv"][-1] == "btop"


def test_s30_launch_refuses_other_tools():
    with pytest.raises(SystemExit):
        cli.main(["launch", "--mac", "alphapro", "--tool", "bash", "--dry-run"])
