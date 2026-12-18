#!/usr/bin/env python3
"""F5: check a peers.toml (ops-peers/1). Exit 0 usable; 2 sha mismatch; 3 malformed; 4 stale (age or this Mac's key).

Usage: validate-peers.py FILE [--sha256 PIN] [--own-fingerprint SHA256:...] [--now ISO] [--max-age-days 30]
Prints fingerprints only, never key material.
"""

from __future__ import annotations

import argparse
import importlib.util
from datetime import UTC, datetime
from pathlib import Path

_spec = importlib.util.spec_from_file_location("ops_peers", Path(__file__).resolve().parents[1] / "packages" / "ops-core" / "src" / "ops_core" / "peers.py")
peers = importlib.util.module_from_spec(_spec)  # type: ignore[arg-type]
_spec.loader.exec_module(peers)  # type: ignore[union-attr]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--sha256")
    ap.add_argument("--own-fingerprint")
    ap.add_argument("--now")
    ap.add_argument("--max-age-days", type=int, default=peers.MAX_AGE_DAYS)
    a = ap.parse_args(argv)
    try:
        text = Path(a.file).read_text()
    except OSError:
        print("STOP: the peer list file is missing or unreadable. Nothing changed.")
        return 3
    if a.sha256 and peers.sha256_text(text) != a.sha256.lower():
        print("STOP: the peer list does not match its pinned sha256 (altered or wrong file). Nothing changed.")
        return 2
    try:
        doc = peers.loads(text)
    except peers.PeersError as exc:
        print(f"STOP: the peer list is malformed ({exc}). Nothing changed.")
        return 3
    if a.own_fingerprint is not None:
        now = datetime.strptime(a.now, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC) if a.now else None
        why = peers.stale_reasons(doc, a.own_fingerprint or None, now, a.max_age_days)
        if why:
            for w in why:
                print(f"STOP: {w}. Nothing changed.")
            print("Ask for a fresh kit built on BotMachine (gen-peers.py), then paste the block again.")
            return 4
    for p in doc["peer"]:
        print(f"peer {p['name']}: {p.get('fingerprint_sha256', 'not enrolled')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
