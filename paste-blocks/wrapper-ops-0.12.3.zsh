( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: pre-check, $(TZ=America/New_York /bin/date '+%Y-%m-%d %H:%M ET')"
  TB=$( { /sbin/ifconfig bridge0 2>/dev/null || true; } | /usr/bin/awk '/status:/ {print $2}')
  if [[ $TB == active ]]; then print -r -- "docked: yes (Thunderbolt Bridge active)"; else print -r -- "docked: no (Thunderbolt Bridge ${TB:-absent}; fine for this step)"; fi
  OLLAMA=${OPS_OLLAMA_URL:-http://127.0.0.1:11434}
  if /usr/bin/curl -fsS -m 2 "$OLLAMA/api/version" >/dev/null 2>&1; then print -r -- "Ollama: answering"; else print -r -- "Ollama: not answering (fine for this step)"; fi
  if SWAPLINE=${OPS_TEST_SWAPUSAGE:-$(/usr/sbin/sysctl -n vm.swapusage)}; then :; else stop "reading swap (sysctl vm.swapusage) failed. Nothing changed."; fi
  SWAP=$(print -r -- "$SWAPLINE" | /usr/bin/awk '{v = $6; sub("M", "", v); print v}')
  print -r -- "swap: $SWAPLINE"
  [[ -n $SWAP ]] || stop "could not read swap use from: $SWAPLINE. Nothing changed."
  if /usr/bin/awk -v s="$SWAP" 'BEGIN {exit (s + 0 > 0) ? 0 : 1}'; then
    print -r -- "STOP: swap in use is ${SWAP}M (the limit for this step is 0.00M). Close something heavy or restart, then paste again. Nothing changed."
    exit 2
  fi
  N=block-ops-0.12.3.zsh
  WANT=b8a2cd3d40ed2f8a2e777c2aa14bae589b72cdf2d47a17f768582cbdc39e1701
  H=david@botmachine
  H=$H.local
  if D=$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/ops-s261-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s26-author-0.12.3/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
  GOT=$(/usr/bin/shasum -a 256 "$D/$N" | /usr/bin/awk '{print $1}')
  if [[ $GOT == "$WANT" ]]; then :; else stop "$N does not match its sha256. Nothing changed."; fi
  /bin/zsh -f "$D/$N"
)
