"""S2 §4.1 scrubber: planted API key, private-key block, ?key= URL and token are caught in health, log, cite and
config paths, and no output ever contains the planted secret."""

from __future__ import annotations

import importlib
import io
import json
import subprocess
import sys

import pytest

from ops_core.cite import CiteRecord, format_cite
from ops_core.health import build_health, ensure_health
from ops_core.hostmap import load_hostmap
from ops_core.log import get_logger
from ops_core.shared import load_shared

# ``ops_core.scrub`` the function shadows the submodule attribute, so load the module itself.
S = importlib.import_module("ops_core.scrub")


@pytest.mark.parametrize("name, category", [("api-key", "api-key"), ("ssh-block", "private-key"),
                                            ("pkcs8-key", "private-key"), ("query-url", "url-query"),
                                            ("bearer", "bearer-token")])
def test_each_planted_secret_is_caught(planted, secret_values, name, category):
    clean, found = S.scrub(f"before {planted[name]} after")
    assert found.counts.get(category, 0) >= 1
    assert f"[redacted:{category}]" in clean
    for v in secret_values:
        assert v not in clean
    assert "before" in clean and "after" in clean


def test_more_key_shapes(planted):
    shapes = ["xai-" + "a1B2c3D4e5F6g7H8i9", "ghp_" + "A" * 36, "AKIA" + "ABCDEFGHIJKLMNOP",
              "password=" + "hunter2hunter2", '"api_key": "' + "abcd1234efgh5678" + '"', "eyJ" + "a" * 10 + ".b" + "b" * 10 + ".c" + "c" * 10,
              "https://host.example/path" + chr(63) + "token=" + "x" * 12, "?key=" + "k" * 10]
    for s in shapes:
        assert S.scan(s), "missed a shape"


def test_clean_text_is_untouched():
    for s in ["Ollama not answering; rules-only", "3 up, 1 warn", "http://127.0.0.1:11434/api/version",
              "token refresh failed", "secrets_present: sample-api-keys", "[redacted:api-key]"]:
        assert S.scrub(s) == (s, S.Findings())


def test_findings_never_hold_the_value(planted, secret_values):
    f = S.scan(" ".join(planted.values()))
    text = repr(f) + str(f.counts) + f.summary()
    assert f.total >= 5
    for v in secret_values:
        assert v not in text
    err = S.SecretFound(f, "health")
    for v in secret_values:
        assert v not in str(err)


def test_scrub_obj_and_ensure_clean(planted, secret_values):
    obj = {"a": [planted["api-key"], {"b": planted["bearer"]}], planted["query-url"]: 1}
    clean, found = S.scrub_obj(obj)
    assert found.total == 3
    dumped = json.dumps(clean)
    for v in secret_values:
        assert v not in dumped
    with pytest.raises(S.SecretFound) as exc:
        S.ensure_clean(obj, "sample")
    for v in secret_values:
        assert v not in str(exc.value)


def test_health_path_marks_payload_invalid(planted, secret_values):
    for value in planted.values():
        h = build_health(app="sample-app", version="1.2.3", host="botmachine", summary="ok", theme_id="huddy",
                         theme_source="huddy-theme 0.1.0", swap_used_mb=0, rss_mb=1,
                         checks=[{"id": "x", "status": "ok", "detail": value[:80].replace("/", "")}])
        out = ensure_health(json.dumps(h), app="sample-app", version="1.2.3", host="botmachine")
        assert out["summary"] == "invalid-health"
        dumped = json.dumps(out)
        for v in secret_values:
            assert v not in dumped


def test_log_path_scrubs_every_record(planted, secret_values, tmp_path):
    buf = io.StringIO()
    path = tmp_path / "ops.log"
    log = get_logger("ops-test-secrets", stream=buf, path=path)
    for value in planted.values():
        log.info("value %s seen", value)
    try:
        raise RuntimeError(planted["api-key"])
    except RuntimeError:
        log.exception("failure")
    for h in log.handlers:
        h.flush()
    for text in (buf.getvalue(), path.read_text(encoding="utf-8")):
        assert text.count("[redacted:") >= 6
        for v in secret_values:
            assert v not in text


def test_logger_times_are_iso_utc_z_and_default_info():
    buf = io.StringIO()
    log = get_logger("ops-test-time", stream=buf)
    log.debug("hidden")
    log.info("shown")
    line = buf.getvalue().strip()
    assert "hidden" not in line and "shown" in line
    stamp = line.split(" ", 1)[0]
    assert stamp.endswith("Z") and "T" in stamp and len(stamp) == 24
    assert log.level == 20


def test_cite_path_scrubs(planted, secret_values):
    c = format_cite(CiteRecord(title=f"Report {planted['api-key']}", article_id=1, revision=2,
                               url=planted["query-url"]))
    for v in secret_values:
        assert v not in c.text
    assert any("query string stripped" in n for n in c.notes)
    assert any(n.startswith("scrubbed:") for n in c.notes)


def test_config_path_refuses_planted_secret(planted, secret_values, tmp_path):
    for value in planted.values():
        p = tmp_path / "shared.json"
        p.write_text(json.dumps({"schema": "ops-shared/1", "theme": "huddy", "note": value}))
        with pytest.raises(S.SecretFound) as exc:
            load_shared(p)
        for v in secret_values:
            assert v not in str(exc.value)


def test_hostmap_path_refuses_planted_secret(planted, secret_values, tmp_path):
    p = tmp_path / "fleet.json"
    p.write_text(json.dumps({"schema": "ops-hostmap/1", "machines": [
        {"name": "airhub", "status": "active", "ssh_alias": "airhub", "model": planted["bearer"]}]}))
    with pytest.raises(S.SecretFound) as exc:
        load_hostmap(p)
    for v in secret_values:
        assert v not in str(exc.value)


SCRIPT = r'''
import json, sys
import importlib
from ops_core import health, cite, shared, log
scrub = importlib.import_module("ops_core.scrub")
p = json.load(open(sys.argv[1], encoding="utf-8"))
import pathlib
out = []
f = scrub.scan(" ".join(p.values())); out.append(f.summary())
for v in p.values():
    h = health.build_health(app="a", version="1.0.0", host="airhub", summary="s", theme_id="huddy",
                            theme_source="huddy-theme 0.1.0", swap_used_mb=0, rss_mb=1,
                            checks=[{"id": "x", "status": "ok", "detail": v[:60].replace("/", "")}])
    out.append(json.dumps(health.ensure_health(json.dumps(h))))
    out.append(cite.format_cite(cite.CiteRecord(title=v, article_id=1, revision=1)).text)
lg = log.get_logger("sub")
lg.warning("planted %s", p["api-key"])
pp = pathlib.Path(sys.argv[1]).with_name("shared.json"); pp.write_text(json.dumps({"schema": "ops-shared/1", "x": p["bearer"]}))
try:
    shared.load_shared(pp)
except Exception as exc:
    print("refused:", exc, file=sys.stderr)
print("\n".join(out))
'''


def test_no_output_stream_contains_a_planted_secret(tmp_path, planted, secret_values):
    """End to end in a child process: stdout and stderr carry counts and categories only."""
    values = tmp_path / "planted.json"
    values.write_text(json.dumps(planted), encoding="utf-8")
    r = subprocess.run([sys.executable, "-c", SCRIPT, str(values)], capture_output=True, text=True, timeout=60,
                       cwd=tmp_path)
    assert r.returncode == 0, r.stderr[-400:]
    assert "refused:" in r.stderr and "secret-like" in r.stderr and "[redacted:" in r.stderr
    both = r.stdout + r.stderr
    for v in secret_values:
        assert v not in both
