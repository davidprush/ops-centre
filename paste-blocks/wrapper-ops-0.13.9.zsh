( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: fetch block-ops-0.13.9.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.13.9.zsh
  WANT=d1d76835d3b6fed214cf0cd095a0ce6caf3f3b67d94043748fd94c254335eb88
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s309-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s30g-fixes-0.13.9/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
  GOT=$(/usr/bin/shasum -a 256 "$D/$N" | /usr/bin/awk '{print $1}')
  if [[ $GOT == "$WANT" ]]; then :; else stop "$N does not match its sha256. Nothing changed."; fi
  /bin/zsh -f "$D/$N"
)
