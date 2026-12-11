# Ops Centre 0.14.5 paste blocks (AirHub, AlphaPro, AirClient)

One universal block, `paste-blocks/block-ops-0.14.5.zsh`, which finds out which Mac it is on. It updates ops-web 0.14.4 to 0.14.5 (page layout only: six tabs and a page per computer, no scrolling).

- Apply: paste `wrapper-ops-0.14.5.zsh` on each Mac (quit Ops.app first). It fetches the block from BotMachine pinned to its sha256, runs it with `/bin/zsh -f`, shows the plan and asks for `APPROVE OPS 0.14.5 <sha8>`.
- Rollback: paste `rollback-ops-0.14.5.zsh` (quit Ops.app first). It puts ops-web 0.14.4 back from `venv-s24.before-s37` and asks for `APPROVE OPS 0.14.5 UNDO`.
- Swap is shown for information only and never stops the block.
- Touched: the ops-web package in `venv-s24` and a restart of the ops-web LaunchAgent. Not touched: settings (`~/.config/ops-centre`), SSHush, authorized_keys, admin keys, LaunchAgent files, ops-collector, ops-agent, Ops.app. The block fingerprints these before and after and stops if they differ.
- Ops.app opens on Fleet after a full quit and relaunch (approved by David Dec 11, 2026).
