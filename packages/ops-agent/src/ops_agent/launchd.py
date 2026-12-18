"""S16.1 live launchd backend: the two LaunchAgents and the kill switch (Spec 2.1 §5.3, §14.6).

* ``com.opscentre.agent``: ``ops-agent run`` (5 s sampler, memory-only ring, Nice 10, LowPriorityIO,
  Background, no port), every Mac.
* ``com.opscentre.collector``: ``ops-collector run --real-fleet`` (AirHub only).
* ``com.opscentre.web`` (S26): ``ops-web serve --live-config FILE`` on 127.0.0.1 only (every Mac).

``Launchctl`` wraps ``/bin/launchctl`` for one domain (``gui/<uid>``) and one plist folder, so tests can use a
scratch label and a scratch plist folder. Installs go beside the existing apps: only these two labels are ever
bootstrapped, booted out or disabled; every other job stays loaded. The kill switch boots both out and disables them
(they stay off across logins until ``enable``); the apps they watch are not touched.
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

AGENT_LABEL = "com.opscentre.agent"  # F6 (decision 7); was net.secondbrain.ops-agent
COLLECTOR_LABEL = "com.opscentre.collector"
WEB_LABEL = "com.opscentre.web"  # S26 (0.13.0): ops-web on 127.0.0.1 only
LABELS = (AGENT_LABEL, COLLECTOR_LABEL)  # the kill switch pair; ops-web is managed with --which web
LEGACY_LABELS = {"agent": "net.secondbrain.ops-agent", "collector": "net.secondbrain.ops-collector",
                 "web": "net.secondbrain.ops-web"}  # F6: still managed so they can be moved aside or restored by undo
LABEL_RE = re.compile(r"^(?:com\.opscentre\.(?:agent|collector|web)|net\.secondbrain\.ops-(?:agent|collector|web))(\.s161test-[a-z0-9]{4,12})?$")
LAUNCHCTL = "/bin/launchctl"
PLUTIL = "/usr/bin/plutil"


@dataclass
class Done:
    label: str
    action: str
    ok: bool
    detail: str = ""


class Launchctl:
    """``launchctl`` for this user's GUI domain, limited to the Ops Centre labels (or a scratch test label)."""

    def __init__(self, plist_dir: str | Path | None = None, domain: str | None = None,
                 launchctl: str = LAUNCHCTL, dry_run: bool = False) -> None:
        self.plist_dir = Path(plist_dir) if plist_dir else Path.home() / "Library" / "LaunchAgents"
        self.domain = domain or f"gui/{os.getuid()}"
        self.launchctl = launchctl
        self.dry_run = dry_run
        self.log: list[str] = []

    @staticmethod
    def check_label(label: str) -> str:
        if not LABEL_RE.match(label):
            raise ValueError(f"refusing label {label[:60]}: only the Ops Centre LaunchAgents are managed here")
        return label

    def plist_path(self, label: str) -> Path:
        return self.plist_dir / f"{self.check_label(label)}.plist"

    def _run(self, *words: str) -> subprocess.CompletedProcess[str]:
        self.log.append(" ".join([self.launchctl, *words]))
        if self.dry_run:
            return subprocess.CompletedProcess([self.launchctl, *words], 0, "", "")
        return subprocess.run([self.launchctl, *words], capture_output=True, text=True, timeout=20, check=False)

    def loaded(self, label: str) -> bool:
        if self.dry_run:
            return False
        return subprocess.run([self.launchctl, "print", f"{self.domain}/{self.check_label(label)}"],
                              capture_output=True, text=True, timeout=20, check=False).returncode == 0

    def write_plist(self, label: str, text: str) -> Path:
        p = self.plist_path(label)
        if self.dry_run:
            self.log.append(f"write {p.name}")
            return p
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".plist.tmp")
        tmp.write_text(text, encoding="utf-8")
        os.chmod(tmp, 0o644)
        lint = subprocess.run([PLUTIL, "-lint", str(tmp)], capture_output=True, text=True, check=False)
        if lint.returncode != 0:
            tmp.unlink(missing_ok=True)
            raise ValueError(f"plist for {label} failed plutil -lint")
        os.replace(tmp, p)
        return p

    def load(self, label: str) -> Done:
        p = self.plist_path(label)
        self._run("enable", f"{self.domain}/{label}")
        if self.loaded(label):
            return Done(label, "load", True, "already loaded")
        r = self._run("bootstrap", self.domain, str(p))
        return Done(label, "load", r.returncode == 0 and (self.dry_run or self.loaded(label)),
                    f"bootstrap exit {r.returncode}")

    def unload(self, label: str) -> Done:
        if not self.dry_run and not self.loaded(label):
            return Done(label, "unload", True, "was not loaded")
        r = self._run("bootout", f"{self.domain}/{self.check_label(label)}")
        return Done(label, "unload", self.dry_run or not self.loaded(label), f"bootout exit {r.returncode}")

    def kill(self, labels: tuple[str, ...] = LABELS) -> list[Done]:
        """The kill switch: boot out and disable only these labels; other jobs and the apps are untouched."""
        out = []
        for label in labels:
            self.check_label(label)
            u = self.unload(label)
            r = self._run("disable", f"{self.domain}/{label}")
            out.append(Done(label, "kill", u.ok and r.returncode == 0, f"{u.detail}; disabled"))
        return out

    def uninstall(self, labels: tuple[str, ...] = LABELS) -> list[Done]:
        """Boot out, clear the disable override and remove the plist files (the installed apps stay)."""
        out = []
        for label in labels:
            u = self.unload(label)
            self._run("enable", f"{self.domain}/{label}")
            p = self.plist_path(label)
            if not self.dry_run and p.exists():
                p.unlink()
            out.append(Done(label, "uninstall", u.ok, f"{u.detail}; {p.name} removed"))
        return out


def agent_plist(exe: str) -> str:
    from importlib.resources import files

    return files("ops_agent").joinpath("data", f"{AGENT_LABEL}.plist").read_text(encoding="utf-8").replace(
        "__OPS_AGENT__", exe)
