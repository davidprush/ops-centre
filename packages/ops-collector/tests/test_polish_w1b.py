"""OPS-POLISH-W1b: models.json names this Mac only when the collector knows it; otherwise this_mac is null."""
from __future__ import annotations

import json


def _run(state, hostmap_path, clock, ff, this):
    tr = ff.FakeTransport()
    tr.models_feed = True
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr)
    if this is not None:
        col.source.this = this
        if hasattr(tr, "this"):
            tr.this = this
    col.cycle()
    return (state / "models.json").read_bytes()


def test_w1b_this_set_is_unchanged(state, hostmap_path, clock, ff, tmp_path):
    raw = _run(state, hostmap_path, clock, ff, "alphapro")
    doc = json.loads(raw)
    assert doc["this_mac"] == "alphapro"
    assert b'"this_mac":"alphapro"' in raw


def test_w1b_this_unset_writes_null_not_airhub(state, hostmap_path, clock, ff):
    raw = _run(state, hostmap_path, clock, ff, "")
    doc = json.loads(raw)
    assert doc["this_mac"] is None
    assert b'"this_mac":"airhub"' not in raw
    assert all(r.get("from") != "airhub" for r in doc.get("routes") or [])
