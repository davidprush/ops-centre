"""S16 (0.6.0): SSHush key metadata (``sshush-keys/1``) and the Keys-card handoff records.

SSHush 1.1.0 is the source of record. ``validate_keys()`` checks a ``sshush keys --json`` document field by field and
runs the scrubber; anything that fails either becomes an ``invalid-keys`` record that carries a short reason and never
the raw text. Only the allowlisted metadata fields survive (``purpose``, ``type``, the SHA-256 ``fingerprint``,
``comment``, ``created_at``, ``has_passphrase``, ``retired``, ``installed_on`` names, ``age_s``, ``rekey_pending``);
private or public key text, ``private_path``, ``public_text``, PEM / OpenSSH headers and key blobs are refused.

``n_keys`` is optional: SSHush 1.1.0 does not emit it, so the count is taken from ``keys`` (a reported ``n_keys``
that disagrees with the array is invalid).

Key *changes* are never made here. ``handoff_argv()`` names the SSHush 1.1.0 CLI verb for a Keys-card action,
``parse_phrase()`` reads the typed approval SSHush's own preview asks for, ``build_handoff()`` records the plan (bound
to its sha256) and ``HandoffJournal`` keeps the mode-``0600`` scrubbed journal (fingerprints only). 0.7.0 (S16.1,
SSHush 1.1.2): Retire (``sshush keys retire <fp>``, ``APPROVE RETIRE <fp>``) and Copy public key (``sshush keys
copy-public <fp>``, ``APPROVE COPY PUBLIC <fp>``) are real handoffs; SSHush copies to the clipboard and never prints
key text. A forbidden field is reported generically (its name is never echoed).
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .scrub import scan_obj, scrub, scrub_obj

SCHEMA = "sshush-keys/1"
CACHE_SCHEMA = "ops-keys/1"
HANDOFF_SCHEMA = "ops-keys-handoff/1"
INVALID = "invalid-keys"
FIELDS: tuple[str, ...] = ("id", "purpose", "type", "fingerprint", "comment", "created_at", "has_passphrase",
                           "retired", "installed_on", "age_s", "rekey_pending")
FORBIDDEN_FIELDS: frozenset[str] = frozenset({
    "private_path", "public_text", "private_key", "public_key", "private", "public", "passphrase", "pem", "blob",
    "key_text", "key", "secret", "token"})
KEY_TEXT = re.compile(
    r"BEGIN OPENSSH|PRIVATE KEY|BEGIN [A-Z ]*KEY|"
    r"(?:ssh-(?:ed25519|rsa|dss)|ecdsa-sha2-nistp\d+|sk-ssh-ed25519@openssh\.com)\s+AAAA|"
    r"AAAAC3NzaC1lZDI1NTE5|AAAAB3NzaC1yc2E|b3BlbnNzaC1rZXktdjE")
FINGERPRINT = re.compile(r"^SHA256:[A-Za-z0-9+/]{43}$")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$")
REKEY_ID = re.compile(r"^rk_[A-Za-z0-9_-]{1,40}$")
PHRASE = re.compile(r'--confirm "(APPROVE [^"\n]{1,200})"')
COMING = "coming with SSHush 1.1.1"
CREATE_SETS: dict[str, tuple[str, ...]] = {"mesh": ("mesh", "keys"), "ops": ("mesh", "ops-keys")}
PURPOSES: tuple[str, ...] = ("mesh-admin", "mesh-sync", "mesh-tasks", "ops-read", "ops-act", "ops-models")
# Keys-card actions that hand off to a SSHush 1.1.0 CLI verb, with the typed-approval form SSHush prints.
KEY_ACTIONS: dict[str, str] = {
    "keys-create": "APPROVE NEW KEYS ", "keys-rekey": "APPROVE REKEY ", "keys-undo-rekey": "APPROVE UNDO REKEY ",
    "keys-install": "APPROVE KEYS ", "keys-remove": "APPROVE KEYS ",
    "keys-retire": "APPROVE RETIRE ", "keys-copy-public": "APPROVE COPY PUBLIC "}
# S16.1: nothing is disabled any more (SSHush 1.1.2 has CLI verbs for Retire and Copy public key).
DISABLED_KEY_ACTIONS: dict[str, str] = {}
FINGERPRINT_ACTIONS: dict[str, tuple[str, ...]] = {"keys-retire": ("keys", "retire"),
                                                   "keys-copy-public": ("keys", "copy-public")}
UNDO = re.compile(r"sshush undo apply ([A-Za-z0-9_-]{1,64})")
JOURNAL_NAME = "keys-handoff.jsonl"


class KeysRefused(ValueError):
    """A Keys-card request that is refused (the message never carries key material)."""


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def has_key_text(obj: Any) -> bool:
    """True when any string (keys included) in ``obj`` looks like private or public key text."""
    if isinstance(obj, str):
        return bool(KEY_TEXT.search(obj))
    if isinstance(obj, Mapping):
        return any(has_key_text(str(k)) or has_key_text(v) for k, v in obj.items())
    if isinstance(obj, (list, tuple)):
        return any(has_key_text(v) for v in obj)
    return False


def invalid(reason: str, now: datetime | None = None) -> dict[str, Any]:
    """The ``invalid-keys`` record: a short reason only, never the document's text."""
    when = (now or datetime.now(UTC)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"schema": CACHE_SCHEMA, "state": INVALID, "reason": reason[:120], "checked_at": when, "n_keys": 0,
            "keys": []}


