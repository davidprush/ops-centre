"""S25 (ops-core 0.10.1): one strict ssh policy for the collector and the act engine.

* Every ssh call names its own config with ``-F`` (never ``~/.ssh/config``), offers exactly one identity
  (``IdentitiesOnly=yes``, ``IdentityAgent=none``, so neither the ssh agent nor general keys are used), checks host
  keys strictly (``StrictHostKeyChecking=yes``) against its own known_hosts only (``GlobalKnownHostsFile=/dev/null``),
  and looks a Mac's key up under one ``HostKeyAlias`` per Mac: ``ops-<mac>``.
* :func:`build_trust` writes that known_hosts by re-keying lines from trusted sources (the collector-known_hosts the
  Ops health fix writes, SSHush's own pins, a scratch fleet's file) to ``ops-<mac>``. Two different keys of one type
  for one Mac is a conflict: nothing is trusted for that Mac.
* :func:`classify_failure` turns ssh's exit-255 stderr into one of four honest states. The raw stderr (it names
  addresses) is never kept.

Importing this module starts nothing and reads nothing.
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

ALIAS_PREFIX = "ops-"
SSH = "/usr/bin/ssh"

# exit-255 failure kinds, most informative first (a later endpoint never hides an earlier, better verdict)
HOSTKEY, AUTH, DNS, UNREACHABLE, CLOSED = "hostkey", "auth", "dns", "unreachable", "closed"
FAILURE_RANK = {AUTH: 3, HOSTKEY: 2, CLOSED: 1, UNREACHABLE: 1, DNS: 0}
FAILURE_LABEL = {HOSTKEY: "host key not trusted", AUTH: "key not accepted", DNS: "name does not resolve",
                 UNREACHABLE: "unreachable", CLOSED: "unreachable (the Mac closed the connection)"}

# directives that can run a program, pull in other files or offer other keys: a config carrying one is not used
UNSAFE_DIRECTIVES = frozenset({
    "include", "match", "proxycommand", "proxyjump", "localcommand", "knownhostscommand", "pkcs11provider",
    "securitykeyprovider", "remotecommand", "certificatefile", "addkeystoagent", "identityagent", "permitlocalcommand",
    "forwardagent", "controlmaster", "controlpath", "controlpersist", "sendenv", "setenv", "requesttty",
    "localforward", "remoteforward", "dynamicforward", "tunnel", "tunneldevice", "globalknownhostsfile"})
SAFE_VALUES = {"identityagent": {"none"}, "permitlocalcommand": {"no"}, "forwardagent": {"no"},
               "globalknownhostsfile": {"/dev/null"}}


def host_key_alias(mac: str) -> str:
    """The one ``HostKeyAlias`` the collector and the act engine use for ``mac``."""
    return ALIAS_PREFIX + mac


def quote(value: str) -> str:
    """A double-quoted ssh option value (paths may hold spaces: ``~/Library/Application Support``)."""
    if any(c in value for c in '"\n\r\0'):
        raise ValueError("a path holds a character ssh cannot take")
    return f'"{value}"'


def strict_options(known_hosts: str | Path, alias: str, identity: str | Path | None) -> list[str]:
    """``-o`` options for one strict call. On the command line they win over anything in the ``-F`` config."""
    opts = ["-o", "IdentitiesOnly=yes", "-o", "IdentityAgent=none", "-o", "StrictHostKeyChecking=yes",
            "-o", f"UserKnownHostsFile={quote(str(known_hosts))}", "-o", "GlobalKnownHostsFile=/dev/null",
            "-o", f"HostKeyAlias={alias}", "-o", "CheckHostIP=no", "-o", "UpdateHostKeys=no", "-o", "BatchMode=yes",
            "-o", "PasswordAuthentication=no", "-o", "KbdInteractiveAuthentication=no", "-o", "ForwardAgent=no",
            "-o", "ClearAllForwardings=yes", "-o", "ProxyCommand=none", "-o", "PermitLocalCommand=no",
            "-o", "KnownHostsCommand=none"]
    if identity:
        opts += ["-o", f"IdentityFile={quote(str(identity))}"]
    return opts


CLOSED_HINTS = ("connection closed", "connection reset", "kex_exchange_identification", "banner exchange")
UNREACHABLE_HINTS = ("connect to host", "connection refused", "timed out", "no route to host", "network is unreachable",
                     "host is down", "broken pipe", "mux_client", "control socket", "bad configuration option",
                     "connection to ",
                     # ops-core 0.11.3: ssh rejected its own command line (e.g. an unquoted ControlPath with a space):
                     # no connection was made, so this is never the remote program's exit 255
                     "command-line line 0", "extra arguments at end of line", "garbage at end of line")


def classify_failure(stderr: bytes | str) -> str:
    """The honest state behind an ssh exit 255 (connection-level failure); ``unreachable`` when nothing says more."""
    return connection_failure(stderr) or UNREACHABLE


def connection_failure(stderr: bytes | str) -> str | None:
    """The connection-level failure ssh reported, or ``None`` when stderr carries no ssh error at all: then exit 255
    came from the remote program (``/usr/bin/sample`` exits 255 on a bad argument), so the login worked."""
    e = (stderr.decode("utf-8", "replace") if isinstance(stderr, bytes) else stderr).lower()
    if ("host key verification failed" in e or "remote host identification has changed" in e
            or "host key is known for" in e or "no matching host key type" in e or "host key for" in e
            and "has changed" in e):
        return HOSTKEY
    if "permission denied" in e or "too many authentication failures" in e or "no more authentication" in e:
        return AUTH
    if ("could not resolve hostname" in e or "nodename nor servname" in e or "name or service not known" in e
            or "temporary failure in name resolution" in e):
        return DNS
    if any(h in e for h in CLOSED_HINTS):  # accepted, then dropped (e.g. sshd PerSourcePenalties after refusals)
        return CLOSED
    if any(h in e for h in UNREACHABLE_HINTS):
        return UNREACHABLE
    return None


def looks_like_json(stdout: bytes) -> bool:
    """An ops-agent reply is a JSON object; anything else came from some other program."""
    return stdout.lstrip()[:1] == b"{"


# ---- known_hosts -----------------------------------------------------------------------------------------------
KnownHosts = dict[str, set[tuple[str, str]]]


def read_known_hosts(path: str | Path) -> KnownHosts:
    """Plain known_hosts lines by lower-cased name (hashed, marker and comment lines are skipped)."""
    out: KnownHosts = {}
    try:
        text = Path(path).expanduser().read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for line in text.splitlines():
        s = line.strip()
        if not s or s[0] in "#@|":
            continue
        p = s.split()
        if len(p) < 3:
            continue
        for name in p[0].split(","):
            out.setdefault(name.lower(), set()).add((p[1], p[2]))
    return out


def sshush_root(explicit: str = "", home: str | Path | None = None) -> Path | None:
    """SSHush's state folder: ``explicit``, else ``$SSHUSH_STATE_DIR``, else ``<home>/.local/share/sshush``; it must
    hold ``known_hosts`` and ``ssh_config.d/sshush.conf``. ``~/.ssh`` is never searched."""
    base = Path(home).expanduser() if home else Path.home()
    for cand in (explicit, os.environ.get("SSHUSH_STATE_DIR", ""), str(base / ".local" / "share" / "sshush")):
        if not cand:
            continue
        r = Path(cand).expanduser()
        if (r / "known_hosts").is_file() and (r / "ssh_config.d" / "sshush.conf").is_file():
            return r
    return None


def sshush_pins(root: Path | None, macs: Iterable[str]) -> KnownHosts:
    """SSHush's pinned host key per Mac, keyed ``ops-<mac>`` (a source for :func:`build_trust`). A Mac is pinned when
    its SSHush host entries (``mac``, ``mac-tb``, ``mac-ops-read``, ``mac-tb-ops-read``) agree on one HostKeyAlias
    and SSHush's known_hosts has a key for it."""
    out: KnownHosts = {}
    if root is None:
        return out
    skh = read_known_hosts(root / "known_hosts")
    st: dict[str, dict[str, str]] = {}
    cur: list[str] = []
    try:
        lines = (root / "ssh_config.d" / "sshush.conf").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return out
    for line in lines:
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        k, _, v = s.partition(" ")
        if k.lower() == "host":
            cur = v.split()
            for n in cur:
                st.setdefault(n, {})
        else:
            for n in cur:
                st[n][k.lower()] = v.strip().strip('"')
    for mac in macs:
        names = [mac, f"{mac}-tb", f"{mac}-ops-read", f"{mac}-tb-ops-read"]
        aliases = {st[n]["hostkeyalias"] for n in names if n in st and "hostkeyalias" in st[n]}
        if len(aliases) == 1:
            keys = skh.get(next(iter(aliases)).lower())
            if keys:
                out[host_key_alias(mac)] = set(keys)
    return out


