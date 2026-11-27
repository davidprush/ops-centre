"""ops-agent 0.2.0: the fast ``sample`` path (fresh private cache, cold parallel probes, no jsonschema)."""

from __future__ import annotations

import copy
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

import pytest

from ops_agent import cli, fastpath, probes
from ops_agent import sample as sample_mod
from ops_agent.config import load_config
from ops_agent.sample import collect
from ops_core.machine import machine_errors

SECRET = "s" + "k-" + "Zq9" * 9


def _no_probes(monkeypatch):
    def boom(*_a, **_k):
        raise AssertionError("a probe ran on the warm path")

    for name in ("run", "cpu_pct", "ram_mb", "swap_used_mb", "uptime_s", "power", "model_states", "disks",
                 "theme_hashes", "interfaces"):
        monkeypatch.setattr(probes, name, boom)
    monkeypatch.setattr(subprocess, "Popen", boom)


def test_constants_match_ops_core():
    import ops_core
    from ops_core.shared import DEFAULTS

    assert tuple(ops_core.HOSTS) == fastpath.HOSTS
    assert DEFAULTS["models"] == sample_mod.DEFAULT_MODELS


def test_fast_check_agrees_with_contract(cfg_file, tmp_path):
    theme = tmp_path / "theme"
    theme.mkdir()
    (theme / "huddy.tcss").write_text("Screen {}\n", encoding="utf-8")
    cfg = load_config(cfg_file(extra=f'theme_dir = "{theme}"\n[apps.sample-app]\ncommand = ["/bin/echo"]\n'
                                     'version = "1.2.0rc1"\n'))
    good = collect(cfg)
    assert good["apps"] == {"sample-app": "1.2.0rc1"} and "huddy.tcss" in good["theme_hashes"]
    assert fastpath.fast_errors(good) == [] == machine_errors(good, temperature_readable=False)
    bad = [
        ("schema", "ops-machine/2"), ("host", "laptop"), ("sampled_at", "yesterday"), ("cpu_pct", 101),
        ("cpu_pct", True), ("load", [0, 0]), ("ram", {"used_mb": 9, "total_mb": 8}), ("swap_used_mb", -1),
        ("temperature", {"state": "read", "celsius": 50, "source": "smc"}), ("disks", [{"volume": "a/b", "free_gb": 1}]),
        ("volumes", {"work": "listed", "models": "absent"}), ("uptime_s", 1.5),
        ("power", {"source": "ac", "battery_pct": 101}), ("models", {"ollama": "maybe", "lmstudio": "disabled"}),
        ("apps", {"x": SECRET}), ("theme_hashes", {"a.css": "0" * 63}), ("note", SECRET),
        ("network", {"lan": {"link": "up", "address": "has space"}, "thunderbolt": {"link": "up"}}),
    ]
    for key, value in bad:
        s = copy.deepcopy(good)
        s[key] = value
        assert fastpath.fast_errors(s), key
        assert machine_errors(s, temperature_readable=False), key
    for key in ("ram", "models"):
        s = copy.deepcopy(good)
        del s[key]
        assert fastpath.fast_errors(s) and machine_errors(s, temperature_readable=False)


def test_fresh_cache_is_served_without_probes(cfg_file, monkeypatch, private_cache):
    cfg_path = str(cfg_file())
    first = json.loads(cli._sample(cfg_path))  # cold: probes run, cache written
    f = private_cache / fastpath.SAMPLE_FILE
    assert oct(f.stat().st_mode & 0o777) == "0o600" and oct(private_cache.stat().st_mode & 0o777) == "0o700"
    _no_probes(monkeypatch)
    assert json.loads(cli._sample(cfg_path)) == first
    code, text = cli.read_only("sample --json", cfg_path)
    assert code == 0 and json.loads(text) == first


