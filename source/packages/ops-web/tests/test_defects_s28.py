"""0.13.1 field defects from David's screenshots of the 0.13.0 page: future first-seen times, 1.56 MB of swap shown
amber, LM Studio 'down' while Ollama is up."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

from test_models_card import section
from webhelpers import TOOLS, start  # noqa: F401

import modelsfixtures  # noqa: E402
from ops_web import models_card, view
from ops_web.state import Snapshot

T = datetime(2026, 12, 2, 20, 30, tzinfo=UTC)  # 3:30 PM ET


def stamp(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def test_an_alert_is_never_first_seen_after_the_last_check() -> None:
    later = T + timedelta(minutes=30)  # the 4:00 PM ET of the screenshot, after the 3:30 PM check
    snap = Snapshot(status="live", updated_at=T, alerts=[{"level": "warn", "host": "airhub", "text": "x",
                                                          "first_seen": stamp(later), "last_seen": stamp(later)}])
    rows = view.alert_rows(snap, [], {"airhub": "AirHub"})
    assert rows[0]["when"] == "3:30 PM ET \u00b7 last 3:30 PM ET"
    ok = Snapshot(status="live", updated_at=T, alerts=[{"level": "warn", "host": "airhub", "text": "x",
                                                        "first_seen": stamp(T - timedelta(hours=1)),
                                                        "last_seen": stamp(T - timedelta(minutes=1))}])
    assert view.alert_rows(ok, [], {})[0]["when"] == "2:30 PM ET \u00b7 last 3:29 PM ET"  # normal times untouched


def test_a_megabyte_or_two_of_swap_is_not_a_warning() -> None:
    def tone(mb: float) -> str:
        rows = view.metrics({"swap_used_mb": mb})
        return next(r["tone"] for r in rows if r["label"] == "Swap")

    assert tone(0.0) == "ok" and tone(1.56) == "ok" and tone(512.0) == "ok"
    assert tone(1024.0) == "warn" and tone(5000.0) == "down"
    label, t = models_card._swap(1.56, 0.0)
    assert label == "swap 1.6 MB" and t == "ok" and "guard" not in label  # 0.14.0: the one swap format
    label, t = models_card._swap(2048.0, 0.0)
    assert label == "swap 2.00 GB" and t == "warn"
    assert models_card._swap(4096.0)[1] == "down"


def test_lmstudio_down_while_ollama_is_up_reads_not_used(fleet: tuple[Path, Path]) -> None:
    doc = modelsfixtures.fleet_models("demo")
    n = 0

    def walk(o: object) -> None:
        nonlocal n
        if isinstance(o, dict):
            lm, ol = o.get("lmstudio"), o.get("ollama")
            if isinstance(lm, dict) and isinstance(ol, dict) and ol.get("state") == "up":
                lm["state"] = "down"
                n += 1
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(doc)
    assert n
    (fleet[0] / "models.json").write_text(json.dumps(doc), encoding="utf-8")
    srv, c = start(*fleet)
    try:
        html = c.get("/")
    finally:
        srv.shutdown()
        srv.server_close()
    lm = re.findall(r'title="?LM Studio"?>LM Studio ([^<]+)</i>', section(html))
    assert "not used" in lm and "down" not in lm


def test_airhub_reaches_airclient_over_the_thunderbolt_bridge_through_alphapro() -> None:
    from ops_web.layout import default_layout

    lay = default_layout()
    names = {m.id: m.name for m in lay.machines}

    def seg(a: str, b: str, state: str) -> dict[str, str]:
        return {"kind": "tb", "from": a, "to": b, "state": state}

    up = [seg("airhub", "alphapro", "up"), seg("alphapro", "airclient", "up")]
    assert view.bridge_note(lay, up, names) == "AirHub \u2014 AirClient via AlphaPro (Thunderbolt Bridge)"
    down = [seg("airhub", "alphapro", "up"), seg("alphapro", "airclient", "down")]
    note = view.bridge_note(lay, down, names)
    assert note.startswith("AirHub \u2014 AirClient: the Thunderbolt Bridge via AlphaPro is not confirmed") and "Wi-Fi" in note
    assert not re.search(r"\d+\.\d+\.\d+\.\d+", view.bridge_note(lay, up, names))  # no addresses in the UI line
