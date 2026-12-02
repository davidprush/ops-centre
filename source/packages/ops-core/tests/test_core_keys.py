"""ops-core 0.6.0 (S16): ``sshush-keys/1`` validation and scrubbing, the Keys-card handoff records, the 0600 journal,
the real-state refusal, the routine ``keys.json`` write and the declared test extras."""

from __future__ import annotations

import copy
import json
import stat
import sys
from datetime import UTC, datetime
from importlib.metadata import requires
from pathlib import Path
from typing import Any

import pytest

import ops_core
from ops_core.keys import (
    DISABLED_KEY_ACTIONS,
    FIELDS,
    INVALID,
    KEY_ACTIONS,
    HandoffJournal,
    KeysRefused,
    build_handoff,
    check_typed,
    handoff_argv,
    load_cached,
    parse_keys_output,
    parse_phrase,
    preview_lines,
    refuse_real_state,
    validate_keys,
)
from ops_core.relocate import ROUTINE_WRITE_PATTERNS, is_routine_path

TOOLS = Path(__file__).resolve().parents[3] / "tools"
sys.path.insert(0, str(TOOLS))
import stubsshush  # noqa: E402

NOW = datetime(2026, 11, 28, 15, 0, tzinfo=UTC)


def doc(keys: list[dict[str, Any]] | None = None, **extra: Any) -> dict[str, Any]:
    d: dict[str, Any] = {"schema": "sshush-keys/1", "app": "sshush", "version": "1.1.0",
                         "checked_at": "2026-11-28T15:00:00Z",
                         "keys": stubsshush.fixture_keys() if keys is None else keys}
    d.update(extra)
    return d


def planted() -> dict[str, str]:
    return {"private-key": "-----BEGIN OPENSSH " + "PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjEAAAAA\n-----END OPENSSH "
                           + "PRIVATE KEY-----",
            "api-key": "sk-" + "proj-" + "Q7wE9rT1yU3iO5pA7sD9",
            "key-url": "https://feeds.example.test/v1?" + "key=" + "Zq7Lm2Vt" * 3,
            "token": "gh" + "p_" + "A1b2C3d4E5f6G7h8I9j0" * 2}


def test_version_and_exports() -> None:
    assert ops_core.__version__ == "0.11.0"
    assert ops_core.validate_keys is validate_keys and ops_core.HandoffJournal is HandoffJournal


def test_fixture_validates_field_for_field_without_n_keys() -> None:
    src = doc()
    assert "n_keys" not in src  # SSHush 1.1.0 does not emit it
    out = validate_keys(src, NOW)
    assert out["state"] == "ok" and out["n_keys"] == len(src["keys"]) == 7 and out["n_keys_reported"] is False
    for got, want in zip(out["keys"], src["keys"], strict=True):
        assert tuple(got) == FIELDS
        assert got == {f: want[f] for f in FIELDS}


def test_n_keys_optional_but_must_match_when_reported() -> None:
    assert validate_keys(doc(n_keys=7), NOW)["n_keys_reported"] is True
    bad = validate_keys(doc(n_keys=3), NOW)
    assert bad["state"] == INVALID and "n_keys" in bad["reason"] and bad["keys"] == []


@pytest.mark.parametrize("field", ["private_path", "public_text", "private_key", "passphrase"])
def test_forbidden_fields_make_the_document_invalid(field: str) -> None:
    d = doc()
    d["keys"][0][field] = "/x/y" if field == "private_path" else "value"
    out = validate_keys(d, NOW)
    assert out["state"] == INVALID and out["keys"] == [] and "/x/y" not in json.dumps(out)
    # S16.1 carry-over fix 2: the reason is generic and never names the forbidden field
    assert field not in out["reason"] and "not allowed" in out["reason"]


@pytest.mark.parametrize("kind", ["private-key", "api-key", "key-url", "token"])
def test_planted_secrets_are_caught_and_never_stored(kind: str) -> None:
    value = planted()[kind]
    d = doc()
    d["keys"][2]["comment"] = value
    out = validate_keys(d, NOW)
    text = json.dumps(out)
    assert out["state"] == INVALID and out["keys"] == []
    for frag in ("b3BlbnNzaC1rZXktdjEAAAAA", "BEGIN OPENSSH", "PRIVATE KEY", "Q7wE9rT1yU3iO5pA7sD9", "Zq7Lm2Vt",
                 "A1b2C3d4E5f6G7h8I9j0"):
        assert frag not in text


def test_public_key_text_is_refused() -> None:
    d = doc()
    d["keys"][0]["comment"] = stubsshush.FAKE_PUB
    out = validate_keys(d, NOW)
    assert out["state"] == INVALID and "AAAAC3NzaC1lZDI1NTE5" not in json.dumps(out)


