"""Stage F1: the fleet host list comes from the host-map config (ops-hosts/1), with the built-in defaults unchanged."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from ops_core import hostlist
from ops_core.hostlist import HostsConfigError, load_hosts, parse_hosts

OLD_HOSTS = ("airhub", "alphapro", "airclient", "botmachine", "mediaserver")
OLD_DISPLAY = {"airhub": "AirHub", "alphapro": "AlphaPro", "airclient": "AirClient", "botmachine": "BotMachine",
               "mediaserver": "MediaServer"}


def test_defaults_are_the_pre_f1_values():
    hs = hostlist.default_hosts()
    assert tuple(h["name"] for h in hs) == OLD_HOSTS
    assert {h["name"]: h["display_name"] for h in hs} == OLD_DISPLAY
    assert {h["name"]: h["status"] for h in hs if h["status"] != "active"} == {"mediaserver": "observe-only"}
    assert frozenset(h["name"] for h in hs if h["link"] == "ethernet") == frozenset({"botmachine", "mediaserver"})


def test_compiled_names_now_read_the_config():
    import ops_core
    from ops_agent import fastpath
    from ops_collector import collector
    from ops_core import constants, hostmap
    assert constants.HOSTS == OLD_HOSTS == tuple(ops_core.HOSTS) == fastpath.HOSTS
    assert hostmap.DISPLAY == OLD_DISPLAY
    assert hostmap.DEFAULT_STATUS == {"mediaserver": "observe-only"}
    assert collector.ETHERNET_HOSTS == frozenset({"botmachine", "mediaserver"})


def test_default_hostmap_unchanged():
    from ops_core.hostmap import default_hostmap
    want = {"schema": "ops-hostmap/1", "machines": [
        {"name": h, "display_name": OLD_DISPLAY[h], "model": None, "lan_address": None, "local_name": None,
         "thunderbolt_address": None, "link": "unknown", "ssh_alias": h,
         "status": "observe-only" if h == "mediaserver" else "active"} for h in OLD_HOSTS]}
    assert default_hostmap() == want


def test_shipped_layout_resolves_to_pre_f1_values():
    from ops_web.layout import default_layout
    lay = default_layout()
    got = [(m.id, m.name, m.link, m.observe_only) for m in lay.machines]
    assert got == [("airhub", "AirHub", "thunderbolt", False), ("alphapro", "AlphaPro", "thunderbolt", False),
                   ("airclient", "AirClient", "thunderbolt", False), ("botmachine", "BotMachine", "ethernet", False),
                   ("mediaserver", "MediaServer", "ethernet", True)]
    assert lay.lan == ("botmachine", "mediaserver")
    assert lay.thunderbolt == (("alphapro", "airhub"), ("alphapro", "airclient"))


def test_explicit_layout_values_still_win():
    from ops_web.layout import parse
    lay = parse({"schema": "ops-web-layout/1", "machines": [
        {"id": "airhub", "name": "Hub", "glyph": "AH", "link": "wifi", "observe_only": True}], "lan": []})
    m = lay.machines[0]
    assert (m.name, m.link, m.observe_only, lay.lan) == ("Hub", "wifi", True, ())


@pytest.mark.parametrize("content", [None, "", "   \n"])
def test_missing_or_empty_config_gives_defaults(tmp_path, content):
    p = tmp_path / "hosts.json"
    if content is not None:
        p.write_text(content)
    hs, src = load_hosts(p)
    assert src == "built-in" and hs == hostlist.default_hosts()


@pytest.mark.parametrize("content", ["{not json", json.dumps({"schema": "ops-hosts/1", "hosts": []}),
                                     json.dumps({"schema": "x", "hosts": [{"name": "a"}]}),
                                     json.dumps({"schema": "ops-hosts/1", "hosts": [{"name": "a"}, {"name": "a"}]}),
                                     json.dumps({"schema": "ops-hosts/1", "hosts": [{"name": "A b"}]}),
                                     json.dumps({"schema": "ops-hosts/1", "hosts": [{"name": "a", "link": "wifi"}]}),
                                     json.dumps({"schema": "ops-hosts/1", "hosts": [{"name": "a", "extra": 1}]})])
def test_malformed_config_fails_loudly_and_falls_back(tmp_path, capsys, content):
    p = tmp_path / "hosts.json"
    p.write_text(content)
    with pytest.raises(HostsConfigError):
        load_hosts(p, strict=True)
    hs, src = load_hosts(p)
    assert src == "built-in" and hs == hostlist.default_hosts()
    assert "ERROR host-map config is malformed" in capsys.readouterr().err


def test_valid_config_overrides(tmp_path):
    p = tmp_path / "hosts.json"
    p.write_text(json.dumps({"schema": "ops-hosts/1", "hosts": [
        {"name": "airhub", "display_name": "AirHub"}, {"name": "botmachine", "link": "ethernet"}]}))
    hs, src = load_hosts(p, strict=True)
    assert src == str(p)
    assert [h["name"] for h in hs] == ["airhub", "botmachine"] and hs[1]["link"] == "ethernet"
    assert parse_hosts(json.loads(p.read_text()))[0]["status"] == "active"


def _run(env_file: Path | None, code: str) -> subprocess.CompletedProcess[str]:
    import os
    env = {k: v for k, v in os.environ.items() if k != hostlist.CONFIG_ENV}
    if env_file is not None:
        env[hostlist.CONFIG_ENV] = str(env_file)
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, timeout=60)


def test_env_config_reaches_every_reader_in_a_fresh_process(tmp_path):
    p = tmp_path / "hosts.json"
    p.write_text(json.dumps({"schema": "ops-hosts/1", "hosts": [{"name": "airhub"}, {"name": "botmachine",
                                                                                     "link": "ethernet"}]}))
    r = _run(p, "from ops_agent import fastpath; import ops_core; from ops_collector import collector; "
                "print(list(fastpath.HOSTS), list(ops_core.HOSTS), sorted(collector.ETHERNET_HOSTS))")
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "['airhub', 'botmachine'] ['airhub', 'botmachine'] ['botmachine']"


def test_malformed_env_config_does_not_break_imports(tmp_path):
    p = tmp_path / "hosts.json"
    p.write_text("{broken")
    r = _run(p, "from ops_web.layout import default_layout; import ops_core; print(len(default_layout().machines), len(ops_core.HOSTS))")
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "5 5"
    assert "ERROR host-map config is malformed" in r.stderr


def test_fastpath_does_not_import_jsonschema():
    r = _run(None, "import sys; from ops_agent import fastpath; print(fastpath.HOSTS); print('jsonschema' in sys.modules, 'ops_core' in sys.modules)")
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip().splitlines()[-1] == "False False"
