# Ops Centre S24 0.11.0 - AirHub: uninstall. Paste on AirHub.
# Rollback / uninstall: boots out and removes only the Ops Centre LaunchAgent(s), venv-s24 and its links, and Ops.app;
# restores the previous ~/.local/bin/ops-agent link if the install replaced one. Settings and data are kept.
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
  sfx=()
  if [[ -n ${OPS_LABEL_SUFFIX:-} ]]; then sfx=(--label-suffix "$OPS_LABEL_SUFFIX"); fi
  lc=()
  if [[ -n ${OPS_LAUNCHCTL:-} ]]; then lc=(--launchctl "$OPS_LAUNCHCTL"); fi  # tests only: a stand-in launchctl
  if [[ -x $VENV/bin/ops-agent ]]; then
    "$VENV/bin/ops-agent" launchd "${lc[@]}" uninstall --which both "${sfx[@]}"
  fi
  if [[ -L $HOME/.local/bin/ops-agent && $(/usr/bin/readlink "$HOME/.local/bin/ops-agent") == $VENV/* ]]; then rm -f "$HOME/.local/bin/ops-agent"; fi
  if [[ -L $HOME/.local/bin/ops-collector && $(/usr/bin/readlink "$HOME/.local/bin/ops-collector") == $VENV/* ]]; then rm -f "$HOME/.local/bin/ops-collector"; fi
  if [[ -L $HOME/.local/bin/ops-web && $(/usr/bin/readlink "$HOME/.local/bin/ops-web") == $VENV/* ]]; then rm -f "$HOME/.local/bin/ops-web"; fi
  prev=$HOME/.local/share/ops-centre/s24-previous-agent
  if [[ -f $prev && -x $(/bin/cat "$prev") ]]; then
    ln -sfn "$(/bin/cat "$prev")" "$AGENT"
    print -r -- "rollback: ~/.local/bin/ops-agent points at the previous install again"
  fi
  rm -f "$prev"
  rm -rf "$VENV" "$VENV.old"
  if [[ -d $HOME/Applications/Ops.app && $(/usr/bin/defaults read "$HOME/Applications/Ops.app/Contents/Info" CFBundleIdentifier 2>/dev/null) == net.secondbrain.ops-app ]]; then
    rm -rf "$HOME/Applications/Ops.app"
  fi
  print -r -- "Done. venv-s24, its links, its LaunchAgent(s) and Ops.app are gone; settings in ~/.config/ops-centre,"
  print -r -- "~/.ops-relocate and all collector data are kept. Safe to paste twice."
)
