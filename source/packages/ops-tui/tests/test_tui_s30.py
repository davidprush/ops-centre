"""S30 (0.13.0): the TUI Library tab reads tiles.json; L / O open btop / ops for the selected Mac."""

from __future__ import annotations

import json

from ops_tui import data as fleetdata


def test_library_text_from_tiles():
    t = fleetdata.library_text({"library": {"primary": {"host": "airhub", "age_s": 7200, "checksum": "abcdef0123456789"},
                                            "replicas": [{"host": "alphapro", "age_s": 90000, "match": False}]},
                                "backups": {"last_snapshot_age_s": 3600, "tool": "restic", "check": "ok"}},
                               {"airhub": "AirHub"})
    assert "Primary \u00b7 AirHub: 2 h \u00b7 abcdef012345" in t and "does not match" in t and "restic" in t
    assert "no data yet" in fleetdata.library_text({})


def test_load_reads_tiles(tmp_path):
    (tmp_path / "fleet.json").write_text(json.dumps({"hosts": [], "updated_at": None}))
    (tmp_path / "tiles.json").write_text(json.dumps({"library": {"primary": {"host": "airhub", "age_s": 1}}}))
    assert fleetdata.load(tmp_path).tiles["library"]["primary"]["host"] == "airhub"
