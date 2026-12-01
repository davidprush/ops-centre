"""ops-core 0.9.0 (S18): research plans (role / local / online), typed approvals, the scrubbed 0600 journal, the
grokbot-status loader with its cap verdict, and the test-overridable GrokExchange paths."""

from __future__ import annotations

import json
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

import ops_core
from ops_core import research as r
from ops_core import status as st
from ops_core.validate import schema_errors

NOW = datetime(2026, 11, 29, 19, 0, tzinfo=UTC)


def doc(usage: float = 30.0, cap: str = "OK", age_min: float = 10, **extra: object) -> dict[str, object]:
    d: dict[str, object] = {"schema": st.STATUS_SCHEMA, "weekly_usage_pct": usage, "cap_state": cap,
                            "reset_et": "2026-12-05T05:52:00Z",
                            "written_at": (NOW - timedelta(minutes=age_min)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "stage": "S18", "bots": [{"name": "Brainstorm", "task": "verify", "last_activity": "x"}]}
    d.update(extra)
    return d


DECISION = {"backend": "ollama", "host": "fake-alphapro", "model": "qwen3:8b", "url": None, "local": False,
            "reason": "Ollama on fake-alphapro", "warnings": [], "considered": ["x: 1.2 GB free"],
            "route": "alphapro-tunnel", "target_port": 11434}


def test_version_and_exports() -> None:
    assert ops_core.__version__ == "0.10.1"
    for name in ("plan_local", "plan_online", "plan_assign_role", "check_approval", "ResearchJournal",
                 "load_status", "cap_verdict", "exchange_root", "exchange_dirs", "status_path", "CapThresholds"):
        assert hasattr(ops_core, name)


# ---- grokbot-status -------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("usage", "cap", "ok"), [
    (30.0, "OK", True), (43.9, "OK", True), (44.0, "OK", False), (44.5, "OK", False), (45.0, "OK", False),
    (60.0, "OK", False), (10.0, "no new stages", False), (10.0, "hard stop", False)])
def test_cap_fixtures_44_45(usage: float, cap: str, ok: bool) -> None:
    s = st.parse_status(doc(usage, cap), NOW)
    assert s.available and not s.stale and s.usage_pct == usage
    got, why = st.cap_verdict(s)
    assert got is ok and why.startswith("ok:" if ok else "refused:")
    if cap != "OK":
        assert cap in why


def test_configurable_second_threshold() -> None:
    s = st.parse_status(doc(31.0, "OK", thresholds={"no_new_stages_pct": 30, "hard_stop_pct": 35}), NOW)
    assert s.thresholds == st.CapThresholds(30.0, 35.0)
    assert st.cap_verdict(s)[0] is False and "30%" in st.cap_verdict(s)[1]
    assert st.cap_verdict(st.parse_status(doc(29.0), NOW), {"no_new_stages": 25, "hard_stop": 28})[0] is False
    assert st.cap_verdict(st.parse_status(doc(29.0), NOW), {"no_new_stages_pct": 50, "hard_stop_pct": 60})[0]
    with pytest.raises(ValueError):
        st.CapThresholds(46, 45)


def test_status_unavailable_and_stale_are_honest(tmp_path: Path) -> None:
    miss = st.load_status(tmp_path / "none.json", NOW)
    assert not miss.available and "unavailable" in miss.reason and st.cap_verdict(miss)[0] is False
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert not st.load_status(bad, NOW).available
    for broken in ({"cap_state": "OK"}, doc(cap="maybe"), doc(usage=True), [1, 2]):
        assert not st.parse_status(broken, NOW).available
    old = st.parse_status(doc(age_min=240), NOW)
    assert old.available and old.stale and old.age_text() == "4 h old"
    assert st.cap_verdict(old)[0] is False and "stale" in st.cap_verdict(old)[1]
    fresh = st.parse_status(doc(age_min=0.5), NOW)
    assert fresh.age_text() == "30 s old" and fresh.reset_et == "Sat Dec 5, 12:52 AM ET"
    planted = st.parse_status(doc(note="sk-ant-" + "a" * 40), NOW)
    assert not planted.available and "secret" in planted.reason


