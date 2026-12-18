"""Budgets (Spec 2.1 section 12): refresh payload under 30 KB, first paint under 1 s locally (critical path served
well inside it, nothing external to fetch)."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from webhelpers import Client, start

REFRESH_LIMIT = 30 * 1024


def busy(state: Path) -> None:
    """Worst realistic refresh: 12 alerts (the page cap), tiles filled."""
    data = json.loads((state / "alerts.json").read_text())
    for i in range(14):
        data["alerts"].append({"key": f"k{i}", "level": "red" if i % 3 == 0 else "warn", "rule": "swap",
                               "host": "airclient", "text": f"airclient swap {600 + i} MB (warn above 512) " * 2,
                               "first_seen": "2026-11-26T01:40:00Z", "last_seen": "2026-11-26T01:43:00Z",
                               "first_seen_et": "20:40 ET", "acked": i % 2 == 0})
    (state / "alerts.json").write_text(json.dumps(data))
    (state / "tiles.json").write_text(json.dumps({
        "library": {"primary": {"host": "airhub", "age_s": 60, "checksum": "a" * 12},
                    "replicas": [{"host": h, "age_s": 99, "checksum": "b" * 12} for h in ("alphapro", "airclient")]},
        "backups": {"last_snapshot_age_s": 60, "check": "ok"}, "minecraft": {"state": "up", "players": 2},
        "dirlume": {"state": "paused", "pending": 4}}))


def test_refresh_payload_under_30kb(fleet: tuple[Path, Path]) -> None:
    busy(fleet[0])
    srv, c = start(*fleet)
    try:
        sizes = {p: len(c.req("GET", p)[2]) for p in ("/partial", "/partial?alerts=warn", "/api/state")}
        _, h, _ = c.req("GET", "/partial")
        not_modified = c.req("GET", "/partial", headers={"If-None-Match": h["etag"]})
    finally:
        srv.shutdown()
        srv.server_close()
    for p, n in sizes.items():
        assert n < REFRESH_LIMIT, (p, n)
    assert not_modified[0] == 304 and len(not_modified[2]) == 0
    print(f"refresh payload bytes: {sizes}")


def test_first_paint_critical_path_under_1s(fleet: tuple[Path, Path]) -> None:
    t0 = time.perf_counter()
    srv, c = start(*fleet)
    try:
        html = c.get("/")
        for asset in re.findall(r'(?:href|src)="(/static/[a-z.]+)"', html):
            c.get(asset)
        elapsed = time.perf_counter() - t0
    finally:
        srv.shutdown()
        srv.server_close()
    assert elapsed < 1.0, elapsed
    assert not re.search(r'(?:href|src)="https?://', html)  # nothing external to fetch before paint
    assert '<link rel="stylesheet" href="/static/ops.css">' in html and "defer" in html
    print(f"critical path (server start + page + css + js): {elapsed * 1000:.1f} ms")


def test_page_size_reasonable(client: Client) -> None:
    assert len(client.get("/").encode()) < 64 * 1024
    # 0.14.5 (tabbed views, approved by David Dec 11, 2026): the views block adds about 5 KB to the stylesheet
    assert len(client.get("/static/ops.css").encode()) < 56 * 1024
