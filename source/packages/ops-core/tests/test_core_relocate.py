"""ops-core 0.3.0 relocation primitives (S13): secret patterns, tree hashes, host rules, typed approval, the 0600
scrubbed journal and the fleet-wide lock. The full state machine runs against the fake fleet in ops-agent's tests."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest

import ops_core
from ops_core.relocate import (
    REAL_HOSTS,
    STEPS,
    FleetLock,
    Journal,
    LockHeld,
    RelocationRefused,
    approval_phrase,
    approve,
    canonical,
    host_refusal,
    is_secret_path,
    plan_sha,
    select_files,
    tree_sha256,
)
from ops_core.validate import schema, schema_errors


def test_exports_and_steps() -> None:
    assert ops_core.Relocator is not None and ops_core.build_plan is not None and ops_core.__version__ == "0.10.2"
    assert [n for n, _, _ in STEPS] == list(range(1, 9))
    assert [name for _, name, _ in STEPS] == ["check-target", "pre-sync", "stop-source", "final-sync", "start-target",
                                              "health-check", "switch-clients", "freeze-source"]
    for kind in ("ops-reloc-plan/1", "ops-reloc-event/1"):
        assert schema(kind)["title"] == kind


@pytest.mark.parametrize("rel", [".env", "a/.env.local", "x/server.KEY", "tls.pem", "API_TOKEN.txt", "my-secret.json",
                                 ".ssh/config", "keys/id_ed25519", "id_ed25519.pub", "creds/credentials.json",
                                 "deep/.aws/config", "vault.kdbx", ".netrc"])
def test_secret_patterns_match_any_component_case_insensitively(rel: str) -> None:
    assert is_secret_path(rel)


@pytest.mark.parametrize("rel", ["notes/a.md", "data/index.json", "config.toml", "keynote-ideas.md", "envoy.yaml"])
def test_ordinary_files_are_not_secret(rel: str) -> None:
    assert not is_secret_path(rel)


def test_role_excludes_add_to_the_patterns() -> None:
    assert not is_secret_path("cache/blob.bin") and is_secret_path("cache/blob.bin", ["cache/"])


def test_select_files_skips_secrets_and_links_and_hashes_the_tree(tmp_path: Path) -> None:
    (tmp_path / "d" / "sub").mkdir(parents=True)
    (tmp_path / "d" / "a.md").write_text("a")
    (tmp_path / "d" / "sub" / "b.md").write_text("bb")
    (tmp_path / "d" / ".env").write_text("X=1")
    (tmp_path / "d" / ".ssh").mkdir()
    (tmp_path / "d" / ".ssh" / "id_rsa").write_text("k")
    (tmp_path / "d" / "link.md").symlink_to(tmp_path / "d" / "a.md")
    sel = select_files(tmp_path / "d")
    assert [f.rel for f in sel.files] == ["a.md", "sub/b.md"] and sel.excluded == 2 and sel.skipped_links == 1
    assert sel.bytes == 3 and sel.files[0].sha256 == hashlib.sha256(b"a").hexdigest()
    before = tree_sha256(sel.files)
    (tmp_path / "d" / "sub" / "b.md").write_text("bc")  # same size, new content
    assert tree_sha256(select_files(tmp_path / "d").files) != before
    assert select_files(tmp_path / "missing").files == ()


@pytest.mark.parametrize("host", REAL_HOSTS)
def test_every_real_fleet_host_is_refused(host: str) -> None:
    assert "real fleet Mac" in str(host_refusal(host, "127.0.0.1"))


def test_host_rules_need_fake_names_on_loopback() -> None:
    assert host_refusal("fake-a", "127.0.0.1") is None and host_refusal("fake-a", "::1") is None
    assert "not a fake-fleet host" in str(host_refusal("lab-mac", "127.0.0.1"))
    assert "non-loopback" in str(host_refusal("fake-a", "192.0.2.10"))
    assert "no loopback address" in str(host_refusal("fake-a", "host-b.example.test"))


def _plan() -> dict:
    body = {"schema": "ops-reloc-plan/1", "role": "notes-server", "target": "fake-b", "ok": True,
            "source_tree_sha256": "0" * 64}
    body["sha256"] = hashlib.sha256(canonical(body).encode()).hexdigest()
    body["approval_phrase"] = approval_phrase(body)
    return body


def test_typed_approval_is_exact_and_bound_to_both_hashes() -> None:
    p = _plan()
    assert plan_sha(p) == p["sha256"]
    a = approve(p, f"APPROVE MOVE notes-server fake-b {p['sha256'][:8]}")
    assert a.plan_sha256 == p["sha256"] and a.source_tree_sha256 == "0" * 64
    with pytest.raises(RelocationRefused):
        approve(p, f"approve move notes-server fake-b {p['sha256'][:8]}")
    tampered = dict(p, target="fake-c")
    with pytest.raises(RelocationRefused, match="hash does not match"):
        approve(tampered, approval_phrase(tampered))
    failing = dict(p, ok=False)
    failing["sha256"] = plan_sha(failing)
    with pytest.raises(RelocationRefused, match="failing requirement checks"):
        approve(failing, approval_phrase(failing))


def test_journal_is_0600_scrubbed_and_valid(tmp_path: Path, planted: dict[str, str], secret_values: list[str]) -> None:
    j = Journal(tmp_path / "journal")
    for name, value in planted.items():
        j.write("step", "mv-1", "notes-server", "failed", step=4, ms=1.5, detail=f"{name}: {value}")
    j.write("outcome", "mv-1", "notes-server", "rolled-back", detail="ok", files=3)
    assert (j.path.stat().st_mode & 0o777) == 0o600 and (j.folder.stat().st_mode & 0o777) == 0o700
    text = j.path.read_text()
    for v in secret_values:
        assert v not in text
    assert "[redacted:" in text
    recs = [json.loads(x) for x in text.splitlines()]
    assert all(schema_errors("ops-reloc-event/1", r) == [] for r in recs)
    assert recs[0]["name"] == "final-sync" and recs[-1]["extra"] == {"files": 3}
    os.chmod(j.path, 0o644)  # a loosened file is tightened again on the next write
    j.write("outcome", "mv-2", "notes-server", "moved")
    assert (j.path.stat().st_mode & 0o777) == 0o600 and len(j.read()) == len(recs) + 1


def test_fleet_lock_allows_one_move_at_a_time(tmp_path: Path) -> None:
    lock = FleetLock(tmp_path)
    with lock.hold("mv-1", "notes-server"):
        assert lock.holder()["role"] == "notes-server"
        assert (lock.path.stat().st_mode & 0o777) == 0o600
        with pytest.raises(LockHeld, match="role notes-server"):
            with lock.hold("mv-2", "feed-server"):
                pass
    assert lock.holder() is None
    with lock.hold("mv-3", "feed-server"):
        pass
