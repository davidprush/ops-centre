"""S30 (0.13.0): btop / ops launchers (Ghostty + HUDdy, ssh to a host-map alias; three live Macs only)."""

from __future__ import annotations

import json

import pytest

from ops_core.launch import LaunchRefused, launch_argv


def test_btop_over_ssh_with_huddy(tmp_path):
    argv = launch_argv("alphapro", "btop", hostmap=tmp_path / "missing.json")
    assert argv[:5] == ["/usr/bin/open", "-na", "Ghostty", "--args", "--theme=HUDdy"]
    assert argv[-5:] == ["/usr/bin/ssh", "-t", "--", "alphapro", "btop"]


def test_ops_on_this_mac_needs_no_ssh(tmp_path):
    argv = launch_argv("airhub", "ops", hostmap=tmp_path / "m.json", local="airhub")
    assert "/usr/bin/ssh" not in argv and argv[-1].endswith("/.local/bin/ops")


def test_alias_comes_from_the_host_map(tmp_path):
    hm = tmp_path / "hm.json"
    hm.write_text(json.dumps({"schema": "ops-hostmap/1", "machines": [
        {"name": "airclient", "display_name": "AirClient", "ssh_alias": "airclient-tb", "status": "active"}]}))
    assert launch_argv("airclient", "btop", hostmap=hm)[-2] == "airclient-tb"


@pytest.mark.parametrize("mac,tool", [("mediaserver", "btop"), ("botmachine", "ops"), ("airhub", "bash"),
                                      ("airhub", "btop; id")])
def test_refusals(mac, tool, tmp_path):
    with pytest.raises(LaunchRefused):
        launch_argv(mac, tool, hostmap=tmp_path / "none.json")


def test_bad_alias_is_refused(tmp_path):
    hm = tmp_path / "hm.json"
    hm.write_text(json.dumps({"schema": "ops-hostmap/1", "machines": [
        {"name": "airhub", "display_name": "AirHub", "ssh_alias": "-oProxyCommand=x", "status": "active"}]}))
    with pytest.raises((LaunchRefused, ValueError)):
        launch_argv("airhub", "btop", hostmap=hm)
