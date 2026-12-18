#!/usr/bin/env python3
"""F5: build ops-peers/1 (peers.toml) on BotMachine from the collected ops-read public keys and the host map.

Usage: gen-peers.py --hostmap HOSTMAP.json --keys KEYS.txt --out peers.toml [--user david] [--port 22] [--now ISO]
KEYS.txt lines: 'ssh-ed25519 <blob> sshush:<mac>:ops-read'. Writes peers.toml and peers.toml.sha256; prints the sha256,
and per host its fingerprint or why it was left out. Never prints key material.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "ops-core" / "src"))
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("ops_peers", Path(__file__).resolve().parents[1] / "packages" / "ops-core" / "src" / "ops_core" / "peers.py")
peers = importlib.util.module_from_spec(_spec)  # type: ignore[arg-type]
_spec.loader.exec_module(peers)  # type: ignore[union-attr]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hostmap", required=True)
    ap.add_argument("--keys", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--user", default="david")
    ap.add_argument("--port", type=int, default=22)
    ap.add_argument("--now")
    ap.add_argument("--local-names", action="store_true", help="host = <name>.local for every peer")
    ap.add_argument("--tb", action="store_true", help="write tb_host from the host map's thunderbolt_address when it is 169.254.x.x")
    a = ap.parse_args(argv)
    hm = json.loads(Path(a.hostmap).read_text())
    if hm.get("schema") != "ops-hostmap/1":
        print("STOP: the host map is not ops-hostmap/1", file=sys.stderr)
        return 3
    keys: dict[str, str] = {}
    for line in Path(a.keys).read_text().splitlines():
        f = line.split()
        if len(f) == 3 and f[0] == peers.KEY_TYPE and f[2].startswith("sshush:") and f[2].endswith(":ops-read"):
            keys[f[2].split(":")[1]] = f[1]
    now = a.now or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    out, notes = [], []
    for m in hm.get("machines", []):
        name = m.get("name")
        if m.get("status") == "removed":
            notes.append(f"{name}: removed in the host map, left out")
            continue
        if name not in keys:
            host = f"{name}.local"
            out.append({"name": name, "host": host, "user": a.user, "port": a.port, "enrolled": False})
            notes.append(f"{name}: no collected ops-read key, listed with enrolled=false")
            continue
        host = f"{name}.local" if a.local_names else next((h for h in (m.get("local_name"), m.get("lan_address"), m.get("ssh_alias")) if h and not peers._is_ip(h)), None)
        if not host:
            notes.append(f"{name}: no host name in the host map (IP addresses are not written), left out")
            continue
        entry = {"name": name, "host": host, "user": a.user, "port": a.port, "ssh_key_type": peers.KEY_TYPE,
                 "public_key": keys[name], "fingerprint_sha256": peers.fingerprint(keys[name])}
        tb = m.get("thunderbolt_address")
        if a.tb and tb and str(tb).startswith("169.254."):
            entry["tb_host"] = str(tb)
        out.append(entry)
    try:
        text = peers.dumps({"schema": peers.SCHEMA, "generated_at": now, "source_host": peers.SOURCE_HOST, "peer": out})
    except peers.PeersError as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 3
    Path(a.out).write_text(text)
    sha = peers.sha256_text(text)
    Path(a.out + ".sha256").write_text(f"{sha}  {Path(a.out).name}\n")
    print(f"peers.toml sha256 {sha}")
    for p in out:
        print(f"  {p['name']}: {p.get('fingerprint_sha256', 'not enrolled')}")
    for n in notes:
        print(f"  {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
