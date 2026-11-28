"""S16 (0.6.0): read-only collection of ``sshush keys --json`` and the SSHush handoff runner for the Keys card.

``collect()`` runs ``sshush --state <scratch> keys --json`` (no pty, stdin closed, no forwarding, 15 s limit),
validates and scrubs it with ``ops_core.keys`` and writes the ``ops-keys/1`` record atomically (mode ``0600``) as
``keys.json`` in the collector cache. Unparsable, schema-failing or scrub-failing output is stored as
``invalid-keys`` (a short reason), never as raw text. ``keys.json`` is a routine collector write: it never expires a
pending approval.

``SshushCli.preview()`` runs a Keys-card action's SSHush verb **without** ``--confirm`` (SSHush prints its own preview
and the typed approval it wants, then stops); ``SshushCli.apply()`` reruns the same verb with ``--confirm <typed>``
only after the typed phrase matched. Ops Centre never generates, installs or rewrites keys itself. David's real SSHush
state (inside the real HOME) is refused; S16 never sets the opt-in.
"""

from __future__ import annotations

import os
import pwd
import subprocess
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ops_core.keys import invalid, parse_keys_output, refuse_real_state

TIMEOUT_S = 15.0
SAFE_PATH = "/usr/bin:/bin:/usr/sbin:/sbin"


def real_home() -> str:
    """The account's real HOME from the password database (a test's HOME override does not change it)."""
    return pwd.getpwuid(os.getuid()).pw_dir


@dataclass
class Ran:
    code: int
    out: str


class SshushCli:
    """Runs the SSHush 1.1.0 CLI against a scratch state folder (and scratch HOME when given)."""

    def __init__(self, sshush: str | Path, state: str | Path, home: str | Path | None = None,
                 allow_real: bool = False, timeout_s: float = TIMEOUT_S,
                 clipboard_dir: str | Path | None = None) -> None:
        self.sshush = str(sshush)
        self.state = refuse_real_state(state, real_home(), allow_real)
        self.home = refuse_real_state(home, real_home(), allow_real) if home else None
        self.timeout_s = timeout_s
        # tests / evidence: a scratch folder holding a clipboard stand-in, put first on PATH
        self.clipboard_dir = str(refuse_real_state(clipboard_dir, real_home(), allow_real)) if clipboard_dir else None

    def _env(self) -> dict[str, str]:
        dirs = ([self.clipboard_dir] if self.clipboard_dir else []) + [str(Path(self.sshush).parent), SAFE_PATH]
        env = {"PATH": os.pathsep.join(dirs), "LANG": "C.UTF-8",
               "NO_COLOR": "1", "TERM": "dumb"}
        env["HOME"] = str(self.home or self.state.parent)
        return env

    def run(self, words: Sequence[str]) -> Ran:
        argv = [self.sshush, "--state", str(self.state), *words]
        try:
            done = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
                                  timeout=self.timeout_s, env=self._env(), start_new_session=True)
        except subprocess.TimeoutExpired:
            return Ran(124, "sshush did not answer in time")
        except OSError:
            return Ran(127, "sshush is not installed at that path")
        return Ran(done.returncode, (done.stdout or "") + (done.stderr or ""))

    def keys_json(self, now: datetime | None = None) -> dict[str, Any]:
        r = self.run(["keys", "--json"])
        if r.code != 0:
            return invalid(f"sshush keys --json exited {r.code}", now)
        return parse_keys_output(r.out, now)

    def preview(self, words: Sequence[str]) -> Ran:
        """SSHush's own preview: the verb with no ``--confirm`` and no TTY (SSHush stops after printing it)."""
        return self.run(list(words))

    def apply(self, words: Sequence[str], typed: str) -> Ran:
        return self.run([*words, "--confirm", typed])


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-keys-", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def collect(cli: SshushCli, out: Path | None = None, now: datetime | None = None) -> dict[str, Any]:
    """One read-only keys collection: the validated ``ops-keys/1`` record (written to ``out`` when given)."""
    import json

    doc = cli.keys_json(now or datetime.now(UTC))
    if out is not None:
        write_atomic(out, json.dumps(doc, separators=(",", ":")) + "\n")
    return doc
