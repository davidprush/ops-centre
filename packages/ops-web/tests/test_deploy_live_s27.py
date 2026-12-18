"""S27 (0.13.0): live Deploy on this Mac only (``ops-deploy-live/1``), with the S17 plan / ack / phrase / Undo flow.
Simulated: HOME is a scratch folder standing in for the real one, and the tools are the S17 offline stubs."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from ops_web.actions import ActionError
from ops_web.deploy_card import DeployBackend, deploy_view, render


@pytest.fixture
def live(tmp_path, monkeypatch):
    demo = tmp_path / "demo"
    subprocess.run([str(Path(sys.executable).parent / "ops-agent"), "deploy", "demo-fleet", str(demo)], check=True,
                   capture_output=True)
    fleet = json.loads((demo / "deploy-fleet.json").read_text())
    home = Path(fleet["hosts"][0]["home"])
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("HOME", str(home))
    cfg = {"schema": "ops-deploy-live/1", "this_mac": "airhub", "profiles": fleet["profiles"],
           "journal": str(tmp_path / "journal"), "brew": fleet["hosts"][0]["brew"],
           "defaults": fleet["hosts"][0]["defaults"], "killall": fleet["hosts"][0]["killall"]}
    p = tmp_path / "deploy-live.json"
    p.write_text(json.dumps(cfg))
    return p, cfg


def test_live_config_gives_this_mac_only(live):
    p, _ = live
    b = DeployBackend(p)
    assert list(b.hosts) == ["airhub"] and b.cfg["live"] is True
    assert b.hosts["airhub"].scratch is False  # real HOME: the real-Mac path, not the scratch one
    inv = b.inventories()["airhub"]
    assert "refused" not in inv
    dv = deploy_view(b)
    assert dv["enabled"] and dv["live_this_mac"] is True
    assert "live: this Mac only" in render(dv)


def test_scratch_fleet_header_unchanged(tmp_path):
    demo = tmp_path / "d"
    subprocess.run([str(Path(sys.executable).parent / "ops-agent"), "deploy", "demo-fleet", str(demo)], check=True,
                   capture_output=True)
    dv = deploy_view(DeployBackend(demo / "deploy-fleet.json"))
    assert dv["live_this_mac"] is False and "not live" in render(dv) and "scratch fleet" not in render(dv)


@pytest.mark.parametrize("change", [{"this_mac": "mediaserver"}, {"this_mac": "botmachine"}, {"this_mac": ""},
                                    {"hosts": []}, {"remote": "alphapro"}])
def test_live_config_refuses_other_macs_and_unknown_keys(live, change):
    p, cfg = live
    p.write_text(json.dumps({**cfg, **change}))
    with pytest.raises(ActionError):
        DeployBackend(p)


def test_live_install_needs_the_typed_phrase_then_undo_restores(live):
    p, _ = live
    b = DeployBackend(p)
    before = b.hosts["airhub"].inventory()["brew"]
    pl = b.plan({"kind": "deploy-brew-install", "params": {"host": "airhub", "profile": "Brewfile.core"}})
    assert pl["phrase"] and "airhub" in pl["phrase"]
    for typed in ("", "APPROVE", pl["phrase"].lower()):
        with pytest.raises(ActionError):
            b.approve(pl["id"], typed)
    with pytest.raises(ActionError, match="approval card first"):
        b.execute(pl["id"])
    assert b.hosts["airhub"].inventory()["brew"] == before  # nothing ran before the phrase
    b.approve(pl["id"], pl["phrase"])
    assert b.execute(pl["id"], wait=True)["state"] == "done"
    assert b.hosts["airhub"].inventory()["brew"] != before
    u = b.undo(pl["id"])
    b.approve(u["id"], u["phrase"])
    assert b.execute(u["id"], wait=True)["state"] == "done"
    assert b.hosts["airhub"].inventory()["brew"] == before


def test_other_macs_cannot_be_planned_from_this_one(live):
    p, _ = live
    b = DeployBackend(p)
    with pytest.raises(ActionError, match="preview only"):
        b.plan({"kind": "deploy-brew-install", "params": {"host": "alphapro", "profile": "Brewfile.core"}})
