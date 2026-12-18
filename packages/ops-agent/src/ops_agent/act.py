"""``ops-agent act`` (S16.1): run one step of a typed-approved relocation plan on this Mac.

The ``ops-act`` key's forced command is ``<HOME>/.local/bin/ops-agent act``. ``ops_core.actgate`` checks the argv,
the plan hash, the typed phrase and the approval age; this module adds the host-side rules and runs the operations:

* the role must be installed here as an ops-role file (``~/.config/ops-centre/roles/<role>.toml``); its ``[service]``
  verbs are argv lists (``opsvc`` -> ``~/.ops-relocate/bin/opsvc``, ``launchctl`` -> ``/bin/launchctl``; ``$UID`` and
  a leading ``~/`` expanded here), never a shell string;
* paths are confined to the role's data folders and ``~/.ops-relocate``; removal (``rmtree``/``unlink``/
  ``rmdir_if_empty``) and private writes only under ``~/.ops-relocate``; data folders are only ever moved;
* data travels as a tar stream inside the request/response (no rsync, scp, sftp or shell on this key); secret-pattern
  names and links are refused on both ends;
* no pty, no agent forwarding;
* every request (ok, failed or refused) is journaled to ``~/.ops-relocate/act-journal.jsonl`` (``0600``, scrubbed).

Refusals exit 3 and change nothing.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tomllib
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

from ops_core.actgate import (
    MAX_ENVELOPE_BYTES,
    RESULT_SCHEMA,
    ActRefused,
    check_envelope,
    parse_act_argv,
)
from ops_core.relocate import is_secret_path
from ops_core.scrub import scrub

EXIT_REFUSED = 3
JOURNAL = "act-journal.jsonl"
ROLES_DIR = ".config/ops-centre/roles"
SAFE_PATH = "/usr/bin:/bin:/usr/sbin:/sbin"
SVC_TIMEOUT_S = 60.0
VERB_BINS = {"opsvc": None, "launchctl": "/bin/launchctl"}
MAX_TAR_BYTES = 48 * 1024 * 1024


class OpFailed(RuntimeError):
    """An allowed operation that could not complete (exit 1; the engine rolls back)."""


def load_roles(home: Path) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    d = home / ROLES_DIR
    for p in sorted(d.glob("*.toml")) if d.is_dir() else []:
        try:
            data = tomllib.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if data.get("schema") == "ops-role/1" and data.get("id") == p.stem:
            out[p.stem] = data
    return out


class HostOps:
    """The operations one Mac allows for one role, confined to its HOME. Used by ``ops-agent act`` and, for the
    engine Mac itself, in-process by ``ActSshDriver`` (same rules either way)."""

    def __init__(self, home: Path, role: Mapping[str, Any]) -> None:
        self.home = Path(home)
        self.role = dict(role)
        self.role_id = str(role.get("id") or "")
        data = role.get("data") or {}
        self.excludes = [str(x) for x in data.get("exclude") or []]
        rels = [str(p) for p in data.get("paths") or []]
        self.data_roots = [self.home / r[2:] if r.startswith("~/") else self.home / r for r in rels]
        self.relocate = self.home / ".ops-relocate"

    # -- confinement --
    def _path(self, raw: Any, private: bool = False) -> Path:
        if not isinstance(raw, str) or not raw.startswith("/") or any(c in raw for c in "\0\n"):
            raise ActRefused("paths must be absolute")
        p = PurePosixPath(raw)
        if ".." in p.parts:
            raise ActRefused("refusing a '..' path")
        roots = [self.relocate] if private else [self.relocate, *self.data_roots]
        for root in roots:
            try:
                p.relative_to(PurePosixPath(str(root)))
            except ValueError:
                continue
            self._no_escape(Path(raw), root)
            return Path(raw)
        where = "~/.ops-relocate" if private else "this role's data folders or ~/.ops-relocate"
        raise ActRefused(f"refusing a path outside {where}")

    @staticmethod
    def _no_escape(p: Path, root: Path) -> None:
        anc = p
        while not os.path.lexists(anc) and anc != anc.parent:
            anc = anc.parent
        try:
            anc.relative_to(root)
        except ValueError:
            return  # the role folder does not exist yet: nothing to leave it through
        ra, rr = Path(os.path.realpath(anc)), Path(os.path.realpath(root))
        if ra != rr and rr not in ra.parents:
            raise ActRefused("refusing a path that leaves its folder through a link")

    # -- services: role verbs as argv lists --
    def _verb(self, action: str) -> list[str]:
        svc = self.role.get("service") or {}
        argv = svc.get(action)
        if argv is None and action in ("state", "smoke"):
            start = svc.get("start") or []
            if start and start[0] == "opsvc":
                argv = ["opsvc", action, self.role_id]
        if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
            raise ActRefused(f"role {self.role_id} has no service.{action} argv list")
        out: list[str] = []
        head = argv[0]
        if head == "opsvc":
            out = ["/bin/sh", str(self.relocate / "bin" / "opsvc")]
        elif head in VERB_BINS:
            out = [str(VERB_BINS[head])]
        elif head.startswith("~/.local/bin/") and "/" not in head[len("~/.local/bin/"):]:
            out = [str(self.home / head[2:])]
        else:
            raise ActRefused(f"service verb {head[:32]} is not an allowed program")
        uid = str(os.getuid())
        for a in argv[1:]:
            a = a.replace("$UID", uid)
            out.append(str(self.home / a[2:]) if a.startswith("~/") else a)
        return out

    def _svc(self, action: str) -> str:
        env = {"HOME": str(self.home), "PATH": SAFE_PATH, "LANG": "C", "LC_ALL": "C"}
        try:
            r = subprocess.run(self._verb(action), capture_output=True, text=True, timeout=SVC_TIMEOUT_S,
                               check=False, env=env, cwd=str(self.home), stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            raise OpFailed(f"service.{action} timed out") from None
        last = (r.stdout.strip().splitlines() or [""])[-1]
        if action in ("start", "stop") and r.returncode != 0:
            raise OpFailed(f"service.{action} exit {r.returncode}")
        if action == "smoke":
            return "ok" if r.returncode == 0 and last in ("ok", "") else "fail"
        return last

    def facts(self) -> dict[str, Any]:
        env = {"HOME": str(self.home), "PATH": SAFE_PATH, "LANG": "C"}
        r = subprocess.run(["/bin/sh", str(self.relocate / "bin" / "opsvc"), "facts"], capture_output=True, text=True,
                           timeout=SVC_TIMEOUT_S, check=False, env=env, cwd=str(self.home), stdin=subprocess.DEVNULL)
        try:
            raw = json.loads(r.stdout or "{}")
        except ValueError:
            return {}
        if not isinstance(raw, dict):
            return {}
        static = raw.pop("static", None)
        out: dict[str, Any] = dict(static) if isinstance(static, dict) else {}
        out.update(raw)
        return out

    # -- file operations --
    def select(self, path: Path, excludes: Sequence[str]) -> dict[str, Any]:
        root = path
        if not root.is_dir():
            return {"files": [], "excluded": 0, "links": 0}
        pats = tuple(excludes)
        files: list[list[Any]] = []
        excluded = links = 0
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            d = Path(dirpath)
            keep_dirs = []
            for name in sorted(dirnames):
                full = d / name
                rel = full.relative_to(root).as_posix()
                if full.is_symlink():
                    links += 1
                elif is_secret_path(rel, pats) or is_secret_path(name, pats):
                    excluded += 1
                else:
                    keep_dirs.append(name)
            dirnames[:] = keep_dirs
            for name in sorted(filenames):
                full = d / name
                rel = full.relative_to(root).as_posix()
                if full.is_symlink():
                    links += 1
                elif is_secret_path(name, pats):
                    excluded += 1
                elif full.is_file():
                    h = hashlib.sha256()
                    with full.open("rb") as fh:
                        for chunk in iter(lambda: fh.read(1 << 20), b""):
                            h.update(chunk)
                    files.append([rel, full.stat().st_size, h.hexdigest()])
        files.sort()
        return {"files": files, "excluded": excluded, "links": links}

    def send(self, path: Path, names: Sequence[str], excludes: Sequence[str]) -> str:
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            for rel in names:
                pp = PurePosixPath(str(rel))
                if pp.is_absolute() or ".." in pp.parts or is_secret_path(str(rel), tuple(excludes)) \
                        or is_secret_path(pp.name, tuple(excludes)):
                    raise ActRefused("refusing to send a secret-pattern or unsafe name")
                full = path / str(rel)
                if full.is_symlink() or not full.is_file():
                    raise OpFailed("a listed file is missing or is a link")
                info = tar.gettarinfo(str(full), arcname=str(rel))
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                with full.open("rb") as fh:
                    tar.addfile(info, fh)
                if buf.tell() > MAX_TAR_BYTES:
                    raise OpFailed("data larger than one act session carries")
        return base64.b64encode(buf.getvalue()).decode("ascii")

    def receive(self, path: Path, b64: str, excludes: Sequence[str]) -> list[str]:
        raw = base64.b64decode(b64.encode("ascii"), validate=True)
        if len(raw) > MAX_TAR_BYTES:
            raise ActRefused("data larger than one act session carries")
        got: list[str] = []
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
            members = tar.getmembers()
            for m in members:
                pp = PurePosixPath(m.name)
                if not m.isfile() or pp.is_absolute() or ".." in pp.parts:
                    raise ActRefused("refusing a link, device or unsafe name in the data stream")
                if is_secret_path(m.name, tuple(excludes)) or is_secret_path(pp.name, tuple(excludes)):
                    raise ActRefused("refusing a secret-pattern file in the data stream")
            path.mkdir(parents=True, exist_ok=True)
            for m in members:
                dst = path / m.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                src = tar.extractfile(m)
                if src is None:
                    continue
                tmp = dst.with_name(dst.name + ".ops-act-tmp")
                with tmp.open("wb") as fh:
                    shutil.copyfileobj(src, fh)
                os.chmod(tmp, m.mode & 0o755 | 0o600)
                os.utime(tmp, (m.mtime, m.mtime))
                os.replace(tmp, dst)
                got.append(m.name)
        return sorted(got)

    def run(self, op: Mapping[str, Any]) -> Any:  # noqa: C901 - one dispatch table, kept flat on purpose
        name = str(op.get("op"))
        if name == "ping":
            return "pong"
        if name == "facts":
            return self.facts()
        if name.startswith("svc_"):
            return self._svc(name[4:])
        excl = [str(x) for x in op.get("excludes") or self.excludes]
        if name in ("exists", "is_dir", "files", "select", "read_text"):
            p = self._path(op.get("path"))
            if name == "exists":
                return p.exists() or p.is_symlink()
            if name == "is_dir":
                return p.is_dir()
            if name == "files":
                return sorted(x.relative_to(p).as_posix() for x in p.rglob("*") if x.is_file()) if p.is_dir() else []
            if name == "select":
                return self.select(p, excl)
            return p.read_text(encoding="utf-8") if p.is_file() else None
        if name == "mkdirs":
            self._path(op.get("path"), private=True).mkdir(parents=True, exist_ok=True)
            return True
        if name == "send":
            return self.send(self._path(op.get("path")), [str(x) for x in op.get("files") or []], excl)
        if name == "receive":
            return self.receive(self._path(op.get("path"), private=True), str(op.get("data") or ""), excl)
        if name == "unlink":
            p = self._path(op.get("path"), private=True)
            if p.is_file() or p.is_symlink():
                p.unlink()
            return True
        if name == "rmdir_if_empty":
            p = self._path(op.get("path"), private=True)
            try:
                p.rmdir()
            except OSError:
                pass
            return True
        if name == "rmtree":
            p = self._path(op.get("path"), private=True)
            if p == self.relocate:
                raise ActRefused("refusing to remove ~/.ops-relocate itself")
            shutil.rmtree(p, ignore_errors=True)
            return True
        if name == "replace":
            s, d = self._path(op.get("src")), self._path(op.get("dst"))
            if d.exists() or d.is_symlink():
                raise OpFailed("destination exists")
            d.parent.mkdir(parents=True, exist_ok=True)
            os.replace(s, d)
            return True
        if name == "write_private":
            p = self._path(op.get("path"), private=True)
            p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            os.chmod(p.parent, 0o700)
            tmp = p.with_name(p.name + ".tmp")
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(str(op.get("text") or ""))
            os.replace(tmp, p)
            return True
        if name == "backup_copy":
            s, d = self._path(op.get("src")), self._path(op.get("dst"), private=True)
            for rel in op.get("files") or []:
                rel = str(rel)
                pp = PurePosixPath(rel)
                if pp.is_absolute() or ".." in pp.parts or is_secret_path(rel, tuple(excl)):
                    raise ActRefused("refusing to back up a secret-pattern or unsafe name")
                (d / rel).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                shutil.copy2(s / rel, d / rel)
            return True
        raise ActRefused(f"unknown operation {name[:24]}")


def journal(home: Path, rec: dict[str, Any]) -> None:
    """Append one scrubbed line to ``~/.ops-relocate/act-journal.jsonl`` (0600). The install creates that folder; a
    HOME without it (no Ops Centre install) gets nothing written."""
    d = home / ".ops-relocate"
    if not d.is_dir():
        return
    p = d / JOURNAL
    line = scrub(json.dumps(rec, sort_keys=True, separators=(",", ":")))[0]
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    os.chmod(p, 0o600)


def handle(original: str | None, body: bytes, me: str, home: Path, env: Mapping[str, str],
           stdin_tty: bool = False, now: datetime | None = None) -> tuple[int, str]:
    """One act request: ``(exit code, stdout-or-stderr text)``. Exit 0 done, 1 an operation failed, 3 refused."""
    now = now or datetime.now(UTC)
    rec: dict[str, Any] = {"schema": "ops-act-journal/1", "ts": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "host": me}
    try:
        if env.get("SSH_TTY") or stdin_tty:
            raise ActRefused("refused: no pty on the ops-act key")
        if env.get("SSH_AUTH_SOCK"):
            raise ActRefused("refused: agent forwarding on the ops-act key")
        sha, step = parse_act_argv(original)
        rec.update(plan=sha[:12], step=step)
        if len(body) > MAX_ENVELOPE_BYTES:
            raise ActRefused("request too large")
        try:
            env_doc = json.loads(body.decode("utf-8") or "null")
        except (UnicodeDecodeError, ValueError):
            raise ActRefused("request body is not JSON") from None
        plan, kind, side = check_envelope(env_doc, sha, step, me, now)
        rec.update(kind=kind, side=side, role=plan.get("role"))
        roles = load_roles(home)
        role = roles.get(str(plan.get("role")))
        if role is None:
            raise ActRefused(f"role {plan.get('role')} is not installed on this Mac (no ops-role file)")
        if str(role.get("class") or "").startswith("pinned-"):
            raise ActRefused("pinned roles never move")
        ops = env_doc["ops"]
        rec["ops"] = [str(o.get("op")) for o in ops][:32]
    except ActRefused as exc:
        rec.update(status="refused", detail=str(exc)[:240])
        journal(home, rec)
        return EXIT_REFUSED, f"ops-agent act: refused: {exc}"
    host = HostOps(home, role)
    results: list[Any] = []
    try:
        for op in ops:
            results.append(host.run(op))
    except ActRefused as exc:
        rec.update(status="refused", detail=str(exc)[:240], done=len(results))
        journal(home, rec)
        return EXIT_REFUSED, f"ops-agent act: refused: {exc}"
    except (OpFailed, OSError, ValueError, tarfile.TarError) as exc:
        rec.update(status="failed", detail=f"{type(exc).__name__}: {exc}"[:240], done=len(results))
        journal(home, rec)
        return 1, json.dumps({"schema": RESULT_SCHEMA, "ok": False, "error": str(exc)[:240], "results": results})
    rec.update(status="ok", done=len(results))
    journal(home, rec)
    return 0, json.dumps({"schema": RESULT_SCHEMA, "ok": True, "results": results}, separators=(",", ":"))


def main_act(config: str | None) -> int:
    """The forced-command entry point (``ops-agent act``)."""
    from .config import load_config

    home = Path(os.environ.get("HOME") or Path.home())
    try:
        me = load_config(config).host
    except (OSError, ValueError) as exc:
        print(f"ops-agent act: refused: agent settings unreadable ({exc})", file=sys.stderr)
        return EXIT_REFUSED
    original = os.environ.get("SSH_ORIGINAL_COMMAND")
    tty = sys.stdin.isatty()
    try:
        parse_act_argv(original)
        body = b"" if tty else sys.stdin.buffer.read(MAX_ENVELOPE_BYTES + 1)
    except ActRefused:
        body = b""  # refused below without waiting for (or reading) a request body
    code, text = handle(original, body, me, home, os.environ, stdin_tty=tty)
    print(text, file=sys.stdout if code in (0, 1) else sys.stderr)
    return code