def _is_address(name: str) -> bool:
    try:
        ipaddress.ip_address(name)
    except ValueError:
        return name.lower().endswith(".local")
    return True


def _key_errors(i: int, k: Any) -> str:
    if not isinstance(k, Mapping):
        return f"keys[{i}] is not an object"
    bad = sorted(set(map(str, k)) & FORBIDDEN_FIELDS)
    if bad:
        return f"keys[{i}] carries a field that is not allowed (key material is never accepted)"
    missing = [f for f in FIELDS if f not in k]
    if missing:
        return f"keys[{i}] is missing {missing[0]}"
    for f in ("id", "purpose", "type", "fingerprint", "comment", "created_at"):
        if not isinstance(k[f], str):
            return f"keys[{i}].{f} is not a string"
    for f in ("has_passphrase", "retired"):
        if not isinstance(k[f], bool):
            return f"keys[{i}].{f} is not yes/no"
    if not FINGERPRINT.match(k["fingerprint"]):
        return f"keys[{i}].fingerprint is not a SHA-256 fingerprint"
    if not NAME.match(k["id"]) or not NAME.match(k["purpose"]) or not NAME.match(k["type"]):
        return f"keys[{i}] has an unexpected id, purpose or type"
    if len(k["comment"]) > 200:
        return f"keys[{i}].comment is too long"
    try:
        when = datetime.fromisoformat(k["created_at"].replace("Z", "+00:00"))
    except ValueError:
        return f"keys[{i}].created_at is not a time"
    if when.tzinfo is None:
        return f"keys[{i}].created_at has no zone"
    hosts = k["installed_on"]
    if not isinstance(hosts, list) or not all(isinstance(h, str) and NAME.match(h) for h in hosts):
        return f"keys[{i}].installed_on is not a list of member names"
    if any(_is_address(h) for h in hosts):
        return f"keys[{i}].installed_on holds an address, not a member name"
    if isinstance(k["age_s"], bool) or not isinstance(k["age_s"], int) or k["age_s"] < 0:
        return f"keys[{i}].age_s is not a whole number of seconds"
    rp = k["rekey_pending"]
    if not (isinstance(rp, bool) or (isinstance(rp, str) and (rp == "" or REKEY_ID.match(rp)))):
        return f"keys[{i}].rekey_pending is not a rekey id or yes/no"
    return ""


