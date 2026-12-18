"""ops-agent 0.10.0 (S18): local research (stub Ollama on a throwaway loopback port, a stub Second Brain CLI, a decoy
vault) and the online hand-off (a scratch exchange root, a webhook stub on its own loopback port, a missing key).
Nothing here reaches the live Ollama / LM Studio ports, a live GrokExchange, the real vault or any xAI endpoint."""

from __future__ import annotations

import json
import os
import socket
import stat
import subprocess
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from ops_agent import broker, cli, research
from ops_core import research as r
from ops_core import status as st

NOW = datetime(2026, 11, 29, 19, 0, tzinfo=UTC)
KEY = "whk_" + "Q7mZ2pLx" * 4  # a made-up webhook key: it must never appear in any output, file or journal
GB = 1_000_000_000
LIVE_PORTS = (11434, 1234)


class Stub:
    """A loopback HTTP stub (Ollama, LM Studio or the webhook) that records every request."""

    def __init__(self, kind: str, code: int = 200) -> None:
        self.kind, self.code, self.seen = kind, code, []  # type: ignore[var-annotated]
        stub = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a: Any) -> None:
                pass

            def _json(self, obj: Any, code: int = 200) -> None:
                body = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:  # noqa: N802
                stub.seen.append(("GET", self.path, None, dict(self.headers)))
                if stub.kind == "ollama" and self.path == "/api/tags":
                    self._json({"models": [{"name": "qwen3:8b", "size": int(5.2 * GB)},
                                           {"name": "llama3.2:3b", "size": 2 * GB}]})
                elif stub.kind == "ollama" and self.path == "/api/ps":
                    self._json({"models": []})
                elif stub.kind == "lmstudio" and self.path == "/v1/models":
                    self._json({"data": [{"id": "qwen3:8b"}]})
                else:
                    self.send_error(404)

            def do_POST(self) -> None:  # noqa: N802
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n) or b"null")
                stub.seen.append(("POST", self.path, body, dict(self.headers)))
                if stub.kind == "ollama":
                    self._json({"response": "Heat pumps move heat rather than make it [1].", "done": True})
                elif stub.kind == "lmstudio":
                    self._json({"choices": [{"message": {"content": "From LM Studio [1]."}}]})
                else:
                    self._json({"ok": stub.code == 200}, stub.code)

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = int(self.srv.server_address[1])
        assert self.port not in LIVE_PORTS
        self.url = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def posts(self) -> list[tuple[str, Any, dict[str, str]]]:
        return [(p, b, h) for (m, p, b, h) in self.seen if m == "POST"]

    def close(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()


@pytest.fixture
def ollama() -> Iterator[Stub]:
    s = Stub("ollama")
    yield s
    s.close()


@pytest.fixture
def hook() -> Iterator[Stub]:
    s = Stub("webhook")
    yield s
    s.close()


@pytest.fixture(autouse=True)
def steady_ram(monkeypatch: pytest.MonkeyPatch) -> None:
    from ops_agent import probes

    monkeypatch.setattr(probes, "ram_mb", lambda: (16384.0, 65536.0))
    monkeypatch.setattr(probes, "swap_used_mb", lambda: 0.0)


def dead_url() -> str:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return f"http://127.0.0.1:{s.getsockname()[1]}"


BRAIN = """#!/bin/zsh
# stub Second Brain CLI: brain --json wiki search <q> -k N
print -r -- "$@" >> "${0:h}/brain-calls.txt"
if [[ $1 == --json && $2 == wiki && $3 == search ]]; then
  print -r -- '[{"rowid": 7, "wid": 13255, "title": "Heat pump", "url": "https://en.wikipedia.org/wiki/Heat_pump",
  "abstract": "A heat pump moves heat.", "text_len": 900, "snip": "A heat pump is a device that moves heat.",
  "score": 9.1}]'
  exit 0
fi
exit 2
"""


@pytest.fixture
def decoy(tmp_path: Path) -> dict[str, Path]:
    """A decoy vault, a stub brain CLI and a NuzeHub feed export (never the real vault or Wikipedia data)."""
    vault = tmp_path / "decoy-vault"
    (vault / ".obsidian").mkdir(parents=True)
    (vault / ".obsidian" / "app.json").write_text("{}")
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    brain = bin_ / "brain"
    brain.write_text(BRAIN)
    brain.chmod(0o755)
    feeds = tmp_path / "feeds.json"
    feeds.write_text(json.dumps({"items": [
        {"id": "n1", "title": "Heat pump rebates expand", "summary": "New heat pump rebates this winter.",
         "url": "https://example.org/news/heat?utm=1", "published": "2026-11-28"},
        {"id": "n2", "title": "Unrelated", "summary": "Sports.", "url": "https://example.org/s"}]}))
    return {"vault": vault, "brain": brain, "feeds": feeds, "state": tmp_path / "state"}


def decision(route: str = "local-ollama", backend: str = "ollama") -> dict[str, Any]:
    return {"backend": backend, "host": "fake-alphapro", "model": "qwen3:8b", "url": None, "local": True,
            "reason": "Ollama on this Mac", "warnings": [], "considered": [], "route": route, "target_port": None}


# ---- local research ------------------------------------------------------------------------------------------------
def test_local_research_writes_a_cited_note_in_the_decoy_vault(ollama: Stub, decoy: dict[str, Path]) -> None:
    plan = r.plan_local("fake-alphapro", "How does a heat pump work?", decision(), now=NOW)
    j = r.ResearchJournal(decoy["state"] / "journal")
    lines: list[str] = []
    res = research.run_local(plan, plan["phrase"], vault=decoy["vault"], model_url=ollama.url,
                             brain=str(decoy["brain"]), feeds=decoy["feeds"], journal=j, now=NOW, on_line=lines.append)
    assert res["status"] == "done" and res["sources"] == 2 and res["note"].startswith("Research/research-how-does")
    note = (decoy["vault"] / res["note"]).read_text()
    assert "leaves_macs: false" in note and "Heat pumps move heat" in note and "## Sources" in note
    assert "[Heat pump](https://en.wikipedia.org/wiki/Heat_pump)" in note  # the Cite formatter's Markdown
    assert "utm=" not in note  # query strings stripped by the Cite formatter
    assert "Nov 29, 2026, 2:00 PM ET" in note
    (path, body, _), = ollama.posts()
    assert path == "/api/generate" and body["keep_alive"] == 0 and body["model"] == "qwen3:8b"
    assert "Heat pump" in body["prompt"]
    assert [e["event"] for e in j.entries()] == ["confirm", "local-done"]
    assert stat.S_IMODE(j.path.stat().st_mode) == 0o600
    assert os.listdir(decoy["vault"] / ".obsidian") == ["app.json"]  # .obsidian untouched
    assert any("Wikipedia Library: 1 hits" in x for x in lines)


def test_wrong_or_missing_phrase_does_nothing(ollama: Stub, decoy: dict[str, Path]) -> None:
    plan = r.plan_local("fake-alphapro", "How does a heat pump work?", decision(), now=NOW)
    for typed in ("", "CONFIRM LOCAL RESEARCH", plan["phrase"].lower(), "APPROVE ONLINE RESEARCH " + plan["sha256"][:8]):
        with pytest.raises(r.ResearchRefused):
            research.run_local(plan, typed, vault=decoy["vault"], model_url=ollama.url, brain=str(decoy["brain"]))
    assert ollama.seen == [] and not (decoy["vault"] / "Research").exists()
    assert not (decoy["brain"].parent / "brain-calls.txt").exists()


def test_lmstudio_only_when_the_route_says_so(decoy: dict[str, Path]) -> None:
    lm = Stub("lmstudio")
    try:
        plan = r.plan_local("fake-alphapro", "heat pump basics", decision("lmstudio-local", "lmstudio"),
                            sources=["nuzehub"], now=NOW)
        res = research.run_local(plan, plan["phrase"], vault=decoy["vault"], model_url=lm.url, feeds=decoy["feeds"])
        assert [p for p, _, _ in lm.posts()] == ["/v1/chat/completions"]
        assert "From LM Studio" in (decoy["vault"] / res["note"]).read_text()
    finally:
        lm.close()
    assert research.model_url_for({"route": "local-ollama"}, "http://127.0.0.1:1") == "http://127.0.0.1:1"
    assert research.model_url_for({"route": "alphapro-tunnel"}) == research.TUNNEL_URL
    with pytest.raises(r.ResearchRefused):
        research.model_url_for({"route": "rules-only"})
    for bad in ("http://10.0.0.5:11434", "https://127.0.0.1:11434", "http://example.org", "http://127.0.0.1:1/?x=1"):
        with pytest.raises(r.ResearchRefused):
            research.loopback_url(bad)


def test_broker_route_refuses_low_ram_or_swap_and_lmstudio_fallback_is_silent(ollama: Stub) -> None:
    from ops_core.backend import ModelSettings
    from ops_core.models import build_models

    def doc(free: float, swap: float, lm: str = "absent") -> dict[str, Any]:
        return build_models("alphapro", "2026-11-29T19:00:00Z", "up", [{"name": "qwen3:8b", "size_gb": 5.2}], lm,
                            [{"name": "qwen3:8b", "size_gb": 5.2}] if lm == "up" else [], free, 64.0, swap)

    s = ModelSettings(ollama_url=ollama.url, lmstudio_url=dead_url(), lmstudio_fallback=False)
    ok = broker.route("qwen3:8b", doc(40.0, 0.0), [], s)
    assert ok["backend"] == "ollama" and r.plan_local("alphapro", "q about heat", ok, now=NOW)["ok"]
    for free, swap in ((9.0, 0.0), (40.0, 1200.0)):  # below model + 4 GB; swap over the 300 MB guard (0.13.11)
        no = broker.route("qwen3:8b", doc(free, swap), [], s)
        assert no["backend"] == "rules-only"
        assert not r.plan_local("alphapro", "q about heat", no, now=NOW)["ok"]
    assert broker.route("qwen3:8b", doc(9.0, 0.0, "up"), [], s)["backend"] == "rules-only"  # fallback off


def test_cli_local_preview_then_confirm(ollama: Stub, decoy: dict[str, Path], tmp_path: Path,
                                        monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    cfg = tmp_path / "agent.toml"
    cfg.write_text('host = "alphapro"\n')
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("OPS_TYPED", raising=False)
    base = ["--config", str(cfg), "research", "local", "--question", "How does a heat pump work?",
            "--state", str(decoy["state"]), "--ollama-url", ollama.url, "--lmstudio-url", dead_url(),
            "--vault", str(decoy["vault"]), "--brain", str(decoy["brain"]), "--feeds", str(decoy["feeds"])]
    assert cli.main(base) == 0
    out = capsys.readouterr().out
    assert "Ollama: up (2 models)" in out and "LM Studio" not in out  # absent LM Studio stays quiet
    phrase = out.split("OPS_TYPED='")[1].split("'")[0]
    assert phrase.startswith("CONFIRM LOCAL RESEARCH ") and ollama.posts() == []
    saved = decoy["state"] / "plans" / "local.json"
    assert stat.S_IMODE(saved.stat().st_mode) == 0o600
    assert cli.main([*base, "--typed", "CONFIRM LOCAL RESEARCH 00000000"]) == 3
    assert not (decoy["vault"] / "Research").exists()
    assert cli.main([*base, "--typed", phrase]) == 0
    assert "Done: Research/research-how-does" in capsys.readouterr().out
    assert len(list((decoy["vault"] / "Research").iterdir())) == 1
    events = [e["event"] for e in r.ResearchJournal(decoy["state"] / "journal").entries()]
    assert events == ["refused", "confirm", "local-done"]


def test_sources_and_vault_resolution(decoy: dict[str, Path], tmp_path: Path) -> None:
    rows, note = research.wiki_sources("heat pump", str(decoy["brain"]))
    assert note == "Wikipedia Library: 1 hits" and rows[0]["title"] == "Heat pump" and rows[0]["id"] == 13255
    assert research.wiki_sources("x", str(tmp_path / "no-brain"))[1].endswith("not available")
    items, n = research.feed_sources("heat pump rebates", decoy["feeds"])
    assert n == "NuzeHub feeds: 1 items" and items[0]["id"] == "n1"
    assert research.feed_sources("x", None)[1] == "NuzeHub feeds: none configured"
    home = tmp_path / "h"
    assert research.resolve_vault({"SB_VAULT": str(decoy["vault"])}, home) == decoy["vault"]
    conf = tmp_path / "config.env"
    conf.write_text('export SB_VAULT="~/Notes/Brain"\n')
    assert research.resolve_vault({"SB_CONFIG": str(conf)}, home) == home / "Notes" / "Brain"
    assert research.resolve_vault({}, home) == home / "SecondBrain"


def test_planted_secrets_never_reach_a_note(decoy: dict[str, Path]) -> None:
    secret = "sk-ant-" + "P" * 40

    def post(url: str, body: bytes, headers: Any, timeout: float) -> tuple[int, bytes]:
        return 200, json.dumps({"response": f"the key is {secret}"}).encode()

    plan = r.plan_local("fake-alphapro", "heat pump basics", decision(), sources=["nuzehub"], now=NOW)
    res = research.run_local(plan, plan["phrase"], vault=decoy["vault"], model_url="http://127.0.0.1:9",
                             feeds=decoy["feeds"], post=post)
    assert secret not in (decoy["vault"] / res["note"]).read_text()
    with pytest.raises(r.ResearchRefused):
        r.plan_local("fake-alphapro", f"what is {secret}", decision(), now=NOW)


# ---- online hand-off -----------------------------------------------------------------------------------------------
def status_ok(usage: float = 30.0, cap: str = "OK") -> st.GrokbotStatus:
    return st.parse_status({"weekly_usage_pct": usage, "cap_state": cap, "reset_et": "2026-12-05T05:52:00Z",
                            "written_at": (datetime.now(UTC) - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")})


def online_plan(tmp_path: Path, wake: bool = True) -> tuple[dict[str, Any], list[Path]]:
    f = tmp_path / "brief.txt"
    f.write_text("context for the question")
    return r.plan_online("Latest heat pump rebate rules?", r.attachment_rows([f]), status_ok(), wake=wake), [f]


def test_online_request_lands_in_the_test_root_and_rings_the_stub(hook: Stub, tmp_path: Path,
                                                                   capsys: pytest.CaptureFixture[str]) -> None:
    root = tmp_path / "exchange"
    plan, files = online_plan(tmp_path)
    j = r.ResearchJournal(tmp_path / "j")
    res = research.write_request(plan, plan["phrase"], root=root, attachments=files, status=status_ok(),
                                 webhook_url=hook.url + "/hooks/research", key=lambda: KEY, journal=j,
                                 on_line=print)
    req = root / "to-bots" / "research" / plan["request"]
    doc = json.loads(req.read_text())
    assert doc["question"] == "Latest heat pump rebate rules?" and doc["attachments"] == ["brief.txt"]
    assert set(doc) == {"schema", "name", "question", "attachments", "plan_sha256", "created_at", "wake", "reply_to"}
    assert (root / "to-bots" / "research" / req.stem / "brief.txt").read_text() == "context for the question"
    assert not plan["request"][:4].isdigit() and stat.S_IMODE(req.stat().st_mode) == 0o640
    assert res["wake"] == "rang: HTTP 200 (a run started; it has not finished)"
    (path, body, headers), = hook.posts()
    assert path == "/hooks/research" and body == {"event": "research-request", "request": plan["request"]}
    assert headers["Authorization"] == f"Bearer {KEY}"  # the stub saw it; nothing else may
    printed = capsys.readouterr()
    for blob in (printed.out, printed.err, json.dumps(res), j.path.read_text(), req.read_text()):
        assert KEY not in blob
    assert research.arrival(root, plan["request"]) == "pending"
    (root / "from-bots" / "research").mkdir(parents=True)
    (root / "from-bots" / "research" / (req.stem + "-answer.md")).write_text("answer")
    assert research.arrival(root, plan["request"]) == "arrived (1 file)"
    with pytest.raises(r.ResearchRefused, match="already"):
        research.write_request(plan, plan["phrase"], root=root, attachments=files, key=lambda: KEY)


def test_missing_key_wake_off_and_errors_still_write_the_file(hook: Stub, tmp_path: Path) -> None:
    plan, files = online_plan(tmp_path)
    res = research.write_request(plan, plan["phrase"], root=tmp_path / "a", attachments=files,
                                 webhook_url=hook.url, key=lambda: None)
    assert res["wake"].startswith("skipped: no webhook key") and hook.posts() == []
    assert (tmp_path / "a" / "to-bots" / "research" / plan["request"]).is_file()
    off, files = online_plan(tmp_path, wake=False)
    res = research.write_request(off, off["phrase"], root=tmp_path / "b", attachments=files,
                                 webhook_url=hook.url, key=lambda: KEY)
    assert res["wake"] == "skipped: wake is off for this request" and hook.posts() == []
    bad = Stub("webhook", code=500)
    try:
        res = research.write_request(plan, plan["phrase"], root=tmp_path / "c", attachments=files,
                                     webhook_url=bad.url, key=lambda: KEY)
        assert res["wake"].startswith("failed: webhook answered HTTP 500") and KEY not in res["wake"]
    finally:
        bad.close()
    assert research.ring("", "x") == "skipped: no webhook configured"
    for url in ("http://example.org/hook", f"https://h.example/hook?key={KEY}", "https://u:p@h.example/x"):
        out = research.ring(url, "x", key=lambda: KEY)
        assert out.startswith("skipped:") and KEY not in out
    assert research.ring(dead_url(), "x", key=lambda: KEY).startswith("failed: the webhook did not answer")


def test_online_refusals_write_nothing(hook: Stub, tmp_path: Path) -> None:
    root = tmp_path / "x"
    plan, files = online_plan(tmp_path)
    for typed in ("", plan["phrase"].lower(), "APPROVE ONLINE RESEARCH 00000000"):
        with pytest.raises(r.ResearchRefused):
            research.write_request(plan, typed, root=root, attachments=files, webhook_url=hook.url, key=lambda: KEY)
    with pytest.raises(r.ResearchRefused, match="no new stages"):  # cap flipped between preview and execute
        research.write_request(plan, plan["phrase"], root=root, attachments=files, status=status_ok(12, "no new stages"),
                               webhook_url=hook.url, key=lambda: KEY)
    files[0].write_text("changed after the preview")
    with pytest.raises(r.ResearchRefused, match="changed"):
        research.write_request(plan, plan["phrase"], root=root, attachments=files, key=lambda: KEY)
    refused = r.plan_online("q about rebates", [], status_ok(44.0))
    with pytest.raises(r.ResearchRefused, match="refused"):
        research.write_request(refused, refused["phrase"], root=root, key=lambda: KEY)
    assert not root.exists() and hook.posts() == []


def test_keychain_key_is_read_quietly(capsys: pytest.CaptureFixture[str]) -> None:
    seen: list[list[str]] = []

    def run(argv: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        seen.append(argv)
        return subprocess.CompletedProcess(argv, 0, KEY + "\n", "")

    assert research.keychain_key("svc-test", run) == KEY
    assert seen == [["/usr/bin/security", "find-generic-password", "-s", "svc-test", "-w"]]
    assert research.keychain_key("svc", lambda a, **k: subprocess.CompletedProcess(a, 44, "", "not found")) is None
    out = capsys.readouterr()
    assert KEY not in out.out + out.err


def test_cli_online_preview_approve_with_the_stub(hook: Stub, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                 capsys: pytest.CaptureFixture[str]) -> None:
    root = tmp_path / "exchange"
    root.mkdir()
    (root / "grokbot-status.json").write_text(json.dumps(
        {"weekly_usage_pct": 30.0, "cap_state": "OK", "reset_et": "2026-12-05T05:52:00Z",
         "written_at": (datetime.now(UTC) - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")}))
    monkeypatch.delenv("OPS_TYPED", raising=False)
    monkeypatch.setattr(research, "keychain_key", lambda service="", run=None: None)  # missing key
    base = ["research", "online", "--question", "Latest heat pump rebate rules?", "--exchange-root", str(root),
            "--state", str(tmp_path / "state"), "--webhook-url", hook.url]
    assert cli.main(base) == 0
    out = capsys.readouterr().out
    assert "weekly usage 30% · cap OK" in out
    phrase = out.split("OPS_TYPED='")[1].split("'")[0]
    assert not (root / "to-bots").exists()
    assert cli.main([*base, "--typed", phrase]) == 0
    out = capsys.readouterr().out
    assert "wake: skipped: no webhook key in the Keychain" in out and hook.posts() == []
    assert len(list((root / "to-bots" / "research").glob("research-*.json"))) == 1
    (root / "grokbot-status.json").write_text(json.dumps({"weekly_usage_pct": 44.0, "cap_state": "OK",
                                                         "written_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}))
    assert cli.main([*base[:3], "Another question?", *base[4:]]) == 3
    assert "refused: usage 44%" in capsys.readouterr().err


def test_no_xai_endpoints_or_private_paths_in_the_research_code() -> None:
    import ops_core.research as core_r
    import ops_core.status as core_s
    from ops_agent import research_cli

    for mod in (research, research_cli, core_r, core_s):
        text = Path(str(mod.__file__)).read_text()
        for word in ("x.ai", "api.grok", "xai_", "XAI_API", "cookie", "/Volumes/", "Desk" + "top", ".lo" + "cal\""):
            assert word not in text, (mod.__name__, word)
