"""ops-agent 0.7.0 (S16.1): the two LaunchAgents and the kill switch, proven with scratch labels and a scratch plist
folder (a sibling job stays loaded), and the offline local view Ops.app falls back to.

S18 (0.9.0): the live test goes through a launchctl shim: ``print`` / ``bootstrap`` / ``bootout`` reach the real
launchd (scratch labels that boot out completely), while ``enable`` / ``disable`` / ``print-disabled`` are recorded in a
scratch file, so the test never adds an entry to the real launchd disabled map."""

from __future__ import annotations

import os
import plistlib
import re
import secrets
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest

from ops_agent.launchd import AGENT_LABEL, COLLECTOR_LABEL, LABELS, Launchctl, agent_plist
from ops_agent.localview import render

GUI = f"gui/{os.getuid()}"


def _gui_ok() -> bool:
    try:
        return subprocess.run(["/bin/launchctl", "print", GUI], capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def test_only_the_ops_labels_are_managed(tmp_path: Path) -> None:
    lc = Launchctl(tmp_path, dry_run=True)
    for bad in ("com.apple.Finder", "net.secondbrain.ops-agentx", "net.secondbrain.ops-webx", "homebrew.mxcl.ollama",
                "net.secondbrain.ops-agent.s161test-x", "net.secondbrain.ops-agent; id"):
        with pytest.raises(ValueError):
            lc.check_label(bad)
    assert LABELS == ("net.secondbrain.ops-agent", "net.secondbrain.ops-collector")


def test_dry_run_prints_the_exact_launchctl_words(tmp_path: Path) -> None:
    lc = Launchctl(tmp_path, dry_run=True)
    lc.write_plist(AGENT_LABEL, "x")
    lc.load(AGENT_LABEL)
    lc.kill()
    assert lc.log == ["write net.secondbrain.ops-agent.plist",
                      f"/bin/launchctl enable {GUI}/{AGENT_LABEL}",
                      f"/bin/launchctl bootstrap {GUI} {tmp_path}/{AGENT_LABEL}.plist",
                      f"/bin/launchctl bootout {GUI}/{AGENT_LABEL}", f"/bin/launchctl disable {GUI}/{AGENT_LABEL}",
                      f"/bin/launchctl bootout {GUI}/{COLLECTOR_LABEL}",
                      f"/bin/launchctl disable {GUI}/{COLLECTOR_LABEL}"]
    assert not (tmp_path / f"{AGENT_LABEL}.plist").exists()  # dry run writes nothing


def test_agent_plist_is_background_low_priority_and_lints(tmp_path: Path) -> None:
    text = agent_plist("/Users/x/.local/bin/ops-agent")
    d = plistlib.loads(text.encode())
    assert d["Label"] == AGENT_LABEL and d["ProgramArguments"][0] == "/Users/x/.local/bin/ops-agent"
    assert d.get("Nice") == 10 and d.get("LowPriorityIO") is True and d.get("ProcessType") == "Background"
    assert "Sockets" not in d
    (tmp_path / "p.plist").write_text(text)
    assert subprocess.run(["/usr/bin/plutil", "-lint", str(tmp_path / "p.plist")], capture_output=True).returncode == 0


SHIM = r"""#!/bin/zsh
# scratch launchctl shim: the disabled-map verbs are recorded here, everything else is the real launchctl
st="${0:h}/disabled.txt"
case "$1" in
  enable) print -r -- "${2#*/*/} enabled" >> "$st" ;;
  disable) print -r -- "${2#*/*/} disabled" >> "$st" ;;
  print-disabled) [[ -f "$st" ]] && while read -r lb v; do print -r -- "\"$lb\" => $v"; done < "$st" ;;
  *) exec /bin/launchctl "$@" ;;
esac
"""


def shim(where: Path) -> str:
    where.mkdir(parents=True, exist_ok=True)
    exe = where / "launchctl"
    exe.write_text(SHIM)
    exe.chmod(0o755)
    return str(exe)


@pytest.fixture
def scratch(tmp_path: Path) -> Iterator[tuple[Launchctl, str, str]]:
    sfx = ".s161test-" + secrets.token_hex(4)
    lc = Launchctl(tmp_path / "LaunchAgents", launchctl=shim(tmp_path / "shim"))
    a, c = AGENT_LABEL + sfx, COLLECTOR_LABEL + sfx
    try:
        yield lc, a, c
    finally:
        lc.uninstall((a, c))


def _job(label: str) -> str:
    return plistlib.dumps({"Label": label, "ProgramArguments": ["/bin/sleep", "600"], "RunAtLoad": True,
                           "ProcessType": "Background"}).decode()


@pytest.mark.skipif(not _gui_ok(), reason="needs a GUI launchd domain")
def test_bootstrap_bootout_and_the_kill_switch_leave_the_sibling_loaded(scratch: tuple[Launchctl, str, str]) -> None:
    lc, a, c = scratch
    for lb in (a, c):
        lc.write_plist(lb, _job(lb))
        assert lc.load(lb).ok and lc.loaded(lb)
    assert lc.load(a).detail == "already loaded"
    assert lc.unload(a).ok and not lc.loaded(a) and lc.loaded(c)  # bootout touches only its own label
    assert lc.load(a).ok and lc.loaded(a)
    killed = lc.kill((a,))
    assert killed[0].ok and not lc.loaded(a) and lc.loaded(c)  # the kill switch leaves other jobs loaded
    r = subprocess.run([lc.launchctl, "print-disabled", GUI], capture_output=True, text=True)
    assert re.search(rf'"{re.escape(a)}" => (disabled|true)', r.stdout)
    done = lc.uninstall((a, c))
    assert all(d.ok for d in done) and not lc.loaded(c) and not lc.plist_path(c).exists()
    r = subprocess.run([lc.launchctl, "print-disabled", GUI], capture_output=True, text=True)
    assert f'"{a}" => enabled' in r.stdout  # uninstall cleared the override (in the shim)
    real = subprocess.run(["/bin/launchctl", "print-disabled", GUI], capture_output=True, text=True).stdout
    assert a not in real and c not in real  # nothing reached the real disabled map


SAMPLE = {"host": "alphapro", "sampled_at": "2026-11-28T21:59:30Z", "cpu_pct": 7.5,
          "ram": {"used_mb": 9000, "total_mb": 65536}, "swap_used_mb": 0.0,
          "disks": [{"volume": "Macintosh HD", "free_gb": 512}], "apps": {"ops-agent": "0.7.0"},
          "models": {"ollama": "0.13.0"}, "network": {"thunderbolt": {"link": "up"}}}


def test_offline_local_view_is_read_only_and_labelled_et() -> None:
    page = render(SAMPLE, "2026-11-28T21:58:00Z")
    assert "OFFLINE \u00b7 last seen Nov 28, 2026, 4:58 PM ET" in page
    assert "alphapro \u00b7 local view" in page and "0 MB" in page and "8.8 / 64 GB" in page
    for word in ("<button", "<form", "<script", "href=", "onclick", "#ffffff", "#fff;", "#fff}"):
        assert word not in page.lower()
    assert "OFFLINE \u00b7 last seen never" in render(SAMPLE, None)
    assert "&lt;b&gt;" in render(dict(SAMPLE, host="<b>"), None)


def test_offline_local_view_uses_the_theme_tokens() -> None:
    hud, gh = render(SAMPLE, None), render(SAMPLE, None, "github-dark")
    slate = render(SAMPLE, None, "slate")
    assert "background:#080e19" in hud and "color:#5ee1ff" in hud
    assert "background:#0d1117" in gh and "color:#4493f8" in gh
    assert "background:#0d1117" in slate and "color:#4493f8" in slate  # 0.14.1 item 14: Slate is GitHub Dark
    for page in (hud, gh, slate):  # 0.11.2: HUDdy fonts and an amber outlined chip, no bright accent banner
        assert "#ffffff" not in page.lower() and "#fff;" not in page.lower() and ".bar{" not in page
        assert "IBM Plex Sans" in page and "IBM Plex Mono" in page and 'class="chip"' in page
    assert render(SAMPLE, None, "nope") == hud
