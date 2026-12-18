"""Stage F3: research sources and the vault are plug-ins; the Library tile folder comes from config."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from ops_agent import research, research_plugins
from ops_collector import collector, librarycfg


@pytest.fixture(autouse=True)
def _env(tmp_path, monkeypatch):
    monkeypatch.setenv(research_plugins.CONFIG_ENV, str(tmp_path / "research-plugins.json"))
    monkeypatch.setenv(librarycfg.CONFIG_ENV, str(tmp_path / "library.json"))
    research_plugins._WARNED.clear()
    librarycfg._WARNED.clear()
    return tmp_path


def test_no_config_uses_builtins_same_as_before(_env, monkeypatch):
    monkeypatch.setenv("SB_VAULT", str(_env / "vault"))
    assert research.resolve_vault() == _env / "vault"
    assert research.source_plugin("wikipedia", "Wikipedia Library")("q", brain="x")[0] == \
        research.wiki_sources("q", "x")[0]
    assert research.source_plugin("nuzehub", "NuzeHub feeds")("q", feeds=None) == research.feed_sources("q", None)
    assert collector.DEFAULT_LIBRARY_DIR == "~/SecondBrain"


def test_vault_from_second_brain_config(_env, monkeypatch):
    monkeypatch.delenv("SB_VAULT", raising=False)
    cfg = _env / "sb.env"
    cfg.write_text(f'SB_VAULT="{_env / "v2"}"\n')
    monkeypatch.setenv("SB_CONFIG", str(cfg))
    assert research.resolve_vault() == _env / "v2"


@pytest.mark.parametrize("content", [None, "", "  \n"])
def test_missing_or_empty_config(_env, content):
    if content is not None:
        (_env / "research-plugins.json").write_text(content)
        (_env / "library.json").write_text(content)
    assert research_plugins.load_config() == {}
    assert librarycfg.default_library_dir() == "~/SecondBrain"


def test_malformed_configs_loud_and_fallback(_env, capsys):
    (_env / "research-plugins.json").write_text("{bad")
    (_env / "library.json").write_text(json.dumps({"schema": "x"}))
    assert research_plugins.load_config() == {}
    assert librarycfg.default_library_dir() == "~/SecondBrain"
    with pytest.raises(research_plugins.PluginConfigError):
        research_plugins.load_config(strict=True)
    with pytest.raises(librarycfg.LibraryConfigError):
        librarycfg.default_library_dir(strict=True)
    err = capsys.readouterr().err
    assert err.count("research plug-in config is malformed") == 1
    assert err.count("Library tile config is malformed") == 1


def test_config_can_switch_plugins_off_or_change_folder(_env):
    (_env / "research-plugins.json").write_text(json.dumps(
        {"schema": "ops-research-plugins/1", "sources": {"nuzehub": "off"}}))
    (_env / "library.json").write_text(json.dumps({"schema": "ops-library-tile/1", "library_dir": "~/Notes"}))
    assert research.source_plugin("nuzehub", "NuzeHub feeds")("q", feeds=None) == ([], "NuzeHub feeds: plug-in off")
    assert librarycfg.default_library_dir() == "~/Notes"


def test_unknown_plugin_loud_and_builtin(_env, capsys):
    (_env / "research-plugins.json").write_text(json.dumps(
        {"schema": "ops-research-plugins/1", "sources": {"wikipedia": "nope"}, "vault": "nope"}))
    assert research.source_plugin("wikipedia", "Wikipedia Library").__name__ == "wiki"
    assert research_plugins.vault_plugin() is research_plugins.second_brain_vault
    assert "unknown plug-in" in capsys.readouterr().err


def test_malformed_config_does_not_break_imports(_env):
    (_env / "research-plugins.json").write_text("{bad")
    (_env / "library.json").write_text("{bad")
    r = subprocess.run([sys.executable, "-c", "from ops_agent import research; from ops_collector import collector;"
                        " print(collector.DEFAULT_LIBRARY_DIR)"], capture_output=True, text=True,
                       env=dict(os.environ), timeout=60)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "~/SecondBrain"
    assert "ERROR" in r.stderr
