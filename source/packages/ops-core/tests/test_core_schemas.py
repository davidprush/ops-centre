"""S2 §4.1: accept good samples and reject bad ones for every S2 schema."""

from __future__ import annotations

import copy
import json

import pytest

from ops_core import ValidationFailed, manifest, role
from ops_core.health import build_health, ensure_health, health_errors, mark_invalid
from ops_core.hostmap import default_hostmap, hostmap_errors, load_hostmap
from ops_core.machine import load_machine, machine_errors
from ops_core.validate import schema, schema_errors

# ---- ops-app/2 and ops-app/1 ---------------------------------------------------------------------------------------


def test_every_schema_file_ships_and_is_draft_2020_12():
    for kind in ("ops-app/1", "ops-app/2", "ops-health/1", "ops-role/1", "ops-machine/1", "ops-hostmap/1",
                 "ops-shared/1"):
        s = schema(kind)
        assert s["$schema"].endswith("2020-12/schema") and s["title"] == kind


def test_app_v2_good(app_good):
    assert manifest.manifest_errors(app_good) == []
    m = manifest.parse_manifest(app_good, app_version="1.2.3")
    assert m.kind == "app" and m.health_command == ("sample-app", "health", "--json") and m.provides == ("sample-server",)


def test_app_v1_still_accepted(app_good_v1):
    assert manifest.manifest_errors(app_good_v1) == []
    assert manifest.parse_manifest(app_good_v1).schema == "ops-app/1"


def test_app_v2_requires_kind(app_good):
    bad = dict(app_good)
    del bad["kind"]
    assert any("kind" in e for e in manifest.manifest_errors(bad))


@pytest.mark.parametrize("field", ["schema", "id", "name", "version", "audience", "hosts", "health"])
def test_app_missing_required_field(app_good, field):
    bad = dict(app_good)
    del bad[field]
    assert manifest.manifest_errors(bad) != []


@pytest.mark.parametrize("mutate, needle", [
    (lambda d: d.update(audience="someone"), "audience"),
    (lambda d: d.update(id="Bad_ID"), "id"),
    (lambda d: d.update(hosts=["airhub", "laptop"]), "hosts"),
    (lambda d: d.update(kind="daemon"), "kind"),
    (lambda d: d["health"].update(command="sample-app health --json"), "health/command"),
    (lambda d: d["health"].update(command=["sample-app health --json"]), "health/command"),
    (lambda d: d["health"].update(timeout_s=5), "health/timeout_s"),
    (lambda d: d["launch"].update(botmachine="sample-app; rm -rf ~"), "launch/botmachine"),
    (lambda d: d["launch"].update(botmachine="$(whoami)"), "launch/botmachine"),
    (lambda d: d["launch"].update(laptop="x"), "launch"),
    (lambda d: d.update(uses_work_ssd="yes"), "uses_work_ssd"),
    (lambda d: d.update(extra=1), "unknown field"),
], ids=["audience", "id", "hosts", "kind", "shell-string", "shell-string-in-list", "timeout", "launch-meta",
        "launch-subst", "launch-host", "work-ssd-type", "unknown-field"])
def test_app_rejects(app_good, mutate, needle):
    bad = copy.deepcopy(app_good)
    mutate(bad)
    errs = manifest.manifest_errors(bad)
    assert errs and any(needle in e for e in errs), errs


def test_uses_work_ssd_is_generic_no_app_id_is_special_cased(app_good):
    """The coordinator dropped Default 10: ``uses_work_ssd`` is a plain boolean for every id."""
    results = {}
    for app_id in ("sample-app", "ops-demo", "nuzehub", "sshush", "second-brain", "photo-tool"):
        for flag in (True, False):
            d = copy.deepcopy(app_good)
            d["id"], d["uses_work_ssd"] = app_id, flag
            results[(app_id, flag)] = manifest.manifest_errors(d)
    assert all(v == [] for v in results.values()), results
    assert "uses_work_ssd" not in json.dumps(schema("ops-app/2")["properties"]["id"])


def test_app_version_must_equal_dash_dash_version(app_good):
    assert manifest.manifest_errors(app_good, app_version="1.2.3") == []
    assert any("--version" in e for e in manifest.manifest_errors(app_good, app_version="1.2.4"))


def test_app_loads_from_toml_text_and_rejects_bad_toml():
    from pathlib import Path

    text = (Path(__file__).parent / "fixtures" / "app-good-2.toml").read_text(encoding="utf-8")
    assert manifest.loads_manifest(text).id == "sample-app"
    with pytest.raises(ValidationFailed):
        manifest.loads_manifest("schema = ")

# ---- ops-health/1 --------------------------------------------------------------------------------------------------


def test_health_good(health_good):
    assert health_errors(health_good, uses_models=True) == []
    assert health_good["checked_at"].endswith("Z")


@pytest.mark.parametrize("field", ["schema", "app", "version", "host", "checked_at", "status", "summary", "theme",
                                   "resources"])