def keys_errors(doc: Any) -> str:
    """The first problem with a ``sshush-keys/1`` document, or ``""``."""
    if not isinstance(doc, Mapping):
        return "not a JSON object"
    if doc.get("schema") != SCHEMA:
        return "not a sshush-keys/1 document"
    if doc.get("app") != "sshush":
        return "app is not sshush"
    if not isinstance(doc.get("version"), str) or not isinstance(doc.get("checked_at"), str):
        return "version or checked_at missing"
    keys = doc.get("keys")
    if not isinstance(keys, list):
        return "keys is not a list"
    if len(keys) > 256:
        return "too many keys"
    n = doc.get("n_keys")
    if n is not None and (isinstance(n, bool) or not isinstance(n, int) or n != len(keys)):
        return "n_keys does not match the keys array"
    bad = sorted(set(map(str, doc)) & FORBIDDEN_FIELDS)
    if bad:
        return "document carries a field that is not allowed (key material is never accepted)"
    for i, k in enumerate(keys):
        why = _key_errors(i, k)
        if why:
            return why
    return ""


def validate_keys(doc: Any, now: datetime | None = None) -> dict[str, Any]:
    """An ``ops-keys/1`` record from a ``sshush keys --json`` document, or ``invalid-keys`` (reason only).

    Order: key text and the scrubber first (a planted private-key block, API key, key-in-URL query or token makes the
    whole document invalid), then the schema, then only the allowlisted fields are copied.
    """
    if has_key_text(doc):
        return invalid("refused: key text in the keys document", now)
    found = scan_obj(doc)
    if found:
        return invalid(f"refused by the scrubber: {found.summary()}", now)
    why = keys_errors(doc)
    if why:
        return invalid(why, now)
    assert isinstance(doc, Mapping)
    keys = [{f: (list(k[f]) if f == "installed_on" else k[f]) for f in FIELDS} for k in doc["keys"]]
    return {"schema": CACHE_SCHEMA, "state": "ok", "reason": "",
            "source": {"schema": SCHEMA, "app": "sshush", "version": str(doc["version"]),
                       "checked_at": str(doc["checked_at"])},
            "checked_at": str(doc["checked_at"]), "n_keys": len(keys),
            "n_keys_reported": doc.get("n_keys") is not None, "keys": keys}


def parse_keys_output(text: str, now: datetime | None = None) -> dict[str, Any]:
    """``validate_keys()`` over raw ``sshush keys --json`` stdout; unparsable output is ``invalid-keys``."""
    if len(text) > 1024 * 1024:
        return invalid("keys output too large", now)
    try:
        doc = json.loads(text)
    except ValueError:
        return invalid("keys output is not JSON", now)
    return validate_keys(doc, now)


def load_cached(doc: Any, now: datetime | None = None) -> dict[str, Any]:
    """Re-check an ``ops-keys/1`` cache record before it is served (the cache is never trusted blindly)."""
    if not isinstance(doc, Mapping) or doc.get("schema") != CACHE_SCHEMA:
        return invalid("no keys record", now) | {"state": "none"}
    if doc.get("state") != "ok":
        clean, _ = scrub(str(doc.get("reason") or "invalid"))
        out = invalid("key text" if KEY_TEXT.search(clean) else clean, now)
        if isinstance(doc.get("checked_at"), str) and re.match(r"^\d{4}-\d\d-\d\dT[\d:]{8}Z$", doc["checked_at"]):
            out["checked_at"] = doc["checked_at"]
        return out
    src = doc.get("source") if isinstance(doc.get("source"), Mapping) else {}
    raw = {"schema": SCHEMA, "app": "sshush", "version": (src or {}).get("version"),
           "checked_at": doc.get("checked_at"), "keys": doc.get("keys")}
    return validate_keys(raw, now)


# ---- handoffs ------------------------------------------------------------------------------------------------------
def refuse_real_state(state_dir: str | Path, real_home: str | Path, allow_real: bool = False) -> Path:
    """The scratch SSHush state folder, or ``KeysRefused`` when it is David's real SSHush state (inside the real
    HOME) and the explicit opt-in is not set. S16 never sets it."""
    p = Path(state_dir).expanduser().resolve()
    home = Path(real_home).expanduser().resolve()
    if not allow_real and (p == home or home in p.parents):
        raise KeysRefused("refused: that SSHush state is inside the real HOME (David's keys); scratch state only")
    return p


