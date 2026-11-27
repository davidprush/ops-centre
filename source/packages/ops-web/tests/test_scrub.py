"""Planted secrets (API key, private key block, ?key= URL, token, password) never reach HTML or JSON."""

from __future__ import annotations

import json
from pathlib import Path

from webhelpers import Client, fragments, secret_values, start

from ops_core import private_addresses, scan


def plant(state: Path, hm: Path) -> dict[str, str]:
    s = secret_values()
    blob = " | ".join(s.values())
    alerts = json.loads((state / "alerts.json").read_text())
    alerts["alerts"].append({"key": "planted", "level": "red", "rule": "app-down", "host": "airhub",
                             "text": "leak " + blob, "first_seen": "2026-11-26T01:43:00Z",
                             "last_seen": "2026-11-26T01:43:00Z", "first_seen_et": "20:43 ET", "acked": False})
    (state / "alerts.json").write_text(json.dumps(alerts))
    fleet = json.loads((state / "fleet.json").read_text())
    for h in fleet["hosts"]:
        if h["id"] == "alphapro":
            h["reason"] = "timeout " + s["token"]
    (state / "fleet.json").write_text(json.dumps(fleet))
    health = json.loads((state / "health.json").read_text())
    health["hosts"]["airhub"]["apps"].append({"app": "leaky " + s["api-key"], "version": s["token"],
                                              "status": "ok", "summary": blob})
    (state / "health.json").write_text(json.dumps(health))
    (state / "tiles.json").write_text(json.dumps({
        "library": {"primary": {"host": "airhub", "age_s": 60, "checksum": s["api-key"]}},
        "backups": {"last_snapshot_age_s": 60, "check": s["key-url"], "tool": s["password"]},
        "minecraft": {"state": "up", "version": s["token"], "players": 1},
        "dirlume": {"state": s["private-key"], "work_ssd": s["key-url"]}}))
    hmap = json.loads(hm.read_text())
    hmap["machines"][0]["lan_address"] = s["key-url"]
    hm.write_text(json.dumps(hmap))
    return s


def test_planted_secrets_never_appear(fleet: tuple[Path, Path]) -> None:
    state, hm = fleet
    plant(state, hm)
    srv, c = start(state, hm)
    try:
        outputs = {p: c.get(p) for p in ("/", "/partial", "/api/state", "/?alerts=red", "/?theme=github-dark")}
        outputs["HEAD"] = c.req("HEAD", "/")[2].decode()
    finally:
        srv.shutdown()
        srv.server_close()
    for path, text in outputs.items():
        for frag in fragments(secret_values()):
            assert frag not in text, (path, frag[:6])
        assert not scan(text), (path, scan(text).summary())
    assert "[redacted:" in outputs["/"] and "[redacted:" in outputs["/api/state"]
    api = json.loads(outputs["/api/state"])
    assert api["read_only"] is True


def test_no_private_addresses_in_output(client: Client) -> None:
    for p in ("/", "/api/state", "/static/ops.css", "/static/ops.js"):
        assert private_addresses([client.get(p)]) == []
