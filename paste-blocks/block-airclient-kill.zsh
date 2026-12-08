# Ops Centre S24 0.11.0 - AirClient: kill. Paste on AirClient.
# Kill switch: boots out and disables only the Ops Centre LaunchAgent(s) on this Mac (they stay off across logins);
# every other job and every app stays as it is.
( set -e -o pipefail
  cd ~
  print -r -- "== pre-check: $(hostname -s) $(TZ=America/New_York date '+%Y-%m-%d %H:%M ET') =="
  if /sbin/ifconfig bridge0 2>/dev/null | /usr/bin/grep -q 'status: active'; then
    print -r -- "Thunderbolt Bridge: active (docked)"
  else
    print -r -- "Thunderbolt Bridge: not active (not docked)"
    if [[ 0 == 1 && ${OPS_UNDOCKED_OK:-0} != 1 ]]; then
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
  MAC=airclient
  if [[ ${OPS_MAC_CHECK:-1} == 1 ]]; then
    here=${(L)$(/usr/sbin/scutil --get LocalHostName 2>/dev/null || hostname -s)}
    if [[ $here != ${MAC}* ]]; then
      print -r -- "STOP: this block is for AirClient but this Mac is '$here'. Nothing changed."
      exit 2
    fi
  fi
  VENV=$HOME/.local/share/ops-centre/venv-s24
  AGENT=$HOME/.local/bin/ops-agent
  WORK=$(mktemp -d "${TMPDIR:-/tmp}/ops-s24-ops-block.XXXXXX")
  trap '/bin/rm -rf "$WORK"' EXIT
  sfx=()
  if [[ -n ${OPS_LABEL_SUFFIX:-} ]]; then sfx=(--label-suffix "$OPS_LABEL_SUFFIX"); fi
  lc=()
  if [[ -n ${OPS_LAUNCHCTL:-} ]]; then lc=(--launchctl "$OPS_LAUNCHCTL"); fi  # tests only: a stand-in launchctl
  [[ -x $VENV/bin/ops-agent ]] || { print -r -- "STOP: venv-s24 is not installed here; nothing to switch off."; exit 1; }
  "$VENV/bin/ops-agent" launchd "${lc[@]}" kill --which agent "${sfx[@]}"
  print -r -- "Only the Ops Centre label(s) were booted out and disabled; every other job and app is untouched."
  print -r -- "Done. To turn them back on later: paste block-airclient-launchd.zsh with OPS_LOAD=1 (it enables them again)."
)
