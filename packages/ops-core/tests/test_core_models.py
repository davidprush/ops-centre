"""S12 model broker (Spec 2.1 §5.11, §13 item 7): the five routing cases, swap-safe placement, ops-models/1 and
backwards compatibility. Pure decisions: no socket is ever opened."""

from __future__ import annotations

import json
import socket

import pytest

import ops_core
from ops_core import ValidationFailed
from ops_core.backend import Backend, HostInventory, ModelSettings, pick_backend, placement, route_label
from ops_core.models import build_models, host_inventory, models_errors, pull_check

M = "qwen3:8b"
BIG = "llama3.3:70b"
NOW = "2026-11-27T20:15:00Z"


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("broker opened a socket")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def inv(host, ollama="up", models=((M, 5.2),), lmstudio="absent", lm_models=(), free=32.0, swap=0.0):
    return host_inventory(build_models(host, NOW, ollama, [{"name": n, "size_gb": s} for n, s in models], lmstudio,
                                       [{"name": n, "size_gb": s} for n, s in lm_models], free, 64.0, swap))


# ---- §13 item 7: the five routing cases ---------------------------------------------------------------------------
def test_case1_ollama_up_lmstudio_absent_is_silent():
    d = pick_backend(M, local=inv("airhub"), fleet=[inv("alphapro")])
    assert (d.backend, d.host, d.route, d.url) == ("ollama", "airhub", "local-ollama", "http://127.0.0.1:11434")
    assert d.warnings == () and "lmstudio" not in (d.reason + " ".join(d.considered)).lower()
    assert route_label(d) == "Local Ollama"


def test_case2_ollama_down_lmstudio_up_quiet_fallback_or_rules_only():
    local = inv("airhub", "down", (), "up", ((M, 5.2),))
    d = pick_backend(M, {"lmstudio_fallback": True}, local=local)
    assert (d.backend, d.route, d.url, d.warnings) == ("lmstudio", "lmstudio-local", "http://127.0.0.1:1234", ())
    off = pick_backend(M, {"lmstudio_fallback": False}, local=local)
    assert off.backend == "rules-only" and off.route == "rules-only" and off.warnings == ()
    remote = pick_backend(M, local=inv("airhub", "down", ()), fleet=[inv("airclient", "down", (), "up", ((M, 5.2),))])
    assert (remote.route, remote.target_port, remote.url) == ("lmstudio-remote", 1234, None)


def test_case3_alphapro_preferred_for_heavy_remote_model():
    fleet = [inv("botmachine", models=((BIG, 42.0),), free=48.0), inv("airclient", models=((BIG, 42.0),), free=60.0),
             inv("alphapro", models=((BIG, 42.0),), free=96.0)]
    d = pick_backend(BIG, local=inv("airhub", models=((M, 5.2),), free=24.0), fleet=fleet)
    assert (d.backend, d.host, d.route, d.target_port, d.local, d.url) == (
        "ollama", "alphapro", "alphapro-tunnel", 11434, False, None)
    assert route_label(d) == "AlphaPro via tunnel"
    other = pick_backend(BIG, local=inv("airhub", models=()), fleet=fleet[:2])
    assert (other.host, other.route) == ("airclient", "remote-tunnel")  # then another Mac, sorted


def test_case4_both_down_is_rules_only():
    fleet = [inv(h, "down", (), "absent") for h in ("alphapro", "airclient", "botmachine")]
    d = pick_backend(M, local=inv("airhub", "down", (), "down"), fleet=fleet)
    assert (d.backend, d.route, d.host, d.warnings) == ("rules-only", "rules-only", None, ())
    assert route_label(d) == "Rules-only"


def test_case5_remote_routes_only_name_model_ports():
    for fleet in ([inv("alphapro")], [inv("airclient", "down", (), "up", ((M, 5.2),))]):
        d = pick_backend(M, local=inv("airhub", "down", ()), fleet=fleet)
        assert d.target_port in ops_core.backend.MODEL_PORTS and d.url is None


# ---- swap safety ---------------------------------------------------------------------------------------------------
def test_oversize_model_refused():
    p = placement(42.0, 40.0)
    assert not p.ok and p.need_gb == 46.0 and "free RAM 40 GB < model 42 GB + 4 GB" in p.reason
    assert placement(42.0, 46.0).ok
    d = pick_backend(BIG, local=inv("airhub", models=((BIG, 42.0),), free=40.0))
    assert d.backend == "rules-only" and any("free RAM 40 GB < model 42 GB" in c for c in d.considered)


