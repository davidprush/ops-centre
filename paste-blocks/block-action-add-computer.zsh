# Ops Centre S15 0.5.0 - add-computer block (run on the NEW Mac after SSHush onboarding and the ops-web Add action are
# APPROVED). Installs ops-agent 0.5.0 + ops-core 0.5.0 from the S15 release zip into ~/.local/share/ops-centre/venv-s15-agent
# and takes one local sample. The Mac stays observe-only in Ops Centre until its first good sample arrives.
# Usage: copy ops-centre-s15-0.5.0.zip + .sha256 next to OPS_ZIP (default ~/ops-centre-s15-0.5.0.zip), then paste.
# OPS_DRY_RUN=1 checks everything and prints what it would install without installing.
( set -e -o pipefail
  cd ~
  print -r -- "== pre-check: $(hostname -s) $(TZ=America/New_York date '+%Y-%m-%d %H:%M ET') =="
  if /sbin/ifconfig bridge0 2>/dev/null | /usr/bin/grep -q 'status: active'; then
    print -r -- "Thunderbolt Bridge: active (docked)"
  else
    print -r -- "Thunderbolt Bridge: not active (not docked)"
  fi
  if /usr/bin/curl -fsS -m 2 http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
    print -r -- "Ollama: answering on 127.0.0.1:11434"
  else
    print -r -- "Ollama: not answering (fine for this step)"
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
    print -r -- "STOP: Python 3.11-3.13 was not found; nothing was installed."
    print -r -- "Install it, then paste this block again:  brew install python@3.13   (or: uv python install 3.13)"
    exit 1
  fi
  print -r -- "python: $PY ($($PY -c 'import platform; print(platform.python_version())'))"
  print -r -- "== stage =="
  ZIP=${OPS_ZIP:-$HOME/ops-centre-s15-0.5.0.zip}
  if [[ ! -f $ZIP || ! -f $ZIP.sha256 ]]; then
    print -r -- "STOP: missing release zip ops-centre-s15-0.5.0.zip (or its .sha256); nothing was installed."
    print -r -- "Expected at $ZIP. Copy it there (from BotMachine), then paste this block again."
    exit 1
  fi
  STAGE=$(mktemp -d "${TMPDIR:-/tmp}/ops-s15-addagent.XXXXXX")
  /bin/cp "$ZIP" "$STAGE/ops-centre-s15-0.5.0.zip"
  /bin/cp "$ZIP.sha256" "$STAGE/ops-centre-s15-0.5.0.zip.sha256"
  if ! (cd "$STAGE" && /usr/bin/shasum -a 256 -c ops-centre-s15-0.5.0.zip.sha256); then
    print -r -- "STOP: the release zip does not match its .sha256; nothing was installed."
    rm -rf "$STAGE"
    exit 1
  fi
  /usr/bin/ditto -x -k "$STAGE/ops-centre-s15-0.5.0.zip" "$STAGE/x"
  R=$STAGE/x/ops-centre-s15-0.5.0
  (cd "$R" && /usr/bin/shasum -a 256 -c MANIFEST.sha256 >/dev/null)
  print -r -- "MANIFEST.sha256: all files OK"
  VENV=$HOME/.local/share/ops-centre/venv-s15-agent
  if [[ ${OPS_DRY_RUN:-0} == 1 ]]; then
    print -r -- "DRY-RUN: would install ops_core-0.5.0 + ops_agent-0.5.0 into $VENV and take one sample"
    rm -rf "$STAGE"
    exit 0
  fi
  print -r -- "== install =="
  rm -rf "$VENV"
  $PY -m venv "$VENV"
  "$VENV/bin/python" -m pip install -q "$R"/dist/ops_core-0.5.0-py3-none-any.whl "$R"/dist/ops_agent-0.5.0-py3-none-any.whl
  rm -rf "$STAGE"
  print -r -- "== first sample =="
  "$VENV/bin/ops-agent" --version
  "$VENV/bin/python" -c 'import ops_core, ops_agent; print("ops-core", ops_core.__version__, "| ops-agent", ops_agent.__version__)'
  print -r -- "Done. Ops Centre keeps this Mac observe-only until its first good sample, then marks it active."
)