def test_exchange_root_is_test_overridable(tmp_path: Path) -> None:
    assert st.exchange_root(None, {}) == Path("/Users/Shared/GrokExchange")
    assert st.exchange_root(None, {st.EXCHANGE_ENV: str(tmp_path)}) == tmp_path
    assert st.exchange_root(tmp_path / "x", {st.EXCHANGE_ENV: "/elsewhere"}) == tmp_path / "x"
    d = st.exchange_dirs(tmp_path, {})
    assert d["to"] == tmp_path / "to-bots" / "research" and d["from"] == tmp_path / "from-bots" / "research"
    assert st.status_path(tmp_path, {}) == tmp_path / "grokbot-status.json"
    for bad in ("relative/x", "/tmp/../etc"):
        with pytest.raises(ValueError):
            st.exchange_root(bad, {})


# ---- plans ---------------------------------------------------------------------------------------------------------
def test_local_plan_is_stable_and_phrase_bound() -> None:
    a = r.plan_local("fake-alphapro", "  What is a  heat pump? ", DECISION, now=NOW)
    b = r.plan_local("fake-alphapro", "What is a heat pump?", dict(DECISION, considered=["y: 9 GB"]),
                     now=NOW + timedelta(seconds=30))
    assert a["sha256"] == b["sha256"] and a["ok"] and schema_errors(r.PLAN_SCHEMA, a) == []
    assert a["phrase"] == f"CONFIRM LOCAL RESEARCH {a['sha256'][:8]}"
    assert a["route"]["backend"] == "ollama" and a["sources"] == ["wikipedia", "nuzehub"]
    assert r.research_plan_errors(a) == []
    assert r.check_approval(a, a["phrase"], NOW).kind == "local"
    for wrong in ("", "confirm local research " + a["sha256"][:8], a["phrase"] + " ", "CONFIRM LOCAL RESEARCH 00000000"):
        with pytest.raises(r.ResearchRefused):
            r.check_approval(a, wrong, NOW)
    changed = dict(a, question="something else")
    with pytest.raises(r.ResearchRefused, match="hash"):
        r.check_approval(changed, a["phrase"], NOW)


def test_local_plan_refused_without_a_backend_and_live_is_preview_only() -> None:
    none = r.plan_local("fake-alphapro", "q about tides", dict(DECISION, backend="rules-only", route="rules-only",
                                                               considered=["fake-alphapro: needs 9.2 GB"]), now=NOW)
    assert not none["ok"] and any("needs 9.2 GB" in p for p in none["preview"])
    with pytest.raises(r.ResearchRefused, match="refused"):
        r.check_approval(none, none["phrase"], NOW)
    live = r.plan_local("alphapro", "q about tides", DECISION, preview_only=True, now=NOW)
    assert live["preview_only"] and live["phrase"] == ""
    with pytest.raises(r.ResearchRefused, match="preview"):
        r.check_approval(live, "CONFIRM LOCAL RESEARCH " + live["sha256"][:8], NOW)


def test_questions_are_checked() -> None:
    for bad in ("", "hi", "x" * 2001, "my key is sk-ant-" + "b" * 40, "ghp_" + "c" * 36):
        with pytest.raises(r.ResearchRefused):
            r.plan_local("fake-alphapro", bad, DECISION, now=NOW)


