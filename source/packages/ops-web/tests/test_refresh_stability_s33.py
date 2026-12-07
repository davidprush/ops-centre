"""Ops Centre 0.14.2 (item 16): the fleet cards never go half empty and nothing on the page moves after a reload or
a quiet refresh, on a Mac that mirrors AirHub's cache (AirClient: ops-web on 8091, cable out, live data).

Root cause: the mirror copied each ``ops-cache-export/1`` exactly as it came. A partial export (a cache file left out,
a Mac's sample missing while the Mac is online, a Mac missing from ``fleet.json``) deleted the mirrored file or
emptied the card at once, so for one mirror cycle the cards lost their address rows, apps, drive states, bars and
uptime, and everything below them moved up, then down again when the next export was whole. A thin ``fleet.json``
(an online Mac's sample down to its uptime, its apps gone) did the same through the page's own cache reader. In 0.14.1 the first
paint could also come before ops.js placed the Computer actions panel, so the panel and everything after it jumped
once after a reload. 0.14.2 keeps the last good copy through up to ``KEEP_FETCHES`` partial exports, the cache reader
keeps each Mac's last complete entry through a thin or missing one for ``state.HOLD_S`` seconds, and ops.js is a render-blocking script at the end of the body, so the first paint already has the rows
and the panel placed.

The mirror tests always run. The browser test runs when Playwright, a Chromium (OPS_CHROME) and Playwright's WebKit
are available (OPS_PLAYWRIGHT_NODE_MODULES); the focused refresh run sets both. It serves the AirClient mirror config
(mirror source, launcher row) from a fake AirHub whose data changes on every fetch and whose answers come slow, partial
and late, then reloads the page 20 times with 5 quiet refreshes each in Chromium and WebKit, at 1440x900, 1280x800
and 1024x768, in HUDdy and Slate, and checks every painted frame.
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import threading
import time
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
from webhelpers import build_state

from ops_web import mirror, render, state
from ops_web.mirror import Mirror
from ops_web.state import StateReader

KEEP_FETCHES = getattr(mirror, "KEEP_FETCHES", 3)  # 0.14.1 has none: there the mirror tests fail, as they should
HOLD_S = getattr(state, "HOLD_S", 90.0)

SCRIPT = Path(__file__).resolve().parents[3] / "visual-check" / "refresh-stability.mjs"
MODES = ("ok", "slow", "partial", "ok", "late", "nosample", "ok", "thin", "ok", "nohost")
RELOADS, TICKS, REFRESH_MS = int(os.environ.get("OPS_REFRESH_RELOADS", "20")), 5, 500
SIZES = ("1440x900", "1280x800", "1024x768")


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def thin(h: dict[str, Any]) -> None:
    """An online Mac's entry with its sample down to its uptime and its apps gone (the AirClient symptom)."""
    s = h.get("sample")
    if isinstance(s, dict):
        h["sample"] = {k: s[k] for k in ("uptime_s",) if k in s}
    h.pop("apps", None)


def export(base: dict[str, Any], mode: str, i: int) -> dict[str, Any]:
    """One ``ops-cache-export/1``: new values every time (CPU, RAM, swap, uptime inside one tone band), whole or
    partial by ``mode``."""
    files = copy.deepcopy(base)
    fleet = files["fleet.json"]
    fleet["updated_at"] = _now()
    for h in fleet["hosts"]:
        s = h.get("sample")
        if isinstance(s, dict) and s:
            s["sampled_at"] = _now()
            s["cpu_pct"] = float(5 + (i * 13 + len(h["id"])) % 50)
            if isinstance(s.get("ram"), dict) and s["ram"].get("total_mb"):
                s["ram"]["used_mb"] = round(s["ram"]["total_mb"] * (0.25 + (i * 7) % 30 / 100.0), 1)
            s["swap_used_mb"] = 50 + (i * 37) % 400
            if isinstance(s.get("uptime_s"), (int, float)):
                s["uptime_s"] = int(s["uptime_s"]) + i * 60
            if h["id"] == "airclient" and isinstance(s.get("network"), dict):  # the cable is out
                s["network"]["thunderbolt"] = {"address": None, "link": "down"}
    if mode == "partial":
        for name in ("tiles.json", "health.json", "hostmap.json"):
            files.pop(name, None)
    elif mode == "nosample":
        for h in fleet["hosts"]:
            h["sample"] = None
    elif mode == "thin":
        for h in fleet["hosts"]:
            thin(h)
    elif mode == "nohost":
        fleet["hosts"] = [h for h in fleet["hosts"] if h["id"] != "alphapro"]
    return {"schema": "ops-cache-export/1", "exported_at": _now(), "files": files}


