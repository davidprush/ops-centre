"""S25 (0.12.0): the collector's own rotating log, ``~/Library/Logs/ops-centre/collector.log`` by default.

Size rotation (``log_max_bytes``, ``log_backups`` in collector.toml), files 0600 in a 0700 folder. Every message goes
through :func:`clean` first: endpoint names, IPv4 / IPv6 addresses, ``user@host`` forms, ssh key text and private-key
blocks are replaced, then the shared secret scrubber runs. The collector only logs Mac ids, states, endpoint kinds
(thunderbolt / wifi / alias / local) and counts.
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import re
from collections.abc import Iterable
from pathlib import Path

from ops_core.scrub import scrub

LOGGER = "ops_collector"
PRIVATE_KEY = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)", re.S)
KEY_TEXT = re.compile(r"\b(?:ssh-(?:ed25519|rsa|dss)|ecdsa-sha2-\S+|sk-\S+@openssh\.com)\s+[A-Za-z0-9+/=]{16,}|"
                      r"\bAAAA[A-Za-z0-9+/]{16,}={0,3}")
IPV4 = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])")
IPV6 = re.compile(r"(?<![\w:])(?:[0-9A-Fa-f]{1,4}:){7}[0-9A-Fa-f]{1,4}(?![\w:])|"
                  r"(?<![\w:])(?:[0-9A-Fa-f]{1,4}(?::[0-9A-Fa-f]{1,4}){0,6})?::(?:[0-9A-Fa-f]{1,4}(?::[0-9A-Fa-f]{1,4}){0,6})?"
                  r"(?:%\w+)?(?![\w:])")
USER_AT_HOST = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)*\b")
HOSTNAME = re.compile(r"\b[\w-]+(?:\.[\w-]+)*\.(?:local|lan|home|internal|arpa|test|invalid|example|com|net|org)\b",
                      re.I)


def clean(text: str, names: Iterable[str] = ()) -> str:
    out = PRIVATE_KEY.sub("<private key removed>", text)
    out = KEY_TEXT.sub("<key>", out)
    for n in sorted({n for n in names if n and len(n) > 1}, key=len, reverse=True):
        out = re.sub(rf"(?<![\w.-]){re.escape(n)}(?![\w-])", "<endpoint>", out, flags=re.I)
    out = USER_AT_HOST.sub("<user@host>", out)
    out = IPV4.sub("<address>", out)
    out = IPV6.sub(lambda m: m.group(0) if m.group(0) == "::" else "<address>", out)
    out = HOSTNAME.sub("<host>", out)
    return scrub(out)[0]


class _Clean(logging.Filter):
    def __init__(self, names: Iterable[str]) -> None:
        super().__init__()
        self.names = list(names)

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = clean(record.getMessage(), self.names)
        record.args = None
        return True


class PrivateRotatingFileHandler(logging.handlers.RotatingFileHandler):
    """A RotatingFileHandler whose files are created 0600."""

    def _open(self):  # type: ignore[no-untyped-def]
        fd = os.open(self.baseFilename, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        os.chmod(self.baseFilename, 0o600)
        return os.fdopen(fd, "a", encoding=self.encoding or "utf-8")


def setup(path: str, max_bytes: int, backups: int, names: Iterable[str] = ()) -> logging.Logger:
    """The ``ops_collector`` logger writing to ``path`` (replacing any handler an earlier call added)."""
    log = logging.getLogger(LOGGER)
    for h in list(log.handlers):
        log.removeHandler(h)
        h.close()
    log.propagate = False
    log.setLevel(logging.INFO)
    if not path:
        log.addHandler(logging.NullHandler())
        return log
    p = Path(path).expanduser()
    p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(p.parent, 0o700)
    h = PrivateRotatingFileHandler(str(p), maxBytes=max(1024, int(max_bytes)), backupCount=max(1, int(backups)),
                                   encoding="utf-8")
    h.addFilter(_Clean(names))
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%dT%H:%M:%S%z"))
    log.addHandler(h)
    return log
