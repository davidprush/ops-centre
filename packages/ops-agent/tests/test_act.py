"""ops-agent 0.7.0 (S16.1): ``ops-agent act`` without ssh. Every refusal exits 3, is journaled (0600) and changes
nothing; operations stay inside the role's data folders and ``~/.ops-relocate``; the data stream refuses links,
unsafe names and secret-pattern files."""

from __future__ import annotations

import base64
import io
import json
import os
import stat
import tarfile
from datetime import UTC, datetime, timedelta
from importlib.resources import files
from pathlib import Path
from typing import Any

import pytest

from ops_agent.act import EXIT_REFUSED, JOURNAL, HostOps, handle, load_roles
from ops_core.actgate import ActRefused, act_argv, approval_record, envelope
from ops_core.relocate import plan_sha

NOW = datetime(2026, 11, 28, 22, 0, tzinfo=UTC)
DATA = "Library/Application Support/ops-centre/collector"


def mkplan(**over: Any) -> dict[str, Any]:
    p: dict[str, Any] = {"schema": "ops-reloc-plan/1", "role": "ops-collector", "source": "airhub",
                         "target": "alphapro", "class": "service", "ok": True}
    p.update(over)
    p["sha256"] = plan_sha(p)
    return p


@pytest.fixture
def home(tmp_path: Path) -> Path:
    h = tmp_path / "home"
    roles = h / ".config" / "ops-centre" / "roles"
    roles.mkdir(parents=True)
    (roles / "ops-collector.toml").write_text(
        files("ops_agent").joinpath("data", "roles", "ops-collector.toml").read_text(encoding="utf-8"))
    (h / DATA).mkdir(parents=True)
    (h / DATA / "fleet.json").write_text("{}")
    (h / ".ops-relocate").mkdir(mode=0o700)
    return h


def run(home: Path, ops: list[dict[str, Any]], step: int = 1, env: dict[str, str] | None = None,
        plan: dict[str, Any] | None = None, original: str | None = None, at: datetime = NOW,
        **kw: Any) -> tuple[int, str]:
    p = plan or mkplan()
    body = json.dumps(envelope(p, approval_record("move", p, at), ops)).encode()
    return handle(original if original is not None else act_argv(p["sha256"], step), body, "airhub", home,
                  env or {}, now=NOW, **kw)


def jlines(home: Path) -> list[dict[str, Any]]:
    j = home / ".ops-relocate" / JOURNAL
    return [json.loads(x) for x in j.read_text().splitlines()] if j.exists() else []


def test_a_good_request_runs_and_is_journaled_0600(home: Path) -> None:
    code, out = run(home, [{"op": "ping"}, {"op": "exists", "path": str(home / DATA / "fleet.json")}])
    assert code == 0 and json.loads(out)["results"] == ["pong", True]
    j = home / ".ops-relocate" / JOURNAL
    assert stat.S_IMODE(j.stat().st_mode) == 0o600
    rec = jlines(home)[-1]
    assert rec["status"] == "ok" and rec["side"] == "source" and rec["step"] == 1 and rec["ops"] == ["ping", "exists"]
    assert load_roles(home)["ops-collector"]["id"] == "ops-collector"


@pytest.mark.parametrize("case", ["tty", "stdin-tty", "agent", "argv", "rsync", "scp", "sftp", "shell", "id",
                                  "json", "expired", "wrong-step", "outside", "dotdot", "no-role", "pinned",
                                  "mediaserver", "botmachine", "nuzehub", "unknown-op", "not-me"])
