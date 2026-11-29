"""S17 (0.8.0): the Deploy engine on one Mac. Read-only inventory, and execution of **approved plan steps only**.

``DeployHost`` reads this Mac's Homebrew inventory (``brew list --formula/--cask --versions``, parsed by SSHush 1.1.2's
read-only ``sshush.ops.brew.parse_list`` through ``--sshush-python`` when SSHush is installed, otherwise by the same
rules in ``ops_core.deploy.parse_brew_list``), the current value of each candidate setting (``defaults read`` or the
config line) and the sha256 of each HUDdy theme file. ``apply`` re-checks the plan hash, the typed phrase and (for
settings) the per-item acknowledgements with ``ops_core.deploy.check_approval``, captures every previous value / byte
into a ``0600`` undo record first, then runs the plan's steps: ``brew bundle install --file=<plan Brewfile>
--no-upgrade`` (live output line by line), the separate ``brew bundle cleanup --file=<profile> --force`` (only after
its dry run still lists exactly the planned removals), ``defaults write`` / config lines, theme files, profile files.

A scratch HOME (anything but the real HOME) must use stub ``brew`` / ``defaults`` / ``killall``: the real ones act on
the builder's own cellar and preferences whatever ``HOME`` says, so they are refused there.
"""

from __future__ import annotations

import base64
import json
import os
import plistlib
import subprocess
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.parsers.expat import ExpatError

from ops_core.deploy import (
    NAME,
    SETTING,
    SETTINGS,
    ZSH_DIR,
    DeployJournal,
    DeployRefused,
    Setting,
    build_inventory,
    canonical,
    check_approval,
    check_ops,
    pack_files,
    parse_brew_list,
    safe_rel,
    sha256_bytes,
    theme_targets,
)

REAL_BREW = ("/opt/homebrew/bin/brew", "/usr/local/bin/brew", "/opt/homebrew/Library", "/usr/local/Homebrew")
REAL_TOOLS = ("/usr/bin/defaults", "/usr/bin/killall")
SSHUSH_PARSE = (
    "import json,sys\nfrom sshush.ops import brew\nd=json.load(sys.stdin)\n"
    "print(json.dumps({k: brew.parse_list(v) for k, v in d.items()}))"
)
PROFILES = ".config/ops-centre/deploy/profiles"
UNDO = ".config/ops-centre/deploy/undo"
Line = Callable[[str], None]