# Ops Centre 0.14.0 (ops-core 0.11.2): BotMachine never takes SSHush "Install on host" (that writes the whole mesh key
# block into its authorized_keys). Its read-only ops-read lines come only from the ops-read installer.
OPS_READ_INSTALLER = ("the ops-read installer: paste block-ops-read-keydrop-r4.zsh (through its wrapper) on each Mac, "
                      "then ops-read-install-grokbot-r4.py runs as grokbot on BotMachine")
BOTMACHINE_REFUSAL = ("BotMachine is not an SSHush Install on host target. Its read-only ops-read keys come from "
                      + OPS_READ_INSTALLER + ".")


def is_botmachine(host: str) -> bool:
    """BotMachine under any of its names (``botmachine``, ``botmachine.local``, ``BotMachine-TB``, ``bot-machine``)."""
    return re.sub(r"[^a-z]", "", host.lower()).startswith("botmachine")


def handoff_argv(action: str, params: Mapping[str, Any]) -> list[str]:
    """The SSHush 1.1.0 CLI words for a Keys-card action (without the binary, ``--state`` or ``--confirm``)."""
    if action in DISABLED_KEY_ACTIONS:
        raise KeysRefused(f"{action} is not available: {DISABLED_KEY_ACTIONS[action]}")
    if action == "keys-create":
        which = str(params.get("set") or "mesh")
        if which not in CREATE_SETS:
            raise KeysRefused("create: set must be mesh or ops")
        return list(CREATE_SETS[which]) + (["--admin-no-passphrase"] if which == "mesh" and
                                             params.get("admin_no_passphrase") is True else [])
    if action == "keys-rekey":
        purpose = str(params.get("purpose") or "")
        if purpose not in PURPOSES:
            raise KeysRefused("rekey: unknown purpose")
        return ["mesh", "rekey", "--purpose", purpose] + (["--no-passphrase"] if params.get("no_passphrase") is True
                                                          else [])
    if action == "keys-undo-rekey":
        rid = str(params.get("rekey_id") or "")
        if not REKEY_ID.match(rid):
            raise KeysRefused("undo rekey: not a rekey id (rk_...)")
        return ["mesh", "rekey", "--undo", rid]
    if action in FINGERPRINT_ACTIONS:
        fp = str(params.get("fingerprint") or "")
        if not FINGERPRINT.match(fp):
            raise KeysRefused(f"{action.removeprefix('keys-')}: a SHA-256 fingerprint is required")
        return [*FINGERPRINT_ACTIONS[action], fp]
    if action in ("keys-install", "keys-remove"):
        host = str(params.get("host") or "")
        via = str(params.get("via") or "lan")
        if is_botmachine(host):  # 0.11.2: first, so any spelling of BotMachine gets the right pointer
            raise KeysRefused(BOTMACHINE_REFUSAL)
        if not NAME.match(host) or _is_address(host):
            raise KeysRefused("install / remove: a fleet member name is required (no addresses)")
        if via not in ("lan", "tb"):
            raise KeysRefused("install / remove: via must be lan or tb")
        return ["mesh", "authkeys", action.removeprefix("keys-"), "--to", host, "--via", via]
    raise KeysRefused(f"unknown keys action {action!r}")


def parse_phrase(action: str, output: str) -> str:
    """The typed approval SSHush's preview asks for (``--confirm "APPROVE ..."``), checked against the action's form."""
    m = PHRASE.search(output)
    if not m:
        raise KeysRefused("SSHush printed no typed-approval line for this preview")
    phrase = m.group(1)
    if action in FINGERPRINT_ACTIONS and not FINGERPRINT.match(phrase.removeprefix(KEY_ACTIONS[action])):
        raise KeysRefused("SSHush asked for an unexpected approval form for this action")
    if not phrase.startswith(KEY_ACTIONS[action]) or has_key_text(phrase) or scan_obj(phrase):
        raise KeysRefused("SSHush asked for an unexpected approval form for this action")
    return phrase