def test_online_plan_cap_refusal_and_names(tmp_path: Path) -> None:
    f = tmp_path / "notes.txt"
    f.write_text("hello")
    rows = r.attachment_rows([f])
    ok_status = st.parse_status(doc(30.0), NOW)
    p = r.plan_online("2026 heat pump rebates?", rows, ok_status, now=NOW)
    assert p["ok"] and p["phrase"] == f"APPROVE ONLINE RESEARCH {p['sha256'][:8]}"
    assert p["request"].startswith("research-") and not p["request"][0].isdigit() and p["request"].endswith(".json")
    assert p["attachments"] == [{"name": "notes.txt", "size": 5}] and p["wake"] is True
    assert schema_errors(r.PLAN_SCHEMA, p) == []
    for usage, cap in ((44.0, "OK"), (45.0, "OK"), (12.0, "no new stages"), (12.0, "hard stop")):
        refused = r.plan_online("2026 heat pump rebates?", rows, st.parse_status(doc(usage, cap), NOW), now=NOW)
        assert not refused["ok"] and refused["route"]["verdict"].startswith("refused")
        with pytest.raises(r.ResearchRefused, match="refused"):
            r.check_approval(refused, refused["phrase"], NOW)
    unknown = r.plan_online("q about x", [], st.GrokbotStatus(False, "unavailable: no status file yet"), now=NOW)
    assert not unknown["ok"] and unknown["route"]["usage"] == "unknown"
    doc_ = r.request_doc(p, NOW)
    assert set(doc_) == {"schema", "name", "question", "attachments", "plan_sha256", "created_at", "wake", "reply_to"}
    assert doc_["attachments"] == ["notes.txt"]


def test_attachment_rules(tmp_path: Path) -> None:
    (tmp_path / "id_ed25519").write_text("x")
    big = tmp_path / "big.bin"
    with big.open("wb") as fh:
        fh.truncate(r.MAX_ATTACH_BYTES + 1)
    (tmp_path / "ok.txt").write_text("x")
    (tmp_path / "link.txt").symlink_to(tmp_path / "ok.txt")
    for bad in (tmp_path / "id_ed25519", big, tmp_path / "missing.txt", tmp_path / "link.txt", tmp_path):
        with pytest.raises(r.ResearchRefused):
            r.attachment_rows([bad])
    exact = tmp_path / "exact.bin"
    with exact.open("wb") as fh:
        fh.truncate(r.MAX_ATTACH_BYTES)
    assert r.attachment_rows([exact])[0]["size"] == r.MAX_ATTACH_BYTES


def test_role_plan_approve_binding() -> None:
    p = r.plan_assign_role("fake-alphapro", {"research": None}, NOW)
    assert p["ok"] and p["phrase"] == f"APPROVE RESEARCH ROLE fake-alphapro {p['sha256'][:8]}"
    a = r.check_approval(p, p["phrase"], NOW)
    r.check_binding(p, a, {"research": None, "other": "collector moved"}, NOW + timedelta(seconds=60))
    with pytest.raises(r.ResearchRefused, match="moved"):
        r.check_binding(p, a, {"research": "fake-airhub"}, NOW)
    with pytest.raises(r.ResearchRefused, match="too old"):
        r.check_binding(p, a, {"research": None}, NOW + timedelta(seconds=r.APPROVAL_TTL_S + 1))
    live = r.plan_assign_role("alphapro", {}, NOW)
    assert live["preview_only"] and live["phrase"] == ""
    for bad in ("botmachine", "mediaserver", "evil;rm", "fake-"):
        with pytest.raises(r.ResearchRefused):
            r.plan_assign_role(bad, {}, NOW)
    same = r.plan_assign_role("fake-alphapro", {"research": "fake-alphapro"}, NOW)
    assert not same["ok"]


def test_journal_is_0600_and_scrubbed(tmp_path: Path) -> None:
    j = r.ResearchJournal(tmp_path / "j")
    p = r.plan_assign_role("fake-alphapro", {}, NOW)
    e = j.write("approve", p, NOW)
    assert e["plan_sha256"] == p["sha256"] and e["kind"] == "assign-role"
    assert stat.S_IMODE(j.path.stat().st_mode) == 0o600 and stat.S_IMODE(j.folder.stat().st_mode) == 0o700
    j.write("x", None, NOW, note="Bearer " + "z" * 40)
    j.write("x", None, NOW, host="10.1.2.3")
    text = j.path.read_text()
    assert "z" * 40 not in text and "10.1.2.3" not in text
    assert [json.loads(x)["event"] for x in text.splitlines()] == ["approve", "x", "x"]
    assert len(j.entries()) == 3


def test_schema_is_registered() -> None:
    from ops_core.constants import SCHEMA_FILES

    assert "ops-research-plan/1" in SCHEMA_FILES
    assert schema_errors(r.PLAN_SCHEMA, {"schema": r.PLAN_SCHEMA}) != []
