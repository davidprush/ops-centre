"""ops-peers/1: Ops's own peer list (F5).

Stdlib only. The install block reads this file instead of SSHush's folders or a key list inside the script.
BotMachine generates it (tools/gen-peers.py) from the collected ops-read public keys and the host map; it ships in
the kit with a pinned sha256. Only public keys and their fingerprints are in it, never private key material.
"""

from __future__ import annotations

import base64
import hashlib
import ipaddress
import re
import tomllib
from datetime import UTC, datetime, timedelta
from typing import Any

SCHEMA = "ops-peers/1"
SOURCE_HOST = "botmachine"
HOST_NAMES = ("airhub", "alphapro", "airclient", "botmachine", "mediaserver")  # same five as ops-hostmap/1
KEY_TYPE = "ssh-ed25519"
MAX_AGE_DAYS = 30
_HOST_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,62})(?:\.[A-Za-z0-9-]{1,63})*$")
_USER_RE = re.compile(r"^[a-z_][a-z0-9_.-]{0,31}$")
_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_FP_RE = re.compile(r"^SHA256:[A-Za-z0-9+/]{43}$")
PEER_KEYS = ("name", "host", "user", "port", "ssh_key_type", "public_key", "fingerprint_sha256")
OPTIONAL_KEYS = ("tb_host", "enrolled")  # tb_host: Thunderbolt link-local address; enrolled=false: listed host with no ops-read key
KEY_FIELDS = ("ssh_key_type", "public_key", "fingerprint_sha256")
_TB_PREFIX = (169, 254)  # Thunderbolt link-local 169.254/16, compared as octets (no address literal in the source)


class PeersError(ValueError):
    """The peer list is malformed; the caller must stop and change nothing."""


def fingerprint(blob: str) -> str:
    """OpenSSH SHA256 fingerprint of a base64 public key blob (same text ssh-keygen -lf prints)."""
    raw = base64.b64decode(blob, validate=True)
    return "SHA256:" + base64.b64encode(hashlib.sha256(raw).digest()).decode().rstrip("=")


def _ed25519_ok(blob: str) -> bool:
    try:
        raw = base64.b64decode(blob, validate=True)
    except ValueError:
        return False
    n = int.from_bytes(raw[:4], "big")
    if raw[4:4 + n] != KEY_TYPE.encode():
        return False
    rest = raw[4 + n:]
    return len(rest) == 4 + 32 and int.from_bytes(rest[:4], "big") == 32


def _is_ip(text: str) -> bool:
    try:
        ipaddress.ip_address(text)
        return True
    except ValueError:
        return False


