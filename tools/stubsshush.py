"""S16 / S16.1 test and evidence stub of the SSHush 1.1.2 CLI surface the Keys card hands off to (scratch state only).

It answers ``keys --json`` (``sshush-keys/1`` with ``n_keys``, like SSHush 1.1.2), ``keys retire FP`` and ``keys
copy-public FP`` (the stand-in public line goes only to whatever ``pbcopy`` is first on PATH) and the verbs ``mesh keys``,
``mesh ops-keys``, ``mesh rekey --purpose P`` / ``--undo RK`` and ``mesh authkeys install|remove --to H --via V`` the
way SSHush does: without ``--confirm`` it prints a preview and ``Preview only. To apply: --confirm "APPROVE ..."`` and
exits 3; with the exact phrase it changes its scratch ``stub.json``; with a wrong phrase it exits 1 and changes nothing.
Every call is appended to ``calls.log`` in the state folder. It never holds a real key: fingerprints are derived from
names, and the one "public key" line in the authkeys preview is a fixed, obviously fake placeholder used to prove the
card withholds key text.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import stat
import sys
from pathlib import Path
from typing import Any

FAKE_PUB = "ssh-ed25519 " + "AAAAC3NzaC1lZDI1NTE5" + "AAAAIStubStubStubStubStubStubStubStubStubStub" + " stub@scratch"


def fp(name: str) -> str:
    return "SHA256:" + base64.b64encode(hashlib.sha256(name.encode()).digest()).decode().rstrip("=")


def key(kid: str, purpose: str, created: str, *, passphrase: bool = False, retired: bool = False,
        installed: list[str] | None = None, age_s: int = 3600, pending: str | bool = False,
        comment: str = "") -> dict[str, Any]:
    return {"id": kid, "purpose": purpose, "type": "ed25519", "fingerprint": fp(kid),
            "comment": comment or f"{purpose}@botmachine", "created_at": created, "has_passphrase": passphrase,
            "retired": retired, "installed_on": installed or [], "age_s": age_s, "rekey_pending": pending}


def fixture_keys() -> list[dict[str, Any]]:
    """Several rows: active, passphrase, retired, pending rekey, and the three restricted Ops keys."""
    return [
        key("key_admin1", "mesh-admin", "2026-11-20T09:15:00-05:00", passphrase=True,
            installed=["airhub", "alphapro"], age_s=8 * 86400 + 3 * 3600),
        key("key_sync1", "mesh-sync", "2026-11-01T08:00:00-04:00", retired=True, installed=["airhub"],
            age_s=27 * 86400),
        key("key_sync2", "mesh-sync", "2026-11-27T22:40:00-05:00", installed=["alphapro"], age_s=6 * 3600 + 20 * 60,
            pending="rk_0a1b2c3d4e5f"),
        key("key_tasks1", "mesh-tasks", "2026-11-20T09:16:00-05:00", installed=["airhub", "alphapro", "airclient"],
            age_s=8 * 86400),
        key("key_opsread1", "ops-read", "2026-11-26T11:02:00-05:00", installed=["airhub"], age_s=2 * 86400),
        key("key_opsact1", "ops-act", "2026-11-26T11:02:05-05:00", age_s=2 * 86400),
        key("key_opsmodels1", "ops-models", "2026-11-26T11:02:09-05:00", age_s=45 * 60),
    ]


SCRIPT = '''#!{python}
import sys
sys.path.insert(0, {tools!r})
from stubsshush import main
raise SystemExit(main(sys.argv[1:]))
'''


def install(folder: Path, keys: list[dict[str, Any]] | None = None, raw: str | None = None) -> tuple[Path, Path]:
    """Write the stub executable and its scratch state (mode 0700); returns ``(sshush, state)``."""
    folder.mkdir(parents=True, exist_ok=True)
    os.chmod(folder, 0o700)
    exe = folder / "sshush"
    exe.write_text(SCRIPT.format(python=sys.executable, tools=str(Path(__file__).resolve().parent)), encoding="utf-8")
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    state = folder / "state"
    state.mkdir(mode=0o700, exist_ok=True)
    doc: dict[str, Any] = {"keys": fixture_keys() if keys is None else keys, "n": 0}
    if raw is not None:
        doc["raw"] = raw
    (state / "stub.json").write_text(json.dumps(doc), encoding="utf-8")
    return exe, state


def calls(state: Path) -> list[str]:
    p = state / "calls.log"
    return p.read_text(encoding="utf-8").splitlines() if p.exists() else []


def _phrase(words: list[str]) -> tuple[str, list[str]]:
    if words[:2] == ["keys", "retire"] and len(words) == 3:
        return f"APPROVE RETIRE {words[2]}", [f"Retire key {words[2]}", "  the key file is kept and never deleted",
                                              "  Undo: sshush undo apply <change_id> (APPROVE UNDO <id>) un-retires it."]
    if words[:2] == ["keys", "copy-public"] and len(words) == 3:
        return f"APPROVE COPY PUBLIC {words[2]}", [f"Copy the public key for {words[2]} to the clipboard.",
                                                   "  one line, public only; the private key is never read."]
    if words[:2] == ["mesh", "keys"]:
        return "APPROVE NEW KEYS mesh-admin,mesh-sync,mesh-tasks", [
            "Create ed25519 keys in the SSHush state directory (0600):", "  mesh-admin", "  mesh-sync", "  mesh-tasks"]
    if words[:2] == ["mesh", "ops-keys"]:
        return "APPROVE NEW KEYS ops-read,ops-act,ops-models", [
            "Create the restricted Ops Centre keys:", "  ops-read (ops-agent read-only)", "  ops-act (refuse-only)",
            "  ops-models (127.0.0.1:11434 and 127.0.0.1:1234 only)"]
    if words[:2] == ["mesh", "rekey"] and "--undo" in words:
        rid = words[words.index("--undo") + 1]
        return f"APPROVE UNDO REKEY {rid}", [f"Undo rekey {rid}: the new key is retired, the old key comes back."]
    if words[:2] == ["mesh", "rekey"] and "--purpose" in words:
        p = words[words.index("--purpose") + 1]
        return f"APPROVE REKEY {p}", [f"Rekey {p}: retire the active key (kept), create a new one; undo is possible."]
    if words[:2] == ["mesh", "authkeys"]:
        mode, host = words[2], words[words.index("--to") + 1]
        via = words[words.index("--via") + 1] if "--via" in words else "lan"
        sha = hashlib.sha256(f"{mode}|{host}|{via}".encode()).hexdigest()[:12]
        return f"APPROVE KEYS {host} {sha}", [
            f"{mode.title()} this Mac's mesh block in {host}:~/.ssh/authorized_keys (via {via}):",
            "# >>> sshush mesh botmachine >>>", FAKE_PUB, "# <<< sshush mesh botmachine <<<",
            "The block is backed up first; undo restores the exact bytes."]
    return "", []


def _apply(doc: dict[str, Any], words: list[str]) -> str:
    keys: list[dict[str, Any]] = doc["keys"]
    doc["n"] = int(doc.get("n", 0)) + 1
    n = doc["n"]
    when = f"2026-11-28T10:{n:02d}:00-05:00"
    if words[:2] == ["keys", "retire"]:
        for k in keys:
            if k["fingerprint"] == words[2]:
                k["retired"] = True
        return f"retired {words[2]}. Undo: sshush undo apply ch_stub{n:04d}"
    if words[:2] == ["keys", "copy-public"]:
        import shutil
        import subprocess

        pb = shutil.which("pbcopy")
        if not pb:
            raise RuntimeError("clipboard: could not copy to the clipboard (no pbcopy and no tty for OSC 52)")
        subprocess.run([pb], input=FAKE_PUB, text=True, check=True)
        return f"copied public key for {words[2]}"
    if words[:2] in (["mesh", "keys"], ["mesh", "ops-keys"]):
        names = ("mesh-admin", "mesh-sync", "mesh-tasks") if words[1] == "keys" else ("ops-read", "ops-act",
                                                                                        "ops-models")
        for p in names:
            keys.append(key(f"key_{p.replace('-', '')}_n{n}", p, when, age_s=0))
        return f"created {len(names)} key(s)"
    if words[:2] == ["mesh", "rekey"] and "--undo" in words:
        rid = words[words.index("--undo") + 1]
        for k in keys:
            if k["rekey_pending"] == rid:
                k["retired"], k["rekey_pending"] = True, False
        return f"undid {rid}"
    if words[:2] == ["mesh", "rekey"]:
        p = words[words.index("--purpose") + 1]
        for k in keys:
            if k["purpose"] == p and not k["retired"]:
                k["retired"] = True
        keys.append(key(f"key_{p.replace('-', '')}_r{n}", p, when, age_s=0, pending=f"rk_stub{n:04d}"))
        return f"rekeyed {p}: rk_stub{n:04d}"
    mode, host = words[2], words[words.index("--to") + 1]
    for k in keys:
        if str(k["purpose"]).startswith("mesh-") and not k["retired"]:
            if mode == "install" and host not in k["installed_on"]:
                k["installed_on"].append(host)
            if mode == "remove" and host in k["installed_on"]:
                k["installed_on"].remove(host)
    return f"{mode}ed this Mac's mesh block on {host}"


def main(argv: list[str]) -> int:
    if argv[:1] != ["--state"] or len(argv) < 3:
        print("stub sshush: --state DIR required", file=sys.stderr)
        return 2
    state, words = Path(argv[1]), argv[2:]
    with (state / "calls.log").open("a", encoding="utf-8") as fh:
        fh.write(" ".join(words) + "\n")
    doc = json.loads((state / "stub.json").read_text(encoding="utf-8"))
    if words == ["keys", "--json"]:
        if "raw" in doc:
            sys.stdout.write(doc["raw"])
            return 0
        out = {"schema": "sshush-keys/1", "app": "sshush", "version": "1.1.2",
               "checked_at": "2026-11-28T15:00:00Z", "n_keys": len(doc["keys"]), "keys": doc["keys"]}
        sys.stdout.write(json.dumps(out, indent=2) + "\n")
        return 0
    typed = None
    if "--confirm" in words:
        i = words.index("--confirm")
        typed = words[i + 1] if i + 1 < len(words) else ""
        words = words[:i] + words[i + 2:]
    if words[:1] == ["keys"] and len(words) == 3 and words[1] in ("retire", "copy-public"):
        row = next((k for k in doc["keys"] if k["fingerprint"] == words[2]), None)
        if row is None:
            print(f"refused: no key with fingerprint {words[2]}; nothing was changed", file=sys.stderr)
            return 1
        if words[1] == "retire" and row["retired"]:
            print(f"refused: {words[2]} is already retired; nothing was changed", file=sys.stderr)
            return 1
    phrase, preview = _phrase(words)
    if not phrase:
        print("stub sshush: unknown command", file=sys.stderr)
        return 2
    if typed is None:
        print("\n".join(preview))
        print(f'Preview only. To apply: --confirm "{phrase}"')
        return 3
    if typed != phrase:
        print("typed confirmation does not match the preview; nothing was changed", file=sys.stderr)
        return 1
    try:
        msg = _apply(doc, words)
    except RuntimeError as exc:
        print(f"refused: {exc}; nothing was printed", file=sys.stderr)
        return 1
    (state / "stub.json").write_text(json.dumps(doc), encoding="utf-8")
    print(msg)
    return 0
