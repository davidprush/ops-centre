"""F6: the LaunchAgents move to com.opscentre.*; the old net.secondbrain.ops-* labels stay manageable for move-aside and undo."""
from __future__ import annotations

import pytest

from ops_agent.launchd import AGENT_LABEL, COLLECTOR_LABEL, LABELS, LEGACY_LABELS, WEB_LABEL, Launchctl


def test_new_labels() -> None:
    assert (AGENT_LABEL, COLLECTOR_LABEL, WEB_LABEL) == ("com.opscentre.agent", "com.opscentre.collector", "com.opscentre.web")
    assert LABELS == (AGENT_LABEL, COLLECTOR_LABEL)


def test_legacy_labels_still_managed_for_undo() -> None:
    assert set(LEGACY_LABELS) == {"agent", "collector", "web"}
    for old in LEGACY_LABELS.values():
        assert Launchctl.check_label(old) == old


@pytest.mark.parametrize("bad", ["com.opscentre.agentx", "com.opscentre.ops-agent", "com.opscentre.web; id",
                                 "com.opscentre", "com.opscentre.agent.s161test-x", "net.secondbrain.ops-app"])
def test_near_misses_refused(bad: str) -> None:
    with pytest.raises(ValueError):
        Launchctl.check_label(bad)


def test_package_constants_agree() -> None:
    import ops_agent
    import ops_collector
    from ops_web import cli
    assert ops_agent.LABEL == AGENT_LABEL and ops_collector.LABEL == COLLECTOR_LABEL and cli.LABEL == WEB_LABEL