def _write_private(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.fchmod(fd, 0o600)
        os.write(fd, data)
    finally:
        os.close(fd)


def cleanup_listed(lines: Iterable[str]) -> list[str]:
    """Package names under the ``Would uninstall ...:`` headers of ``brew bundle cleanup`` (no ``--force``)."""
    out: list[str] = []
    on = False
    for ln in lines:
        s = ln.strip()
        if s.startswith("Would uninstall"):
            on = True
        elif not s or s.startswith("Run `brew bundle cleanup"):
            on = False
        elif on:
            out.extend(s.split())
    return sorted(out)


class DeployHost:
    """One Mac (or one scratch HOME standing in for it)."""

    def __init__(
        self,
        host: str,
        home: str | Path,
        brew: str = "brew",
        defaults: str = "/usr/bin/defaults",
        killall: str = "/usr/bin/killall",
        sshush_python: str | None = None,
        vault: str = "Obsidian",
        profiles: str | Path | None = None,
        real_home: str | Path | None = None,
        journal_dir: str | Path | None = None,
    ) -> None:
        self.host, self.home = host, Path(home).expanduser().resolve()
        self.brew, self.defaults, self.killall = brew, defaults, killall
        self.sshush_python, self.vault = sshush_python, vault
        real = Path(real_home or Path.home()).expanduser().resolve()
        self.scratch = self.home != real
        if self.scratch:
            for tool in (brew, defaults, killall):
                p = str(Path(tool).resolve()) if "/" in tool else tool
                if tool in ("brew", "defaults", "killall") or p.startswith(REAL_BREW) or p in REAL_TOOLS:
                    raise DeployRefused(f"scratch HOME {host}: {tool} acts on the real Mac; use the stub tools")
        self.profiles = Path(profiles) if profiles else self.home / PROFILES
        self.undo_dir = self.home / UNDO
        self.journal = DeployJournal(journal_dir or self.home / ".config/ops-centre/deploy")

    # ---- subprocess -------------------------------------------------------------------------------------------
    def env(self) -> dict[str, str]:
        return {
            "HOME": str(self.home),
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin",
            "LC_ALL": "C",
            "HOMEBREW_NO_AUTO_UPDATE": "1",
            "HOMEBREW_NO_ANALYTICS": "1",
            "HOMEBREW_NO_ENV_HINTS": "1",
        }

    def run(self, argv: list[str], inp: str | None = None, timeout: float = 60.0) -> tuple[int, str]:
        try:
            r = subprocess.run(
                argv,
                input=inp,
                capture_output=True,
                text=True,
                timeout=timeout,
                env=self.env(),
                cwd=str(self.home),
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return 127, f"{argv[0]}: {exc.__class__.__name__}"
        return r.returncode, (r.stdout or "") + (r.stderr or "")

    def stream(self, argv: list[str], on_line: Line | None, timeout: float = 3600.0) -> tuple[int, list[str]]:
        """Run and hand every output line to ``on_line`` as it arrives (the plan card's live output)."""
        lines: list[str] = []
        p = subprocess.Popen(
            argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=self.env(), cwd=str(self.home)
        )
        assert p.stdout is not None
        for raw in p.stdout:
            ln = raw.rstrip()[:240]
            lines.append(ln)
            if on_line:
                on_line(ln)
        return p.wait(timeout=timeout), lines

    # ---- inventory (read-only) -------------------------------------------------------------------------------
    def brew_inventory(self) -> dict[str, Any]:
        rc1, ftxt = self.run([self.brew, "list", "--formula", "--versions"])
        rc2, ctxt = self.run([self.brew, "list", "--cask", "--versions"])
        if rc1 != 0 or rc2 != 0:
            return {"state": "unavailable", "parser": "", "reason": "brew list failed (is Homebrew installed?)"}
        if self.sshush_python:
            rc, out = self.run([self.sshush_python, "-c", SSHUSH_PARSE], json.dumps({"formulae": ftxt, "casks": ctxt}))
            try:
                d = json.loads(out) if rc == 0 else None
            except ValueError:
                d = None
            if isinstance(d, dict):
                return {
                    "state": "ok",
                    "parser": "sshush.ops.brew (SSHush 1.1.2)",
                    "formulae": {str(n): str(v) for n, v in d.get("formulae", [])},
                    "casks": {str(n): str(v) for n, v in d.get("casks", [])},
                }
        return {
            "state": "ok",
            "parser": "ops_core.deploy (SSHush absent)",
            "formulae": parse_brew_list(ftxt),
            "casks": parse_brew_list(ctxt),
        }

    def _line_file(self, s: Setting) -> Path:
        return self.home / safe_rel(s.where)

    def read_setting(self, s: Setting) -> Any:
        if s.kind == "line":
            f = self._line_file(s)
            if not f.exists():
                return None
            for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
                k, sep, v = ln.partition("=")
                if sep and k.strip() == s.key:
                    return v.strip().strip('"')
            return None
        rc, out = self.run([self.defaults, "read", s.where, s.key])
        return self._coerce(s, out.strip()) if rc == 0 else None

    def _coerce(self, s: Setting, v: Any) -> Any:
        if v is None:
            return None
        try:
            if s.vtype == "bool":
                return bool(v) if isinstance(v, bool | int) else str(v) in ("1", "true", "YES")
            if s.vtype == "int":
                return int(float(v))
            if s.vtype == "float":
                return float(v)
        except (TypeError, ValueError):
            return str(v)[:120]
        v = str(v)
        if s.vtype == "path" and v.startswith(str(self.home) + "/"):
            return "~/" + v[len(str(self.home)) + 1 :]
        return v[:120]

    def settings_current(self) -> dict[str, Any]:
        """Every candidate value: one ``defaults export <domain> -`` per domain; config lines read directly."""
        domains: dict[str, dict[str, Any]] = {}
        for dom in sorted({s.where for s in SETTINGS if s.kind == "defaults"}):
            rc, out = self.run([self.defaults, "export", dom, "-"])
            try:
                data = plistlib.loads(out.encode()) if rc == 0 and out.strip() else {}
            except (plistlib.InvalidFileException, ValueError, ExpatError):
                data = {}
            domains[dom] = data if isinstance(data, dict) else {}
        return {
            s.id: self.read_setting(s) if s.kind == "line" else self._coerce(s, domains[s.where].get(s.key))
            for s in SETTINGS
        }

    def themes_current(self) -> dict[str, str | None]:
        out: dict[str, str | None] = {}
        for _, _, rel in theme_targets(self.vault):
            p = self.home / rel
            out[rel] = sha256_bytes(p.read_bytes()) if p.is_file() else None
        return out

    def zsh_fragments(self, shareable: Iterable[str]) -> dict[str, str]:
        """``~/.config/zsh/<name>.zsh`` for each name the profile lists as shareable (nothing is pre-marked; a fragment
        whose first line is not the shareable mark is refused by the plan)."""
        out: dict[str, str] = {}
        for name in shareable:
            if not NAME.match(name):
                raise DeployRefused(f"zsh fragment name {name!r} refused")
            p = self.home / ".config" / "zsh" / f"{name}.zsh"
            if p.is_file():
                out[name] = p.read_text(encoding="utf-8")
        return out

    def inventory(self, now: datetime | None = None) -> dict[str, Any]:
        return build_inventory(self.host, self.brew_inventory(), self.settings_current(), self.themes_current(), now)

    def dry_run(self, kind: str, file_text: str) -> list[str]:
        """``brew bundle check`` (install) or ``brew bundle cleanup`` without ``--force`` (what it would remove)."""
        f = self.home / ".config/ops-centre/deploy/staging/Brewfile.dryrun"
        _write_private(f, file_text.encode())
        argv = (
            [self.brew, "bundle", "check", "--verbose", f"--file={f}"]
            if kind == "brew-install"
            else [self.brew, "bundle", "cleanup", f"--file={f}"]
        )
        _, out = self.run(argv)
        f.unlink(missing_ok=True)
        return [ln.rstrip()[:200] for ln in out.splitlines() if ln.strip()][:40]

    # ---- writes (approved plans only) ------------------------------------------------------------------------
    def _write_setting(self, s: Setting, value: Any) -> None:
        if s.kind == "line":
            f = self._line_file(s)
            lines = f.read_text(encoding="utf-8").splitlines() if f.exists() else []
            keep = [ln for ln in lines if ln.partition("=")[0].strip() != s.key or not ln.partition("=")[1]]
            if value is not None:
                keep.append(f'{s.key} = "{value}"' if s.quoted else f"{s.key} = {value}")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("\n".join(keep) + "\n", encoding="utf-8")
            return
        if value is None:
            self.run([self.defaults, "delete", s.where, s.key])
            return
        if s.vtype == "bool":
            arg = ["-bool", "true" if value else "false"]
        elif s.vtype == "int":
            arg = ["-int", str(int(value))]
        elif s.vtype == "float":
            arg = ["-float", str(float(value))]
        else:
            v = str(value)
            if s.vtype == "path":
                folder = self.home / safe_rel(v[2:])
                folder.mkdir(parents=True, exist_ok=True)
                v = str(folder)
            arg = ["-string", v]
        rc, out = self.run([self.defaults, "write", s.where, s.key, *arg])
        if rc != 0:
            raise DeployRefused(f"defaults write {s.id} failed: {out.strip()[:80]}")

    def _restore_file(self, rel: str, b64: str | None) -> None:
        p = self.home / safe_rel(rel)
        if b64 is None:
            p.unlink(missing_ok=True)
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(base64.b64decode(b64))

    def _prev_file(self, p: Path) -> str | None:
        return base64.b64encode(p.read_bytes()).decode() if p.is_file() else None

    def apply(
        self,
        plan: Mapping[str, Any],
        typed: str,
        acks: Iterable[str] = (),
        on_line: Line | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        """Run an approved plan. Returns ``{status, lines, undo}``; ``undo`` is the undo record (also saved 0600)."""
        check_approval(plan, typed, acks)
        if plan["host"] != self.host:
            raise DeployRefused(f"plan is for {plan['host']}, this is {self.host}")
        lines: list[str] = []

        def say(ln: str) -> None:
            lines.append(ln)
            if on_line:
                on_line(ln)

        undo: list[dict[str, Any]] = []
        status = "done"
        restarts: set[str] = set()
        check_ops(plan)
        self.journal.write("apply-start", plan, now)
        for op in plan["ops"]:
            kind = op["op"]
            if kind == "profile-write":
                p = self.profiles / str(op["name"])
                undo.append(
                    {
                        "op": "profile-restore",
                        "name": op["name"],
                        "label": f"profile {op['name']}",
                        "restore": self._prev_file(p),
                        "now": "written",
                    }
                )
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(str(op["text"]), encoding="utf-8")
                say(f"wrote profile {op['name']}")
            elif kind == "brew-bundle-install":
                before = self.brew_inventory()
                f = self.home / ".config/ops-centre/deploy/staging" / f"Brewfile.{str(plan['sha256'])[:8]}"
                _write_private(f, str(op["file_text"]).encode())
                rc, _ = self.stream([self.brew, "bundle", "install", f"--file={f}", "--no-upgrade"], say)
                after = self.brew_inventory()
                newf = sorted(set(after.get("formulae", {})) - set(before.get("formulae", {})))
                newc = sorted(set(after.get("casks", {})) - set(before.get("casks", {})))
                for n in newf:
                    undo.append(
                        {
                            "op": "brew-uninstall",
                            "name": n,
                            "cask": False,
                            "label": n,
                            "now": "installed",
                            "restore": None,
                        }
                    )
                for n in newc:
                    undo.append(
                        {
                            "op": "brew-uninstall",
                            "name": n,
                            "cask": True,
                            "label": n,
                            "now": "installed",
                            "restore": None,
                        }
                    )
                status = "done" if rc == 0 else "failed"
            elif kind == "brew-bundle-cleanup":
                planned = sorted(list(op["formulae"]) + list(op["casks"]))
                again = self.dry_run("brew-cleanup", str(op["file_text"]))
                listed = cleanup_listed(again)
                if listed != planned:
                    raise DeployRefused("inventory changed since the cleanup plan: preview again (nothing removed)")
                f = self.home / ".config/ops-centre/deploy/staging" / f"Brewfile.{str(plan['sha256'])[:8]}"
                _write_private(f, str(op["file_text"]).encode())
                rc, _ = self.stream([self.brew, "bundle", "cleanup", f"--file={f}", "--force"], say)
                vers = op.get("versions") or {}
                for n in op["formulae"]:
                    undo.append(
                        {
                            "op": "brew-install",
                            "name": n,
                            "cask": False,
                            "label": n,
                            "now": "removed",
                            "restore": vers.get(n, "formula"),
                        }
                    )
                for n in op["casks"]:
                    undo.append(
                        {
                            "op": "brew-install",
                            "name": n,
                            "cask": True,
                            "label": n,
                            "now": "removed",
                            "restore": vers.get(n, "cask"),
                        }
                    )
                status = "done" if rc == 0 else "failed"
            elif kind == "setting-write":
                s = SETTING[str(op["id"])]
                prev = self.read_setting(s)
                undo.append(
                    {
                        "op": "setting-write",
                        "id": s.id,
                        "label": s.label,
                        "value": prev,
                        "restore": prev,
                        "now": op["value"],
                    }
                )
                self._write_setting(s, op["value"])
                if s.restart:
                    restarts.add(s.restart)
                say(f"{s.label}: {prev!s} -> {op['value']!s}")
            elif kind == "zsh-write":
                rel = f"{ZSH_DIR}/{op['name']}.zsh"
                p = self.home / safe_rel(rel)
                undo.append(
                    {
                        "op": "file-restore",
                        "target": rel,
                        "label": f"zsh {op['name']}",
                        "restore": self._prev_file(p),
                        "now": "written",
                    }
                )
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(str(op["text"]), encoding="utf-8")
                say(f"wrote {rel}")
            elif kind == "theme-write":
                data = pack_files()[str(op["pack"])]
                if sha256_bytes(data) != op["sha256"]:
                    raise DeployRefused("theme pack bytes do not match the plan")
                rel = safe_rel(str(op["target"]))
                p = self.home / rel
                undo.append(
                    {
                        "op": "file-restore",
                        "target": rel,
                        "label": f"{op['app']} {rel.rsplit('/', 1)[-1]}",
                        "restore": self._prev_file(p),
                        "now": str(op["sha256"])[:12],
                    }
                )
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)
                say(f"{op['app']}: {rel} -> {str(op['sha256'])[:12]}")
            elif kind in ("profile-restore", "file-restore"):
                if kind == "profile-restore":
                    p = self.profiles / str(op["name"])
                    b64 = op.get("restore")
                    if b64 is None:
                        p.unlink(missing_ok=True)
                    else:
                        p.write_bytes(base64.b64decode(str(b64)))
                else:
                    self._restore_file(str(op["target"]), op.get("restore"))
                say(f"restored {op.get('label')}")
            elif kind in ("brew-uninstall", "brew-install"):
                verb = "uninstall" if kind == "brew-uninstall" else "install"
                rc, _ = self.stream(
                    [self.brew, verb, "--cask" if op.get("cask") else "--formula", str(op["name"])], say
                )
                if rc != 0:
                    status = "failed"
            else:
                raise DeployRefused(f"unknown step {kind!r}")
        if plan["kind"] == "undo":
            for op in plan["ops"]:
                if op["op"] == "setting-write" and SETTING[str(op["id"])].restart:
                    restarts.add(SETTING[str(op["id"])].restart)
        for app in sorted(restarts):
            rc, out = self.run([self.killall, app])
            say(f"restarted {app}" if rc == 0 else f"{app} restart: {out.strip()[:60]}")
        record = {"plan_sha256": plan["sha256"], "kind": plan["kind"], "host": self.host, "ops": undo}
        if plan["kind"] != "undo":
            _write_private(self.undo_dir / f"{str(plan['sha256'])[:16]}.json", canonical(record).encode())
        self.journal.write("apply", plan, now, status=status, lines=len(lines), undo=len(undo))
        return {"status": status, "lines": lines, "undo": record if plan["kind"] != "undo" else None}

    def undo_record(self, sha: str) -> dict[str, Any] | None:
        p = self.undo_dir / f"{sha[:16]}.json"
        if not p.is_file():
            return None
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else None