@pytest.mark.parametrize("mutate,why", [
    (lambda d: d.update(schema="sshush-keys/2"), "sshush-keys/1"),
    (lambda d: d.update(app="other"), "app"),
    (lambda d: d["keys"][0].update(fingerprint="MD5:aa:bb"), "fingerprint"),
    (lambda d: d["keys"][0].update(installed_on=["192.0.2.10"]), "address"),
    (lambda d: d["keys"][0].update(installed_on=["airhub.local"]), "address"),
    (lambda d: d["keys"][0].update(has_passphrase="yes"), "yes/no"),
    (lambda d: d["keys"][0].update(age_s=-1), "age_s"),
    (lambda d: d["keys"][0].pop("rekey_pending"), "missing"),
    (lambda d: d["keys"][0].update(created_at="yesterday"), "created_at"),
])
def test_schema_failures_become_invalid_keys(mutate: Any, why: str) -> None:
    d = doc()
    mutate(d)
    out = validate_keys(d, NOW)
    assert out["state"] == INVALID and why in out["reason"] and out["keys"] == []


def test_unparsable_output_is_invalid_never_raw() -> None:
    raw = "not json " + planted()["private-key"]
    out = parse_keys_output(raw, NOW)
    assert out["state"] == INVALID and out["reason"] == "keys output is not JSON" and "PRIVATE" not in json.dumps(out)
    assert parse_keys_output("", NOW)["state"] == INVALID


def test_cache_is_revalidated_on_read() -> None:
    good = validate_keys(doc(), NOW)
    assert load_cached(good, NOW)["keys"] == good["keys"]
    tampered = copy.deepcopy(good)
    tampered["keys"][0]["public_text"] = stubsshush.FAKE_PUB
    assert load_cached(tampered, NOW)["state"] == INVALID
    assert load_cached(None, NOW)["state"] == "none"
    bad = {"schema": "ops-keys/1", "state": INVALID, "reason": planted()["private-key"]}
    assert "PRIVATE" not in json.dumps(load_cached(bad, NOW))


def test_handoff_argv_for_each_action_and_disabled_ones() -> None:
    assert handoff_argv("keys-create", {"set": "mesh"}) == ["mesh", "keys"]
    assert handoff_argv("keys-create", {"set": "ops"}) == ["mesh", "ops-keys"]
    assert handoff_argv("keys-rekey", {"purpose": "mesh-sync"}) == ["mesh", "rekey", "--purpose", "mesh-sync"]
    assert handoff_argv("keys-undo-rekey", {"rekey_id": "rk_0a1b"}) == ["mesh", "rekey", "--undo", "rk_0a1b"]
    assert handoff_argv("keys-install", {"host": "alphapro"}) == ["mesh", "authkeys", "install", "--to", "alphapro",
                                                                 "--via", "lan"]
    assert handoff_argv("keys-remove", {"host": "airhub", "via": "tb"})[2:] == ["remove", "--to", "airhub", "--via",
                                                                                "tb"]
    for bad in ({"host": "192.0.2.4"}, {"host": "airhub.local"}, {"host": "a;b"}, {"host": "airhub", "via": "wifi"}):
        with pytest.raises(KeysRefused):
            handoff_argv("keys-install", bad)
    with pytest.raises(KeysRefused):
        handoff_argv("keys-rekey", {"purpose": "root"})
    with pytest.raises(KeysRefused):
        handoff_argv("keys-undo-rekey", {"rekey_id": "../x"})
    # S16.1 (SSHush 1.1.2): Retire and Copy public key are real handoffs by fingerprint
    assert DISABLED_KEY_ACTIONS == {}
    fp = stubsshush.fp("x")
    assert handoff_argv("keys-retire", {"fingerprint": fp}) == ["keys", "retire", fp]
    assert handoff_argv("keys-copy-public", {"fingerprint": fp}) == ["keys", "copy-public", fp]
    assert KEY_ACTIONS["keys-retire"] == "APPROVE RETIRE " and KEY_ACTIONS["keys-copy-public"] == "APPROVE COPY PUBLIC "
    for bad in ("", "SHA256:short", "md5:aa", fp + " ; id"):
        for action in ("keys-retire", "keys-copy-public"):
            with pytest.raises(KeysRefused):
                handoff_argv(action, {"fingerprint": bad})
    out = f'Retire key {fp}\nPreview only. To apply: --confirm "APPROVE RETIRE {fp}"\n'
    assert parse_phrase("keys-retire", out) == f"APPROVE RETIRE {fp}"
    with pytest.raises(KeysRefused):
        parse_phrase("keys-retire", 'Preview only. To apply: --confirm "APPROVE RETIRE everything"')