def test_health_missing_required(health_good, field):
    bad = dict(health_good)
    del bad[field]
    assert health_errors(bad) != []


@pytest.mark.parametrize("mutate", [
    lambda d: d.update(status="fine"),
    lambda d: d.update(checked_at="2026-11-25 20:43:00"),
    lambda d: d.update(checked_at="2026-11-25T20:43:00-05:00"),
    lambda d: d.update(summary="x" * 81),
    lambda d: d.update(summary="read /Users/someone/notes"),
    lambda d: d["resources"].update(swap_guard="red"),
    lambda d: d.update(models={"ollama": "up"}),
    lambda d: d.update(models={"grok-bot": "answering"}),
    lambda d: d.update(counters={"items": "twelve"}),
    lambda d: d.update(checks=[{"id": "c", "status": "ok"}] * 11),
    lambda d: d.update(checks=[{"id": "c", "status": "ok", "detail": "~/private/file.txt"}]),
    lambda d: d.update(host="laptop"),
], ids=["status", "naive-time", "offset-time", "long-summary", "path-in-summary", "swap-guard", "model-state",
        "grok-backend", "counter-type", "too-many-checks", "path-in-detail", "host"])
def test_health_rejects(health_good, mutate):
    bad = copy.deepcopy(health_good)
    mutate(bad)
    assert health_errors(bad) != []


def test_health_models_required_when_manifest_uses_models(health_good):
    bad = dict(health_good)
    del bad["models"]
    assert health_errors(bad, uses_models=False) == []
    assert any("models" in e for e in health_errors(bad, uses_models=True))


def test_health_oversized_payload_rejected_and_marked(health_good):
    text = json.dumps(health_good) + " " * 8192  # valid JSON, but 8 KB or more on the wire
    marked = ensure_health(text, app="sample-app", version="1.2.3", host="botmachine")
    assert marked["status"] == "unknown" and marked["summary"] == "invalid-health"
    assert marked["checks"][0]["detail"] == "oversized"
    assert health_errors(marked) == []
    assert ensure_health(text.encode(), app="sample-app")["checks"][0]["detail"] == "oversized"


def test_ensure_health_never_returns_raw_text():
    for raw in ("not json at all", b"\xff\xfe", "[1, 2, 3]", json.dumps({"schema": "ops-health/1"})):
        out = ensure_health(raw, app="sample-app", version="1.2.3", host="botmachine")
        assert out["summary"] == "invalid-health"
        assert health_errors(out) == []
        assert "not json at all" not in json.dumps(out)


def test_ensure_health_passes_a_valid_payload(health_good):
    assert ensure_health(json.dumps(health_good), uses_models=True) == health_good


def test_mark_invalid_sanitises_its_arguments():
    out = mark_invalid("Raw <Text> with /path", app="Bad App", version="v!", host="laptop")
    assert out["app"] == "unknown" and out["version"] == "0" and out["host"] == "airhub"
    assert out["checks"][0]["detail"] == "invalid"
    assert health_errors(out) == []


def test_build_health_status_and_lmstudio_never_warns():
    h = build_health(app="a", version="1.0.0", host="airhub", summary="ok", theme_id="huddy",
                     theme_source="huddy-theme 0.1.0", swap_used_mb=0, rss_mb=10,
                     models={"ollama": "answering", "lmstudio": "not-installed"},
                     checks=[{"id": "ollama", "status": "ok"}])
    assert h["status"] == "ok" and h["resources"]["swap_guard"] == "ok"
    assert build_health(app="a", version="1.0.0", host="airhub", summary="s", theme_id="huddy",
                        theme_source="huddy-theme 0.1.0", swap_used_mb=600, rss_mb=None)["resources"]["swap_guard"] == "warn"
    assert build_health(app="a", version="1.0.0", host="airhub", summary="s", theme_id="huddy",
                        theme_source="huddy-theme 0.1.0", swap_used_mb=None, rss_mb=None)["resources"]["swap_guard"] is None

# ---- ops-role/1 ----------------------------------------------------------------------------------------------------


def test_role_good(role_good):
    assert role.role_errors(role_good) == []


@pytest.mark.parametrize("field", ["schema", "id", "app", "class", "allowed_hosts"])
def test_role_missing_required(role_good, field):
    bad = dict(role_good)
    del bad[field]
    assert role.role_errors(bad) != []