@dataclass
class Trust:
    """The effective known_hosts (``ops-<mac>`` lines only) and, per Mac, ``pinned`` / ``missing`` / ``conflict``."""

    path: Path
    status: dict[str, str] = field(default_factory=dict)
    source: dict[str, str] = field(default_factory=dict)

    def problem(self, mac: str) -> str | None:
        s = self.status.get(mac, "missing")
        if s == "pinned":
            return None
        return "conflicting pinned host keys" if s == "conflict" else "no pinned host key for this Mac"


def endpoint_names(name: str, port: int | None, extra: Sequence[str] = ()) -> list[str]:
    """known_hosts names that stand for one endpoint: ``[name]:port`` for a non-22 port, then the bare name."""
    n = name.lower()
    out = [f"[{n}]:{port}"] if port and int(port) != 22 else []
    out.append(n)
    out += [e.lower() for e in extra if e]
    return out


def build_trust(macs: Mapping[str, Sequence[Sequence[str]]], out: Path,
                sources: Sequence[tuple[str, KnownHosts]]) -> Trust:
    """Write ``out`` (mode 0600, folder 0700) with ``ops-<mac> <type> <key>`` lines. ``macs`` maps a Mac to the
    known_hosts names of its endpoints (see :func:`endpoint_names`). The first source that knows the Mac (by
    ``ops-<mac>`` or any endpoint name) decides; two keys of one type there is a conflict and nothing is written."""
    trust = Trust(out)
    lines: list[str] = []
    for mac, names in macs.items():
        alias = host_key_alias(mac)
        wanted = [alias.lower(), *[n for group in names for n in group]]
        for label, kh in sources:
            keys: set[tuple[str, str]] = set()
            for n in wanted:
                keys |= kh.get(n, set())
            if not keys:
                continue
            trust.source[mac] = label
            types = [t for t, _ in keys]
            if len(types) != len(set(types)):
                trust.status[mac] = "conflict"
            else:
                trust.status[mac] = "pinned"
                lines += [f"{alias} {t} {b}" for t, b in sorted(keys)]
            break
        else:
            trust.status[mac] = "missing"
    out.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(out.parent, 0o700)
    tmp = out.with_name(out.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write("# ops-<mac> host keys for the Ops Centre collector and act engine (generated; do not edit)\n")
        fh.write("".join(x + "\n" for x in lines))
    os.chmod(tmp, 0o600)
    os.replace(tmp, out)
    return trust


# ---- the -F config ---------------------------------------------------------------------------------------------
def config_problems(text: str, identity: str | None) -> list[str]:
    """Why a collector ssh_config cannot be used (labels only, no values): a directive that could run a program,
    read another file or offer another key, or an IdentityFile other than ``identity``."""
    bad: list[str] = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        k, _, v = s.replace("=", " ", 1).partition(" ")
        k, v = k.lower(), v.strip().strip('"')
        if k in UNSAFE_DIRECTIVES and v.lower() not in SAFE_VALUES.get(k, set()):
            bad.append(f"{k} is not allowed")
        elif k == "identityfile" and identity and str(Path(v).expanduser()) != str(Path(identity).expanduser()):
            bad.append("offers a key other than ops-read")
    return sorted(set(bad))


def generated_config(identity: str, known_hosts: str | Path, connect_timeout: int = 3) -> str:
    """The collector's own config when no usable collector-ssh_config exists: one ``Host *`` with the strict lines.
    Users and ports come from real-fleet.toml on the command line; host names resolve as written."""
    return "\n".join([
        "# Generated by ops-collector 0.12.0 from real-fleet.toml and SSHush's pins.",
        "# Used with ssh -F, so ~/.ssh/config is never read.",
        "Host *", f"  IdentityFile {quote(identity)}", "  IdentitiesOnly yes", "  IdentityAgent none",
        f"  UserKnownHostsFile {quote(str(known_hosts))}", "  GlobalKnownHostsFile /dev/null",
        "  StrictHostKeyChecking yes", "  CheckHostIP no", "  BatchMode yes", "  ForwardAgent no",
        f"  ConnectTimeout {int(connect_timeout)}", ""])
