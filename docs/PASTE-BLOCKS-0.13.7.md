# Ops Centre 0.13.7 paste blocks

- `paste-blocks/wrapper-ops-0.13.7.zsh`: paste this. It makes a staging folder in `${TMPDIR:-/tmp}` (trailing `/` stripped), copies
  the block with `scp` from `david@botmachine.local` (host built in two steps), checks the pinned sha256, then runs it with
  `/bin/zsh -f`. It has no pre-check of its own any more (0.13.6 printed it twice); the block's pre-check is the only one.
- `paste-blocks/block-ops-0.13.7.zsh`: the universal block (AirHub, AlphaPro, AirClient). It is the 0.13.6 block with these changes:
  - ops-agent 0.11.2, ops-collector 0.13.6 (where the package is), ops-web 0.13.7, Ops.app 0.12.0. Unchanged: ops-core 0.11.0,
    huddy-theme 0.2.1, ops-tui 0.1.16 (paused; checked only where installed, never installed), Ops Web.app.
  - Writes `~/.config/ops-centre/ops-app.json` (this Mac's own ops-web: 8090 on AirHub, 8091 elsewhere); undo puts the earlier
    file back or removes it.
  - Local Network: when the first wait runs out it restarts the background ops-web and re-checks (up to 90 s) before it stops.
  - Staging in `${TMPDIR:-/tmp}` with the trailing `/` stripped (no `T//`).
  - Phrase `APPROVE OPS 0.13.7 <zip sha8>`. Undo: `export OPS_UNDO=1` and `APPROVE OPS 0.13.7 UNDO` (back to 0.13.6).
  - Backups: `venv-s24.before-s30.7`, `Ops.app.before-s30.7`, `config.before-s30.7`.
- Rules kept: no `!`; opens with `( set -e -o pipefail` then `cd ~`; run with `/bin/zsh -f`; swap is reported but never stopped
  on; no address is printed.
- Harness: `paste-blocks/test-blocks-s30-0.13.7.zsh <python3.13> <0.13.7 zip> <0.12.3 zip> <0.12.1 zip> <0.11.0 zip> <0.13.0 zip>
  <0.13.0 block> <dev python> <0.13.1 zip> <0.13.1 block> <0.13.2 zip> <0.13.2 block> <0.13.3 zip> <0.13.3 block> <0.13.4 zip>
  <0.13.4 block> <0.13.5 zip> <0.13.5 block> <0.13.6 zip> <0.13.6 block>`.
