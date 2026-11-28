"""S16.1: read SSHush 1.1.2's ``sshush mesh ops-act --to <mac> --command act --json`` answer (``sshush-ops-act/1``).

The paste blocks pipe that JSON here so David sees one plain line and the block knows what to do next:

* ``status: done`` with ``noop: true`` (no ``change_id``): already applied; nothing to approve (exit 0);
* ``status: preview`` with a phrase: a new line or a 1.1.1 bare-name migration; type the phrase (exit 10);
* ``status: done`` with a ``change_id``: changed; the undo command is printed (exit 0);
* ``status: refused`` or anything malformed: stop (exit 3).

``agent_present: false`` stops before any approval (exit 4): install ``~/.local/bin/ops-agent`` first, because the
forced command runs with ``PATH=/usr/bin:/bin:/usr/sbin:/sbin`` and needs that absolute path. No key text is read or
printed (the JSON carries fingerprints and option strings only).
"""

from __future__ import annotations

import json
import re
from typing import Any

SCHEMA = "sshush-ops-act/1"
EXIT_OK, EXIT_REFUSED, EXIT_NO_AGENT, EXIT_NEEDS_APPROVAL = 0, 3, 4, 10
PHRASE = re.compile(r"^APPROVE OPS-ACT (?P<mac>[a-z0-9][a-z0-9-]{0,40}) [0-9a-f]{16}$")
CHANGE_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
ACT_TAIL = re.compile(r'command="(?P<path>/[^"]*/\.local/bin/ops-agent) (?P<mode>act|act-gate)"')
BARE = re.compile(r'command="ops-agent (act|act-gate)"')


def interpret(text: str, mac: str, want: str = "act") -> tuple[int, str]:
    """``(exit code, one line for David)`` for one ``sshush-ops-act/1`` answer about ``mac``."""
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    try:
        doc: Any = json.loads(lines[-1]) if lines else None
    except ValueError:
        doc = None
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        return EXIT_REFUSED, "STOP: not an sshush-ops-act/1 answer (is SSHush 1.1.2 installed?)"
    if doc.get("target") != mac:
        return EXIT_REFUSED, f"STOP: the answer is about {str(doc.get('target'))[:40]!r}, not {mac}"
    status = doc.get("status")
    if status == "refused":
        return EXIT_REFUSED, f"STOP: SSHush refused ops-act on {mac} (see its message above); nothing changed"
    new = str(doc.get("new") or "")
    m = ACT_TAIL.search(new)
    if not m or m.group("mode") != want:
        return EXIT_REFUSED, f"STOP: the new ops-act option is not the absolute ~/.local/bin/ops-agent {want} form"
    if status == "done" and doc.get("noop") is True and "change_id" not in doc:
        return EXIT_OK, f"OK: {mac} already runs {m.group('path')} {want} for ops-act (no-op, nothing to approve)"
    if doc.get("agent_present") is not True:
        return EXIT_NO_AGENT, (f"STOP: ops-agent is not at ~/.local/bin/ops-agent on {mac} yet; run that Mac's "
                               "install block first, then preview again")
    if status == "preview":
        phrase = str(doc.get("phrase") or "")
        pm = PHRASE.match(phrase)
        if not pm or pm.group("mac") != mac:
            return EXIT_REFUSED, "STOP: the preview phrase is not 'APPROVE OPS-ACT <mac> <16 hex>'"
        kind = "migration of the 1.1.1 bare-name line" if BARE.search(str(doc.get("current") or "")) \
            else "new ops-act line"
        return EXIT_NEEDS_APPROVAL, (f"APPROVE ({kind}): sshush mesh ops-act --to {mac} --command {want} "
                                     f'--confirm "{phrase}"')
    if status == "done":
        cid = str(doc.get("change_id") or "")
        if not CHANGE_ID.match(cid):
            return EXIT_REFUSED, "STOP: done without a change_id or noop flag"
        return EXIT_OK, f"OK: {mac} ops-act now runs {m.group('path')} {want}. Undo: sshush undo apply {cid}"
    return EXIT_REFUSED, f"STOP: unknown status {str(status)[:20]!r}"
