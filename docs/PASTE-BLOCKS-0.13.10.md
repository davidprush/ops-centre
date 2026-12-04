# Ops Centre 0.13.10 paste blocks

- `paste-blocks/wrapper-ops-0.13.10.zsh`: paste this. It makes a staging folder in `${TMPDIR:-/tmp}` (trailing `/` stripped), copies
  the block with `scp` from `david@botmachine.local` (host built in two steps), checks the pinned sha256, then runs it with
  `/bin/zsh -f`. The block's pre-check is the only one.
- `paste-blocks/block-ops-0.13.10.zsh`: the universal block (AirHub, AlphaPro, AirClient). It is the 0.13.9 block with these changes:
  - ops-web 0.13.10. Unchanged: ops-core 0.11.0, ops-agent 0.11.2, ops-collector 0.13.6 (where the package is), huddy-theme 0.2.1,
    Ops.app 0.12.0, ops-tui 0.1.16 (paused; checked only where installed, never installed), Ops Web.app.
  - Phrase `APPROVE OPS 0.13.10 <zip sha8>`. Undo: `export OPS_UNDO=1` and `APPROVE OPS 0.13.10 UNDO` (back to 0.13.9).
  - Backups: `venv-s24.before-s30.10`, `Ops.app.before-s30.10`, `config.before-s30.10`.
- Rules kept: no exclamation mark; opens with `( set -e -o pipefail` then `cd ~`; run with `/bin/zsh -f`; staging in `${TMPDIR:-/tmp}`
  with no doubled slash; swap is reported but never stopped on; no address is printed.
- Harness: `paste-blocks/test-blocks-s30-0.13.10.zsh <python3.13> <0.13.10 zip> <0.12.3 zip> <0.12.1 zip> <0.11.0 zip> <0.13.0 zip>
  <0.13.0 block> <dev python> <0.13.1 zip> <0.13.1 block> ... <0.13.8 zip> <0.13.8 block> <0.13.9 zip> <0.13.9 block>`. Section 13
  runs the shipped 0.13.8 straight to 0.13.10; section 14 is David's real path (the shipped 0.13.9, then 0.13.10, undo back to
  exactly 0.13.9, and the 0.13.9 undo still works afterwards).