def test_swap_over_guard_refused():
    assert not placement(5.2, 64.0, swap_used_mb=0.5).ok
    assert placement(5.2, 64.0, swap_used_mb=0.0).ok
    assert placement(5.2, 64.0, swap_used_mb=200.0, swap_guard_mb=256.0).ok
    d = pick_backend(M, {"swap_guard_mb": 0}, local=inv("airhub", swap=12.0), fleet=[inv("alphapro")])
    assert d.host == "alphapro" and any("swap 12 MB over guard 0 MB" in c for c in d.considered)
    # 0.11.1: the default guard is 300 MB, so a little swap (AlphaPro's 1.56 MB) no longer sends the model away
    assert ModelSettings().swap_guard_mb == 300.0
    assert pick_backend(M, local=inv("airhub", swap=12.0), fleet=[inv("alphapro")]).route == "local-ollama"
    assert not placement(5.2, 64.0, swap_used_mb=301.0, swap_guard_mb=ModelSettings().swap_guard_mb).ok
    d = pick_backend(M, {"swap_guard_mb": 64}, local=inv("airhub", swap=12.0))
    assert d.route == "local-ollama"


def test_unknown_size_or_ram_refused():
    assert not placement(None, 64.0).ok and not placement(5.0, None).ok


def test_pull_check_shows_size_ram_swap():
    doc = build_models("airclient", NOW, "up", [], "absent", [], 12.0, 16.0, 0.0)
    c = pull_check(doc, 42.0)
    assert c == {"ok": False, "reason": "refused, free RAM 12 GB < model 42 GB + 4 GB", "need_gb": 46.0,
                 "free_gb": 12.0, "swap_used_mb": 0.0, "swap_guard_mb": 300.0, "size_gb": 42.0}
    assert pull_check(doc, 4.7)["ok"] is True


@pytest.mark.parametrize("bad", [{"swap_guard_mb": -1}, {"swap_guard_mb": "lots"}, {"lmstudio_fallback": "yes"}])
def test_settings_validation(bad):
    with pytest.raises(ValueError):
        ModelSettings.from_any(bad)


# ---- ops-models/1 --------------------------------------------------------------------------------------------------
def test_models_document_round_trip_and_loaded_state():
    doc = build_models("botmachine", NOW, "up", [{"name": M, "size_gb": 5.2, "loaded": True},
                                                 {"name": "llama3.2:3b", "size_gb": 2.0}], "absent", [], 20.0, 32.0, 0)
    assert models_errors(doc) == []
    assert doc["lmstudio"] == {"state": "absent", "models": []}  # absent: normal, not an error
    h = host_inventory(doc)
    assert h.ollama.state == "answering" and h.ollama.loaded == (M,) and h.lmstudio.state == "not-installed"
    assert json.loads(json.dumps(doc)) == doc


@pytest.mark.parametrize("patch", [{"host": "grok"}, {"ollama": {"state": "maybe", "models": []}},
                                   {"lmstudio": {"state": "error", "models": []}}, {"extra": 1},
                                   {"generated_at": "yesterday"}])
def test_models_document_rejects_bad_fields(patch):
    doc = build_models("botmachine", NOW, "up", [], "absent")
    doc.update(patch)
    assert models_errors(doc)


def test_models_document_rejects_secrets_and_odd_names():
    with pytest.raises(ValidationFailed):
        build_models("botmachine", NOW, "up", [{"name": "x; rm -rf", "size_gb": 1}])
    doc = build_models("botmachine", NOW, "up", [])
    doc["ollama"]["models"] = [{"name": "s" + "k-" + "Zq7Lm2Vt" * 3, "size_gb": 1.0, "loaded": False}]
    assert any("secret" in e for e in models_errors(doc))


def test_backwards_compatible_with_0_1_callers():
    h = HostInventory("airhub", Backend("answering", {M: 5.2}), Backend("not-installed"), 32.0, "ok")
    d = pick_backend(M, {"models": {"policy": "ollama-first", "lmstudio_fallback": True}}, local=h)
    assert (d.backend, d.host, d.local, d.url) == ("ollama", "airhub", True, "http://127.0.0.1:11434")
    assert pick_backend(M).backend == "rules-only"
    assert ops_core.pick_backend is pick_backend and ops_core.__version__ == "0.11.4"


def test_no_xai_or_grok_backend_anywhere():
    import inspect

    import ops_core.backend as b
    import ops_core.models as m

    src = (inspect.getsource(b) + inspect.getsource(m)).lower()
    assert "api.x.ai" not in src and "xai_api" not in src and "grok" not in json.dumps(b.BACKENDS + b.ROUTES)
