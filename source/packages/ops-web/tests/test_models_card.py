"""ops-web 0.2.0 Models card (S12, Spec 2.1 §6.10): matrix, loaded state, RAM headroom, swap, routes per app, muted
dash for an absent LM Studio, plan-only actions (Use on this Mac / Pull model / Unload), oversize and swap refusals,
planted secrets, budgets and the read-only guarantees with the card present."""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from webhelpers import TOOLS, Client, fragments, secret_values, start

if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
import modelsfixtures  # noqa: E402

WHITE = re.compile(r"#fff(?:fff)?\b|(?<![\w-])white(?![\w-])|rgb\(\s*255\s*,\s*255\s*,\s*255", re.I)


def write_models(state: Path, variant: str = "demo") -> None:
    (state / "models.json").write_text(json.dumps(modelsfixtures.fleet_models(variant)), encoding="utf-8")


@pytest.fixture
def mclient(fleet: tuple[Path, Path]) -> Iterator[Client]:
    write_models(fleet[0])
    srv, c = start(*fleet)
    yield c
    srv.shutdown()
    srv.server_close()


def section(html: str) -> str:
    m = re.search(r'<section class="?models"? id="?models"?.*?</section>', html, re.S)  # S19: compacted markup
    assert m
    return m.group(0)


def test_matrix_machines_models_and_loaded_state(mclient: Client) -> None:
    s = section(mclient.get("/"))
    heads = re.findall(r'<th[^>]*><b>([^<]+)</b>', s)
    assert heads == ["AirHub", "AlphaPro", "AirClient"]  # MediaServer is observe-only, not a model host
    assert "No column: BotMachine (no model server answering, no model on disk)." in s  # 0.14.0: no dash column
    rows = re.findall(r'<tr><th>([^<]+)<i>([^<]+)</i>', s)
    assert ("qwen3:8b", "5.2 GB") in rows and ("qwen3:30b", "18.6 GB") in rows and ("llama3.3:70b", "42.5 GB") in rows
    assert s.count('class="st ok">loaded<') == 2 and 'class="st accent">ready<' in s
    assert "14.5 GB free of 24" in s and 'class="hb ' in s and "swap 0 MB" in s and "Ollama down" not in s  # 0.14.0
    v = json.loads(mclient.get("/api/state"))["models"]
    assert v["status"] == "live" and v["this_mac"] == "AirHub" and v["fallback"] == "on"


def test_lmstudio_absent_is_a_muted_dash_never_a_warning(mclient: Client) -> None:
    s = section(mclient.get("/"))
    lm = re.findall(r'<i class="?([a-z]+)"? title="LM Studio">LM Studio ([^<]+)</i>', s)
    assert lm == [("muted", "\u2014"), ("ok", "up"), ("muted", "\u2014")]  # 0.14.0: no BotMachine column
    assert not re.search(r'LM Studio[^<]*(error|warn|missing|not found)', s, re.I)
    assert 'class=warn title="LM Studio"' not in s and 'class=down title="LM Studio"' not in s


def test_active_route_per_app(mclient: Client) -> None:
    routes = {r["app"]: (r["label"], r["tone"]) for r in json.loads(mclient.get("/api/state"))["models"]["routes"]}
    assert routes == {"nuzehub": ("Local Ollama", "ok"), "second-brain": ("AlphaPro via tunnel", "accent"),
                      "nuzehub-tui": ("LM Studio fallback (AlphaPro)", "muted"),
                      "batch-summaries": ("Rules-only", "muted")}


def test_action_links_are_plain_get_plans(mclient: Client) -> None:
    s = section(mclient.get("/"))
    labels = set(re.findall(r'<a class=ma href="\?[^"]*plan=(use|pull|unload)[^"]*"(?: title="[^"]*")?>([^<]+)</a>', s))
    assert labels == {("use", "Use on AirHub"), ("pull", "Pull model"), ("unload", "Unload")}  # 0.14.0
    for bad in ("<form", "<button", "<input", "method=", "onclick"):
        assert bad not in s


def test_pull_oversize_refused_cleanly(mclient: Client) -> None:
    html = mclient.get("/?plan=pull&m=llama3.3:70b&h=airclient")
    p = re.search(r'<div class="plan ([a-z]+)" role=status data-plan=pull>(.*?)</div>', html, re.S)
    assert p and p.group(1) == "refused"
    body = p.group(2)
    assert "Download size 42.5 GB" in body and "Free RAM 9.5 GB" in body and "needs 46.5 GB" in body
    assert "Refused: free RAM 9.5 GB &lt; model 42.5 GB + 4 GB. Nothing is downloaded." in body
    assert "<code>" not in body and "--approve" not in body
    assert mclient.get("/models/plan?plan=pull&m=llama3.3:70b&h=airclient") == html


def test_pull_ok_shows_size_check_and_typed_phrase(mclient: Client) -> None:
    html = mclient.get("/?plan=pull&m=gemma3:12b&h=airhub")
    p = re.search(r'<div class="plan ok" role=status data-plan=pull>(.*?)</div>', html, re.S)
    assert p and "Download size 8.1 GB" in p.group(1) and "needs 12.1 GB" in p.group(1)
    assert "type exactly: pull gemma3:12b on airhub" in p.group(1)
    assert "ops-agent models pull --model gemma3:12b --size-gb 8.1 --approve &quot;pull gemma3:12b on airhub&quot;" in p.group(1)