@pytest.mark.parametrize("mutate, needle", [
    (lambda d: d.update({"class": "daemon"}), "class"),
    (lambda d: d["service"].update(stop="launchctl bootout gui/501/x"), "shell string"),
    (lambda d: d["service"].update(start=["launchctl", "bootstrap", "gui/$HOME"]), "only $UID"),
    (lambda d: d["service"].update(start=["sh", "-c", "a; b"]), "metacharacters"),
    (lambda d: d["service"].update(ready=["x", "a~b"]), "~ is allowed"),
    (lambda d: d["data"].update(paths=["/etc/passwd"]), "relative to HOME"),
    (lambda d: d["data"].update(paths=["~/../other"]), "relative to HOME"),
    (lambda d: d["requires"].update(secrets_present=["~/.ssh/id_ed25519"]), "secrets_present"),
    (lambda d: d.update(allowed_hosts=["laptop"]), "allowed_hosts"),
], ids=["class", "shell-string", "bad-expansion", "meta", "tilde", "absolute-path", "dotdot", "secret-path", "hosts"])
def test_role_rejects(role_good, mutate, needle):
    bad = copy.deepcopy(role_good)
    mutate(bad)
    errs = role.role_errors(bad)
    assert errs and any(needle in e for e in errs), errs


def test_role_loader_never_opens_secret_files(role_good, monkeypatch, tmp_path):
    import builtins
    from pathlib import Path

    opened: list[str] = []
    real_open = builtins.open

    def spy(file, *a, **k):
        opened.append(str(file))
        return real_open(file, *a, **k)

    monkeypatch.setattr(builtins, "open", spy)
    text = (Path(__file__).parent / "fixtures" / "role-good.toml").read_text(encoding="utf-8")
    role.loads_role(text)
    assert not any("sample-api-keys" in o or ".ssh" in o for o in opened)

# ---- ops-machine/1 -------------------------------------------------------------------------------------------------


def test_machine_good(machine_good, tmp_path):
    assert machine_errors(machine_good) == []
    p = tmp_path / "s.json"
    p.write_text(json.dumps(machine_good))
    assert load_machine(p)["host"] == "botmachine"


@pytest.mark.parametrize("mutate", [
    lambda d: d.update(temperature={"state": "read", "celsius": 41}),
    lambda d: d.update(temperature={"state": "unknown", "celsius": 41}),
    lambda d: d.update(temperature=41.0),
    lambda d: d["volumes"].update(work="mounted"),
    lambda d: d["disks"].append({"volume": "/Volumes/" + "Data", "free_gb": 1}),
    lambda d: d.update(cpu_pct=140),
    lambda d: d["ram"].update(used_mb=99999),
    lambda d: d["models"].update(lmstudio="missing"),
    lambda d: d.update(notes="file names here"),
    lambda d: d.pop("swap_used_mb"),
], ids=["temp-no-source", "temp-unknown-with-value", "temp-bare-number", "volume-state", "volume-path", "cpu",
        "ram", "model-state", "extra-field", "missing-swap"])
def test_machine_rejects(machine_good, mutate):
    bad = copy.deepcopy(machine_good)
    mutate(bad)
    assert machine_errors(bad) != []


def test_machine_never_invent_temperature_hook(machine_good):
    read = copy.deepcopy(machine_good)
    read["temperature"] = {"state": "read", "celsius": 41.5, "source": "smc-user"}
    assert machine_errors(read) == []
    assert any("invented" in e for e in machine_errors(read, temperature_readable=False))
    assert machine_errors(machine_good, temperature_readable=False) == []

# ---- ops-hostmap/1 -------------------------------------------------------------------------------------------------


def test_hostmap_good(hostmap_good, tmp_path):
    assert hostmap_errors(hostmap_good) == []
    p = tmp_path / "fleet.json"
    p.write_text(json.dumps({"machines": hostmap_good["machines"], "roles": {}}))
    assert [m["name"] for m in load_hostmap(p)["machines"]] == ["airhub", "alphapro", "mediaserver"]


def test_hostmap_missing_file_gives_names_only_defaults(tmp_path):
    d = load_hostmap(tmp_path / "absent.json")
    assert hostmap_errors(d) == []
    assert [m["name"] for m in d["machines"]] == ["airhub", "alphapro", "airclient", "botmachine", "mediaserver"]
    assert all(m["lan_address"] is None and m["thunderbolt_address"] is None for m in d["machines"])
    assert {m["name"]: m["status"] for m in d["machines"]}["mediaserver"] == "observe-only"
    assert load_hostmap(None, missing="empty")["machines"] == []
    assert d == default_hostmap()


@pytest.mark.parametrize("mutate", [
    lambda d: d["machines"][0].update(status="offline"),
    lambda d: d["machines"][0].update(name="laptop"),
    lambda d: d["machines"][0].update(link="usb"),
    lambda d: d["machines"].append(dict(d["machines"][0])),
    lambda d: d["machines"][0].update(local_name="airhub.example.com"),
], ids=["status", "name", "link", "duplicate", "local-name"])
def test_hostmap_rejects(hostmap_good, mutate):
    bad = copy.deepcopy(hostmap_good)
    mutate(bad)
    assert hostmap_errors(bad) != []


def test_schema_errors_never_echo_values():
    errs = schema_errors("ops-app/2", {"schema": "ops-app/2", "id": "Secret_Value_123", "audience": "Someone Else"})
    joined = " ".join(errs)
    assert errs and "Secret_Value_123" not in joined and "Someone Else" not in joined
