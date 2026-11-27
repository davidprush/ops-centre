# Ops Centre S3 0.1.2 - BotMachine block (live-tested on BotMachine with a throwaway HOME).
# Installs huddy-theme 0.1.0, ops-core 0.1.1, ops-agent 0.1.2, ops-collector and ops-tui 0.1.0 from the local s3-0.1.2/dist folder into ~/.local/share/ops-centre/venv-s3
# and links ~/.local/bin/ops, ops-agent and ops-collector. LaunchAgents are loaded only with OPS_LAUNCHAGENTS=1. No keys are installed.
( set -e -o pipefail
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
  print -r -- "== requirements =="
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
  print -r -- "== stage =="
  DIST=${OPS_DIST:-/Users/Shared/GrokProjects/ops-centre/s3-0.1.2/dist}
  STAGE=$(mktemp -d "${TMPDIR:-/tmp}/ops-s3-install.XXXXXX")
  cp "$DIST"/*-py3-none-any.whl "$DIST"/*-py3-none-any.whl.sha256 "$STAGE"/ 2>/dev/null || true
  for w in huddy_theme-0.1.0 ops_core-0.1.1 ops_agent-0.1.2 ops_collector-0.1.0 ops_tui-0.1.0; do
    if [[ ! -f $STAGE/$w-py3-none-any.whl ]]; then
      print -r -- "Missing wheel $w-py3-none-any.whl; nothing was installed."
      print -r -- "Expected in $DIST. Rebuild or copy the s3-0.1.2/dist folder there, then paste this block again."
      rm -rf "$STAGE"
      exit 1
    fi
  done
  (cd "$STAGE" && /usr/bin/shasum -a 256 -c ./*.whl.sha256)
  print -r -- "== install =="
  VENV=$HOME/.local/share/ops-centre/venv-s3
  rm -rf "$VENV"
  $PY -m venv "$VENV"
  "$VENV/bin/python" -m pip install -q "$STAGE"/huddy_theme-0.1.0-py3-none-any.whl "$STAGE"/ops_core-0.1.1-py3-none-any.whl "$STAGE"/ops_agent-0.1.2-py3-none-any.whl "$STAGE"/ops_collector-0.1.0-py3-none-any.whl "$STAGE"/ops_tui-0.1.0-py3-none-any.whl
  mkdir -p "$HOME/.local/bin"
  for t in ops ops-agent ops-collector; do ln -sf "$VENV/bin/$t" "$HOME/.local/bin/$t"; done
  rm -rf "$STAGE"
  CONF=$HOME/.config/ops-centre
  mkdir -p "$CONF"
  if [[ ! -f $CONF/agent.toml ]]; then
    print -r -- 'host = "botmachine"' > "$CONF/agent.toml"
    print -r -- 'link = "auto"' >> "$CONF/agent.toml"
    print -r -- 'disks = ["/"]' >> "$CONF/agent.toml"
    print -r -- "wrote $CONF/agent.toml"
  else
    print -r -- "kept the existing $CONF/agent.toml"
  fi
  print -r -- "== check =="
  "$VENV/bin/ops" about
  "$VENV/bin/ops-agent" sample --json | "$VENV/bin/python" -c 'import json, sys; s = json.load(sys.stdin); print("sample:", s["schema"], s["host"], "temperature", s["temperature"]["state"], "swap", s["swap_used_mb"], "MB")'
  if "$VENV/bin/ops-agent" act --plan 0000000000000000000000000000000000000000000000000000000000000000 --step 1 2>/dev/null; then
    print -r -- "act: NOT refused (unexpected)"; exit 1
  else
    print -r -- "act: refused, as it should be in 0.1.x"
  fi
  print -r -- "== LaunchAgents =="
  if [[ ${OPS_LAUNCHAGENTS:-0} == 1 ]]; then
    mkdir -p "$HOME/Library/LaunchAgents"
    for t in ops-agent ops-collector; do
      "$VENV/bin/$t" plist > "$HOME/Library/LaunchAgents/net.secondbrain.$t.plist"
      /bin/launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/net.secondbrain.$t.plist"
      print -r -- "loaded net.secondbrain.$t"
    done
  else
    print -r -- "not loaded (paste again with OPS_LAUNCHAGENTS=1 to load net.secondbrain.ops-agent and net.secondbrain.ops-collector)"
  fi
  print -r -- "Done. Start the fleet view with:  ~/.local/bin/ops   (t: theme, F10: menu, a: alerts, q: quit)"
)