def test_pull_swap_at_the_300_mb_guard_is_allowed(fleet: tuple[Path, Path]) -> None:
    write_models(fleet[0], "swap")
    srv, c = start(*fleet)
    try:
        html = c.get("/?plan=pull&m=gemma3:12b&h=airclient")
    finally:
        srv.shutdown()
        srv.server_close()
    # 0.13.11: the guard is 300 MB (it was 0 MB, which refused every Pull on a Mac with any swap)
    # AirClient has 9.5 GB free for a 12.1 GB need, so the plan is refused for RAM, never for its 300 MB swap
    assert "swap 300 MB \u00b7 model load guard 300 MB" in html and "Refused: swap" not in html
    assert "swap 300 MB" in section(html) and "over guard" not in section(html)  # 0.14.0: amber from 1 GB  # 0.13.1: card flags from 1 GB


def test_unload_plan_is_keep_alive_zero(mclient: Client) -> None:
    html = mclient.get("/?plan=unload&m=qwen3:30b&h=alphapro")
    assert 'data-plan=unload' in html and "Loaded: yes" in html
    assert "POST /api/generate {&quot;model&quot;: &quot;qwen3:30b&quot;, &quot;keep_alive&quot;: 0}" in html
    assert "ops-agent models unload --model qwen3:30b" in html


def test_use_on_this_mac_is_a_loopback_dry_run(mclient: Client) -> None:
    html = mclient.get("/?plan=use&m=qwen3:30b&h=alphapro")
    p = re.search(r'data-plan=use>(.*?)</div>', html, re.S)
    assert p and "Tunnel 127.0.0.1:11501 \u2192 AlphaPro 127.0.0.1:11434" in p.group(1)
    assert "Dry run: this page opens nothing" in p.group(1) and "closes after 10 min idle" in p.group(1)
    assert "0.0.0.0" not in html.replace("never binds 0.0.0.0", "")


@pytest.mark.parametrize("q", ["?plan=pull&m=nope:1b&h=airhub", "?plan=use&m=qwen3:8b&h=mediaserver",
                               "?plan=rm&m=qwen3:8b&h=airhub", "?plan=pull&m=%3Cscript%3E&h=airhub"])
def test_unknown_plans_are_calm(mclient: Client, q: str) -> None:
    html = mclient.get("/" + q)
    assert "<script>" not in html and "Traceback" not in html
    v = json.loads(mclient.get("/api/state" + q))["models"]["plan"]
    assert v is None or v["title"] == "Unknown model or Mac"


def test_mutating_verbs_refused_on_plan_route(mclient: Client) -> None:
    for method in ("POST", "PUT", "DELETE", "PATCH"):
        status, headers, _ = mclient.req(method, "/models/plan?plan=pull&m=gemma3:12b&h=airhub", body=b"{}")
        assert status == 405 and headers["allow"] == "GET, HEAD"


def test_no_inventory_and_offline_are_calm(client: Client, offline_client: Client) -> None:
    for c in (client, offline_client):
        s = section(c.get("/"))
        assert "No model inventory yet" in s and "warn" not in s and "down" not in s


def test_planted_secrets_never_reach_models_card(fleet: tuple[Path, Path]) -> None:
    vals = secret_values()
    d = modelsfixtures.fleet_models()
    d["hosts"][0]["ollama"]["models"].append({"name": vals["api-key"], "size_gb": 1.0, "loaded": True})
    d["routes"].append({"app": vals["token"], "model": vals["password"], "from": "airhub"})
    d["catalog"].append({"name": vals["key-url"], "size_gb": 1.0})
    d["note"] = vals["private-key"]
    (fleet[0] / "models.json").write_text(json.dumps(d), encoding="utf-8")
    srv, c = start(*fleet)
    try:
        out = "".join(c.get(p) for p in ("/", "/partial", "/api/state", "/?plan=pull&m=qwen3:8b&h=airclient"))
    finally:
        srv.shutdown()
        srv.server_close()
    for frag in fragments(vals):
        assert frag not in out, frag


def test_zero_white_both_themes_with_plan(mclient: Client) -> None:
    for q in ("/", "/?theme=github-dark", "/?plan=pull&m=llama3.3:70b&h=airclient",
              "/?theme=github-dark&plan=use&m=qwen3:30b&h=alphapro", "/static/ops.css"):
        assert not WHITE.search(mclient.get(q)), q


def test_busy_models_refresh_under_30kb(fleet: tuple[Path, Path]) -> None:
    from test_budgets import REFRESH_LIMIT, busy

    busy(fleet[0])
    write_models(fleet[0], "busy")
    srv, c = start(*fleet)
    try:
        sizes = {p: len(c.req("GET", p)[2]) for p in ("/partial", "/partial?plan=unload&m=model-0:3b&h=airhub",
                                                      "/api/state")}
    finally:
        srv.shutdown()
        srv.server_close()
    for p, n in sizes.items():
        assert n < REFRESH_LIMIT, (p, n)
    print(f"busy refresh payload bytes with Models card: {sizes}")
