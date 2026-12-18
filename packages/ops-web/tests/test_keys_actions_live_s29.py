"""S29 (0.13.0): Keys on the real SSHush state (``--keys-real``: SSHush's own preview + typed phrase still), and
cautious live actions (``--actions-real-fleet``: plans and paste blocks for live Macs; execute refused; NuzeHub and
pinned roles locked). Simulated: the S16 stub SSHush and the S13 fake fleet stand in for David's Macs."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import pytest

from ops_agent.relocfleet import make_fleet
from ops_web import cli
from ops_web.actions import ActionError, ActionsBackend
from ops_web.keys_card import KeysBackend

TOOLS = Path(__file__).resolve().parents[3] / "tools"
sys.path.insert(0, str(TOOLS))
import stubsshush  # noqa: E402

CLOCK = datetime(2026, 12, 2, 19, 0, tzinfo=UTC)


@pytest.fixture
def real_home_state():
    from ops_agent.keys import real_home

    d = Path(tempfile.mkdtemp(prefix=".ops-s29-test-", dir=real_home()))
    try:
        yield d
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_real_state_is_refused_without_the_opt_in(real_home_state, tmp_path):
    exe, _ = stubsshush.install(tmp_path / "sshush")
    with pytest.raises(ActionError, match="real HOME"):
        KeysBackend(exe, real_home_state / "state", journal_dir=tmp_path / "j", clock=lambda: CLOCK)


def test_real_state_with_the_opt_in_still_uses_sshush_preview_and_phrase(real_home_state, tmp_path):
    exe, st = stubsshush.install(tmp_path / "sshush")
    target = real_home_state / "state"
    shutil.copytree(st, target)
    kb = KeysBackend(exe, target, journal_dir=tmp_path / "j", clock=lambda: CLOCK, allow_real=True,
                     clipboard_dir=tmp_path / "clip")
    assert kb.real is True
    doc = kb.refresh()
    assert doc.get("state") == "ok"
    p = kb.plan({"kind": "keys-create", "params": {"set": "mesh"}})
    assert p["phrase"] and p["state"] == "planned"
    with pytest.raises(ActionError):
        kb.approve(p["id"], "APPROVE")


def test_live_config_flags(tmp_path):
    p = tmp_path / "live.json"
    p.write_text(json.dumps({"schema": "ops-web-live/1", "keys_real": True, "actions_real_fleet": False}))
    ns = cli.parser().parse_args(["serve", "--live-config", str(p)])
    cli.apply_live_config(ns)
    assert ns.keys_real is True and ns.actions_real_fleet is False
    p.write_text(json.dumps({"schema": "ops-web-live/1", "keys_real": "yes"}))
    with pytest.raises(SystemExit):
        cli.apply_live_config(cli.parser().parse_args(["serve", "--live-config", str(p)]))


@pytest.fixture
def live_actions(tmp_path):
    f = make_fleet(tmp_path / "afleet", files=2)
    return ActionsBackend(f.root, clock=lambda: CLOCK, probe=lambda a, p: {"ping": True, "ssh": True},
                          real_fleet=True), f


def test_live_move_plans_but_never_executes_from_here(live_actions):
    b, f = live_actions
    doc = b.plan({"kind": "move", "role": "notes server", "target": "alphapro", "via": "drag-mouse"})
    assert doc["phrase"]
    b.approve(doc["id"], doc["phrase"])
    with pytest.raises(ActionError, match="waits for David's go"):
        b.execute(doc["id"])


def test_nuzehub_and_pinned_roles_stay_locked(live_actions):
    b, _ = live_actions
    with pytest.raises(ActionError, match="locked until S23"):
        b.plan({"kind": "move", "role": "nuzehub-server", "target": "alphapro", "via": "drag-mouse"})
    with pytest.raises(ActionError, match="pinned"):
        b.plan({"kind": "move", "role": "x", "role_class": "pinned-hardware", "target": "alphapro",
                "via": "drag-mouse"})


def test_without_the_opt_in_the_scratch_fleet_still_executes(tmp_path):
    f = make_fleet(tmp_path / "afleet", files=2)
    b = ActionsBackend(f.root, clock=lambda: CLOCK, probe=lambda a, p: {"ping": True, "ssh": True})
    doc = b.plan({"kind": "move", "role": "notes server", "target": "alphapro", "via": "drag-mouse"})
    b.approve(doc["id"], doc["phrase"])
    assert b.execute(doc["id"])["state"] == "moved"
