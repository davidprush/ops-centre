# Ops Centre S24 0.11.0 - AirHub: install. Paste on AirHub.
# Installs ops-agent 0.10.0 (+ ops-core; Ops Centre 0.11.0) into ~/.local/share/ops-centre/venv-s24 from the release zip, links
# ~/.local/bin/ops-agent (the exact path SSHush 1.1.2's forced command runs), copies Ops.app to ~/Applications and
# checks the forced-command path in a clean zsh. ops-collector and ops-web are installed here (AirHub only runs them).
# Existing apps and LaunchAgents are not touched. OPS_DRY_RUN=1 checks everything and installs nothing.
# Takes ops-centre-s24-0.11.0.zip (+ .sha256) from ~ or OPS_ZIP, else copies it from BotMachine by host name.
( set -e -o pipefail
  cd ~
  print -r -- "== pre-check: $(hostname -s) $(TZ=America/New_York date '+%Y-%m-%d %H:%M ET') =="
  if /sbin/ifconfig bridge0 2>/dev/null | /usr/bin/grep -q 'status: active'; then
    print -r -- "Thunderbolt Bridge: active (docked)"
  else
    print -r -- "Thunderbolt Bridge: not active (not docked)"
    if [[ 1 == 1 && ${OPS_UNDOCKED_OK:-0} != 1 ]]; then
      print -r -- "STOP: this Mac is not docked. Dock it (Thunderbolt Bridge active), or paste again with OPS_UNDOCKED_OK=1 to go over Wi-Fi. Nothing changed."
      exit 2
    fi
  fi
  OLLAMA=${OPS_OLLAMA_URL:-http://127.0.0.1:11434}
  if /usr/bin/curl -fsS -m 2 "$OLLAMA/api/version" >/dev/null 2>&1; then
    print -r -- "Ollama: answering on ${OLLAMA#http://}"
  else
    print -r -- "Ollama: not answering (fine for this step)"
  fi
  SWAP_MB=$(/usr/sbin/sysctl -n vm.swapusage | /usr/bin/awk '{v = $6; sub("M", "", v); printf "%d", v}')
  print -r -- "swap: $(/usr/sbin/sysctl -n vm.swapusage)"
  if (( SWAP_MB >= ${OPS_SWAP_STOP_MB:-1024} )); then
    print -r -- "STOP: swap in use is ${SWAP_MB} MB (1024 MB or more). Close something heavy, then paste again. Nothing changed."
    exit 2
  elif (( SWAP_MB >= ${OPS_SWAP_WARN_MB:-512} )); then
    print -r -- "WARNING: swap in use is ${SWAP_MB} MB (512 MB or more); continuing."
  fi
  MAC=airhub
  if [[ ${OPS_MAC_CHECK:-1} == 1 ]]; then
    here=${(L)$(/usr/sbin/scutil --get LocalHostName 2>/dev/null || hostname -s)}
    if [[ $here != ${MAC}* ]]; then
      print -r -- "STOP: this block is for AirHub but this Mac is '$here'. Nothing changed."
      exit 2
    fi
  fi
  VENV=$HOME/.local/share/ops-centre/venv-s24
  AGENT=$HOME/.local/bin/ops-agent
  WORK=$(mktemp -d "${TMPDIR:-/tmp}/ops-s24-ops-block.XXXXXX")
  trap '/bin/rm -rf "$WORK"' EXIT
  print -r -- "== requirements =="
  PY=""
  for c in ${=OPS_PYTHONS:-/opt/homebrew/bin/python3.13 /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.11 /usr/local/bin/python3 /usr/bin/python3}; do
    if [[ -x $c ]] && $c -c 'import sys; sys.exit(0 if (3, 11) <= sys.version_info[:2] < (3, 14) else 1)' 2>/dev/null; then
      PY=$c; break
    fi
  done
  if [[ -z $PY ]]; then
    print -r -- "STOP: Python 3.11-3.13 was not found; nothing was installed."
    print -r -- "Install it, then paste this block again:  brew install python@3.13   (or: uv python install 3.13)"
    exit 1
  fi
  print -r -- "python: $PY ($($PY -c 'import platform; print(platform.python_version())'))"
  print -r -- "== stage =="
  ZIP=${OPS_ZIP:-$HOME/ops-centre-s24-0.11.0.zip}
  if [[ ! -f $ZIP && -z ${OPS_ZIP:-} ]]; then
    /usr/bin/scp -q "botmachine:/Users/Shared/GrokProjects/ops-centre/releases/ops-centre-s24-0.11.0.zip*" "$WORK"/ 2>/dev/null || true
    ZIP=$WORK/ops-centre-s24-0.11.0.zip
  fi
  if [[ ! -f $ZIP || ! -f $ZIP.sha256 ]]; then
    print -r -- "STOP: missing release zip ops-centre-s24-0.11.0.zip (or its .sha256); nothing was installed."
    print -r -- "Put it and its .sha256 in ~ (or set OPS_ZIP), or check that BotMachine answers as botmachine, then paste again."
    exit 1
  fi
  if [[ $ZIP != $WORK/ops-centre-s24-0.11.0.zip ]]; then
    /bin/cp "$ZIP" "$WORK/ops-centre-s24-0.11.0.zip"
    /bin/cp "$ZIP.sha256" "$WORK/ops-centre-s24-0.11.0.zip.sha256"
  fi
  if ! (cd "$WORK" && /usr/bin/shasum -a 256 -c ops-centre-s24-0.11.0.zip.sha256 >/dev/null); then
    print -r -- "STOP: the release zip does not match its .sha256; nothing was installed."
    exit 1
  fi
  print -r -- "ops-centre-s24-0.11.0.zip: sha256 OK"
  /usr/bin/ditto -x -k "$WORK/ops-centre-s24-0.11.0.zip" "$WORK/x"
  R=$WORK/x/ops-centre-s24-0.11.0
  (cd "$R" && /usr/bin/shasum -a 256 -c MANIFEST.sha256 >/dev/null)
  print -r -- "MANIFEST.sha256: all files OK"
  /usr/bin/codesign --verify --deep --strict "$R/app/Ops.app"
  print -r -- "Ops.app: signature valid (ad-hoc)"
  print -r -- "== settings =="
  mkdir -p "$HOME/.config/ops-centre/roles" "$HOME/.local/share/ops-centre" "$HOME/.ops-relocate/bin" "$HOME/.ops-relocate/services" "$HOME/.local/bin" "$HOME/Applications"
  chmod 700 "$HOME/.ops-relocate"
  if [[ -f $HOME/.config/ops-centre/agent.toml ]]; then
    have=$(/usr/bin/awk -F'"' '/^host *=/ {print $2; exit}' "$HOME/.config/ops-centre/agent.toml")
    if [[ -n $have && $have != $MAC ]]; then
      print -r -- "STOP: ~/.config/ops-centre/agent.toml says host = $have, not $MAC. Nothing installed."
      exit 1
    fi
    print -r -- "agent.toml: kept (host = ${have:-$MAC})"
  else
    print -r -- "host = \"$MAC\"" > "$HOME/.config/ops-centre/agent.toml"
    print -r -- "agent.toml: written (host = $MAC)"
  fi
  if [[ ${OPS_DRY_RUN:-0} == 1 ]]; then
    print -r -- "DRY-RUN: would install ops-agent + ops-collector + ops-web (Ops Centre 0.11.0) into $VENV, link ~/.local/bin/ops-agent and copy Ops.app"
    exit 0
  fi
  print -r -- "== install (beside the existing apps) =="
  if [[ -L $AGENT && $(/usr/bin/readlink "$AGENT") != $VENV/* && ! -f $HOME/.local/share/ops-centre/s24-previous-agent ]]; then
    /usr/bin/readlink "$AGENT" > "$HOME/.local/share/ops-centre/s24-previous-agent" 2>/dev/null || true
  fi
  rm -rf "$VENV.old"
  if [[ -d $VENV ]]; then mv "$VENV" "$VENV.old"; fi
  if ! ( $PY -m venv "$VENV" && "$VENV/bin/python" -m pip install -q "$R"/dist/ops_core-0.10.0-py3-none-any.whl "$R"/dist/ops_agent-0.10.0-py3-none-any.whl "$R"/dist/ops_collector-0.10.0-py3-none-any.whl "$R"/dist/huddy_theme-0.2.0-py3-none-any.whl "$R"/dist/ops_web-0.11.0-py3-none-any.whl ); then
    rm -rf "$VENV"
    if [[ -d $VENV.old ]]; then mv "$VENV.old" "$VENV"; fi
    print -r -- "STOP: pip install failed; the previous venv-s24 (if any) is back in place."
    exit 1
  fi
  rm -rf "$VENV.old"
  ln -sfn "$VENV/bin/ops-agent" "$HOME/.local/bin/ops-agent"
  ln -sfn "$VENV/bin/ops-collector" "$HOME/.local/bin/ops-collector"
  ln -sfn "$VENV/bin/ops-web" "$HOME/.local/bin/ops-web"
  role=$("$VENV/bin/python" -c 'from importlib.resources import files; print(files("ops_agent") / "data")')
  /bin/cp "$role/roles/ops-collector.toml" "$HOME/.config/ops-centre/roles/ops-collector.toml"
  /bin/cp "$role/opsvc.sh" "$HOME/.ops-relocate/bin/opsvc"
  chmod 700 "$HOME/.ops-relocate/bin/opsvc"
  if [[ ! -f $HOME/.ops-relocate/services/ops-collector.env ]]; then
    cat > "$HOME/.ops-relocate/services/ops-collector.env" <<'ENVEOF'
KIND=launchd
APP=ops-collector
LABEL=net.secondbrain.ops-collector
PLIST="$HOME/Library/LaunchAgents/net.secondbrain.ops-collector.plist"
VERSION_CMD="$HOME/.local/bin/ops-collector --version"
READY_FILE="$HOME/Library/Application Support/ops-centre/collector/fleet.json"
SMOKE="$HOME/.local/bin/ops-collector status"
ENVEOF
    print -r -- "wrote ~/.ops-relocate/services/ops-collector.env (launchd service helper config)"
  fi
  if [[ ! -f $HOME/.config/ops-centre/collector.toml ]]; then
    print -r -- 'hostmap = "~/.config/ops-centre/hostmap.json"' > "$HOME/.config/ops-centre/collector.toml"
    print -r -- 'state_dir = "~/Library/Application Support/ops-centre/collector"' >> "$HOME/.config/ops-centre/collector.toml"
    print -r -- 'loopback_only = false   # only takes effect with run --real-fleet (the LaunchAgent)' >> "$HOME/.config/ops-centre/collector.toml"
    print -r -- "wrote ~/.config/ops-centre/collector.toml"
  fi
  rm -rf "$HOME/Applications/Ops.app"
  /usr/bin/ditto "$R/app/Ops.app" "$HOME/Applications/Ops.app"
  /usr/bin/codesign --verify --deep --strict "$HOME/Applications/Ops.app"
  print -r -- "== check =="
  "$VENV/bin/python" -c 'import ops_core, ops_agent; print("ops-core", ops_core.__version__, "| ops-agent", ops_agent.__version__)'
  print -r -- "== forced-command path (clean zsh, PATH=/usr/bin:/bin:/usr/sbin:/sbin) =="
  fc=$(/usr/bin/env -i HOME="$HOME" PATH=/usr/bin:/bin:/usr/sbin:/sbin /bin/zsh -f -c '"$HOME/.local/bin/ops-agent" --version' 2>&1) || true
  if [[ $fc == 0.10.0 ]]; then
    print -r -- "~/.local/bin/ops-agent resolves in a clean zsh: ops-agent $fc"
  else
    print -r -- "STOP: ~/.local/bin/ops-agent does not run under the forced-command PATH (got: ${fc[1,80]})"
    exit 1
  fi
  print -r -- "Done: ops-collector and ops-web are installed here (AirHub only runs them). Nothing was started; next paste block-airhub-launchd.zsh."
)