def validate(doc: Any) -> dict[str, Any]:
    if not isinstance(doc, dict):
        raise PeersError("not a table")
    extra = set(doc) - {"schema", "generated_at", "source_host", "peer"}
    if extra:
        raise PeersError("unknown top-level keys: " + ", ".join(sorted(extra)))
    if doc.get("schema") != SCHEMA:
        raise PeersError("schema is not " + SCHEMA)
    ts = doc.get("generated_at")
    if not isinstance(ts, str) or not _TS_RE.match(ts):
        raise PeersError("generated_at must be an ISO UTC time like 2026-12-16T22:00:00Z")
    if doc.get("source_host") != SOURCE_HOST:
        raise PeersError("source_host must be " + SOURCE_HOST)
    peers = doc.get("peer")
    if not isinstance(peers, list) or not peers or len(peers) > len(HOST_NAMES):
        raise PeersError("peer must be a list of 1 to 5 entries")
    seen: set[str] = set()
    for p in peers:
        if not isinstance(p, dict):
            raise PeersError("each peer must be a table")
        enrolled = p.get("enrolled", True)
        if not isinstance(enrolled, bool):
            raise PeersError("enrolled must be true or false")
        need = set(PEER_KEYS) if enrolled else {"name", "host", "user", "port"}
        missing = need - set(p)
        extra_p = set(p) - need - set(OPTIONAL_KEYS)
        if missing or extra_p or (not enrolled and set(p) & set(KEY_FIELDS)):
            raise PeersError("each peer needs exactly: " + ", ".join(sorted(need)) + " (plus optional " + ", ".join(OPTIONAL_KEYS) + ")")
        name = p["name"]
        if name not in HOST_NAMES or name in seen:
            raise PeersError(f"peer name {name!r} is not one of the host-map hosts or is repeated")
        seen.add(name)
        host = p["host"]
        if not isinstance(host, str) or _is_ip(host) or not _HOST_RE.match(host):
            raise PeersError(f"{name}: host must be a host name (no IP addresses)")
        if not isinstance(p["user"], str) or not _USER_RE.match(p["user"]):
            raise PeersError(f"{name}: bad user")
        port = p["port"]
        if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
            raise PeersError(f"{name}: bad port")
        if "tb_host" in p:
            tb = p["tb_host"]
            try:
                addr = ipaddress.ip_address(tb) if isinstance(tb, str) else None
                tb_ok = addr is not None and addr.version == 4 and tuple(addr.packed[:2]) == _TB_PREFIX
            except ValueError:
                tb_ok = False
            if not tb_ok:
                raise PeersError(f"{name}: tb_host must be a 169.254.x.x Thunderbolt link-local address")
        if not enrolled:
            continue
        if p["ssh_key_type"] != KEY_TYPE:
            raise PeersError(f"{name}: ssh_key_type must be {KEY_TYPE}")
        if not isinstance(p["public_key"], str) or not _ed25519_ok(p["public_key"]):
            raise PeersError(f"{name}: public_key is not an ed25519 public key blob")
        fp = p["fingerprint_sha256"]
        if not isinstance(fp, str) or not _FP_RE.match(fp) or fp != fingerprint(p["public_key"]):
            raise PeersError(f"{name}: fingerprint_sha256 does not match public_key")
    return doc


def loads(text: str) -> dict[str, Any]:
    try:
        doc = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise PeersError(f"not valid TOML: {exc}") from None
    return validate(doc)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def stale_reasons(doc: dict[str, Any], own_fingerprint: str | None, now: datetime | None = None,
                  max_age_days: int = MAX_AGE_DAYS) -> list[str]:
    """Empty when the list is usable on this Mac. Messages carry fingerprints only."""
    now = now or datetime.now(UTC)
    made = datetime.strptime(doc["generated_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    out = []
    if now - made > timedelta(days=max_age_days):
        out.append(f"the peer list is older than {max_age_days} days (generated {doc['generated_at']})")
    if made - now > timedelta(minutes=10):
        out.append(f"the peer list is dated in the future ({doc['generated_at']})")
    fps = {p["fingerprint_sha256"] for p in doc["peer"] if p.get("enrolled", True)}
    if not own_fingerprint:
        out.append("this Mac has no ops-read key, so its fingerprint cannot be checked against the list")
    elif own_fingerprint not in fps:
        out.append(f"this Mac's ops-read key {own_fingerprint} is not in the peer list")
    return out


def dumps(doc: dict[str, Any]) -> str:
    """Deterministic TOML (the generator's output; loads(dumps(d)) == d)."""
    validate(doc)
    lines = [f'schema = "{doc["schema"]}"', f'generated_at = "{doc["generated_at"]}"',
             f'source_host = "{doc["source_host"]}"']
    for p in sorted(doc["peer"], key=lambda q: HOST_NAMES.index(q["name"])):
        lines += ["", "[[peer]]"]
        enrolled = p.get("enrolled", True)
        for k in (PEER_KEYS if enrolled else ("name", "host", "user", "port")):
            v = p[k]
            lines.append(f"{k} = {v}" if k == "port" else f'{k} = "{v}"')
        if "tb_host" in p:
            lines.append(f'tb_host = "{p["tb_host"]}"')
        if "enrolled" in p:
            lines.append("enrolled = " + ("true" if enrolled else "false"))
    return "\n".join(lines) + "\n"
