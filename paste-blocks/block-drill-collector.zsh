# Ops Centre S14 0.4.0 - Drill 1 (collector round trip) block (any Mac with the release zip; live-tested on BotMachine).
# Drill 1 on THIS Mac only: two scratch sshd on 127.0.0.1 with fake HOMEs under ${TMPDIR:-/tmp} stand in for AirHub and
# AlphaPro, and ops-collector moves fake-airhub -> fake-alphapro -> back over real sshd/rsync with a pre-move backup,
# measured downtime and a 0600 scrubbed journal. Type the approval phrase it prints (OPS_DRILL_YES=1 accepts it for you).
# Installs nothing: a temporary venv, the scratch sshd, keys and fake HOMEs are all removed when it ends.
( set -e -o pipefail
  cd ~
  print -r -- "== pre-check: $(hostname -s) $(TZ=America/New_York date '+%Y-%m-%d %H:%M ET') =="
  if /sbin/ifconfig bridge0 2>/dev/null | /usr/bin/grep -q 'status: active'; then
    print -r -- "Thunderbolt Bridge: active (docked)"
  else
    print -r -- "Thunderbolt Bridge: not active (not docked; fine for this drill)"
  fi
  if /usr/bin/curl -fsS -m 2 http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
    print -r -- "Ollama: answering on 127.0.0.1:11434"
  else
    print -r -- "Ollama: not answering (fine: the drill does not use it)"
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
    print -r -- "Python 3.11-3.13 was not found; nothing was run."
    print -r -- "Install it, then paste this block again:  brew install python@3.13   (or: uv python install 3.13)"
    exit 1
  fi
  print -r -- "python: $PY ($($PY -c 'import platform; print(platform.python_version())'))"
  for t in ${=OPS_DRILL_TOOLS:-/usr/sbin/sshd /usr/bin/ssh-keygen /usr/bin/rsync /usr/bin/shasum /usr/bin/ssh}; do
    if [[ ! -x $t ]]; then
      print -r -- "Missing $t (macOS ships it); nothing was run."
      exit 1
    fi
  done
  print -r -- "tools: sshd, ssh-keygen, rsync, shasum present"
  print -r -- "== stage =="
  ZIP=${OPS_ZIP:-/Users/Shared/GrokProjects/ops-centre/releases/ops-centre-s14-0.4.0.zip}
  if [[ ! -f $ZIP || ! -f $ZIP.sha256 ]]; then
    print -r -- "Missing release zip ops-centre-s14-0.4.0.zip (or its .sha256); nothing was run."
    print -r -- "Expected at $ZIP. Copy the S14 release there (or set OPS_ZIP), then paste this block again."
    exit 1
  fi
  STAGE=$(mktemp -d "${TMPDIR:-/tmp}/ops-s14-drillstage.XXXXXX")
  trap '/bin/rm -rf "$STAGE"' EXIT
  /bin/cp "$ZIP" "$STAGE/ops-centre-s14-0.4.0.zip"
  /bin/cp "$ZIP.sha256" "$STAGE/ops-centre-s14-0.4.0.zip.sha256"
  if ! (cd "$STAGE" && /usr/bin/shasum -a 256 -c ops-centre-s14-0.4.0.zip.sha256); then
    print -r -- "The release zip does not match its .sha256; nothing was run."
    exit 1
  fi
  /usr/bin/ditto -x -k "$STAGE/ops-centre-s14-0.4.0.zip" "$STAGE/x"
  R=$STAGE/x/ops-centre-s14-0.4.0
  (cd "$R" && /usr/bin/shasum -a 256 -c MANIFEST.sha256 >/dev/null)
  print -r -- "MANIFEST.sha256: all files OK"
  print -r -- "== temporary drill venv (removed at the end) =="
  $PY -m venv "$STAGE/venv"
  "$STAGE/venv/bin/python" -m pip install -q "$R"/dist/ops_core-0.4.0-py3-none-any.whl "$R"/dist/ops_agent-0.4.0-py3-none-any.whl "$R"/dist/ops_collector-0.1.3-py3-none-any.whl
  print -r -- "ops-agent $("$STAGE/venv/bin/ops-agent" --version)"
  args=()
  if [[ ${OPS_DRILL_YES:-0} == 1 ]]; then args+=(--yes-phrase); fi
  if [[ -n ${OPS_DRILL_EXPORT:-} ]]; then args+=(--export "$OPS_DRILL_EXPORT"); fi
  print -r -- "== drill 1: ops-collector fake-airhub -> fake-alphapro -> back =="
  "$STAGE/venv/bin/ops-agent" relocate drill-collector "${args[@]}"
  print -r -- "Done. The scratch fleet, its sshd and the temporary venv are gone; no real Mac was contacted."
)