def fake_airhub(src: Path, hostmap: Path) -> tuple[ThreadingHTTPServer, str]:
    base = {n: json.loads((src / n).read_text()) for n in mirror.FILES if (src / n).exists()}
    base["hostmap.json"] = json.loads(hostmap.read_text())
    count = [0]

    class Hub(BaseHTTPRequestHandler):
        def log_message(self, *a: Any) -> None:
            pass

        def do_GET(self) -> None:  # noqa: N802
            i = count[0]
            count[0] += 1
            mode = MODES[i % len(MODES)]
            time.sleep({"slow": 1.5, "late": mirror.TIMEOUT_S + 0.5}.get(mode, 0.0))
            body = json.dumps(export(base, mode, i)).encode()
            try:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except OSError:
                pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Hub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


# ---- the mirror keeps its last good copy through a partial export (always run) ----------------------------------
def _mirror(tmp_path: Path, docs: list[dict[str, Any]]) -> tuple[Mirror, Path]:
    dest = tmp_path / "dst"
    it = iter(docs)
    return Mirror("http://127.0.0.1:8090", dest, fetch=lambda _u: json.dumps(next(it)).encode()), dest


def _base(tmp_path: Path) -> dict[str, Any]:
    (tmp_path / "src").mkdir()
    state, hm = build_state(tmp_path / "src")
    files = {n: json.loads((state / n).read_text()) for n in mirror.FILES if (state / n).exists()}
    files["hostmap.json"] = json.loads(hm.read_text())
    return files


def test_a_file_missing_from_an_export_keeps_its_last_good_copy_then_goes(tmp_path: Path) -> None:
    base = _base(tmp_path)
    whole = {"schema": "ops-cache-export/1", "files": base}
    part = {"schema": "ops-cache-export/1", "files": {k: v for k, v in base.items() if k != "health.json"}}
    m, dest = _mirror(tmp_path, [whole] + [part] * KEEP_FETCHES + [whole, part])
    assert m.fetch_once() and (dest / "health.json").exists()
    for _ in range(KEEP_FETCHES - 1):
        assert m.fetch_once() and json.loads((dest / "health.json").read_text()) == base["health.json"]
    assert m.fetch_once() and not (dest / "health.json").exists()  # missing KEEP_FETCHES times in a row: gone
    assert m.fetch_once() and (dest / "health.json").exists()
    assert m.fetch_once() and (dest / "health.json").exists()  # the count starts again


def test_a_missing_sample_or_mac_keeps_its_last_good_copy_for_a_few_fetches(tmp_path: Path) -> None:
    base = _base(tmp_path)
    online = [h["id"] for h in base["fleet.json"]["hosts"] if h.get("state") in ("ok", "undocked")
              and isinstance(h.get("sample"), dict)]
    assert online
    hid = online[0]
    nosample = copy.deepcopy(base)
    for h in nosample["fleet.json"]["hosts"]:
        h["sample"] = None
    nohost = copy.deepcopy(base)
    nohost["fleet.json"]["hosts"] = [h for h in nohost["fleet.json"]["hosts"] if h["id"] != hid]
    docs = [base, nosample, nohost] + [nosample] * KEEP_FETCHES
    m, dest = _mirror(tmp_path, [{"schema": "ops-cache-export/1", "files": f} for f in docs])

    def entry() -> dict[str, Any] | None:
        return next((h for h in json.loads((dest / "fleet.json").read_text())["hosts"] if h["id"] == hid), None)

    assert m.fetch_once()
    want = entry()
    assert want is not None and isinstance(want["sample"], dict)
    assert m.fetch_once() and entry()["sample"] == want["sample"]  # kept, its own sampled_at unchanged
    assert m.fetch_once() and entry() is not None and entry()["sample"] == want["sample"]  # the Mac is kept too
    for _ in range(KEEP_FETCHES):
        m.fetch_once()
    assert entry()["sample"] is None  # missing in every export since: really gone


def test_the_cache_reader_keeps_a_macs_last_complete_entry_through_a_thin_or_missing_one(tmp_path: Path) -> None:
    (tmp_path / "s").mkdir()
    st, hm = build_state(tmp_path / "s")
    reader = StateReader(st, hm)
    fleet = json.loads((st / "fleet.json").read_text())
    online = [h for h in fleet["hosts"] if h.get("state") in ("ok", "undocked") and isinstance(h.get("sample"), dict)]
    assert len(online) >= 2
    a, b = online[0]["id"], online[1]["id"]
    t0 = datetime.now(UTC)
    first = {h["id"]: h for h in reader.read(t0).hosts}
    bad = copy.deepcopy(fleet)
    bad["hosts"] = [h for h in bad["hosts"] if h["id"] != b]
    for h in bad["hosts"]:
        if h["id"] == a:
            thin(h)
            h["sample"]["uptime_s"] = 12345
    (st / "fleet.json").write_text(json.dumps(bad))
    held = {h["id"]: h for h in reader.read(t0).hosts}
    assert set(held) == set(first)  # the missing Mac is kept
    assert set(held[a]["sample"]) == set(first[a]["sample"]) and held[a]["sample"]["uptime_s"] == 12345
    assert held[a].get("apps") == first[a].get("apps")
    later = {h["id"]: h for h in reader.read(t0 + timedelta(seconds=HOLD_S + 1)).hosts}
    assert b not in later and set(later[a]["sample"]) == {"uptime_s"}  # still thin after HOLD_S: shown as it is
    (st / "fleet.json").write_text(json.dumps(fleet))
    assert {h["id"] for h in reader.read(t0).hosts} == set(first)