def test_stale_cache_falls_back_to_cold_path(cfg_file, monkeypatch, private_cache):
    cfg_path = str(cfg_file())
    cli._sample(cfg_path)
    f = private_cache / fastpath.SAMPLE_FILE
    old = time.time() - fastpath.FRESH_S - 5
    os.utime(f, (old, old))
    monkeypatch.setattr(probes, "cpu_pct", lambda: 42.5)
    s = json.loads(cli._sample(cfg_path))
    assert s["cpu_pct"] == 42.5 and machine_errors(s, temperature_readable=False) == []
    assert time.time() - f.stat().st_mtime < 5  # rewritten fresh


@pytest.mark.parametrize("tamper", ["mode", "json", "secret", "host", "symlink", "future", "dirmode"])
def test_unsafe_or_tampered_cache_is_ignored(tamper, cfg_file, monkeypatch, private_cache, tmp_path):
    cfg_path = str(cfg_file())
    good = json.loads(cli._sample(cfg_path))
    f = private_cache / fastpath.SAMPLE_FILE
    if tamper == "mode":
        f.chmod(0o644)
    elif tamper == "json":
        f.write_text("{not json", encoding="utf-8")
    elif tamper == "secret":
        f.write_text(json.dumps(dict(good, apps={"x": SECRET})), encoding="utf-8")
    elif tamper == "host":
        f.write_text(json.dumps(dict(good, host="airhub")), encoding="utf-8")
    elif tamper == "symlink":
        target = tmp_path / "elsewhere.json"
        target.write_text(json.dumps(good), encoding="utf-8")
        target.chmod(0o600)
        f.unlink()
        f.symlink_to(target)
    elif tamper == "future":
        later = time.time() + 3600
        os.utime(f, (later, later))
    elif tamper == "dirmode":
        private_cache.chmod(0o755)
    monkeypatch.setattr(probes, "cpu_pct", lambda: 7.5)
    s = json.loads(cli._sample(cfg_path))
    assert s["cpu_pct"] == 7.5 and s["host"] == "botmachine"
    assert SECRET not in json.dumps(s) and machine_errors(s, temperature_readable=False) == []


def test_slow_readings_reused_within_ttl(cfg_file, monkeypatch):
    cfg = load_config(cfg_file())
    calls = {"power": 0, "models": 0}
    real_power, real_models = probes.power, probes.model_states

    def power():
        calls["power"] += 1
        return real_power()

    def models(m):
        calls["models"] += 1
        return real_models(m)

    monkeypatch.setattr(probes, "power", power)
    monkeypatch.setattr(probes, "model_states", models)
    t = time.time()
    collect(cfg, now=t)
    collect(cfg, now=t + 5)
    assert calls == {"power": 1, "models": 1}
    collect(cfg, now=t + fastpath.SLOW_TTL_S + 6)
    assert calls == {"power": 2, "models": 2}


def test_sampler_writes_private_cache(agent_bin, cfg_file, private_cache):
    env = dict(os.environ, OPS_AGENT_CONFIG=str(cfg_file()))
    subprocess.run([agent_bin, "run", "--interval", "0.1", "--count", "2"], env=env, check=True, timeout=30)
    f = private_cache / fastpath.SAMPLE_FILE
    assert oct(f.stat().st_mode & 0o777) == "0o600"
    s = json.loads(f.read_text(encoding="utf-8"))
    assert machine_errors(s, temperature_readable=False) == [] and s["host"] == "botmachine"
    assert not list(private_cache.glob(".*.tmp"))


def test_hot_path_imports_no_jsonschema(cfg_file, tmp_path):
    code = ("import sys\nfrom ops_agent import cli\ncli.main(['--config', sys.argv[1], 'sample', '--json'])\n"
            "print(sorted(m for m in ('jsonschema', 'ops_core', 'importlib.resources', 'http.client') "
            "if m in sys.modules), file=sys.stderr)\n")
    env = dict(os.environ, OPS_AGENT_CACHE_DIR=str(tmp_path / "cold"))
    out = subprocess.run([sys.executable, "-c", code, str(cfg_file())], capture_output=True, text=True, check=True,
                         env=env)
    assert out.stderr.strip() == "['http.client']"  # only the loopback models probe
    assert json.loads(out.stdout)["schema"] == "ops-machine/1"


