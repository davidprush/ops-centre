# Ops Centre 0.13.3 paste blocks

- `paste-blocks/wrapper-ops-0.13.3.zsh`: paste this. Pre-check (date, docked, Ollama, swap as info only), a staging folder in
  `${TMPDIR:-/tmp}`, `scp` of the block from `david@botmachine.local`, the pinned sha256, then `/bin/zsh -f`.
- `paste-blocks/block-ops-0.13.3.zsh`: the universal block (AirHub, AlphaPro, AirClient), as 0.13.2 plus:
  - ops-web 0.13.3, ops-collector 0.13.3 (when present), ops-agent 0.11.1 (ops-core 0.11.0, huddy-theme 0.2.1, Ops.app 0.11.3 unchanged); phrase `APPROVE OPS 0.13.3 <zip sha8>`; undo `OPS_UNDO=1` and `APPROVE OPS 0.13.3 UNDO`.
  - The Local Network step (AlphaPro and AirClient only, only when the mirror is blocked): see CHANGES.md. Its own phrase
    `APPROVE OPS 0.13.3 LOCAL NETWORK` is asked only when the install plan did not already cover it (a re-paste).
  - One plan line names the Drives card and the two read-only tile writers. Nothing is configured: they work from defaults.
  - `Ops Web.app` goes to `~/Applications` only then; undo removes it.
  - Backups: `venv-s24.before-s30.3`, `Ops.app.before-s30.3`, `config.before-s30.3`.
- Rules kept: no `!`, `( set -e -o pipefail` then `cd ~`, no heredocs, swap reported never stopped on, no address printed.
- Harness: `paste-blocks/test-blocks-s30-0.13.3.zsh <python3.13> <0.13.3 zip> <0.12.3 zip> <0.12.1 zip> <0.11.0 zip> <0.13.0 zip> <0.13.0 block> <dev python> <0.13.1 zip> <0.13.1 block> <0.13.2 zip> <0.13.2 block>`.
