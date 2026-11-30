# Ops Centre S24 0.11.0 - AirHub: launchd. Paste on AirHub.
# LaunchAgents: net.secondbrain.ops-agent and net.secondbrain.ops-collector (run --real-fleet). First pastes print a dry run only;
# OPS_LOAD=1 writes the plist(s) (plutil -lint) and bootstraps them into gui/<uid>. Nothing else is loaded or changed.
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
  [[ -x $AGENT ]] || { print -r -- "STOP: ~/.local/bin/ops-agent is missing; paste the install block first."; exit 1; }
  sfx=()
  if [[ -n ${OPS_LABEL_SUFFIX:-} ]]; then sfx=(--label-suffix "$OPS_LABEL_SUFFIX"); fi
  lc=()
  if [[ -n ${OPS_LAUNCHCTL:-} ]]; then lc=(--launchctl "$OPS_LAUNCHCTL"); fi  # tests only: a stand-in launchctl
  "$HOME/.local/bin/ops-collector" plist --real-fleet > "$WORK/collector.plist"
  from=(--from "$WORK/collector.plist")
  print -r -- "== dry run (prints exactly what would be written and run) =="
  "$AGENT" launchd write --which agent "${sfx[@]}" --dry-run
  "$AGENT" launchd write --which collector "${from[@]}" "${sfx[@]}" --dry-run
  "$AGENT" launchd "${lc[@]}" load --which both "${sfx[@]}" --dry-run
  if [[ ${OPS_LOAD:-0} != 1 ]]; then
    print -r -- "Dry run only. To write and load them, paste this block again with:  OPS_LOAD=1"
    exit 0
  fi
  print -r -- "== write and load =="
  "$AGENT" launchd write --which agent "${sfx[@]}"
  "$AGENT" launchd write --which collector "${from[@]}" "${sfx[@]}"
  "$AGENT" launchd "${lc[@]}" load --which both "${sfx[@]}"
  "$AGENT" launchd "${lc[@]}" status --which both "${sfx[@]}"
  print -r -- "Done. Only the Ops Centre label(s) were loaded; every other job is untouched."
)
