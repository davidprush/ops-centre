( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: fetch block-ops-0.14.3.zsh from BotMachine (rollback to 0.14.2; the block runs the pre-check)"
  N=block-ops-0.14.3.zsh
  WANT=d5dec10f37c545b89fec1627f1fac6689e0b91c6c6f7a8b06ff991e4f686acf7
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s353-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s35-independence-0.14.3/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
  GOT=$(/usr/bin/shasum -a 256 "$D/$N" | /usr/bin/awk '{print $1}')
  if [[ $GOT == "$WANT" ]]; then :; else stop "$N does not match its sha256. Nothing changed."; fi
  /usr/bin/env OPS_UNDO=1 /bin/zsh -f "$D/$N"
)
