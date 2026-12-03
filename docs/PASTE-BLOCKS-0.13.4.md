# Ops Centre 0.13.4 paste blocks

- `paste-blocks/wrapper-ops-0.13.4.zsh`: paste this. Pre-check (date, docked, Ollama, swap as info only), a staging folder in
  `${TMPDIR:-/tmp}`, `scp` of the block from `david@botmachine.local`, the pinned sha256, then `/bin/zsh -f`.
- `paste-blocks/block-ops-0.13.4.zsh`: the universal block (AirHub, AlphaPro, AirClient), as 0.13.3 plus:
  - ops-web 0.13.4, ops-collector 0.13.4 (when present), ops-agent 0.11.1 (ops-core 0.11.0, huddy-theme 0.2.1, Ops.app 0.11.3
    unchanged); phrase `APPROVE OPS 0.13.4 <zip sha8>`; undo `OPS_UNDO=1` and `APPROVE OPS 0.13.4 UNDO`. It upgrades from 0.13.2, 0.13.3
    and the older supported states.
  - `Ops Web.app`: an identical copy already in `~/Applications` is kept, a different one is replaced; it is registered with
    Launch Services (`lsregister -f`); undo unregisters (`lsregister -u`) an app the block created, then removes it.
  - The Local Network step and its own phrase `APPROVE OPS 0.13.4 LOCAL NETWORK` (asked only when the plan did not cover it): as 0.13.3.
  - The plan line for the tiles says Time Machine is read with `destinationinfo` first and `latestbackup` only when the disk is
    already mounted; nothing is ever mounted.
  - Backups: `venv-s24.before-s30.4`, `Ops.app.before-s30.4`, `config.before-s30.4`.
- Rules kept: no `!`, `( set -e -o pipefail` then `cd ~`, no heredocs, swap reported never stopped on, no address printed.
- Harness: `paste-blocks/test-blocks-s30-0.13.4.zsh <python3.13> <0.13.4 zip> <0.12.3 zip> <0.12.1 zip> <0.11.0 zip> <0.13.0 zip> <0.13.0 block> <dev python> <0.13.1 zip> <0.13.1 block> <0.13.2 zip> <0.13.2 block> <0.13.3 zip> <0.13.3 block>`.
