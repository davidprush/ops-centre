# Ops Centre 0.14.1 paste blocks

- `paste-blocks/wrapper-ops-0.14.1.zsh`: paste this. It makes a staging folder in `${TMPDIR:-/tmp}` (trailing `/` stripped),
  copies the block with `scp` from `david@botmachine.local` (host built on two lines), checks the pinned sha256, then runs it
  with `/bin/zsh -f`. The block's pre-check is the only one.
- `paste-blocks/block-ops-0.14.1.zsh`: the universal block (AirHub, AlphaPro, AirClient). It is the 0.14.0 block with these
  changes only:
  - ops-web 0.14.1, ops-agent 0.11.4 (the sampler is restarted so the live Thunderbolt reading starts at once), Ops.app
    0.12.2. Unchanged: ops-core 0.11.2, ops-collector 0.13.8, huddy-theme 0.2.1, ops-tui 0.1.16 (paused), Ops Web.app.
  - Phrase `APPROVE OPS 0.14.1 <zip sha8>`. Undo: `export OPS_UNDO=1` and `APPROVE OPS 0.14.1 UNDO` (back to 0.14.0).
  - Backups: `venv-s24.before-s32.1`, `Ops.app.before-s32.1`, `config.before-s32.1`.
- Rules kept: no exclamation mark and no `#` comment lines; opens with `( set -e -o pipefail` then `cd ~`; run with
  `/bin/zsh -f`; staging in `${TMPDIR:-/tmp}` with no doubled slash; swap is reported but never stopped on; no address
  is printed. It never touches BotMachine's authorized_keys and never runs SSHush Install on host.
- Harness: `paste-blocks/test-blocks-s32-0.14.1.zsh <python3.13> <0.14.1 zip> ... <0.13.11 zip> <0.13.11 block> <0.14.0 zip>
  <0.14.0 block>`. Section 16 runs the shipped 0.13.11 straight to 0.14.1; section 17 is David's real path (the shipped
  0.14.0, then 0.14.1, undo back to exactly 0.14.0, and the 0.14.0 undo still works afterwards).

## The wrapper, per Mac (quit Ops.app first)

**Run on AirHub**

```zsh
( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: fetch block-ops-0.14.1.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.14.1.zsh
  WANT=5bff40e5e449e760eb5d25c7b48105a5c47cbdd78fdc70455fae9d3e4691c4f8
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s321-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s32-fixes-0.14.1/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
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
  print -r -- "step: fetch block-ops-0.14.1.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.14.1.zsh
  WANT=5bff40e5e449e760eb5d25c7b48105a5c47cbdd78fdc70455fae9d3e4691c4f8
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s321-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s32-fixes-0.14.1/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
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
  print -r -- "step: fetch block-ops-0.14.1.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.14.1.zsh
  WANT=5bff40e5e449e760eb5d25c7b48105a5c47cbdd78fdc70455fae9d3e4691c4f8
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s321-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s32-fixes-0.14.1/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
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
  print -r -- "step: fetch block-ops-0.14.1.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.14.1.zsh
  WANT=5bff40e5e449e760eb5d25c7b48105a5c47cbdd78fdc70455fae9d3e4691c4f8
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s321-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s32-fixes-0.14.1/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
  GOT=$(/usr/bin/shasum -a 256 "$D/$N" | /usr/bin/awk '{print $1}')
  if [[ $GOT == "$WANT" ]]; then :; else stop "$N does not match its sha256. Nothing changed."; fi
  /bin/zsh -f "$D/$N"
)
```
