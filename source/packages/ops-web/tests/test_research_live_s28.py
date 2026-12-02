"""S28 (0.13.0): Research on a live Mac. ``allow_live`` (local jobs) and ``allow_live_role`` (the research role) turn
the preview-only plans into typed-approval plans; both stay off by default."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from ops_core import research as r
from ops_web.research_card import ResearchBackend

NOW = datetime(2026, 12, 2, 19, 0, tzinfo=UTC)


def backend(tmp_path, **cfg):
    p = tmp_path / "research.json"
    p.write_text(json.dumps({"journal": str(tmp_path / "j"), "role_file": str(tmp_path / "role.json"), **cfg}))
    return ResearchBackend(p, clock=lambda: NOW)


def test_live_role_is_preview_only_by_default(tmp_path):
    p = backend(tmp_path).plan({"kind": "research-role", "params": {"host": "alphapro"}})
    assert p["preview_only"] is True


def test_live_role_with_the_opt_in_needs_the_phrase_and_writes_role_json(tmp_path):
    b = backend(tmp_path, allow_live_role=True)
    p = b.plan({"kind": "research-role", "params": {"host": "alphapro"}})
    assert p["preview_only"] is False and p["phrase"].startswith("APPROVE RESEARCH ROLE alphapro ")
    from ops_web.actions import ActionError

    with pytest.raises(ActionError):
        b.approve(p["id"], "APPROVE")
    b.approve(p["id"], p["phrase"])
    b.execute(p["id"])
    import time

    for _ in range(50):
        if (tmp_path / "role.json").exists():
            break
        time.sleep(0.05)
    assert "alphapro" in (tmp_path / "role.json").read_text()


@pytest.mark.parametrize("m", ["botmachine", "mediaserver"])
def test_never_botmachine_or_mediaserver(m):
    with pytest.raises(r.ResearchRefused):
        r.plan_assign_role(m, {}, NOW, allow_live=True)


def test_default_machine_is_alphapro():
    assert r.DEFAULT_MACHINE == "alphapro"
