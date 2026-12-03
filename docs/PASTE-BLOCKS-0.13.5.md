# Ops Centre 0.13.5 paste blocks

- `paste-blocks/wrapper-ops-0.13.5.zsh`: paste this. It runs the pre-check (date, docked, Ollama, swap as info only), makes a
  staging folder in `${TMPDIR:-/tmp}`, copies the block with `scp` from `david@botmachine.local`, checks the pinned sha256, then
  runs it with `/bin/zsh -f`.
- `paste-blocks/block-ops-0.13.5.zsh`: the universal block (AirHub, AlphaPro, AirClient). It is the 0.13.4 block with these changes:
  - ops-collector 0.13.5 where the collector package is installed. Everything else stays: ops-web 0.13.4, ops-agent 0.11.1,
    ops-core 0.11.0, huddy-theme 0.2.1, Ops.app 0.11.3.
  - Phrase `APPROVE OPS 0.13.5 <zip sha8>`. Undo: `OPS_UNDO=1` and `APPROVE OPS 0.13.5 UNDO`. The Local Network phrase is
    `APPROVE OPS 0.13.5 LOCAL NETWORK`, as in 0.13.4.
  - It upgrades from 0.13.4 (only ops-collector moves), and from 0.13.3, 0.13.2 and the older supported states.
  - A Mac with no collector package (AirClient) that is already on 0.13.4 says `already 0.13.5 here, nothing to install`. It
    asks for no phrase and keeps the helper.
  - Backups: `venv-s24.before-s30.5`, `Ops.app.before-s30.5`, `config.before-s30.5`.
- Rules kept: no `!`; opens with `( set -e -o pipefail` then `cd ~`; no heredocs; swap is reported but never stopped on; no address is printed.
- Harness: `paste-blocks/test-blocks-s30-0.13.5.zsh <python3.13> <0.13.5 zip> <0.12.3 zip> <0.12.1 zip> <0.11.0 zip> <0.13.0 zip> <0.13.0 block> <dev python> <0.13.1 zip> <0.13.1 block> <0.13.2 zip> <0.13.2 block> <0.13.3 zip> <0.13.3 block> <0.13.4 zip> <0.13.4 block>`.