def preview_lines(output: str, limit: int = 24) -> list[str]:
    """SSHush's preview text as scrubbed lines. A line that holds key text is withheld whole (never shown)."""
    clean, _ = scrub(output)
    lines = [("[line withheld: key text]" if has_key_text(ln) else ln.rstrip()[:200])
             for ln in clean.splitlines() if ln.strip()]
    return lines[:limit]


def build_handoff(action: str, params: Mapping[str, Any], argv: Sequence[str], preview: Sequence[str], phrase: str,
                  fingerprints: Sequence[str], now: datetime | None = None) -> dict[str, Any]:
    """The handoff plan Ops Centre records: the SSHush verb, its preview and phrase, bound to the plan's sha256."""
    if action not in KEY_ACTIONS:
        raise KeysRefused(f"{action} has no SSHush handoff")
    fps = [f for f in fingerprints if FINGERPRINT.match(f)]
    body = {"schema": HANDOFF_SCHEMA, "action": action,
            "params": {k: v for k, v in params.items() if isinstance(v, str | bool | int)},
            "argv": list(argv), "preview": list(preview), "phrase": phrase, "fingerprints": fps,
            "scope": ("this Mac's whole mesh key block on the target host" if action in ("keys-install", "keys-remove")
                      else "one key, by fingerprint" if action in FINGERPRINT_ACTIONS else ""),
            "created_at": (now or datetime.now(UTC)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}
    clean, _ = scrub_obj(body)
    if has_key_text(clean):
        raise KeysRefused("handoff refused: key text")
    clean["sha256"] = hashlib.sha256(canonical(clean).encode()).hexdigest()
    return dict(clean)


def plan_sha(plan: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical({k: v for k, v in plan.items() if k != "sha256"}).encode()).hexdigest()


def check_typed(plan: Mapping[str, Any], typed: str) -> None:
    """The typed phrase must equal SSHush's phrase for this exact (unchanged) plan."""
    if plan_sha(plan) != plan.get("sha256"):
        raise KeysRefused("plan changed since it was previewed: preview again")
    if not typed or typed != plan.get("phrase"):
        raise KeysRefused("typed approval does not match SSHush's phrase; nothing was changed")


class HandoffJournal:
    """The Keys-card journal: one scrubbed JSON line per event, file mode ``0600`` in a ``0700`` folder.

    Entries carry the action, the plan sha256, the phrase, fingerprints and outcome; never key text (an entry that
    still looks like key material after scrubbing is refused, not written).
    """

    def __init__(self, folder: str | Path) -> None:
        self.folder = Path(folder)
        self.path = self.folder / JOURNAL_NAME

    def write(self, event: str, plan: Mapping[str, Any] | None = None, now: datetime | None = None,
              **extra: str | int | bool) -> dict[str, Any]:
        entry: dict[str, Any] = {"ts": (now or datetime.now(UTC)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                 "event": event}
        if plan is not None:
            entry.update({"action": plan.get("action"), "plan_sha256": plan.get("sha256"),
                          "phrase": plan.get("phrase"), "fingerprints": list(plan.get("fingerprints") or [])})
        entry.update({k: v for k, v in list(extra.items())[:8]})
        clean, _ = scrub_obj(entry)
        if has_key_text(clean):
            raise KeysRefused("journal entry refused: key text")
        self.folder.mkdir(parents=True, exist_ok=True)
        os.chmod(self.folder, 0o700)
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.fchmod(fd, 0o600)
            os.write(fd, (canonical(clean) + "\n").encode())
        finally:
            os.close(fd)
        return dict(clean)

    def entries(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return [json.loads(ln) for ln in self.path.read_text(encoding="utf-8").splitlines() if ln.strip()]
