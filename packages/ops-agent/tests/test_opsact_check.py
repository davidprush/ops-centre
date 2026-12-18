"""ops-agent 0.7.0 (S16.1): ``ops-agent opsact-check`` reads SSHush 1.1.2's ``sshush-ops-act/1`` JSON (the shapes in
SSHush's ``paste-blocks/OPS-ACT-UPDATE.md`` and ``mesh/opsact.py``): no-op, preview (new line or 1.1.1 bare-name
migration), done with a change_id, refused, and a missing agent."""

from __future__ import annotations

import io
import json
from typing import Any

import pytest

from ops_agent import cli
from ops_agent.opsactcheck import EXIT_NEEDS_APPROVAL, EXIT_NO_AGENT, EXIT_OK, EXIT_REFUSED, interpret

NEW = 'restrict,command="/Users/someone/.local/bin/ops-agent act"'
GATE = 'restrict,command="/Users/someone/.local/bin/ops-agent act-gate"'
BARE = 'restrict,command="ops-agent act-gate"'


def doc(**kw: Any) -> str:
    d: dict[str, Any] = {"schema": "sshush-ops-act/1", "target": "alphapro", "current": GATE, "new": NEW,
                         "agent_present": True}
    d.update(kw)
    return json.dumps(d) + "\n"


def test_noop_is_already_applied() -> None:
    code, line = interpret(doc(current=NEW, status="done", noop=True), "alphapro")
    assert code == EXIT_OK and "no-op" in line and "/Users/someone/.local/bin/ops-agent act" in line


def test_preview_new_line_and_bare_name_migration_need_the_phrase() -> None:
    phrase = "APPROVE OPS-ACT alphapro 0123456789abcdef"
    code, line = interpret(doc(status="preview", phrase=phrase), "alphapro")
    assert code == EXIT_NEEDS_APPROVAL and "new ops-act line" in line
    assert line.endswith(f'sshush mesh ops-act --to alphapro --command act --confirm "{phrase}"')
    code, line = interpret(doc(current=BARE, status="preview", phrase=phrase), "alphapro")
    assert code == EXIT_NEEDS_APPROVAL and "migration of the 1.1.1 bare-name line" in line
    # migration of a same-mode bare line is a preview, never a noop
    code, _ = interpret(doc(current='restrict,command="ops-agent act"', status="preview", phrase=phrase), "alphapro")
    assert code == EXIT_NEEDS_APPROVAL


def test_done_with_change_id_prints_the_undo() -> None:
    code, line = interpret(doc(status="done", change_id="chg_0a1b2c3d"), "alphapro")
    assert code == EXIT_OK and line.endswith("Undo: sshush undo apply chg_0a1b2c3d")


@pytest.mark.parametrize("text", [
    "", "not json", json.dumps({"schema": "x"}), doc(status="refused"), doc(target="airhub", status="done", noop=True),
    doc(status="preview", phrase="APPROVE OPS-ACT airhub 0123456789abcdef"),
    doc(status="preview", phrase="APPROVE OPS-ACT alphapro 0123"), doc(status="done"),
    doc(status="done", change_id="x; rm -rf /"), doc(new=BARE, status="done", noop=True),
    doc(new=GATE, status="done", noop=True), doc(status="weird"),
])
def test_anything_else_stops(text: str) -> None:
    assert interpret(text, "alphapro")[0] == EXIT_REFUSED


def test_missing_agent_stops_before_approval() -> None:
    phrase = "APPROVE OPS-ACT alphapro 0123456789abcdef"
    code, line = interpret(doc(status="preview", phrase=phrase, agent_present=False), "alphapro")
    assert code == EXIT_NO_AGENT and "~/.local/bin/ops-agent" in line


def test_cli_reads_stdin(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(doc(current=NEW, status="done", noop=True)))
    assert cli.main(["opsact-check", "--mac", "alphapro"]) == 0
    assert capsys.readouterr().out.startswith("OK: alphapro already runs")
    with pytest.raises(SystemExit):
        cli.main(["opsact-check", "--mac", "botmachine"])
