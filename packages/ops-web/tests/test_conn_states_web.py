"""ops-web 0.12.0 (S25): the collector's honest connection states on the dashboard and in the TUI, with /partial at
or under 28,672 B (30 KB minus 2 KB headroom) in every state, at the worst realistic size (12+ alerts, long reasons)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_budgets import busy
from webhelpers import start

LIMIT = 30 * 1024 - 2048
STATES = {"hostkey-untrusted": "Host key untrusted", "key-refused": "Key not installed", "no-dns": "Name unresolved",
          "unreachable": "Unreachable", "no-forced-command": "Forced cmd not run"}
TEXT = {"hostkey-untrusted": "host key not trusted", "key-refused": "ops-read key not accepted",
        "no-dns": "name does not resolve", "unreachable": "unreachable",
        "no-forced-command": "login worked but the forced command did not run"}


def put_state(state: Path, st: str) -> None:
    f = json.loads((state / "fleet.json").read_text())
    reason = "thunderbolt: key not accepted; wifi: name does not resolve; alias: unreachable (the Mac closed the connection)"
    for h in f["hosts"]:
        h.update(state=st, reason=reason[:160], sample=None, endpoint="thunderbolt", failures=3)
    (state / "fleet.json").write_text(json.dumps(f))
    a = json.loads((state / "alerts.json").read_text())
    for h in f["hosts"]:
        a["alerts"].append({"key": f"conn:{h['id']}", "level": "red" if st == "hostkey-untrusted" else "warn",
                            "rule": st, "host": h["id"], "text": f"{h['id']}: {TEXT[st]}",
                            "first_seen": "2026-11-26T01:40:00Z", "last_seen": "2026-11-26T01:43:00Z",
                            "first_seen_et": "20:40 ET", "acked": False})
    (state / "alerts.json").write_text(json.dumps(a))


@pytest.mark.parametrize("st", sorted(STATES))
def test_every_connection_state_is_shown_within_budget(fleet: tuple[Path, Path], st: str) -> None:
    busy(fleet[0])
    put_state(fleet[0], st)
    srv, c = start(*fleet)
    try:
        sizes = {p: c.req("GET", p) for p in ("/partial", "/partial?select=airhub", "/")}
    finally:
        srv.shutdown()
        srv.server_close()
    for p, (code, _, body) in sizes.items():
        assert code == 200
        if p.startswith("/partial"):
            assert len(body) <= LIMIT, (st, p, len(body))
        assert STATES[st] in body.decode(), (st, p)
    print(f"{st}: /partial {len(sizes['/partial'][2])} B, select {len(sizes['/partial?select=airhub'][2])} B")


def test_local_endpoint_chip_and_tui_labels() -> None:
    from ops_tui.app import STATE_LABEL
    from ops_web.view import CONN_BADGES

    assert {k: v[0] for k, v in CONN_BADGES.items()} == STATES
    assert all(tone == ("warn" if k == "key-refused" else "down") for k, (_, tone) in CONN_BADGES.items())
    assert STATE_LABEL["hostkey-untrusted"] == "HOST KEY" and STATE_LABEL["key-refused"] == "KEY REFUSED"
    assert STATE_LABEL["no-dns"] == "NO DNS" and STATE_LABEL["no-forced-command"] == "NO AGENT"
    assert STATE_LABEL["unreachable"] == "NO LINK" and STATE_LABEL["silent"] == "SILENT"
