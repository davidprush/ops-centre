"""0.13.7 (David's review of 0.13.6): alert dates, observe-only MediaServer, key-not-installed hint, Dirlume reason,
"Online now", dry-run names, no stray dots on buttons, LM Studio optional, the Thunderbolt-first mirror and the CSS
that keeps names whole at 1024 px."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from ops_web import render
from ops_web.mirror import SshSource
from ops_web.research_card import research_view
from ops_web.view import CONN_BADGES, KEY_HINT, alert_rows, et_when, tiles_view

STATIC = Path(render.__file__).parent / "static"
NOW = datetime(2026, 12, 3, 18, 0, tzinfo=UTC)  # 1:00 PM ET


def test_alert_time_carries_a_date_when_not_today() -> None:
    assert et_when(datetime(2026, 12, 3, 17, 14, tzinfo=UTC), NOW) == "12:14 PM ET"
    other = et_when(datetime(2026, 12, 1, 21, 0, tzinfo=UTC), NOW)
    assert "Dec" in other and "1" in other and "4:00 PM ET" in other
    assert et_when(None, NOW) == "never"


def _snap(alerts: list[dict[str, Any]]) -> Any:
    return SimpleNamespace(alerts=alerts, updated_at=NOW, status="live")


def test_observe_only_mac_is_never_red() -> None:
    snap = _snap([{"level": "red", "host": "mediaserver", "text": "unreachable",
                   "first_seen": "2026-12-01T21:00:00Z", "last_seen": "2026-12-03T17:59:00Z"},
                  {"level": "red", "host": "airhub", "text": "down", "first_seen": "2026-12-03T17:00:00Z",
                   "last_seen": "2026-12-03T17:59:00Z"}])
    rows = alert_rows(snap, [], {"mediaserver": "MediaServer", "airhub": "AirHub"}, NOW, frozenset({"mediaserver"}))
    ms, ah = rows
    assert ms["level"] == "muted" and ms["tag"] == "Observe"
    assert ms["when"].startswith("Dec 1") and ms["when"].endswith("last 12:59 PM ET")
    assert ah["level"] == "red" and ah["tag"] == "Red" and "Dec" not in ah["when"]


def test_key_refused_is_actionable() -> None:
    label, tone = CONN_BADGES["key-refused"]
    assert label == "Key not installed" and tone == "warn"
    hint = KEY_HINT.format(name="BotMachine")
    assert "ops-read key not installed on BotMachine" in hint and "SSHush \u203a Install on host" in hint


def test_dirlume_with_only_a_version_gives_a_reason() -> None:
    rows = tiles_view({"dirlume": {"version": "0.4.2"}}, {})["dirlume"]
    assert rows[0] == {"k": "Version", "v": "0.4.2", "tone": ""}
    assert {"k": "Status", "v": "not reported", "tone": "muted"} in rows
    assert any(r.get("note") == "1" and "status file" in r["v"] for r in rows)
    assert not any(r["v"] == "\u2014" for r in rows)


def test_actions_panel_dry_run_names_and_no_stray_dots() -> None:
    a = {"enabled": True, "selected": "", "pending": None, "show_dry": True,  # 0.13.11: listed in dry-run display
         "machines": [{"id": "fake-airhub", "name": "fake-airhub", "stands_in_for": "airhub", "status": "ok"}]}
    html = render.actions_panel(a)
    assert 'title="dry-run name for airhub"' in html and "dry-run" in html
    assert "The fake-* names are dry-run stand-ins for your Macs." in html
    assert 'class="ico"' not in html and "\u2022" not in html
    off = render.actions_panel(None)
    assert 'class="ico"' not in off and "\u2022" not in off


def test_lm_studio_is_optional_in_research() -> None:
    def row(lm: str | None) -> dict[str, Any]:
        doc = {"schema": "ops-models/1", "host": "alphapro", "ollama": {"state": "up", "models": ["a"]},
               "lmstudio": {"state": lm} if lm else {}, "ram": {"free_gb": 20}}
        rv = research_view({"hosts": [doc]}, [{"id": "alphapro", "state": "ok"}], None)
        return next(r for r in rv["rows"] if r["id"] == "alphapro")
    assert row("up")["lmstudio"] == "up"
    assert row(None)["lmstudio"] == "\u2014" and row("absent")["lmstudio"] == "\u2014"
    for st in ("down", "not-answering"):
        assert row(st)["lmstudio"] == "not used"


def test_css_keeps_names_whole_and_headings_consistent() -> None:
    css = (STATIC / "ops.css").read_text()
    assert "#ffffff" not in css.lower() and not re.search(r"#fff\b", css, re.I)
    tail = css[css.index("0.13.7"):]
    assert "white-space: nowrap" in tail or "white-space:nowrap" in tail
    assert ".models h2" in tail and ".fields[hidden]" in tail and "table-layout" in tail
    assert "word-break: break-all" not in tail


def test_mirror_tries_thunderbolt_first_and_retries_after_wifi(tmp_path: Path) -> None:
    (tmp_path / "fleet.json").write_text(json.dumps({"hosts": [
        {"id": "airhub", "sample": {"network": {"thunderbolt": {"address": "169.254.40.1", "link": "up"}}}}]}))
    calls: list[str] = []

    def runner(argv: list[str], **kw: Any) -> Any:
        if str(argv[0]).endswith("arp"):
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        calls.append(argv[-2])
        if argv[-2].startswith("169.254"):
            return SimpleNamespace(returncode=255, stdout=b"", stderr=b"ssh: connect to host x port 22: timed out")
        return SimpleNamespace(returncode=0, stdout=b'{"schema":"ops-cache-export/1","files":{}}', stderr=b"")

    t = [1000.0]
    s = SshSource({"user": "david", "lan": "airhub.local", "alias": "ops-mirror-airhub", "name": "airhub",
                   "identity": "~/.ssh/ops-mirror", "known_hosts": "~/.ssh/known_hosts"}, tmp_path, runner=runner,
                  launchd=lambda: False)
    s.clock = lambda: t[0]
    assert s.candidates() == [("thunderbolt", "169.254.40.1"), ("lan", "airhub.local")]
    s.fetch()
    assert calls == ["169.254.40.1", "airhub.local"] and s.last_via == "lan"
    assert s.candidates() == [("lan", "airhub.local")]
    t[0] += 61
    assert s.candidates()[0] == ("thunderbolt", "169.254.40.1")
