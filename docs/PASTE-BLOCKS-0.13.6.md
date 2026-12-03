# Ops Centre 0.13.6 paste blocks

- `paste-blocks/wrapper-ops-0.13.6.zsh`: paste this. It runs the pre-check (date, docked, Ollama, swap as info only), makes a
  staging folder in `${TMPDIR:-/tmp}`, copies the block with `scp` from `david@botmachine.local` (host built in two steps), checks the
  pinned sha256, then runs it with `/bin/zsh -f`.
- `paste-blocks/block-ops-0.13.6.zsh`: the universal block (AirHub, AlphaPro, AirClient). It is the 0.13.5 block with these changes:
  - ops-web 0.13.6 (the Host allowlist), and ops-tui 0.1.16 where ops-tui is installed. Everything else stays: ops-collector 0.13.5,
    ops-agent 0.11.1, ops-core 0.11.0, huddy-theme 0.2.1, Ops.app 0.11.3.
  - The check step proves the allowlist: `Host: evil.example` must get 421, or the block stops.
  - Phrase `APPROVE OPS 0.13.6 <zip sha8>`. Undo: `export OPS_UNDO=1` and `APPROVE OPS 0.13.6 UNDO` (back to 0.13.5). The Local
    Network phrase is `APPROVE OPS 0.13.6 LOCAL NETWORK`.
  - It upgrades from 0.13.5 (only ops-web and ops-tui move), from 0.13.4 (ops-collector 0.13.5 too), and from the older supported states.
  - Backups: `venv-s24.before-s30.6`, `Ops.app.before-s30.6`, `config.before-s30.6`.
- Rules kept: no `!`; opens with `( set -e -o pipefail` then `cd ~`; no heredocs; swap is reported but never stopped on; no address is printed.
- Harness: `paste-blocks/test-blocks-s30-0.13.6.zsh <python3.13> <0.13.6 zip> <0.12.3 zip> <0.12.1 zip> <0.11.0 zip> <0.13.0 zip> <0.13.0 block> <dev python> <0.13.1 zip> <0.13.1 block> <0.13.2 zip> <0.13.2 block> <0.13.3 zip> <0.13.3 block> <0.13.4 zip> <0.13.4 block> <0.13.5 zip> <0.13.5 block>`.