def test_refusals_exit_3_are_journaled_and_change_nothing(home: Path, case: str) -> None:
    before = sorted(p.relative_to(home).as_posix() for p in home.rglob("*") if JOURNAL not in p.name)
    ops: list[dict[str, Any]] = [{"op": "ping"}]
    kw: dict[str, Any] = {}
    raw = {"rsync": "rsync --server -logDtpre.iLsfxC . /tmp/x", "scp": "scp -t /tmp", "sftp": "internal-sftp",
           "shell": "/bin/sh -c id", "id": "id", "argv": "ops-agent act --plan x --step 1"}
    if case == "tty":
        kw["env"] = {"SSH_TTY": "/dev/ttys009"}
    elif case == "stdin-tty":
        kw["stdin_tty"] = True
    elif case == "agent":
        kw["env"] = {"SSH_AUTH_SOCK": "/tmp/agent.sock"}
    elif case in raw:
        kw["original"] = raw[case]
    elif case == "expired":
        kw["at"] = NOW - timedelta(hours=1)
    elif case == "wrong-step":
        ops = [{"op": "rmtree", "path": str(home / ".ops-relocate" / "x")}]
    elif case == "outside":
        ops = [{"op": "read_text", "path": "/etc/hosts"}]
    elif case == "dotdot":
        ops = [{"op": "read_text", "path": str(home / DATA / ".." / ".." / "x")}]
    elif case == "no-role":
        (home / ".config" / "ops-centre" / "roles" / "ops-collector.toml").unlink()
    elif case == "pinned":
        f = home / ".config" / "ops-centre" / "roles" / "ops-collector.toml"
        f.write_text(f.read_text().replace('class = "service"', 'class = "pinned-host"'))
    elif case == "mediaserver":
        kw["plan"] = mkplan(target="mediaserver")
    elif case == "botmachine":
        kw["plan"] = mkplan(target="botmachine")
    elif case == "nuzehub":
        kw["plan"] = mkplan(role="nuzehub-server")
    elif case == "unknown-op":
        ops = [{"op": "exec", "argv": ["id"]}]
    elif case == "not-me":
        kw["plan"] = mkplan(source="airclient")
    if case == "json":
        p = mkplan()
        code, out = handle(act_argv(p["sha256"], 1), b"not json", "airhub", home, {}, now=NOW)
    else:
        code, out = run(home, ops, **kw)
    assert code == EXIT_REFUSED and "refused" in out
    assert jlines(home)[-1]["status"] == "refused"
    after = sorted(p.relative_to(home).as_posix() for p in home.rglob("*") if JOURNAL not in p.name)
    if case not in ("no-role",):
        assert after == before


def _tar(entries: list[tuple[str, bytes | None, str]]) -> str:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data, kind in entries:
            info = tarfile.TarInfo(name)
            if kind == "link":
                info.type, info.linkname = tarfile.SYMTYPE, "/etc/hosts"
                tar.addfile(info)
            else:
                info.size = len(data or b"")
                tar.addfile(info, io.BytesIO(data or b""))
    return base64.b64encode(buf.getvalue()).decode()


@pytest.mark.parametrize("entries", [
    [("ok.json", b"{}", "file"), ("evil", None, "link")],
    [("../escape.json", b"{}", "file")],
    [("/abs.json", b"{}", "file")],
    [(".env", b"X=1", "file")],
    [("deep/server.key", b"k", "file")],
    [("my-token.txt", b"t", "file")],
])
def test_the_data_stream_refuses_links_unsafe_names_and_secrets(home: Path, entries: list[Any]) -> None:
    stage = home / ".ops-relocate" / "stage" / "ops-collector"
    code, out = run(home, [{"op": "receive", "path": str(stage), "data": _tar(entries)}], step=2)
    assert code == EXIT_REFUSED and not stage.exists() and not (home / "escape.json").exists()


def test_receive_lands_only_in_relocate_and_send_refuses_secrets(home: Path) -> None:
    stage = home / ".ops-relocate" / "stage" / "ops-collector"
    code, out = run(home, [{"op": "receive", "path": str(stage), "data": _tar([("h/a.json", b"{}", "file")])}], step=2)
    assert code == 0 and (stage / "h" / "a.json").read_text() == "{}"
    code, _ = run(home, [{"op": "receive", "path": str(home / DATA / "x"), "data": _tar([("a", b"1", "file")])}],
                  step=2)
    assert code == EXIT_REFUSED  # data folders are written only through replace, never received into directly
    (home / DATA / ".env").write_text("X=1")
    code, _ = run(home, [{"op": "send", "path": str(home / DATA), "files": [".env"]}], step=2)
    assert code == EXIT_REFUSED


def test_replace_never_overwrites_and_rmtree_keeps_relocate(home: Path) -> None:
    stage = home / ".ops-relocate" / "stage"
    stage.mkdir()
    code, out = run(home, [{"op": "replace", "src": str(stage), "dst": str(home / DATA)}], step=5)
    assert code == 1 and "destination exists" in out and stage.is_dir()
    code, _ = run(home, [{"op": "rmtree", "path": str(home / ".ops-relocate")}], step=9)
    assert code == EXIT_REFUSED and (home / ".ops-relocate").is_dir()


def test_a_link_out_of_the_data_folder_is_refused(home: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.json").write_text("{}")
    os.symlink(outside, home / DATA / "hop")
    code, out = run(home, [{"op": "read_text", "path": str(home / DATA / "hop" / "secret.json")}])
    assert code == EXIT_REFUSED and "link" in out


def test_role_verbs_run_with_the_safe_path_only(home: Path) -> None:
    role = load_roles(home)["ops-collector"]
    ops = HostOps(home, role)
    assert ops._verb("stop")[:2] == ["/bin/sh", str(home / ".ops-relocate" / "bin" / "opsvc")]
    bad = dict(role, service={"stop": ["/bin/rm", "-rf", "/"]})
    with pytest.raises(ActRefused, match="not an allowed program"):
        HostOps(home, bad)._verb("stop")
