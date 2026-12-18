"""0.13.8 (David's review of 0.13.7): the key-not-installed alert is amber like its badge, the Computer actions button
row is never cut by the window's bottom edge, and a role's full name wraps at word boundaries instead of an ellipsis."""

from __future__ import annotations

import inspect
import re
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from ops_web import render
from ops_web.view import CONN_BADGES, alert_rows, key_not_installed

STATIC = Path(render.__file__).parent / "static"
NOW = datetime(2026, 12, 3, 21, 0, tzinfo=UTC)  # 4:00 PM ET
KEY_TEXT = "botmachine: ops-read key not installed there (SSHush \u203a Install on host)"


def _snap(alerts: list[dict[str, Any]]) -> Any:
    return SimpleNamespace(alerts=alerts, updated_at=NOW, status="live")


def _css_tail() -> str:
    css = (STATIC / "ops.css").read_text()
    return css[css.index("/* 0.13.8"):]


def test_key_not_installed_alert_is_amber_like_its_badge() -> None:
    stamp = {"first_seen": "2026-12-03T20:00:00Z", "last_seen": "2026-12-03T20:59:00Z"}
    snap = _snap([
        {"level": "red", "rule": "key-refused", "host": "botmachine", "text": KEY_TEXT, **stamp},  # an older collector's
        {"level": "warn", "rule": "key-refused", "host": "airclient", "text": KEY_TEXT, **stamp},
        {"level": "red", "host": "alphapro", "text": KEY_TEXT.replace("botmachine", "alphapro"), **stamp},  # no rule
        {"level": "red", "rule": "hostkey-untrusted", "host": "airhub", "text": "airhub: host key not trusted", **stamp},
    ])
    rows = alert_rows(snap, [], {}, NOW)
    assert [r["level"] for r in rows[:4]] == ["warn", "warn", "warn", "red"]
    assert [r["tag"] for r in rows[:4]] == ["Warn", "Warn", "Warn", "Red"]
    assert CONN_BADGES["key-refused"][1] == rows[0]["level"] == "warn"
    assert key_not_installed({"rule": "key-refused"}) and not key_not_installed({"rule": "unreachable", "text": "x"})
    assert key_not_installed({"rule": "conn-key-refused", "text": ""})  # the rule id older state files carry


def test_key_not_installed_alert_renders_amber_in_the_feed() -> None:
    snap = _snap([{"level": "red", "rule": "key-refused", "host": "botmachine", "text": KEY_TEXT,
                   "first_seen": "2026-12-03T20:00:00Z", "last_seen": "2026-12-03T20:59:00Z"}])
    row = alert_rows(snap, [], {}, NOW)[0]
    html = render.monitor({"live": [], "alerts": {"items": [row], "counts": {"all": 1, "red": 0, "warn": 1},
                                                  "filter": "all"},
                           "oversight": {"last_check": "4:00 PM ET", "fleet_uptime": "4 of 5 online", "cadence": "60 s",
                                         "mode": "Read-only"}}, "huddy")
    assert '<div class="alert warn"><span class="tag">Warn</span>' in html and 'class="alert red"' not in html
    assert "ops-read installer" in html and "never SSHush Install on host" in html  # 0.14.0: BotMachine


def test_role_names_wrap_at_word_boundaries_without_ellipsis() -> None:
    tail = _css_tail()
    rule = re.search(r"\.role \.rname, \.role \.rn \{([^}]*)\}", tail)
    assert rule is not None
    body = rule.group(1)
    assert "white-space: normal" in body and "text-overflow: clip" in body and "overflow: visible" in body
    assert "word-break: normal" in body and "overflow-wrap: normal" in body
    assert "break-all" not in tail and "anywhere" not in tail and "#ffffff" not in tail.lower()


def test_role_name_markup_carries_the_full_name() -> None:
    html = render._role({"name": "Second Brain Wikipedia library", "class": "pinned-policy", "glyph": "\u25c7",
                         "pinned": True, "tone": "ok"}, {}, live=False)
    assert '<span class="rname">Second Brain Wikipedia library</span>' in html and "\u2026" not in html


def test_actions_panel_sticks_inside_the_window_below_1600px() -> None:
    tail = _css_tail()
    m = re.search(r"@media \(max-width: 1599px\) \{\s*\.fleet > \.actions \{([^}]*)\}", tail)
    assert m is not None
    body = m.group(1)
    assert "position: sticky" in body and "bottom: 0" in body and "background: var(--bg)" in body
    assert ".actions .menu { position: sticky" not in tail  # the row alone cannot rise above the panel's own top


def test_actions_panel_is_a_direct_child_of_the_fleet_section() -> None:
    css = (STATIC / "ops.css").read_text()
    assert "@media (max-width: 1599px) {\n  .fleet { grid-template-columns: minmax(0, 1fr); }" in css
    assert render.actions_panel(None).startswith('<aside class="actions"')
    assert '</div>{actions_panel(v.get("actions"))}</section>' in inspect.getsource(render)
