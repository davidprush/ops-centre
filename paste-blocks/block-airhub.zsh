# Ops Centre S13 0.3.0 - AirHub block (optional; structural only - the builder never runs it on AirHub).
# Paste into zsh on AirHub (where the collector runs). Copies the S13 release zip from BotMachine (by host name), checks its
# sha256 and MANIFEST, installs ops-web 0.3.0 into ~/.local/share/ops-centre/venv-s13 and Ops.app into ~/Applications.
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
    print -r -- "Ollama: not answering (fine: the Models card shows it as down)"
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
  STAGE=$(mktemp -d "${TMPDIR:-/tmp}/ops-s13-install.XXXXXX")
  /usr/bin/scp -q "botmachine:/Users/Shared/GrokProjects/ops-centre/releases/ops-centre-s13-0.3.0.zip*" "$STAGE"/ || true
  if [[ ! -f $STAGE/ops-centre-s13-0.3.0.zip || ! -f $STAGE/ops-centre-s13-0.3.0.zip.sha256 ]]; then
    print -r -- "Could not copy ops-centre-s13-0.3.0.zip and its .sha256 from BotMachine; nothing was installed."
    print -r -- "Check that BotMachine is reachable as botmachine (try: /usr/bin/ssh botmachine true), then paste this block again."
    rm -rf "$STAGE"
    exit 1
  fi
  if ! (cd "$STAGE" && /usr/bin/shasum -a 256 -c ops-centre-s13-0.3.0.zip.sha256); then
    print -r -- "The release zip does not match its .sha256; nothing was installed."
    rm -rf "$STAGE"
    exit 1
  fi
  /usr/bin/ditto -x -k "$STAGE/ops-centre-s13-0.3.0.zip" "$STAGE/x"
  R=$STAGE/x/ops-centre-s13-0.3.0
  (cd "$R" && /usr/bin/shasum -a 256 -c MANIFEST.sha256 >/dev/null)
  print -r -- "MANIFEST.sha256: all files OK"
  /usr/bin/codesign --verify --deep --strict "$R/app/Ops.app"
  print -r -- "Ops.app: signature valid (ad-hoc)"
  print -r -- "== install =="
  VENV=$HOME/.local/share/ops-centre/venv-s13
  rm -rf "$VENV"
  $PY -m venv "$VENV"
  "$VENV/bin/python" -m pip install -q "$R"/dist/huddy_theme-0.1.0-py3-none-any.whl "$R"/dist/ops_core-0.3.0-py3-none-any.whl "$R"/dist/ops_web-0.3.0-py3-none-any.whl
  mkdir -p "$HOME/.local/bin" "$HOME/Applications"
  ln -sf "$VENV/bin/ops-web" "$HOME/.local/bin/ops-web"
  rm -rf "$HOME/Applications/Ops.app"
  /usr/bin/ditto "$R/app/Ops.app" "$HOME/Applications/Ops.app"
  /usr/bin/codesign --verify --deep --strict "$HOME/Applications/Ops.app"
  rm -rf "$STAGE"
  print -r -- "== check =="
  "$VENV/bin/ops-web" --version
  "$VENV/bin/python" -c 'import huddy_theme, ops_core; print("huddy-theme", huddy_theme.__version__, "| ops-core", ops_core.__version__)'
  "$VENV/bin/ops-web" selftest | /usr/bin/tail -1
  print -r -- "Ops.app: $HOME/Applications/Ops.app (window title Ops Centre, opens http://127.0.0.1:8090/)"
  print -r -- "== LaunchAgent =="
  if [[ ${OPS_LAUNCHAGENTS:-0} == 1 ]]; then
    mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs/ops-centre"
    "$VENV/bin/ops-web" plist > "$HOME/Library/LaunchAgents/net.secondbrain.ops-web.plist"
    /bin/launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/net.secondbrain.ops-web.plist"
    print -r -- "loaded net.secondbrain.ops-web (read-only, 127.0.0.1:8090)"
  else
    print -r -- "not loaded (paste again with OPS_LAUNCHAGENTS=1 to keep ops-web running as net.secondbrain.ops-web)"
  fi
  print -r -- "Done. Start it by hand with:  ~/.local/bin/ops-web   then open http://127.0.0.1:8090/ or ~/Applications/Ops.app"
)