# ---- the browser test --------------------------------------------------------------------------------------------
def _webkit_installed() -> bool:
    cache = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or Path.home() / "Library" / "Caches" / "ms-playwright")
    return any(cache.glob("webkit-*"))


BROWSERS = bool(os.environ.get("OPS_PLAYWRIGHT_NODE_MODULES") and os.environ.get("OPS_CHROME") and shutil.which("node"))


def analyse(doc: dict[str, Any]) -> dict[str, Any]:
    """Numbers for one browser / size / theme: frames, worst box move between any two painted frames (cards and
    sections), card bodies that lost something they had, CLS after first paint (Chromium reports it)."""
    ref: dict[str, list[int]] | None = None
    worst, moved, lost, frames = 0, 0, [], 0
    had: dict[str, list[int]] = {}
    for run in doc["runs"]:
        for f in run["frames"]:
            frames += 1
            geo = {"card " + k: v[:4] for k, v in f["c"].items()} | {"section " + k: v for k, v in f["s"].items()}
            if ref is None:
                ref = geo
            d = max((abs(a - b) for k in set(geo) | set(ref) for a, b in zip(geo.get(k, [-999] * 4),
                                                                              ref.get(k, [-999] * 4), strict=True)), default=0)
            if d > 1:
                moved += 1
                worst = max(worst, d)
            for k, v in f["c"].items():
                body = v[4:9]
                best = had.setdefault(k, body)
                if any(b < h for b, h in zip(body, best, strict=True)):
                    lost.append((k, f["t"], f["k"], body, best))
                had[k] = [max(b, h) for b, h in zip(body, best, strict=True)]
    return {"reloads": len(doc["runs"]), "ticks_min": min(r["ticks"] for r in doc["runs"]),
            "frames_sampled": sum(r.get("n", 0) for r in doc["runs"]), "frames_distinct": frames,
            "moved_frames": moved, "worst_px": worst, "lost_frames": len(lost), "lost": lost[:3],
            "cls": round(max(r["cls"] for r in doc["runs"]), 5)}


@pytest.mark.skipif(not BROWSERS, reason="no Playwright / Chromium here")
def test_reloads_and_refreshes_never_move_or_empty_anything(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert _webkit_installed(), "Playwright's WebKit is not installed (node playwright-core/cli.js install webkit)"
    from ops_web.launch_actions import LaunchBackend
    from ops_web.server import app_for, serve_in_thread

    (tmp_path / "src").mkdir()
    state, hm = build_state(tmp_path / "src")
    hub, hub_url = fake_airhub(state, hm)
    dest = tmp_path / "mirror"
    agent = tmp_path / "ops-agent"
    agent.write_text("#!/bin/sh\nexit 1\n")
    agent.chmod(0o755)
    monkeypatch.setattr(render, "REFRESH_MS", REFRESH_MS)
    m = Mirror(hub_url, dest, every_s=0.3)
    assert m.fetch_once()
    app = app_for(dest, dest / "hostmap.json")
    app.mirror = m
    app.launch_actions = LaunchBackend(str(agent), host="airclient")  # AirClient's launcher row
    m.start()
    srv, _ = serve_in_thread(app, "127.0.0.1", 0)
    run = tmp_path / "run"
    run.mkdir()
    shutil.copy(SCRIPT, run / SCRIPT.name)
    (run / "node_modules").symlink_to(os.environ["OPS_PLAYWRIGHT_NODE_MODULES"])
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    combos = [(b, s, t) for b in ("chromium", "webkit") for s in SIZES for t in ("huddy", "slate")]
    results: dict[str, Any] = {}
    try:
        for start in range(0, len(combos), 3):  # three browsers at a time
            procs = []
            for b, s, t in combos[start:start + 3]:
                out = tmp_path / f"{b}-{s}-{t}.json"
                procs.append(((b, s, t), out, subprocess.Popen(
                    [shutil.which("node") or "node", str(run / SCRIPT.name), url, b, os.environ["OPS_CHROME"], s, t,
                     str(RELOADS), str(TICKS), str(out)], cwd=run, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)))
            for key, out, p in procs:
                log = p.communicate(timeout=1200)[0].decode("utf-8", "replace")
                assert p.returncode == 0 and out.exists(), f"{key}: {log[-1500:]}"
                results[" ".join(key)] = analyse(json.loads(out.read_text()))
    finally:
        m.stop()
        srv.shutdown()
        hub.shutdown()
    keep = os.environ.get("OPS_REFRESH_RESULTS")
    if keep:
        Path(keep).write_text(json.dumps(results, indent=1))
    bad = {k: v for k, v in results.items() if v["reloads"] != RELOADS or v["ticks_min"] < TICKS or v["moved_frames"]
           or v["lost_frames"] or v["cls"] > 0}
    assert not bad, json.dumps(bad, indent=1)[:4000]
