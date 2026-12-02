"""S26 (0.13.0): the collector's live inventory feeds: models.json from each Mac's ``models --json`` (ops-read key)
and keys.json from ``ops-agent keys --allow-real-read`` (read-only)."""

from __future__ import annotations

import json
import stat
import sys
from pathlib import Path

from ops_collector.config import load_config
from ops_collector.transport import Reply


def test_models_feed_is_written_per_mac(state, hostmap_path, clock, ff):
    tr = ff.FakeTransport()
    tr.models_feed = True
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr)
    col.cycle()
    doc = json.loads((state / "models.json").read_text())
    assert doc["schema"] == "ops-models-fleet/1" and doc["hosts"]
    assert all(h["schema"] == "ops-models/1" for h in doc["hosts"])
    assert stat.S_IMODE((state / "models.json").stat().st_mode) == 0o600
    assert any(c == "models --json" for _, c in tr.calls)


def test_models_feed_ignores_a_non_models_reply(state, hostmap_path, clock, ff):
    col = ff.make_collector(str(state), hostmap_path, clock)  # an older agent answers with a sample: ignored
    col.cycle()
    assert not (state / "models.json").exists()


def test_models_feed_drops_secret_like_or_wrong_schema(state, hostmap_path, clock, ff):
    def bad(command: str) -> Reply:
        if command.startswith("models"):
            return Reply("ok", json.dumps({"schema": "ops-models/1", "note": "token " + ff.planted_secret()}).encode(),
                         "thunderbolt")
        return ff.FakeTransport({"x": "healthy"}).call({"name": "airhub"}, command)

    tr = ff.FakeTransport({h: bad for h, *_ in ff.MEMBERS})
    col = ff.make_collector(str(state), hostmap_path, clock, transport=tr)
    col.cycle()
    assert not (state / "models.json").exists()
    assert ff.planted_secret() not in "".join(p.read_text(errors="replace") for p in state.rglob("*") if p.is_file())


def test_keys_feed_runs_the_read_only_agent_command(state, hostmap_path, clock, ff, tmp_path):
    log = tmp_path / "argv.json"
    stub = tmp_path / "ops-agent"
    stub.write_text(f"#!{sys.executable}\nimport json,sys,pathlib\npathlib.Path({str(log)!r}).write_text(json.dumps(sys.argv[1:]))\n"
                    "o=sys.argv[sys.argv.index('--out')+1]\npathlib.Path(o).write_text('{}')\n")
    stub.chmod(0o755)
    col = ff.make_collector(str(state), hostmap_path, clock, agent=str(stub), keys_sshush="/opt/x/sshush",
                            keys_state=str(tmp_path / "st"))
    col.cycle()
    argv = json.loads(log.read_text())
    assert argv[:3] == ["keys", "--sshush", "/opt/x/sshush"] and "--allow-real-read" in argv
    assert argv[argv.index("--out") + 1] == str(state / "keys.json")


def test_keys_feed_is_off_by_default(state, hostmap_path, clock, ff):
    col = ff.make_collector(str(state), hostmap_path, clock)
    col.cycle()
    assert not (state / "keys.json").exists()


def test_config_accepts_the_feed_keys(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text('keys_sshush = "~/.local/bin/sshush"\nkeys_state = "~/.local/share/sshush"\n')
    cfg = load_config(p)
    assert cfg.keys_sshush.endswith("sshush") and cfg.sources["keys_state"] == "c.toml"
    assert Path(cfg.keys_state).name == "sshush"


def test_tiles_feed_library_and_backups(state, hostmap_path, clock, ff, tmp_path):
    vault = tmp_path / "vault"
    (vault / "notes").mkdir(parents=True)
    (vault / "notes" / "a.md").write_text("secret-free body never read")
    status = tmp_path / "restic.json"
    status.write_text(json.dumps({"last_snapshot_at": "2026-12-01T05:00:00Z", "check": "ok"}))
    col = ff.make_collector(str(state), hostmap_path, clock, library_dir=str(vault), backup_status_file=str(status))
    col.cycle()
    tiles = json.loads((state / "tiles.json").read_text())
    prim = tiles["library"]["primary"]
    assert len(prim["checksum"]) == 12 and prim["age_s"] >= 0
    assert tiles["backups"]["tool"] == "restic" and tiles["backups"]["check"] == "ok"
    assert "body never read" not in (state / "tiles.json").read_text()


def test_tiles_feed_never_invents_a_backup(state, hostmap_path, clock, ff, tmp_path):
    col = ff.make_collector(str(state), hostmap_path, clock, backup_status_file=str(tmp_path / "none.json"))
    col.cycle()
    assert not (state / "tiles.json").exists()
