# Ops Centre 0.14.0 paste blocks

- `paste-blocks/wrapper-ops-0.14.0.zsh`: paste this. It makes a staging folder in `${TMPDIR:-/tmp}` (trailing `/` stripped),
  copies the block with `scp` from `david@botmachine.local` (host built on two lines), checks the pinned sha256, then runs it
  with `/bin/zsh -f`. The block's pre-check is the only one.
- `paste-blocks/block-ops-0.14.0.zsh`: the universal block (AirHub, AlphaPro, AirClient). It is the 0.13.11 block with these
  changes:
  - ops-web 0.14.0, ops-core 0.11.2, ops-collector 0.13.8 (where the package is; AirHub runs it), Ops.app 0.12.1. Unchanged:
    ops-agent 0.11.3, huddy-theme 0.2.1, ops-tui 0.1.16 (paused; checked only where installed, never installed), Ops Web.app.
  - AirHub only: pins BotMachine's host key for the collector (real `ssh-keyscan`, written only for fingerprint
    `SHA256:NSSnL1xOOJ1eUHxhMaVSJ5vOxU468zCk7hWJuebQdmU`; undo restores the earlier file), restarts the collector, then
    `ops-collector check botmachine --real-fleet` (WARN, never STOP).
  - Phrase `APPROVE OPS 0.14.0 <zip sha8>`. Undo: `export OPS_UNDO=1` and `APPROVE OPS 0.14.0 UNDO` (back to 0.13.11).
  - Backups: `venv-s24.before-s31.0`, `Ops.app.before-s31.0`, `config.before-s31.0`.
- Rules kept: no exclamation mark and no `#` comment lines; opens with `( set -e -o pipefail` then `cd ~`; run with
  `/bin/zsh -f`; staging in `${TMPDIR:-/tmp}` with no doubled slash; swap is reported but never stopped on; no address
  is printed. It never touches BotMachine's authorized_keys and never runs SSHush Install on host.
- Harness: `paste-blocks/test-blocks-s31-0.14.0.zsh <python3.13> <0.14.0 zip> ... <0.13.10 zip> <0.13.10 block> <0.13.11 zip>
  <0.13.11 block>`. Section 15 runs the shipped 0.13.10 straight to 0.14.0; section 16 is David's real path (the shipped
  0.13.11, then 0.14.0, undo back to exactly 0.13.11, and the 0.13.11 undo still works afterwards).

## The wrapper, per Mac (quit Ops.app first)

**Run on AirHub**

```zsh
( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: fetch block-ops-0.14.0.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.14.0.zsh
  WANT=8d275ac85e034b7f0c3da0e7066526116e7b2477db93cd2cc21c4d8d5301ce50
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s310-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s31-fixes-0.14.0/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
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
  print -r -- "step: fetch block-ops-0.14.0.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.14.0.zsh
  WANT=8d275ac85e034b7f0c3da0e7066526116e7b2477db93cd2cc21c4d8d5301ce50
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s310-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s31-fixes-0.14.0/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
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
  print -r -- "step: fetch block-ops-0.14.0.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.14.0.zsh
  WANT=8d275ac85e034b7f0c3da0e7066526116e7b2477db93cd2cc21c4d8d5301ce50
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s310-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s31-fixes-0.14.0/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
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
  print -r -- "step: fetch block-ops-0.14.0.zsh from BotMachine (the block runs the pre-check)"
  N=block-ops-0.14.0.zsh
  WANT=8d275ac85e034b7f0c3da0e7066526116e7b2477db93cd2cc21c4d8d5301ce50
  H=david@botmachine
  H=$H.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if D=$(/usr/bin/mktemp -d "$TD/ops-s310-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s31-fixes-0.14.0/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
  GOT=$(/usr/bin/shasum -a 256 "$D/$N" | /usr/bin/awk '{print $1}')
  if [[ $GOT == "$WANT" ]]; then :; else stop "$N does not match its sha256. Nothing changed."; fi
  /bin/zsh -f "$D/$N"
)
```
