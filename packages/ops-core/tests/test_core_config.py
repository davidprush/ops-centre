"""Shared settings (ops-shared/1), host map loading and time formatting."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from ops_core import shared
from ops_core.hostmap import default_hostmap, load_hostmap, private_addresses
from ops_core.scrub import SecretFound
from ops_core.timefmt import et_label, iso_z, parse_iso_z
from ops_core.validate import ValidationFailed

FIXTURES = Path(__file__).parent / "fixtures"


def test_missing_shared_gives_defaults(tmp_path):
    s = shared.load_shared(tmp_path / "nope.json")
    assert s == shared.DEFAULTS
    assert s["theme"] == "huddy" and s["models"]["policy"] == "ollama-first" and s["models"]["lmstudio_fallback"]
    assert s["host"]["lan_address"] is None
    s["theme"] = "x"
    assert shared.DEFAULTS["theme"] == "huddy"  # a copy


def test_default_path_is_under_config():
    assert shared.DEFAULT_PATH == "~/.config/ops-centre/shared.json"


def test_shared_file_overlays_defaults():
    s = shared.load_shared(FIXTURES / "shared-good.json")
    assert s["theme"] == "github-dark"
    assert s["models"]["lmstudio_fallback"] is False and s["models"]["policy"] == "ollama-first"
    assert s["host"]["id"] == "botmachine" and s["swap_guard"]["stop_mb"] == 1024


def test_effective_app_settings_win():
    s = shared.defaults()
    e = shared.effective({"theme": "github-dark", "models": {"lmstudio_fallback": False}}, s)
    assert e["theme"] == "github-dark" and e["models"]["lmstudio_fallback"] is False
    assert e["models"]["ollama_url"] == "http://127.0.0.1:11434"


@pytest.mark.parametrize("data", [{"schema": "ops-shared/1", "theme": "Neon Theme"},
                                  {"schema": "ops-shared/1", "models": {"ollama_url": "http://198.51.100.7:11434"}},
                                  {"schema": "ops-shared/1", "collector": {"interval_s": 1}},
                                  {"schema": "ops-shared/2"}])
def test_bad_shared_rejected(tmp_path, data):
    p = tmp_path / "shared.json"
    p.write_text(json.dumps(data))
    with pytest.raises(ValidationFailed):
        shared.load_shared(p)


def test_shared_not_json(tmp_path):
    p = tmp_path / "shared.json"
    p.write_text("{")
    with pytest.raises(ValidationFailed):
        shared.load_shared(p)


def test_planted_secret_refused_and_not_logged(tmp_path, planted, secret_values, caplog):
    p = tmp_path / "shared.json"
    p.write_text(json.dumps({"schema": "ops-shared/1", "note": planted["api-key"]}))
    with caplog.at_level("DEBUG"), pytest.raises(SecretFound) as exc:
        shared.load_shared(p)
    assert "api-key" in str(exc.value)
    for v in secret_values:
        assert v not in str(exc.value) and v not in caplog.text


def test_hostmap_defaults_names_only(tmp_path):
    for hm in (load_hostmap(tmp_path / "missing.json"), load_hostmap(None), default_hostmap()):
        names = [m["name"] for m in hm["machines"]]
        assert names == ["airhub", "alphapro", "airclient", "botmachine", "mediaserver"]
        for m in hm["machines"]:
            assert m["lan_address"] is None and m["thunderbolt_address"] is None and m["local_name"] is None
        assert hm["machines"][-1]["status"] == "observe-only"
    assert load_hostmap(tmp_path / "missing.json", missing="empty")["machines"] == []


def test_hostmap_takes_fleet_machines(tmp_path, hostmap_good):
    p = tmp_path / "fleet.json"
    p.write_text(json.dumps({"machines": hostmap_good["machines"], "roles": {}}))
    assert load_hostmap(p)["machines"] == hostmap_good["machines"]
    p.write_text("not json")
    with pytest.raises(ValidationFailed):
        load_hostmap(p)


def test_private_address_detection():
    # built at run time so this source holds no private-address literals
    text = [".".join(map(str, q)) for q in ((10, 1, 2, 3), (192, 168, 1, 20), (100, 101, 102, 103), (172, 20, 0, 1))]
    text.append(":".join(["fd12", "3456", "", "1"]))
    assert private_addresses(text) == sorted(text)
    assert private_addresses(["192.0.2.10 198.51.100.7 203.0.113.9 2001:db8::20 127.0.0.1 version 1.2.3.4"]) == []


def test_times():
    when = datetime(2026, 11, 26, 1, 43, 0, tzinfo=UTC)
    assert iso_z(when) == "2026-11-26T01:43:00Z"
    assert parse_iso_z("2026-11-26T01:43:00Z") == when
    with pytest.raises(ValueError):
        parse_iso_z("2026-11-26T01:43:00+00:00")
    assert et_label(when) == "20:43 ET"
    assert et_label(when, with_date=True) == "2026-11-25 20:43 ET"
    assert et_label(datetime(2026, 7, 1, 16, 0, tzinfo=UTC)) == "12:00 ET"
