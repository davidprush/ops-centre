# Ops Centre S24 0.11.0 - AirClient: opsact. Paste on AirHub (the engine Mac).
# Sets AirClient's ops-act forced command with SSHush 1.1.2 (`sshush mesh ops-act --to airclient --command act`):
# preview -> `ops-agent opsact-check` -> typed `APPROVE OPS-ACT airclient <plan16>` -> done (undo printed).
# `noop: true` (already applied) stops with nothing to approve; a 1.1.1 bare-name line is a migration and needs
# the typed phrase. Paste block-airclient-install.zsh on AirClient first (SSHush checks agent_present).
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
  [[ -x $AGENT ]] || { print -r -- "STOP: ~/.local/bin/ops-agent is missing on AirHub; paste block-airhub-install.zsh first."; exit 1; }
  SSHUSH=${OPS_SSHUSH:-sshush}
  command -v "$SSHUSH" >/dev/null || { print -r -- "STOP: sshush (1.1.2) is not on PATH. Nothing changed."; exit 1; }
  print -r -- "== ops-act preview for airclient (changes nothing) =="
  "$SSHUSH" mesh ops-act --to airclient --command act --json > "$WORK/preview.json" || true
  rc=0; line=$("$AGENT" opsact-check --mac airclient < "$WORK/preview.json" 2>&1) || rc=$?
  print -r -- "$line"
  if (( rc == 0 )); then
    print -r -- "Done. Nothing to approve (no-op)."
    exit 0
  elif (( rc != 10 )); then
    exit $rc
  fi
  phrase=${line##*--confirm \"}
  phrase=${phrase%\"}
  print -r -- "Type exactly to approve:  $phrase"
  typed=${OPS_TYPED:-}
  if [[ -z $typed ]]; then read -r typed; fi
  if [[ $typed != $phrase ]]; then
    print -r -- "refused: the typed phrase does not match. Nothing changed."
    exit 3
  fi
  "$SSHUSH" mesh ops-act --to airclient --command act --confirm "$typed" --json > "$WORK/done.json" || true
  "$AGENT" opsact-check --mac airclient < "$WORK/done.json"
  print -r -- "Done. Run the same block again: it should now report a no-op."
)