def test_phrase_parsing_checks_the_sshush_form() -> None:
    out = 'Rekey mesh-sync\nPreview only. To apply: --confirm "APPROVE REKEY mesh-sync"\n'
    assert parse_phrase("keys-rekey", out) == "APPROVE REKEY mesh-sync"
    with pytest.raises(KeysRefused):
        parse_phrase("keys-create", out)  # wrong form for the action
    with pytest.raises(KeysRefused):
        parse_phrase("keys-rekey", "no approval line")


def test_preview_withholds_key_text_lines() -> None:
    lines = preview_lines("Install block:\n" + stubsshush.FAKE_PUB + "\n" + planted()["api-key"] + "\nend")
    assert lines[1] == "[line withheld: key text]" and "AAAA" not in "".join(lines)
    assert "Q7wE9rT1yU3iO5pA7sD9" not in "".join(lines)


def test_handoff_is_bound_to_its_hash_and_the_typed_phrase() -> None:
    plan = build_handoff("keys-rekey", {"purpose": "mesh-sync"}, ["mesh", "rekey", "--purpose", "mesh-sync"],
                         ["Rekey mesh-sync"], "APPROVE REKEY mesh-sync", [stubsshush.fp("key_sync2"), "not-a-fp"], NOW)
    assert plan["fingerprints"] == [stubsshush.fp("key_sync2")] and len(plan["sha256"]) == 64
    check_typed(plan, "APPROVE REKEY mesh-sync")
    for typed in ("", "APPROVE REKEY mesh-admin", "approve rekey mesh-sync"):
        with pytest.raises(KeysRefused):
            check_typed(plan, typed)
    changed = dict(plan, argv=["mesh", "rekey", "--purpose", "mesh-admin"])
    with pytest.raises(KeysRefused, match="plan changed"):
        check_typed(changed, "APPROVE REKEY mesh-sync")
    inst = build_handoff("keys-install", {"host": "alphapro"}, ["mesh"], [], "APPROVE KEYS alphapro 0123456789ab", [],
                         NOW)
    assert inst["scope"] == "this Mac's whole mesh key block on the target host"
    with pytest.raises(KeysRefused):
        build_handoff("keys-delete", {}, [], [], "APPROVE DELETE x", [], NOW)


def test_journal_is_0600_scrubbed_and_refuses_key_text(tmp_path: Path) -> None:
    j = HandoffJournal(tmp_path / "jr")
    plan = build_handoff("keys-create", {"set": "ops"}, ["mesh", "ops-keys"], ["Create"],
                         "APPROVE NEW KEYS ops-read,ops-act,ops-models", [], NOW)
    j.write("plan", plan, NOW)
    j.write("refused", plan, NOW, reason=planted()["token"])
    assert stat.S_IMODE(j.path.stat().st_mode) == 0o600 and stat.S_IMODE(j.folder.stat().st_mode) == 0o700
    text = j.path.read_text()
    assert "A1b2C3d4E5f6G7h8I9j0" not in text and [e["event"] for e in j.entries()] == ["plan", "refused"]
    with pytest.raises(KeysRefused):
        j.write("refused", plan, NOW, reason=stubsshush.FAKE_PUB)
    assert "AAAA" not in j.path.read_text()


def test_real_state_inside_the_real_home_is_refused(tmp_path: Path) -> None:
    home = tmp_path / "realhome"
    with pytest.raises(KeysRefused, match="real HOME"):
        refuse_real_state(home / "Library/Application Support/SSHush", home)
    with pytest.raises(KeysRefused):
        refuse_real_state(home, home)
    assert refuse_real_state(tmp_path / "scratch/state", home) == (tmp_path / "scratch/state").resolve()


def test_keys_json_is_a_routine_collector_write() -> None:
    assert is_routine_path("keys.json", ROUTINE_WRITE_PATTERNS)
    assert not is_routine_path("history/keys.md", ROUTINE_WRITE_PATTERNS)


@pytest.mark.parametrize("dist", ["ops-core", "ops-agent", "ops-collector", "ops-tui", "ops-web"])
def test_test_extras_are_declared(dist: str) -> None:
    reqs = [r.replace(" ", "") for r in requires(dist) or []]
    for name in ("pytest-asyncio", "pytest-textual-snapshot", "types-jsonschema"):
        assert any(r.startswith(name) and 'extra=="test"' in r for r in reqs), (dist, name)
