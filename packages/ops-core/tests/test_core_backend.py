"""pick_backend(): pure decision over settings and a mock inventory (S2 Defaults 5-6, Spec 2.1 §5.11)."""

from __future__ import annotations

import socket

import pytest

from ops_core.backend import Backend, HostInventory, ModelSettings, pick_backend

M = "qwen3:8b"
HAS = Backend("answering", {M: 5.2})
ABSENT = Backend("not-installed")
DOWN = Backend("not-answering")


def host(name, ollama=ABSENT, lmstudio=ABSENT, ram=32.0, swap="ok"):
    return HostInventory(name, ollama, lmstudio, ram, swap)


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    """pick_backend() must never open a socket: any attempt fails the test."""
    def refuse(*a, **k):
        raise AssertionError("pick_backend opened a socket")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def test_local_ollama_first():
    d = pick_backend(M, local=host("airhub", HAS), fleet=[host("alphapro", HAS)])
    assert (d.backend, d.host, d.local, d.url) == ("ollama", "airhub", True, "http://127.0.0.1:11434")


def test_fleet_order_local_then_alphapro_then_others():
    fleet = [host("botmachine", HAS), host("airclient", HAS), host("alphapro", HAS)]
    d = pick_backend(M, local=host("airhub", DOWN), fleet=fleet)
    assert (d.backend, d.host, d.local, d.url) == ("ollama", "alphapro", False, None)
    d = pick_backend(M, local=host("airhub", DOWN), fleet=[host("botmachine", HAS), host("airclient", HAS)])
    assert d.host == "airclient"  # others in sorted order
    assert any("not-answering" in c for c in d.considered)


def test_model_not_present_moves_on():
    d = pick_backend(M, local=host("airhub", Backend("answering", {"llama3:8b": 4.7})), fleet=[host("alphapro", HAS)])
    assert d.host == "alphapro"
    assert "airhub ollama: model not present" in d.considered


def test_latest_tag_matches():
    d = pick_backend("qwen3", local=host("airhub", Backend("answering", {"qwen3:latest": 5.0})))
    assert d.backend == "ollama"


def test_ram_rule_refuses_without_headroom():
    d = pick_backend(M, local=host("airhub", HAS, ram=9.0), fleet=[host("alphapro", HAS, ram=64)])
    assert d.host == "alphapro"
    assert any("refused, free RAM 9 GB < model 5.2 GB + 4 GB" in c for c in d.considered)
    assert pick_backend(M, local=host("airhub", HAS, ram=9.5)).backend == "ollama"


def test_unknown_ram_is_refused():
    d = pick_backend(M, local=host("airhub", HAS, ram=None))
    assert d.backend == "rules-only"
    assert any("free RAM unknown" in c for c in d.considered)


def test_swap_stop_refuses_and_warn_is_named():
    d = pick_backend(M, local=host("airhub", HAS, swap="stop"), fleet=[host("alphapro", HAS, swap="warn")])
    assert (d.backend, d.host) == ("ollama", "alphapro")
    assert "swap guard warn" in d.reason and d.warnings == ("alphapro swap guard warn",)
    assert any("swap guard stop" in c for c in d.considered)


def test_lmstudio_is_fallback_only_and_silent():
    # Ollama works -> LM Studio never chosen, never mentioned, even when it is absent.
    d = pick_backend(M, local=host("airhub", HAS, lmstudio=ABSENT))
    assert d.backend == "ollama" and d.warnings == () and "lmstudio" not in " ".join(d.considered) + d.reason
    # Ollama absent everywhere -> LM Studio local, then remote.
    d = pick_backend(M, local=host("airhub", DOWN, lmstudio=HAS), fleet=[host("alphapro", DOWN, lmstudio=HAS)])
    assert (d.backend, d.host, d.url) == ("lmstudio", "airhub", "http://127.0.0.1:1234")
    d = pick_backend(M, local=host("airhub", DOWN), fleet=[host("alphapro", DOWN, lmstudio=HAS)])
    assert (d.backend, d.host, d.local) == ("lmstudio", "alphapro", False)


def test_lmstudio_absent_is_never_an_error():
    d = pick_backend(M, local=host("airhub", DOWN), fleet=[host("alphapro", DOWN)])
    assert d.backend == "rules-only"
    assert d.warnings == ()
    assert not any("lmstudio" in c for c in d.considered)


def test_lmstudio_fallback_off():
    d = pick_backend(M, {"lmstudio_fallback": False}, local=host("airhub", DOWN, lmstudio=HAS))
    assert d.backend == "rules-only"


def test_rules_only_policy_and_settings_shapes():
    assert pick_backend(M, {"models": {"policy": "rules-only"}}, local=host("airhub", HAS)).backend == "rules-only"
    assert pick_backend(M, ModelSettings(), local=host("airhub", HAS)).backend == "ollama"
    assert pick_backend(M).backend == "rules-only"  # no inventory at all


@pytest.mark.parametrize("bad", [{"policy": "grok"}, {"ollama_url": "http://203.0.113.5:11434"},
                                 {"lmstudio_url": "https://127.0.0.1:1234"},
                                 {"ollama_url": "http://127.0.0.1:11434/" + chr(63) + "key=x"}])
def test_settings_validation(bad):
    with pytest.raises(ValueError):
        ModelSettings.from_any(bad)


def test_grok_is_never_a_backend():
    fleet = [host(h, DOWN, DOWN) for h in ("alphapro", "airclient", "botmachine")]
    for local in (host("airhub", HAS), host("airhub", DOWN), None):
        d = pick_backend(M, local=local, fleet=fleet)
        assert d.backend in ("ollama", "lmstudio", "rules-only")
        assert "grok" not in repr(d).lower() and "xai" not in repr(d).lower()


def test_remote_decision_has_no_url_or_tunnel():
    d = pick_backend(M, local=host("airhub", DOWN), fleet=[host("alphapro", HAS)])
    assert d.url is None and d.local is False
