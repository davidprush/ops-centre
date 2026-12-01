( set -e -o pipefail
  cd ~
  N=block-airhub-collector-ssh-0.12.1.zsh
  WANT=baa03cdcacb7a146e98fa2d0ef9e564124538aac1cf496f5c809f68c51c278ad
  H=david@botmachine
  H=$H.local
  if D=$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/ops-s25-wrap.XXXXXX"); then :; else print -r -- "STOP: could not make a staging folder (mktemp). Nothing changed."; exit 1; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s25-collector-ssh-0.12.1/paste-blocks/$N" "$D/$N"; then :; else print -r -- "STOP: could not copy $N from BotMachine ($H). Nothing changed."; exit 1; fi
  GOT=$(/usr/bin/shasum -a 256 "$D/$N" | /usr/bin/awk '{print $1}')
  if [[ $GOT == "$WANT" ]]; then :; else print -r -- "STOP: $N does not match its sha256. Nothing changed."; exit 1; fi
  /bin/zsh -f "$D/$N"
)
