# Paste blocks, Ops Centre 0.14.4 (peer reading)

One universal block for AirHub, AlphaPro and AirClient (it detects which Mac it is on). Paste the wrapper
(`wrapper-ops-0.14.4.zsh`, pinned to the block's sha256) on each Mac; it fetches the block from BotMachine, checks the
sha256 and runs it with `/bin/zsh -f`. Needs Ops Centre 0.14.3 on the Mac (the 0.14.3 block first if not).

The block: shows its plan; lists exactly which `authorized_keys` lines it adds (key fingerprints only); waits for the
typed phrase `APPROVE OPS 0.14.4 <zip sha8>`; backs up `~/.ssh/authorized_keys` before touching it (copy in
`~/.local/share/ops-centre/config.before-s36.4`); installs ops-web 0.14.4 / ops-collector 0.13.10 (offline, from the
zip, backup `venv-s24.before-s36.4`); sets this Mac's `real-fleet-local.toml` (AlphaPro, AirClient); restarts the
LaunchAgents; checks each peer. Pasting it again is safe (it says "nothing to change here" and re-checks the peers).

Order: paste it on all three Macs; then once more on any Mac to see every peer "reads fine".

Rollback: `rollback-ops-0.14.4.zsh`, phrase `APPROVE OPS 0.14.4 UNDO`: removes only the lines between
`# >>> ops-0.14.4 peer-read >>>` and `# <<< ops-0.14.4 peer-read <<<`, puts back `real-fleet-local.toml` and the
0.14.3 packages. The 0.14.3 local collector LaunchAgent stays.
