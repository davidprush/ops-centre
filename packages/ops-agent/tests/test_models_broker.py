"""ops-agent 0.2.0 model broker (S12): loopback inventory against fake Ollama / LM Studio servers, routing, swap
safety, explicit unload (``keep_alive: 0``), typed-approval pulls, the restricted ``ops-models`` tunnel (refusals, idle
teardown, a real scratch sshd on 127.0.0.1 with ``permitopen``), planted secrets and modularity in a fresh HOME.
Nothing here contacts another machine."""

from __future__ import annotations

import getpass
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from ops_agent import broker, cli
from ops_agent import models as client
from ops_agent.config import AgentConfig
from ops_agent.tunnel import TunnelManager, TunnelRefused, TunnelSpec, authorized_keys_line, ssh_argv
from ops_core.backend import ModelSettings

M, BIG = "qwen3:8b", "llama3.3:70b"
GB = 1_000_000_000
SECRET = "s" + "k-" + "Zq7Lm2Vt" * 3


class Fake:
    """A fake model server on 127.0.0.1 (Ollama or LM Studio shape) that records every request."""

    def __init__(self, kind: str, port: int = 0, tags: list[dict[str, Any]] | None = None,
                 loaded: list[str] | None = None) -> None:
        self.kind, self.seen = kind, []  # type: ignore[var-annotated]
        self.tags = tags if tags is not None else [{"name": M, "size": int(5.2 * GB)},
                                                   {"name": "llama3.2:3b", "size": 2 * GB}]
        self.loaded = loaded if loaded is not None else [M]
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a: Any) -> None:
                pass

            def _json(self, obj: Any) -> None:
                body = json.dumps(obj).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:  # noqa: N802
                fake.seen.append(("GET", self.path, None))
                if fake.kind == "ollama" and self.path == "/api/tags":
                    self._json({"models": fake.tags})
                elif fake.kind == "ollama" and self.path == "/api/ps":
                    self._json({"models": [{"name": n, "model": n} for n in fake.loaded]})
                elif fake.kind == "lmstudio" and self.path == "/v1/models":
                    self._json({"data": [{"id": M}]})
                else:
                    self.send_error(404)

            def do_POST(self) -> None:  # noqa: N802
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n) or b"null")
                fake.seen.append(("POST", self.path, body))
                self._json({"done": True, "status": "success"})

        self.srv = ThreadingHTTPServer(("127.0.0.1", port), H)
        self.port = int(self.srv.server_address[1])
        self.url = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def close(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()


@pytest.fixture(autouse=True)
def steady_ram(monkeypatch: pytest.MonkeyPatch) -> None:
    """This Mac's RAM and swap are fixed for the routing tests (48 GB free of 64, swap 0) so results never depend
    on what BotMachine happens to be running."""
    from ops_agent import probes

    monkeypatch.setattr(probes, "ram_mb", lambda: (16384.0, 65536.0))
    monkeypatch.setattr(probes, "swap_used_mb", lambda: 0.0)


@pytest.fixture
def ollama() -> Iterator[Fake]:
    f = Fake("ollama")
    yield f
    f.close()


@pytest.fixture
def lmstudio() -> Iterator[Fake]:
    f = Fake("lmstudio")
    yield f
    f.close()


def dead_url() -> str:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return f"http://127.0.0.1:{s.getsockname()[1]}"


def settings(ollama_url: str, lm_url: str | None = None, fallback: bool = True, guard: float = 0.0) -> ModelSettings:
    return ModelSettings(lmstudio_fallback=fallback, ollama_url=ollama_url, lmstudio_url=lm_url or dead_url(),
                         swap_guard_mb=guard)


def doc(host: str, free: float = 40.0, swap: float = 0.0, ollama: str = "up", models: Any = ((M, 5.2),),
        lm: str = "absent") -> dict[str, Any]:
    from ops_core.models import build_models

    return build_models(host, "2026-11-27T20:15:00Z", ollama, [{"name": n, "size_gb": s} for n, s in models], lm,
                        [{"name": M, "size_gb": 5.2}] if lm == "up" else [], free, 64.0, swap)


# ---- inventory (loopback only) -------------------------------------------------------------------------------------
def test_inventory_reads_tags_and_ps(ollama: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client.shutil, "which", lambda *_: None)
    d = broker.inventory(AgentConfig(host="botmachine"), settings(ollama.url))
    assert d["schema"] == "ops-models/1" and d["ollama"]["state"] == "up"
    assert d["ollama"]["models"] == [{"name": M, "size_gb": 5.2, "loaded": True},
                                     {"name": "llama3.2:3b", "size_gb": 2.0, "loaded": False}]
    assert {p for _, p, _ in ollama.seen} == {"/api/tags", "/api/ps"}
    assert d["ram"]["total_gb"] and d["swap_used_mb"] is not None


def test_lmstudio_absent_is_quiet(ollama: Fake, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
                                  caplog: pytest.LogCaptureFixture) -> None:
    monkeypatch.setattr(client.shutil, "which", lambda *_: None)
    monkeypatch.setattr(client, "Path", lambda *_: Path("/nonexistent-lm-studio"))
    d = broker.inventory(AgentConfig(host="botmachine"), settings(ollama.url))
    assert d["lmstudio"] == {"state": "absent", "models": []}
    out = capsys.readouterr()
    assert out.err == "" and not caplog.records
    assert "\u2014" in cli._models_summary(d) and "error" not in cli._models_summary(d).lower()


def test_lmstudio_up_and_disabled(lmstudio: Fake) -> None:
    assert client.lmstudio_inventory(lmstudio.url) == ("up", [{"name": M, "size_gb": None}])
    assert client.lmstudio_inventory(lmstudio.url, enabled=False) == ("disabled", [])


def test_ollama_down_and_non_loopback_refused() -> None:
    assert client.ollama_inventory(dead_url()) == ("down", [])
    for bad in ("http://192.0.2.10:11434", "http://0.0.0.0:11434", "https://127.0.0.1:11434",
                "http://u:p@127.0.0.1:11434"):
        with pytest.raises(client.NotLoopback):
            client.request(bad, "GET", "/api/tags")


# ---- routing: the five §13 item 7 cases through the agent ---------------------------------------------------------
def test_route_case1_ollama_up_lmstudio_absent(ollama: Fake) -> None:
    s = settings(ollama.url)
    r = broker.route(M, broker.inventory(AgentConfig(host="airhub"), s), [doc("alphapro")], s)
    assert (r["backend"], r["route"], r["label"], r["warnings"]) == ("ollama", "local-ollama", "Local Ollama", ())


def test_route_case2_lmstudio_fallback_on_and_off(lmstudio: Fake) -> None:
    on = settings(dead_url(), lmstudio.url, fallback=True)
    local = broker.inventory(AgentConfig(host="airhub"), on)
    assert local["ollama"]["state"] == "down" and local["lmstudio"]["state"] == "up"
    local["lmstudio"]["models"][0]["size_gb"] = 5.2  # LM Studio does not report sizes; the card's plan supplies them
    assert broker.route(M, local, [], on)["route"] == "lmstudio-local"
    off = settings(dead_url(), lmstudio.url, fallback=False)
    assert broker.route(M, local, [], off)["route"] == "rules-only"


def test_route_case3_alphapro_for_heavy_model() -> None:
    fleet = [doc("airclient", 60, models=((BIG, 42.0),)), doc("alphapro", 96, models=((BIG, 42.0),))]
    r = broker.route(BIG, doc("airhub", 20), fleet, ModelSettings())
    assert (r["host"], r["route"], r["target_port"], r["label"]) == ("alphapro", "alphapro-tunnel", 11434,
                                                                      "AlphaPro via tunnel")


def test_route_case4_both_down_rules_only() -> None:
    s = settings(dead_url(), dead_url())
    r = broker.route(M, broker.inventory(AgentConfig(host="airhub"), s), [doc("alphapro", ollama="down", models=())], s)
    assert (r["backend"], r["route"], r["label"]) == ("rules-only", "rules-only", "Rules-only")


def test_route_case5_tunnel_restricted_to_model_ports() -> None:
    for port in (22, 80, 443, 8090, 5900, 11435, 0):
        with pytest.raises(TunnelRefused):
            TunnelSpec("host-b.example.test", port)
    for bind in ("0.0.0.0", "::", "192.0.2.10", "host-b.example.test", ""):
        with pytest.raises(TunnelRefused):
            TunnelSpec("host-b.example.test", 11434, 11501, bind)
    for host in ("a b", "x;id", "-oProxyCommand=id", "Host", ""):
        with pytest.raises(TunnelRefused):
            TunnelSpec(host)
    assert TunnelSpec("host-b.example.test", 1234, 11502, "::1").bind == "::1"
    argv = ssh_argv(TunnelSpec("host-b.example.test"), 11501, "/k/ops-models")
    for want in ("-N", "BatchMode=yes", "ConnectTimeout=3", "ExitOnForwardFailure=yes", "IdentitiesOnly=yes"):
        assert want in argv
    assert argv[argv.index("-L") + 1] == "127.0.0.1:11501:127.0.0.1:11434" and argv[0] == "/usr/bin/ssh"
    assert "0.0.0.0" not in " ".join(argv)


def test_authorized_keys_line_is_restricted() -> None:
    line = authorized_keys_line("ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExample ops-models")
    assert line.startswith('restrict,port-forwarding,permitopen="127.0.0.1:11434",permitopen="127.0.0.1:1234",')
    assert 'command="/usr/bin/false"' in line and "pty" not in line
    with pytest.raises(TunnelRefused):
        authorized_keys_line("ssh-rsa AAAA x\nssh-ed25519 AAAA")


# ---- swap safety, unload, pull ---------------------------------------------------------------------------------------
def test_oversize_pull_refused_and_swap_guard() -> None:
    plan = broker.pull_plan(BIG, 42.0, doc("airclient", free=12.0), ModelSettings())
    assert plan["status"] == "refused" and plan["approval"] is None
    assert plan["check"]["reason"] == "refused, free RAM 12 GB < model 42 GB + 4 GB"
    swap = broker.pull_plan(M, 5.2, doc("airclient", free=60.0, swap=3000.0), ModelSettings())
    assert swap["status"] == "refused" and "swap 3000 MB over guard 300 MB" in swap["check"]["reason"]
    at = broker.pull_plan(M, 5.2, doc("airclient", free=60.0, swap=300.0), ModelSettings())  # 0.13.11: at the guard
    assert at["status"] == "ready for typed approval"
    ok = broker.pull_plan(M, 5.2, doc("airclient", free=60.0), ModelSettings())
    assert ok["status"] == "ready for typed approval" and ok["approval"] == f"pull {M} on airclient"


def test_pull_needs_exact_phrase_and_passing_check(ollama: Fake) -> None:
    good = {"ok": True, "reason": "fits"}
    assert client.pull(ollama.url, M, "botmachine", "yes", good)["status"] == "refused"
    assert client.pull(ollama.url, BIG, "botmachine", f"pull {BIG} on botmachine",
                       {"ok": False, "reason": "refused, free RAM"})["status"] == "refused"
    assert not [s for s in ollama.seen if s[0] == "POST"]
    res = client.pull(ollama.url, M, "botmachine", f"pull {M} on botmachine", good)
    assert res["status"] == "pulled" and ollama.seen[-1] == ("POST", "/api/pull", {"model": M, "stream": False})


def test_unload_sets_keep_alive_zero(ollama: Fake) -> None:
    res = client.unload(ollama.url, M)
    assert res["status"] == "unloaded" and res["request"] == {"model": M, "keep_alive": 0}
    assert ollama.seen[-1] == ("POST", "/api/generate", {"model": M, "keep_alive": 0})
    assert client.unload(dead_url(), M)["status"] == "not answering"


# ---- idle teardown (fake ssh process, injectable clock) ---------------------------------------------------------------
def test_idle_tunnel_closes_after_timeout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A stand-in for ssh that listens on the requested loopback port; the manager must stop it once idle."""
    fake_ssh = tmp_path / "ssh"
    fake_ssh.write_text("#!" + sys.executable + "\nimport socket, sys, time\nspec = sys.argv[sys.argv.index('-L') + 1]\n"
                        "b, p = spec.split(':')[:2]\ns = socket.socket(); s.bind((b, int(p))); s.listen(1)\n"
                        "time.sleep(120)\n")
    fake_ssh.chmod(0o700)
    monkeypatch.setattr("ops_agent.tunnel.SSH", str(fake_ssh))
    now = [1000.0]
    mgr = TunnelManager(key="/nonexistent/ops-models", idle_timeout_s=600, clock=lambda: now[0])
    t = mgr.open(TunnelSpec("host-b.example.test"))
    assert t.alive() and t.url.startswith("http://127.0.0.1:")
    assert mgr.open(TunnelSpec("host-b.example.test")) is t  # re-used, not a second ssh
    now[0] += 599
    assert mgr.reap() == [] and t.alive()
    mgr.touch(t)
    now[0] += 600
    closed = mgr.reap()
    assert closed == [t] and not t.alive() and t.closed_reason.startswith("idle") and mgr.tunnels == {}
    with socket.socket() as s:
        assert s.connect_ex(("127.0.0.1", t.local_port)) != 0  # port released
    mgr.close_all()


# ---- real scratch sshd on 127.0.0.1 with the ops-models key ------------------------------------------------------------
@pytest.fixture(scope="module")
def models_sshd(tmp_path_factory: pytest.TempPathFactory) -> Iterator[dict[str, Any]]:
    if not Path("/usr/sbin/sshd").exists():
        pytest.skip("needs /usr/sbin/sshd")
    root = tmp_path_factory.mktemp("models-sshd")
    os.chmod(root, 0o700)
    keys = root / "keys"
    keys.mkdir(mode=0o700)
    for name in ("host", "ops-models"):
        subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", f"s12-fake-{name}", "-f",
                        str(keys / name)], check=True)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    me = getpass.getuser()
    (root / "authorized_keys").write_text(authorized_keys_line((keys / "ops-models.pub").read_text()) + "\n")
    (root / "sshd.conf").write_text("\n".join([
        "ListenAddress 127.0.0.1", f"Port {port}", f"HostKey {keys / 'host'}",
        f"AuthorizedKeysFile {root / 'authorized_keys'}", f"PidFile {root / 'sshd.pid'}", "UsePAM no",
        "StrictModes no", "PasswordAuthentication no", "KbdInteractiveAuthentication no", "PubkeyAuthentication yes",
        f"AllowUsers {me}", "AllowTcpForwarding local", "PermitOpen any", "GatewayPorts no", "PermitTunnel no",
        "X11Forwarding no", "AllowAgentForwarding no", "LogLevel VERBOSE", ""]))
    hostpub = (keys / "host.pub").read_text().split()
    (root / "known_hosts").write_text(f"[127.0.0.1]:{port} {hostpub[0]} {hostpub[1]}\n")
    (root / "ssh_config").write_text("\n".join([
        "Host host-b.example.test", "  HostName 127.0.0.1", f"  Port {port}", f"  User {me}",
        f"  UserKnownHostsFile {root / 'known_hosts'}", "  StrictHostKeyChecking yes", "  CheckHostIP no", ""]))
    subprocess.run(["/usr/sbin/sshd", "-f", str(root / "sshd.conf"), "-E", str(root / "sshd.log")], check=True)
    deadline = time.time() + 5
    while time.time() < deadline:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                break
        time.sleep(0.05)
    yield {"root": root, "port": port, "key": str(keys / "ops-models"), "config": str(root / "ssh_config")}
    try:
        os.kill(int((root / "sshd.pid").read_text().strip()), 15)
    except (OSError, ValueError):
        pass
    subprocess.run(["/usr/bin/pkill", "-f", str(root)], capture_output=True, check=False)
    time.sleep(0.3)
    shutil.rmtree(root, ignore_errors=True)


def _ssh(fx: dict[str, Any], *args: str, timeout: float = 10) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["/usr/bin/ssh", "-F", fx["config"], "-i", fx["key"], "-o", "BatchMode=yes", "-o",
                           "IdentitiesOnly=yes", *args], capture_output=True, text=True, timeout=timeout, check=False)


def _port_free(port: int) -> bool:
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def test_permitopen_allows_model_port_through_tunnel(models_sshd: dict[str, Any]) -> None:
    if not _port_free(11434):
        pytest.skip("127.0.0.1:11434 is in use on this Mac; the round trip needs the fake Ollama there")
    fake = Fake("ollama", 11434)
    mgr = TunnelManager(key=models_sshd["key"], ssh_config=models_sshd["config"], idle_timeout_s=600)
    try:
        t = mgr.open(TunnelSpec("host-b.example.test", 11434))
        assert client.ollama_inventory(t.url)[0] == "up"
        assert client.unload(t.url, M)["status"] == "unloaded"
        assert ("POST", "/api/generate", {"model": M, "keep_alive": 0}) in fake.seen
    finally:
        mgr.close_all()
        fake.close()


def test_permitopen_refuses_other_ports_and_shells(models_sshd: dict[str, Any]) -> None:
    other = Fake("ollama")  # a server on a non-model port: the ops-models key must never reach it
    try:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            lport = s.getsockname()[1]
        proc = subprocess.Popen(["/usr/bin/ssh", "-F", models_sshd["config"], "-i", models_sshd["key"], "-o",
                                 "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-N", "-L",
                                 f"127.0.0.1:{lport}:127.0.0.1:{other.port}", "host-b.example.test"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.time() + 5
            while time.time() < deadline and _port_free(lport):
                time.sleep(0.05)
            with pytest.raises(OSError):
                urllib.request.urlopen(f"http://127.0.0.1:{lport}/api/tags", timeout=3).read()
        finally:
            proc.terminate()
            err = proc.communicate(timeout=5)[1]
        assert "prohibited" in err.lower() and other.seen == []
        sshd_port = _ssh(models_sshd, "-W", f"127.0.0.1:{models_sshd['port']}", "host-b.example.test")
        assert sshd_port.returncode != 0 and "SSH-2.0" not in sshd_port.stdout
        shell = _ssh(models_sshd, "host-b.example.test", "id")
        assert "uid=" not in shell.stdout and shell.returncode != 0
        pty = _ssh(models_sshd, "-tt", "host-b.example.test")
        assert "uid=" not in pty.stdout
    finally:
        other.close()


# ---- planted secrets and modularity -----------------------------------------------------------------------------------
def test_planted_secret_never_reaches_inventory_or_route() -> None:
    leaky = Fake("ollama", tags=[{"name": M, "size": 5 * GB}, {"name": "leak-" + SECRET, "size": GB},
                                 {"name": "x; " + SECRET, "size": GB}], loaded=[SECRET])
    try:
        s = settings(leaky.url)
        inv = broker.inventory(AgentConfig(host="botmachine"), s)
        text = json.dumps(inv) + json.dumps(broker.route(SECRET, inv, [], s))
    finally:
        leaky.close()
    assert [m["name"] for m in inv["ollama"]["models"]] == [M]
    assert "Zq7Lm2VtZq7Lm2Vt" not in json.dumps(inv)
    assert text.count("Zq7Lm2VtZq7Lm2Vt") == text.count(SECRET)  # only the caller's own requested name, echoed


def test_modularity_fresh_home_no_collector(tmp_path: Path, agent_bin: str) -> None:
    home = tmp_path / "fresh-home"
    home.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("OPS_")}
    env.update(HOME=str(home), OPS_AGENT_CACHE_DIR=str(tmp_path / "cache"))
    r = subprocess.run([agent_bin, "models", "route", "--model", M], capture_output=True, text=True, env=env,
                       timeout=30, check=False)
    assert r.returncode == 0 and r.stderr == "", r.stderr
    d = json.loads(r.stdout)
    assert d["backend"] in ("ollama", "lmstudio", "rules-only") and d["warnings"] == []
    probe = ("from ops_core import pick_backend, HostInventory, Backend; "
             "print(pick_backend('qwen3:8b').backend, pick_backend('qwen3:8b', local=HostInventory('airhub', "
             "Backend('answering', {'qwen3:8b': 5.2}), ram_free_gb=32.0)).route)")
    r2 = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, env=env, timeout=30,
                        check=False, cwd=home)
    assert r2.returncode == 0 and r2.stdout.split() == ["rules-only", "local-ollama"] and r2.stderr == ""
    assert not (home / "Library").exists() and not (home / ".config").exists()


def test_cli_models_json_and_plans(capsys: pytest.CaptureFixture[str], tmp_path: Path,
                                   monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    assert cli.main(["models", "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["schema"] == "ops-models/1" and d["lmstudio"]["state"] in ("absent", "down", "up", "disabled")
    assert cli.main(["models", "tunnel-plan", "--host", "host-b.example.test", "--target-port", "22"]) == 3
    assert "refused" in capsys.readouterr().err
    assert cli.main(["models", "tunnel-plan", "--host", "host-b.example.test", "--bind", "0.0.0.0"]) == 3
    capsys.readouterr()
    assert cli.main(["models", "tunnel-plan", "--host", "host-b.example.test"]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert "127.0.0.1:11501:127.0.0.1:11434" in plan["argv"] and plan["idle_close_s"] == 600
    assert cli.main(["models", "pull", "--model", BIG, "--size-gb", "4000"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "refused"
    assert cli.main(["models", "unload", "--model", M, "--url", "http://192.0.2.10:11434"]) == 3
