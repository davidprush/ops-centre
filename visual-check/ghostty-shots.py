"""Real Ghostty shots of the ``ops`` TUI, locally and over ssh to a scratch localhost sshd (Template V1-V3, V14, V15).

Ghostty runs one command directly (no tmux). The harness never presets COLORTERM: Ghostty is started through
``env -u COLORTERM`` so nothing leaks in from the harness, and each case runs through a small wrapper that first
records TERM / TERM_PROGRAM / COLORTERM / LANG as the TUI process sees them (``env-seen.log``); the app then adds the
colour system it chose after ``force_truecolor()``. Over ssh only TERM reaches the remote side, which is the point.
Forced cases (and only these) change the environment: TERM=xterm-256color / xterm-16color with COLORTERM and
TERM_PROGRAM unset. Screenshot method as NuzeHub TUI 0.2.3: ``screencapture -x -o -l <window id>``.

The wrapper scripts and Ghostty configs go into <scratch dir>, which must be outside the work tree (the S2 harness
wrote them into the work-tree root; S3 refuses any scratch dir inside a folder holding a pyproject.toml).

Usage: python ghostty-shots.py <out dir> <scratch dir> <venv> <winlist binary> <ssh_config> <state dir> <ssh host>

S24: ``OPS_SHOT_THEMES=slate`` shoots the opt-in HUDdy Slate instead (local and ssh: 80x24, 120x40, 200x50, a selected
row, the detail view and the see-through F10 menu); the default (unset) is the HUDdy / GitHub Dark set as before.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

OUT, WORK, VENV, WINLIST, SSH_CFG, STATE = (Path(a) for a in sys.argv[1:7])
SSH_HOST = sys.argv[7]
GHOSTTY_BIN = "/Applications/Ghostty.app/Contents/MacOS/ghostty"
ENVLOG = OUT / "env-seen.log"
GHOSTTY_CONFIG = """\
font-size = 14
font-family = MesloLGS NF
window-width = {cols}
window-height = {rows}
window-save-state = never
confirm-close-surface = false
quit-after-last-window-closed = true
window-padding-x = 2
window-padding-y = 2
window-padding-balance = false
theme = GitHub Dark
background = #101216
foreground = #8b949e
macos-titlebar-style = transparent
"""
FORCED = {
    "forced-256": "unset COLORTERM TERM_PROGRAM\nexport TERM=xterm-256color\n",
    "forced-16": "unset COLORTERM TERM_PROGRAM\nexport TERM=xterm-16color\n",
}
FIRST_ROW = 4  # menu bar, tabs, pane top border, table header, then the first data row


def cases() -> list[dict]:
    themes = tuple(os.environ.get("OPS_SHOT_THEMES", "huddy,github-dark").split(","))
    if themes == ("slate",):
        return slate_cases()
    out = []
    for mode in ("local", "ssh"):
        for theme in themes:
            for cols, rows in ((80, 24), (120, 40), (200, 50)):
                out.append(dict(name=f"{mode}-{theme}-{cols}x{rows}", mode=mode, theme=theme, cols=cols, rows=rows,
                                select=0, screen="main", forced=None))
            out.append(dict(name=f"{mode}-{theme}-120x40-select", mode=mode, theme=theme, cols=120, rows=40, select=2,
                            screen="main", forced=None))
            out.append(dict(name=f"{mode}-{theme}-120x40-detail", mode=mode, theme=theme, cols=120, rows=40,
                            select=4, screen="detail", forced=None))
    for forced in FORCED:
        out.append(dict(name=f"local-huddy-120x40-{forced}", mode="local", theme="huddy", cols=120, rows=40, select=0,
                        screen="main", forced=forced))
    for screen in ("menu", "alerts", "settings"):
        out.append(dict(name=f"local-huddy-120x40-{screen}", mode="local", theme="huddy", cols=120, rows=40,
                        select=0, screen=screen, forced=None))
    out.append(dict(name="local-huddy-80x24-ascii", mode="local", theme="huddy", cols=80, rows=24, select=0,
                    screen="main", forced=None, ascii=True))
    for c in out:
        c["sel_row"] = FIRST_ROW + c["select"] if c["screen"] == "main" else None
        c["idle"] = c["name"] in ("local-huddy-120x40", "ssh-huddy-120x40")
    return out


def slate_cases() -> list[dict]:
    out = []
    for mode in ("local", "ssh"):
        for cols, rows in ((80, 24), (120, 40), (200, 50)):
            out.append(dict(name=f"{mode}-slate-{cols}x{rows}", mode=mode, theme="slate", cols=cols, rows=rows, select=0,
                            screen="main", forced=None))
        out.append(dict(name=f"{mode}-slate-120x40-select", mode=mode, theme="slate", cols=120, rows=40, select=2,
                        screen="main", forced=None))
        out.append(dict(name=f"{mode}-slate-120x40-detail", mode=mode, theme="slate", cols=120, rows=40, select=4,
                        screen="detail", forced=None))
        out.append(dict(name=f"{mode}-slate-120x40-menu", mode=mode, theme="slate", cols=120, rows=40, select=0,
                        screen="menu", forced=None))
    for c in out:
        c["sel_row"] = FIRST_ROW + c["select"] if c["screen"] == "main" else None
        c["idle"] = c["name"] in ("local-slate-120x40", "ssh-slate-120x40")
    return out


def sh(cmd: list[str], timeout: float = 15) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False).stdout


def ghostty_running() -> bool:
    return bool(sh(["/usr/bin/pgrep", "-x", "ghostty"]).strip())


def quit_ghostty() -> None:
    sh(["/usr/bin/osascript", "-e", 'tell application "Ghostty" to quit'], timeout=10)
    for _ in range(32):
        if not ghostty_running():
            return
        time.sleep(0.25)
    sh(["/usr/bin/pkill", "-x", "ghostty"])
    time.sleep(1)


def window() -> tuple[str, int, int] | None:
    best = None
    for line in sh([str(WINLIST)]).splitlines():
        m = re.match(r"id=(\d+) pid=\d+ owner=Ghostty size=([\d.]+)x([\d.]+)", line)
        if m:
            w, h = int(float(m.group(2))), int(float(m.group(3)))
            if best is None or w * h > best[1] * best[2]:
                best = (m.group(1), w, h)
    return best


def cpu_seconds(pid: str) -> float | None:
    t = sh(["/bin/ps", "-o", "time=", "-p", pid]).strip()
    if not t:
        return None
    parts = [float(x) for x in t.split(":")]
    sec = 0.0
    for p in parts:
        sec = sec * 60 + p
    return sec


def idle_cpu(seconds: float = 10.0) -> str:
    pids = sh(["/usr/bin/pgrep", "-f", f"{VENV}/bin/ops "]).split()
    if not pids:
        return "idle: ops process not found"
    pid = pids[-1]
    a, t0 = cpu_seconds(pid), time.monotonic()
    time.sleep(seconds)
    b, t1 = cpu_seconds(pid), time.monotonic()
    if a is None or b is None:
        return "idle: process ended during the measurement"
    return f"idle CPU over {t1 - t0:.1f} s: {100 * (b - a) / (t1 - t0):.2f}% (cpu time {b - a:.2f} s)"


def wrapper(c: dict) -> Path:
    args = ["--theme", c["theme"], "--select", str(c["select"]), "--state-dir", f"'{STATE}'"]
    if c["screen"] != "main":
        args += ["--start", c["screen"]]
    if c.get("ascii"):
        args.append("--ascii")
    p = WORK / f"tui-{c['name']}"
    p.write_text("#!/bin/zsh\n" + FORCED.get(c["forced"] or "", "")
                 + f"print -r -- \"{c['name']} (app side): TERM=${{TERM-<unset>}} TERM_PROGRAM=${{TERM_PROGRAM-<unset>}} "
                 f"COLORTERM=${{COLORTERM-<unset>}} LANG=${{LANG-<unset>}} SSH_CONNECTION=${{SSH_CONNECTION:+set}}\" "
                 f">> {ENVLOG}\n"
                 f"export OPS_TUI_ENV_LOG={ENVLOG}\n"
                 f"exec {VENV}/bin/ops {' '.join(args)}\n")
    p.chmod(0o755)
    if c["mode"] == "local":
        return p
    launcher = WORK / f"ssh-{c['name']}"
    launcher.write_text("#!/bin/zsh\n"
                        f"print -r -- \"{c['name']} (ssh client side): TERM=${{TERM-<unset>}} "
                        f"TERM_PROGRAM=${{TERM_PROGRAM-<unset>}} COLORTERM=${{COLORTERM-<unset>}}\" >> {ENVLOG}\n"
                        f"exec /usr/bin/ssh -F {SSH_CFG} -t {SSH_HOST} {p}\n")
    launcher.chmod(0o755)
    return launcher


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for parent in [WORK, *WORK.parents]:
        if (parent / "pyproject.toml").exists():
            raise SystemExit(f"scratch dir {WORK} is inside a source tree; use a folder under $TMPDIR")
    WORK.mkdir(parents=True, exist_ok=True)
    if ghostty_running():
        raise SystemExit("Ghostty is already running; refusing to take shots")
    results, meta = [], []
    for c in cases():
        conf = WORK / f"g{c['cols']}x{c['rows']}.conf"
        conf.write_text(GHOSTTY_CONFIG.format(cols=c["cols"], rows=c["rows"]))
        cmd = ["/usr/bin/env", "-u", "COLORTERM", GHOSTTY_BIN, "--config-default-files=false",
               f"--config-file={conf}", "-e", "/bin/zsh", str(wrapper(c))]
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        win = None
        for _ in range(60):
            time.sleep(0.25)
            win = window()
            if win and win[1] >= 400:
                break
        time.sleep(6 if c["mode"] == "ssh" else 5)
        png = OUT / f"{c['name']}.png"
        note = ""
        try:
            if not win:
                raise RuntimeError("no Ghostty window")
            win = window() or win
            png.unlink(missing_ok=True)
            r = subprocess.run(["/usr/sbin/screencapture", "-x", "-o", "-l", win[0], str(png)], capture_output=True,
                               text=True, timeout=20)
            if r.returncode != 0 or not png.exists() or png.stat().st_size < 1000:
                raise RuntimeError(f"screencapture rc={r.returncode}")
            if c["idle"]:
                note = idle_cpu()
            results.append(f"{c['name']}: captured window {win[0]} ({win[1]}x{win[2]} pt) {note}".rstrip())
            meta.append(c)
        except Exception as exc:  # noqa: BLE001 - recorded, never hidden
            results.append(f"{c['name']}: NOT CAPTURED ({exc})")
        finally:
            quit_ghostty()
            time.sleep(1.0)
    (OUT / "cases.json").write_text(json.dumps(meta, indent=1) + "\n")
    (OUT / "shots.txt").write_text("\n".join(results) + "\n")
    print("\n".join(results))
    return 0 if len(meta) == len(cases()) else 1


if __name__ == "__main__":
    sys.exit(main())
