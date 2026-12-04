"""ops-agent 0.2.0: sample / health / act / read-only key dispatcher / no listening port / runtime files."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from importlib.metadata import version
from pathlib import Path

import pytest

import ops_agent
from ops_agent import cli
from ops_agent.config import load_config
from ops_agent.health import collect as collect_health
from ops_agent.sample import Ring, collect
from ops_core.health import build_health
from ops_core.machine import machine_errors

WORK = "/Volumes/" + "Work"


def test_versions_and_installed_wheel(agent_bin):
    assert ops_agent.__version__ == "0.11.3" == version("ops-agent")
    assert "site-packages" in ops_agent.__file__
    out = subprocess.run([agent_bin, "--version"], capture_output=True, text=True, check=True).stdout.strip()
    assert out == "0.11.3"


def test_sample_validates_and_never_invents(cfg_file):
    cfg = load_config(cfg_file())
    s = collect(cfg)
    assert machine_errors(s, temperature_readable=False) == []
    assert s["temperature"] == {"state": "unknown"}
    assert s["volumes"]["work"] in ("mounted-writable", "mounted-readonly", "not-mounted", "check-failed")
    assert s["volumes"] == {"work": "not-mounted", "models": "not-mounted"}  # 0.11.3: nothing found -> not-mounted
    assert s["network"]["thunderbolt"]["link"] == "up" and s["network"]["lan"]["address"] is None
    assert s["models"]["lmstudio"] in ("answering", "not-answering", "not-installed", "disabled")


def test_undocked_override_and_volume_paths_from_config(cfg_file, tmp_path):
    cfg = load_config(cfg_file(extra=f'work_volume = "{tmp_path}/not-a-mount"\n', link="undocked"))
    s = collect(cfg)
    assert s["network"]["thunderbolt"]["link"] == "down"
    assert s["volumes"]["work"] == "not-mounted"  # a folder that is not a mount point is not mounted; contents never listed


def test_no_work_ssd_path_in_installed_sources():
    root = Path(ops_agent.__file__).parent
    for p in root.rglob("*"):
        if p.is_file() and p.suffix in (".py", ".plist", ".txt", ".toml"):
            assert WORK not in p.read_text(encoding="utf-8"), p.name


def test_config_refuses_shell_string_command(tmp_path):
    p = tmp_path / "agent.toml"
    p.write_text('host = "airhub"\n[apps.x]\ncommand = "echo hi; id"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="argv list"):
        load_config(p)
    p.write_text('host = "laptop"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="host must be"):
        load_config(p)


def test_health_fixtures_limit_and_scrub(cfg_file):
    folder = cfg_file.health
    good = build_health(app="sample-notes", version="1.0.0", host="botmachine", summary="ok", theme_id="huddy",
                        theme_source="huddy-theme 0.1.0", swap_used_mb=0, rss_mb=10, status="ok",
                        checks=[{"id": "fixture", "status": "ok", "detail": "ok"}])
    (folder / "sample-notes.json").write_text(json.dumps(good), encoding="utf-8")
    (folder / "leaky.json").write_text(json.dumps(dict(good, app="leaky", summary="key " + "s" + "k-" + "Ab3" * 8)),
                                       encoding="utf-8")
    slow = [sys.executable, "-c", "import time; time.sleep(5)"]
    cfg = load_config(cfg_file(extra=f'[apps.slow-app]\ncommand = {json.dumps(slow)}\nversion = "1.0.0"\n'))
    t = time.monotonic()
    out = collect_health(cfg)
    assert time.monotonic() - t < 4.0  # the 2-second limit per app
    by_app = {p["app"]: p for p in out["apps"]}
    assert by_app["slow-app"]["summary"] == "invalid-health" and by_app["slow-app"]["checks"][0]["detail"] == "timed out"
    assert by_app["sample-notes"]["status"] == "ok"
    assert by_app["leaky"]["summary"] == "invalid-health"
    assert "Ab3Ab3" not in json.dumps(out)


def test_act_refuses_without_the_exact_forced_command(capsys, monkeypatch, tmp_path):
    # S16.1: `act` is real now, but only for SSH_ORIGINAL_COMMAND = the exact act argv plus a valid envelope
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("SSH_ORIGINAL_COMMAND", raising=False)
    assert cli.main(["act", "--plan", "0" * 64, "--step", "1"]) == cli.EXIT_REFUSED
    assert "refused" in capsys.readouterr().err
    monkeypatch.setenv("SSH_ORIGINAL_COMMAND", "/bin/sh -c id")
    assert cli.main(["act"]) == cli.EXIT_REFUSED
    assert not (tmp_path / ".ops-relocate").exists()  # nothing is created on a Mac without an install
    assert cli.main(["act-gate"]) == cli.EXIT_REFUSED


@pytest.mark.parametrize("cmd", ["", "bash", "/bin/sh -c id", "act --plan x --step 1", "sample; id", "sample --json x",
                                 "health && id", "scp -t /tmp", "ops-agent act", "'unterminated"])
def test_read_only_key_refuses_everything_else(cmd):
    code, text = cli.read_only(cmd)
    assert code == cli.EXIT_REFUSED and "runs only 'sample', 'health' and 'models --json'" in text


@pytest.mark.parametrize("cmd", ["sample", "sample --json", "health --json", "ops-agent sample --json"])
def test_read_only_key_runs_sample_and_health(cmd, cfg_file):
    code, text = cli.read_only(cmd, str(cfg_file()))
    assert code == 0 and isinstance(json.loads(text), dict)


def test_running_agent_has_no_listening_socket(agent_bin, cfg_file):
    env = dict(os.environ, OPS_AGENT_CONFIG=str(cfg_file()))
    proc = subprocess.Popen([agent_bin, "run", "--interval", "0.2", "--count", "40"], env=env)
    try:
        time.sleep(1.5)
        assert proc.poll() is None
        lsof = subprocess.run(["/usr/sbin/lsof", "-nP", "-a", "-p", str(proc.pid), "-i"], capture_output=True,
                              text=True, check=False)
        assert "LISTEN" not in lsof.stdout and "UDP" not in lsof.stdout
    finally:
        proc.terminate()
        proc.wait(5)


def test_import_is_inert():
    code = (
        "import sys\nbad=[]\n"
        "def hook(e,a):\n"
        "    if e in ('socket.bind','socket.connect','subprocess.Popen','_thread.start_new_thread','open') and "
        "(e!='open' or (len(a)>1 and isinstance(a[1],str) and a[1][:1] in 'wax')):\n"
        "        bad.append(e)\n"
        "sys.addaudithook(hook)\nimport ops_agent, ops_agent.cli, ops_agent.sample, ops_agent.health\n"
        "print(bad)\n")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip()
    assert out == "[]"


def test_ring_is_ten_minutes_in_memory():
    r = Ring()
    for i in range(200):
        r.add({"i": i})
    assert len(r) == 120 and r.latest() == {"i": 199}


def test_plist_and_disable_dry_run(capsys):
    text = cli.plist_text()
    assert "<string>net.secondbrain.ops-agent</string>" in text and "<key>Nice</key><integer>10</integer>" in text
    assert "<key>LowPriorityIO</key><true/>" in text and "__OPS_AGENT__" not in text
    code, msg = cli.disable(dry_run=True)
    assert code == 0 and "bootout" in msg and "net.secondbrain.ops-agent" in msg
