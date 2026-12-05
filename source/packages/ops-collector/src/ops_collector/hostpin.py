"""Ops Centre 0.14.0 (ops-collector 0.13.8): pin one Mac's ed25519 host key for the collector.

``python -m ops_collector.hostpin --mac botmachine --host botmachine.local --fingerprint SHA256:... [--port N]
[--known-hosts ~/.config/ops-centre/collector-known_hosts] [--backup-dir DIR]``

It asks the Mac for its host key with ``ssh-keyscan`` (no login, no key offered) and writes the line
``ops-<mac> ssh-ed25519 <key>`` to the collector's known_hosts only when the key's fingerprint is the one given
(the fingerprint printed by BotMachine itself). A different key already pinned there, or a different answer, stops
with nothing written. With ``--backup-dir`` the earlier file (or the fact that there was none) is kept for undo. Only
fingerprints are printed.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import os
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

KEYSCAN = "/usr/bin/ssh-keyscan"
KTYPE = "ssh-ed25519"


def fingerprint(blob_b64: str) -> str:
    """``SHA256:<unpadded base64>`` of a key blob, as ``ssh-keygen -l`` prints it."""
    try:
        raw = base64.b64decode(blob_b64, validate=True)
    except (binascii.Error, ValueError):
        return ""
    return "SHA256:" + base64.b64encode(hashlib.sha256(raw).digest()).decode().rstrip("=")


def pinned(path: Path, names: set[str]) -> list[str]:
    """Key blobs of type ssh-ed25519 already in ``path`` under any of ``names``."""
    out: list[str] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for line in text.splitlines():
        p = line.strip().split()
        if len(p) >= 3 and not p[0].startswith(("#", "@", "|")) and p[1] == KTYPE \
                and names & {n.lower() for n in p[0].split(",")}:
            out.append(p[2])
    return out


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ops_collector.hostpin")
    ap.add_argument("--mac", required=True)
    ap.add_argument("--host", required=True)
    ap.add_argument("--fingerprint", required=True)
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--known-hosts", default="~/.config/ops-centre/collector-known_hosts")
    ap.add_argument("--backup-dir", default="")
    ap.add_argument("--keyscan", default=KEYSCAN)
    a = ap.parse_args(argv)
    kh = Path(a.known_hosts).expanduser()
    alias = f"ops-{a.mac}"
    host = a.host.lower()
    names = {alias, host, f"[{host}]:{a.port}"} if a.port else {alias, host}
    have = pinned(kh, names)
    if have:
        fps = {fingerprint(b) for b in have}
        if fps == {a.fingerprint}:
            print(f"{a.mac}: host key {a.fingerprint} already pinned for the collector")
            return 0
        print(f"STOP: the collector already pins a different host key for {a.mac} "
              f"({', '.join(sorted(fps))}); nothing written")
        return 3
    argv2 = [a.keyscan, "-T", "5", "-t", "ed25519"] + (["-p", str(a.port)] if a.port else []) + [a.host]
    try:
        out = subprocess.run(argv2, capture_output=True, text=True, timeout=20, check=False).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    blobs = [p[2] for p in (ln.split() for ln in out.splitlines() if ln and not ln.startswith("#"))
             if len(p) >= 3 and p[1] == KTYPE]
    if not blobs:
        print(f"{a.mac}: did not answer ssh-keyscan; nothing written (the next paste tries again)")
        return 4
    match = [b for b in blobs if fingerprint(b) == a.fingerprint]
    if not match:
        print(f"STOP: {a.mac} answered with host key {fingerprint(blobs[0])}, not {a.fingerprint}; nothing written")
        return 5
    if a.backup_dir:
        bk = Path(a.backup_dir).expanduser()
        bk.mkdir(parents=True, exist_ok=True)
        if kh.is_file():
            shutil.copy2(kh, bk / "collector-known_hosts.orig")
        else:
            (bk / "collector-known_hosts.created").write_text("", encoding="utf-8")
        (bk / "collector-known_hosts.path").write_text(str(kh), encoding="utf-8")
    kh.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    text = kh.read_text(encoding="utf-8") if kh.is_file() else ""
    if text and not text.endswith("\n"):
        text += "\n"
    tmp = kh.with_name(kh.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text + f"{alias} {KTYPE} {match[0]}\n")
    os.replace(tmp, kh)
    os.chmod(kh, 0o600)
    print(f"{a.mac}: host key {a.fingerprint} pinned for the collector (HostKeyAlias {alias})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