def test_cold_and_warm_latency(agent_bin, cfg_file, private_cache):
    cfg = str(cfg_file())
    env = dict(os.environ, OPS_AGENT_CACHE_DIR=str(private_cache))

    def timed(cold: bool) -> float:
        if cold:  # no sampler running: no fresh sample, no slow readings (the bytecode cache stays, as in real use)
            for name in (fastpath.SAMPLE_FILE, fastpath.SLOW_FILE):
                (private_cache / name).unlink(missing_ok=True)
        t = time.perf_counter()
        subprocess.run([agent_bin, "--config", cfg, "sample", "--json"], env=env, capture_output=True, check=True)
        return time.perf_counter() - t

    timed(True)  # first run ever on this cache folder
    cold = [timed(True) for _ in range(5)]
    warm = [timed(False) for _ in range(5)]
    assert statistics.median(cold) < 0.25, cold
    assert statistics.median(warm) < 0.25, warm
    assert statistics.median(warm) < statistics.median(cold)


def test_bytecode_cache_is_private_and_only_for_the_command(agent_bin, cfg_file, private_cache):
    env = dict(os.environ, OPS_AGENT_CACHE_DIR=str(private_cache))
    subprocess.run([agent_bin, "--config", str(cfg_file()), "sample", "--json"], env=env, capture_output=True,
                   check=True)
    folder = private_cache / "pycache"
    if (Path(os.__file__).parent / "__pycache__").is_dir():
        assert not folder.exists()  # the interpreter already has bytecode: nothing to do
    else:
        assert folder.is_dir() and oct(folder.stat().st_mode & 0o777) == "0o700"
        assert list(folder.rglob("*.pyc"))
    code = "import sys, ops_agent.cli; print(sys.pycache_prefix)"
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "None"  # importing the package (tests, the TUI) never redirects bytecode


@pytest.mark.skipif(sys.platform != "darwin", reason="libSystem readings are macOS only")
def test_native_readings_match_subprocess_probes():
    from ops_agent import native

    assert native.memsize_bytes() == int(probes.sysctl("hw.memsize") or 0)
    now = time.time()
    assert abs((probes.uptime_s(now) or 0) - (probes.uptime_s_sysctl(now) or 0)) <= 1
    assert abs((probes.swap_used_mb() or 0.0) - (probes.swap_used_mb_sysctl() or 0.0)) < 256
    a, b = native.ram_mb(), probes.ram_mb_vmstat()
    assert a is not None and b is not None and a[1] == b[1] and abs(a[0] - b[0]) < 1024
    probes._CPU_LAST.clear()
    first = probes.cpu_pct_sampler()  # first cycle: ps
    time.sleep(0.2)
    second = probes.cpu_pct_sampler()  # tick delta since the first cycle
    assert first is not None and second is not None and 0.0 <= first <= 100.0 and 0.0 <= second <= 100.0


def test_one_shot_cpu_never_sleeps_and_sampler_uses_ticks(cfg_file, monkeypatch):
    def no_sleep(*_a):
        raise AssertionError("the one-shot CPU probe slept")

    monkeypatch.setattr(probes.time, "sleep", no_sleep)
    v = probes.cpu_pct()
    assert v is not None and 0.0 <= v <= 100.0
    used = []
    monkeypatch.setattr(probes, "cpu_pct", lambda: used.append("oneshot") or 1.0)
    monkeypatch.setattr(probes, "cpu_pct_sampler", lambda: used.append("sampler") or 2.0)
    cfg = load_config(cfg_file())
    assert collect(cfg)["cpu_pct"] == 1.0 and collect(cfg, sampler=True)["cpu_pct"] == 2.0
    assert used == ["oneshot", "sampler"]
