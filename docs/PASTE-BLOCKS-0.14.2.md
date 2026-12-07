# Ops Centre 0.14.2 paste blocks

- `paste-blocks/wrapper-ops-0.14.2.zsh`: paste this. It makes a staging folder in `${TMPDIR:-/tmp}` (trailing `/` stripped),
  copies the block with `scp` from `david@botmachine.local` (host built on two lines), checks the pinned sha256, then runs it
  with `/bin/zsh -f`. The block's pre-check is the only one.
- `paste-blocks/block-ops-0.14.2.zsh`: the universal block (AirHub, AlphaPro, AirClient). It is the 0.14.1 block with these
  changes only:
  - ops-web 0.14.2. Unchanged: ops-agent 0.11.4, Ops.app 0.12.2, ops-core 0.11.2, ops-collector 0.13.8, huddy-theme
    0.2.1, ops-tui 0.1.16 (paused), Ops Web.app.
  - Phrase `APPROVE OPS 0.14.2 <zip sha8>`. Undo: `export OPS_UNDO=1` and `APPROVE OPS 0.14.2 UNDO` (back to 0.14.1).
  - Backups: `venv-s24.before-s33.2`, `Ops.app.before-s33.2`, `config.before-s33.2`.
- Rules kept: no exclamation mark and no `#` comment lines; opens with `( set -e -o pipefail` then `cd ~`; run with
  `/bin/zsh -f`; staging in `${TMPDIR:-/tmp}` with no doubled slash; swap is reported but never stopped on; no address
  is printed. It never touches BotMachine's authorized_keys and never runs SSHush Install on host.
- Harness: `paste-blocks/test-blocks-s33-0.14.2.zsh <python3.13> <0.14.2 zip> ... <0.14.0 zip> <0.14.0 block> <0.14.1 zip>
  <0.14.1 block>`. Section 17 runs the shipped 0.14.0 straight to 0.14.2; section 18 is David's real path (the shipped
  0.14.1, then 0.14.2, undo back to exactly 0.14.1, and the 0.14.1 undo still works afterwards).

## The wrapper, per Mac (quit Ops.app first)

**Run on AirHub**

```zsh
( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: fetch block-ops-0.14.2.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.14.2.zsh
  WANT=4ab16d8c5b66799511dad1495f76850a2b4784d586c4f5f444b6de2cb6687bd8
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s332-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s33-fixes-0.14.2/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
  GOT=$(/usr/bin/shasum -a 256 "$D/$N" | /usr/bin/awk '{print $1}')
  if [[ $GOT == "$WANT" ]]; then :; else stop "$N does not match its sha256. Nothing changed."; fi
  /bin/zsh -f "$D/$N"
)
```

**Run on AlphaPro**

```zsh
( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: fetch block-ops-0.14.2.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.14.2.zsh
  WANT=4ab16d8c5b66799511dad1495f76850a2b4784d586c4f5f444b6de2cb6687bd8
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s332-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s33-fixes-0.14.2/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
  GOT=$(/usr/bin/shasum -a 256 "$D/$N" | /usr/bin/awk '{print $1}')
  if [[ $GOT == "$WANT" ]]; then :; else stop "$N does not match its sha256. Nothing changed."; fi
  /bin/zsh -f "$D/$N"
)
```

**Run on AirClient**

```zsh
( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: fetch block-ops-0.14.2.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.14.2.zsh
  WANT=4ab16d8c5b66799511dad1495f76850a2b4784d586c4f5f444b6de2cb6687bd8
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s332-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s33-fixes-0.14.2/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
  GOT=$(/usr/bin/shasum -a 256 "$D/$N" | /usr/bin/awk '{print $1}')
  if [[ $GOT == "$WANT" ]]; then :; else stop "$N does not match its sha256. Nothing changed."; fi
  /bin/zsh -f "$D/$N"
)
```

**Run on <Mac> (undo, only if needed)**

```zsh
export OPS_UNDO=1
( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: fetch block-ops-0.14.2.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.14.2.zsh
  WANT=4ab16d8c5b66799511dad1495f76850a2b4784d586c4f5f444b6de2cb6687bd8
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s332-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s33-fixes-0.14.2/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
  GOT=$(/usr/bin/shasum -a 256 "$D/$N" | /usr/bin/awk '{print $1}')
  if [[ $GOT == "$WANT" ]]; then :; else stop "$N does not match its sha256. Nothing changed."; fi
  /bin/zsh -f "$D/$N"
)
```
