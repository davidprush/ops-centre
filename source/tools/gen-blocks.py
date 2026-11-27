"""Writes the S3 paste blocks (paste-blocks/block-*.zsh). Run from the repo root: python3 tools/gen-blocks.py"""

from __future__ import annotations

from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "paste-blocks"
DIST = "/Users/Shared/GrokProjects/ops-centre/s3-0.1.2/dist"
VENV = "$HOME/.local/share/ops-centre/venv-s3"

PRECHECK = """( set -e -o pipefail
  cd ~
  print -r -- "== pre-check: $(hostname -s) $(TZ=America/New_York date '+%Y-%m-%d %H:%M ET') =="
  if /sbin/ifconfig bridge0 2>/dev/null | /usr/bin/grep -q 'status: active'; then
    print -r -- "Thunderbolt Bridge: active (docked)"
  else
    print -r -- "Thunderbolt Bridge: not active (not docked; fine for this install)"
  fi
  if /usr/bin/curl -fsS -m 2 http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
    print -r -- "Ollama: answering on 127.0.0.1:11434"
  else
    print -r -- "Ollama: not answering (fine: the agent reports it and carries on)"
  fi
  print -r -- "swap: $(/usr/sbin/sysctl -n vm.swapusage)"
"""

PYTHON = """  print -r -- "== requirements =="
  PY=""
  for c in ${=OPS_PYTHONS:-/opt/homebrew/bin/python3.13 /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.11 /usr/local/bin/python3 /usr/bin/python3}; do
    if [[ -x $c ]] && $c -c 'import sys; sys.exit(0 if (3, 11) <= sys.version_info[:2] < (3, 14) else 1)' 2>/dev/null; then
      PY=$c; break
    fi
  done
  if [[ -z $PY ]]; then
    print -r -- "Python 3.11-3.13 was not found; nothing was installed."
    print -r -- "Install it, then paste this block again:  brew install python@3.13   (or: uv python install 3.13)"
    exit 1
  fi
  print -r -- "python: $PY ($($PY -c 'import platform; print(platform.python_version())'))"
"""


def wheel_check(wheels: list[str], hint: str) -> str:
    names = " ".join(wheels)
    return f"""  for w in {names}; do
    if [[ ! -f $STAGE/$w-py3-none-any.whl ]]; then
      print -r -- "Missing wheel $w-py3-none-any.whl; nothing was installed."
      print -r -- "{hint}"
      rm -rf "$STAGE"
      exit 1
    fi
  done
  (cd "$STAGE" && /usr/bin/shasum -a 256 -c ./*.whl.sha256)
"""


def agent_toml(host: str) -> str:
    return f"""  CONF=$HOME/.config/ops-centre
  mkdir -p "$CONF"
  if [[ ! -f $CONF/agent.toml ]]; then
    print -r -- 'host = "{host}"' > "$CONF/agent.toml"
    print -r -- 'link = "auto"' >> "$CONF/agent.toml"
    print -r -- 'disks = ["/"]' >> "$CONF/agent.toml"
    print -r -- "wrote $CONF/agent.toml"
  else
    print -r -- "kept the existing $CONF/agent.toml"
  fi
"""


AGENT_CHECK = """  "$VENV/bin/ops-agent" sample --json | "$VENV/bin/python" -c 'import json, sys; s = json.load(sys.stdin); print("sample:", s["schema"], s["host"], "temperature", s["temperature"]["state"], "swap", s["swap_used_mb"], "MB")'
  if "$VENV/bin/ops-agent" act --plan 0000000000000000000000000000000000000000000000000000000000000000 --step 1 2>/dev/null; then
    print -r -- "act: NOT refused (unexpected)"; exit 1
  else
    print -r -- "act: refused, as it should be in 0.1.x"
  fi
"""

LAUNCH = """  print -r -- "== LaunchAgents =="
  if [[ ${{OPS_LAUNCHAGENTS:-0}} == 1 ]]; then
    mkdir -p "$HOME/Library/LaunchAgents"
    for t in {tools}; do
      "$VENV/bin/$t" plist > "$HOME/Library/LaunchAgents/net.secondbrain.$t.plist"
      /bin/launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/net.secondbrain.$t.plist"
      print -r -- "loaded net.secondbrain.$t"
    done
  else
    print -r -- "not loaded (paste again with OPS_LAUNCHAGENTS=1 to load {labels})"
  fi
"""


def header(title: str, what: str) -> str:
    return f"# Ops Centre S3 0.1.2 - {title}\n# {what}\n"


