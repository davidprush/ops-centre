# Ops Centre 0.13.11 paste blocks

- `paste-blocks/wrapper-ops-0.13.11.zsh`: paste this. It makes a staging folder in `${TMPDIR:-/tmp}` (trailing `/` stripped),
  copies the block with `scp` from `david@botmachine.local` (host built on two lines), checks the pinned sha256, then runs it
  with `/bin/zsh -f`. The block's pre-check is the only one.
- `paste-blocks/block-ops-0.13.11.zsh`: the universal block (AirHub, AlphaPro, AirClient). It is the 0.13.10 block with these
  changes:
  - ops-web 0.13.11, ops-core 0.11.1, ops-agent 0.11.3 (drive states), ops-collector 0.13.7 (where the package is; AirHub
    runs it). Unchanged: huddy-theme 0.2.1, Ops.app 0.12.0, ops-tui 0.1.16 (paused; checked only where installed, never installed), Ops Web.app.
  - After install and after undo it restarts the ops-agent sampler (`net.secondbrain.ops-agent`, only if loaded) so the drive
    and link checks run on the installed code.
  - Phrase `APPROVE OPS 0.13.11 <zip sha8>`. Undo: `export OPS_UNDO=1` and `APPROVE OPS 0.13.11 UNDO` (back to 0.13.10).
  - Backups: `venv-s24.before-s30.11`, `Ops.app.before-s30.11`, `config.before-s30.11`.
- Rules kept: no exclamation mark and no `#` comment lines inside the subshell; opens with `( set -e -o pipefail` then `cd ~`;
  run with `/bin/zsh -f`; staging in `${TMPDIR:-/tmp}` with no doubled slash; swap is reported but never stopped on; no address
  is printed.
- Harness: `paste-blocks/test-blocks-s30-0.13.11.zsh <python3.13> <0.13.11 zip> ... <0.13.9 zip> <0.13.9 block> <0.13.10 zip>
  <0.13.10 block>`. Section 14 runs the shipped 0.13.9 straight to 0.13.11; section 15 is David's real path (the shipped 0.13.10,
  then 0.13.11, undo back to exactly 0.13.10, and the 0.13.10 undo still works afterwards).

## The wrapper, per Mac (quit Ops.app first)

**Run on AirHub**

```zsh
( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: fetch block-ops-0.13.11.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.13.11.zsh
  WANT=2aeecfd89bbf5c98023b9f38042f9d95efdfccc4049de7aa4429207bb9b9adc4
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s3011-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s30i-fixes-0.13.11/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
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
  print -r -- "step: fetch block-ops-0.13.11.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.13.11.zsh
  WANT=2aeecfd89bbf5c98023b9f38042f9d95efdfccc4049de7aa4429207bb9b9adc4
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s3011-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s30i-fixes-0.13.11/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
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
  print -r -- "step: fetch block-ops-0.13.11.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.13.11.zsh
  WANT=2aeecfd89bbf5c98023b9f38042f9d95efdfccc4049de7aa4429207bb9b9adc4
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s3011-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s30i-fixes-0.13.11/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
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
  print -r -- "step: fetch block-ops-0.13.11.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.13.11.zsh
  WANT=2aeecfd89bbf5c98023b9f38042f9d95efdfccc4049de7aa4429207bb9b9adc4
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s3011-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s30i-fixes-0.13.11/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
  GOT=$(/usr/bin/shasum -a 256 "$D/$N" | /usr/bin/awk '{print $1}')
  if [[ $GOT == "$WANT" ]]; then :; else stop "$N does not match its sha256. Nothing changed."; fi
  /bin/zsh -f "$D/$N"
)
```
