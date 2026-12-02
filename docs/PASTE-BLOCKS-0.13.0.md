# Ops Centre 0.13.0 paste blocks

- `paste-blocks/wrapper-ops-0.13.0.zsh`: paste this. Pre-check (date, docked, Ollama, swap as info only), then a staging
  folder in `${TMPDIR:-/tmp}`, `scp` of the block from `david@botmachine.local` (host name built in two steps), the pinned
  sha256, then `/bin/zsh -f`.
- `paste-blocks/block-ops-0.13.0.zsh`: one universal block for AirHub, AlphaPro and AirClient (detected from the
  LocalHostName; any other Mac stops with rc 2, nothing changed).
  - Needs Ops Centre installed (venv-s24 and Ops.app). AirHub needs ops-collector 0.12.1, 0.12.2 or 0.13.0.
  - Stops before any change if an ops-web started by hand answers on this Mac's port.
  - Plan, then the typed phrase `APPROVE OPS 0.13.0 <zip sha8>`.
  - Backups: `venv-s24.before-s27.1`, `~/.local/share/ops-centre/Ops.app.before-s27.1`,
    `~/.local/share/ops-centre/config.before-s27.1` (ops-web-live.json, deploy-live.json, collector.toml, the LaunchAgent).
  - Installs offline from the zip: ops-core 0.11.0, ops-agent 0.11.0, huddy-theme 0.2.1, ops-web 0.13.0, any present
    ops-collector to 0.13.0, ops-tui 0.1.14 if present; Ops.app 0.11.2.
  - Writes `~/.config/ops-centre/deploy-live.json` (this Mac only) and `ops-web-live.json` (0600; Keys only when sshush and
    its state exist), installs the `net.secondbrain.ops-web` LaunchAgent on 127.0.0.1 (AirHub 8090, others 8091).
  - AirHub: adds the read-only keys feed to a flat collector.toml and restarts the collector.
  - A failed step restores everything. A rerun on an installed Mac changes nothing (it reloads a stopped LaunchAgent).
  - Undo: `OPS_UNDO=1` and `APPROVE OPS 0.13.0 UNDO`.
- Rules kept: no `!`, `( set -e -o pipefail` then `cd ~`, no Desktop or /Volumes/Work, swap reported never stopped on.
- Harness: `paste-blocks/test-blocks-s27-0.13.0.zsh <python3.13> <0.13.0 zip> <0.12.3 zip> <0.12.1 zip> <0.11.0 zip>`.