def botmachine() -> str:
    wheels = ["huddy_theme-0.1.0", "ops_core-0.1.1", "ops_agent-0.1.2", "ops_collector-0.1.0", "ops_tui-0.1.0"]
    return (header("BotMachine block (live-tested on BotMachine with a throwaway HOME).",
                   "Installs huddy-theme 0.1.0, ops-core 0.1.1, ops-agent 0.1.2, ops-collector and ops-tui 0.1.0 from the "
                   "local s3-0.1.2/dist folder into ~/.local/share/ops-centre/venv-s3\n# and links ~/.local/bin/ops, "
                   "ops-agent and ops-collector. LaunchAgents are loaded only with OPS_LAUNCHAGENTS=1. No keys are "
                   "installed.")
            + PRECHECK + PYTHON
            + f"""  print -r -- "== stage =="
  DIST=${{OPS_DIST:-{DIST}}}
  STAGE=$(mktemp -d "${{TMPDIR:-/tmp}}/ops-s3-install.XXXXXX")
  cp "$DIST"/*-py3-none-any.whl "$DIST"/*-py3-none-any.whl.sha256 "$STAGE"/ 2>/dev/null || true
"""
            + wheel_check(wheels, "Expected in $DIST. Rebuild or copy the s3-0.1.2/dist folder there, then paste this block again.")
            + f"""  print -r -- "== install =="
  VENV={VENV}
  rm -rf "$VENV"
  $PY -m venv "$VENV"
  "$VENV/bin/python" -m pip install -q {" ".join(f'"$STAGE"/{w}-py3-none-any.whl' for w in wheels)}
  mkdir -p "$HOME/.local/bin"
  for t in ops ops-agent ops-collector; do ln -sf "$VENV/bin/$t" "$HOME/.local/bin/$t"; done
  rm -rf "$STAGE"
"""
            + agent_toml("botmachine")
            + """  print -r -- "== check =="
  "$VENV/bin/ops" about
"""
            + AGENT_CHECK
            + LAUNCH.format(tools="ops-agent ops-collector", labels="net.secondbrain.ops-agent and net.secondbrain.ops-collector")
            + """  print -r -- "Done. Start the fleet view with:  ~/.local/bin/ops   (t: theme, F10: menu, a: alerts, q: quit)"
)
""")


def member(host: str, display: str, observe: bool = False) -> str:
    wheels = ["ops_core-0.1.1", "ops_agent-0.1.2"]
    note = (" MediaServer is observe-only: the agent is sampled and never changed." if observe else "")
    return (header(f"{display} block (optional; structural only - the builder never runs it on {display}).",
                   f"Paste into zsh on {display}. Copies ops-core 0.1.1 and ops-agent 0.1.2 from BotMachine (by host "
                   f"name), checks their sha256 and installs\n# them into ~/.local/share/ops-centre/venv-s3.{note} No "
                   "keys are installed; the ops-read line is printed for you to add yourself.")
            + PRECHECK + PYTHON
            + f"""  print -r -- "== stage =="
  STAGE=$(mktemp -d "${{TMPDIR:-/tmp}}/ops-s3-install.XXXXXX")
  /usr/bin/scp -q "botmachine:{DIST}/ops_*-py3-none-any.whl*" "$STAGE"/ || true
"""
            + wheel_check(wheels, "Check that BotMachine is reachable as botmachine (try: /usr/bin/ssh botmachine true) and that its s3-0.1.2/dist folder has the wheels, then paste this block again.")
            + f"""  print -r -- "== install =="
  VENV={VENV}
  rm -rf "$VENV"
  $PY -m venv "$VENV"
  "$VENV/bin/python" -m pip install -q {" ".join(f'"$STAGE"/{w}-py3-none-any.whl' for w in wheels)}
  mkdir -p "$HOME/.local/bin"
  ln -sf "$VENV/bin/ops-agent" "$HOME/.local/bin/ops-agent"
  rm -rf "$STAGE"
"""
            + agent_toml(host)
            + """  print -r -- "== check =="
  "$VENV/bin/ops-agent" --version
"""
            + AGENT_CHECK
            + LAUNCH.format(tools="ops-agent", labels="net.secondbrain.ops-agent")
            + """  print -r -- "For the collector, add one line to ~/.ssh/authorized_keys yourself (the public half of the ops-read key):"
  print -r -- '  restrict,command="'"$VENV"'/bin/ops-agent read-only" ssh-ed25519 <ops-read public key> ops-read'
  print -r -- "Done."
)
""")


def disable() -> str:
    return (header("disable block (optional; structural only - never run by the builder).",
                   "Boots out and removes only the net.secondbrain.ops-agent and net.secondbrain.ops-collector "
                   "LaunchAgents, the venv-s3 folder and the three links.\n# Configs under ~/.config/ops-centre and "
                   "the collector cache are kept.")
            + PRECHECK
            + """  print -r -- "== disable =="
  STAGE=$(mktemp -d "${TMPDIR:-/tmp}/ops-s3-disable.XXXXXX")
  for label in net.secondbrain.ops-agent net.secondbrain.ops-collector; do
    /bin/launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
    if [[ -f $HOME/Library/LaunchAgents/$label.plist ]]; then
      rm -f "$HOME/Library/LaunchAgents/$label.plist"
      print -r -- "removed LaunchAgent $label" >> "$STAGE/removed.txt"
    fi
  done
  if [[ -d $HOME/.local/share/ops-centre/venv-s3 ]]; then
    rm -rf "$HOME/.local/share/ops-centre/venv-s3"
    print -r -- "removed ~/.local/share/ops-centre/venv-s3" >> "$STAGE/removed.txt"
  fi
  for t in ops ops-agent ops-collector; do
    if [[ -L $HOME/.local/bin/$t ]]; then rm -f "$HOME/.local/bin/$t"; print -r -- "removed ~/.local/bin/$t" >> "$STAGE/removed.txt"; fi
  done
  if [[ -f $STAGE/removed.txt ]]; then /bin/cat "$STAGE/removed.txt"; else print -r -- "nothing to remove"; fi
  rm -rf "$STAGE"
  print -r -- "Done."
)
""")


def main() -> None:
    blocks = {"botmachine": botmachine(), "airhub": member("airhub", "AirHub"),
              "alphapro": member("alphapro", "AlphaPro"), "airclient": member("airclient", "AirClient"),
              "mediaserver": member("mediaserver", "MediaServer", observe=True), "disable": disable()}
    for name, text in blocks.items():
        (OUT / f"block-{name}.zsh").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
