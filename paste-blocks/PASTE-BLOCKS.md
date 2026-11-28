# Ops Centre S16.1 0.7.0 - paste blocks

Each block is one `( set -e -o pipefail ... )` subshell: paste it whole into zsh on the Mac its name says. Every block
starts with `cd ~` and the same pre-check (Thunderbolt Bridge: an undocked Mac stops unless you paste with
`OPS_UNDOCKED_OK=1` to go over Wi-Fi, except the kill and uninstall blocks, which never wait; Ollama `/api/version`, which
no step needs; swap: 512 MB or more warns, 1024 MB or more stops), then refuses to run on the wrong Mac (`STOP: this block is for AirHub but this Mac is ...`).
Nothing is written to the Work SSD; staging is a `${TMPDIR:-/tmp}/ops-s161-block.*` folder that
is removed when the block ends. A block that stops has changed nothing. Order and checkboxes: `CHECKLIST.md`.

The release is `ops-centre-s16.1-0.7.0.zip` (+ `.sha256`): put both in `~` (or set `OPS_ZIP=<path>`); if neither is
there the install block copies them from BotMachine by host name (`/usr/bin/scp botmachine:...releases/`).

| Block | Paste on | What it does |
|---|---|---|
| `block-<mac>-install.zsh` | that Mac | Checks the zip sha256 and MANIFEST, Python 3.11-3.13, the Ops.app signature and any existing `~/.config/ops-centre/agent.toml` (stops if it names another host); installs into `~/.local/share/ops-centre/venv-s161` and links `~/.local/bin/ops-agent` (the path SSHush 1.1.2's forced command runs), copies the collector role and `opsvc`, copies Ops.app to `~/Applications`, then proves `~/.local/bin/ops-agent --version` = 0.7.0 in a clean `zsh -f` with `PATH=/usr/bin:/bin:/usr/sbin:/sbin`. AirHub: core + agent + collector + web (+ huddy-theme); AlphaPro: core + agent + collector (installed, not loaded; the drill can move it there); AirClient: core + agent. Starts nothing. `OPS_DRY_RUN=1` checks and installs nothing. Pasting again upgrades in place (the previous venv comes back if pip fails). |
| `block-<mac>-launchd.zsh` | that Mac | First paste: dry run that prints the plist(s) and the exact `launchctl` lines. `OPS_LOAD=1`: writes (`plutil -lint`) and bootstraps `net.secondbrain.ops-agent` (every Mac) and, on AirHub, `net.secondbrain.ops-collector` running `ops-collector run --real-fleet`. Only those labels are ever touched. |
| `block-<mac>-hostmap.zsh` | that Mac | First paste writes `~/.config/ops-centre/hostmap.json` (and on AirHub `real-fleet.toml`) as 0600 templates with `<PLACEHOLDERS>` and stops. Fill them from your network notes (Thunderbolt addresses and Wi-Fi names live only in these files; they are never printed or copied), paste again: validates the map and, on AirHub, builds the 0700 act-gated fleet folder `~/.config/ops-centre/fleet-act` (AlphaPro: Thunderbolt then Wi-Fi; AirClient: Wi-Fi only, it has no direct Thunderbolt path to AirHub; BotMachine and MediaServer are never fleet members). |
| `block-airhub-opsact.zsh` | AirHub | AirHub runs the engine in-process: only re-checks the forced-command path. |
| `block-alphapro-opsact.zsh`, `block-airclient-opsact.zsh` | AirHub | `sshush mesh ops-act --to <mac> --command act --json` preview, read by `ops-agent opsact-check`: no-op (already applied) stops with nothing to approve; `agent_present: false` stops (install on that Mac first); a new line or a 1.1.1 bare-name migration prints `APPROVE OPS-ACT <mac> <16 hex>`: type it exactly (or `OPS_TYPED=...`) and SSHush applies it and prints `sshush undo apply <change>`. A wrong phrase changes nothing. Pasting again reports the no-op. |
| `block-<mac>-smoke.zsh` | that Mac | Forced-command path, `ops-agent sample --json` and `health --json`, the offline local view Ops.app falls back to, LaunchAgent status; AirHub also ops-web `/healthz` (or the exact line to start it on the collector cache: `~/.local/bin/ops-web serve --state-dir "$HOME/Library/Application Support/ops-centre/collector"`), the collector's first sample per Mac (`ops-collector status`) and the act fleet status. Changes nothing. |
| `block-fleet-drill.zsh` | AirHub | Collector drill over ops-act: plan AirHub -> AlphaPro, typed `APPROVE MOVE ops-collector alphapro <sha8>`, pre-move backup, move, 7-day freeze of the AirHub copy; then the separate typed `APPROVE MOVE BACK ops-collector airhub <sha8>` brings it back. Wrong phrase: exit 3, nothing moves. `OPS_DRILL_YES=1` types the printed phrases for you. Needs install + launchd + hostmap on all three, and `block-alphapro-opsact.zsh`, first. |
| `block-<mac>-kill.zsh` | that Mac | Kill switch (`ops-agent launchd kill`, the S16.1 form of `ops-agent disable` that also covers the collector on AirHub): boots out and disables only the Ops Centre LaunchAgent(s); they stay off across logins until `block-<mac>-launchd.zsh` with `OPS_LOAD=1`. Apps and every other job are untouched. |
| `block-<mac>-uninstall.zsh` | that Mac | Rollback: boots out and removes the Ops Centre LaunchAgent(s) and plists, `venv-s161`, its links and Ops.app; puts back the previous `~/.local/bin/ops-agent` link if the install replaced one. Keeps `~/.config/ops-centre`, `~/.ops-relocate` and all collector data. Safe to paste twice. |

The S16 0.6.0 blocks (BotMachine install, scratch drills, S15 actions) stay in `ops-centre-s16-0.6.0.zip`; they are not
repeated here.

## Tested on BotMachine

`test-blocks.zsh <python with ops-core> ops-centre-s16.1-0.7.0.zip` runs every block's structural checks and then runs
the blocks live in throwaway HOMEs on BotMachine only (never another host): the wrong-Mac, swap, missing-zip,
missing-Python, altered-zip, dry-run and wrong-host stops; all three installs (and an upgrade paste); the launchd dry
runs; host maps filled with documentation-range values; the ops-act blocks against a fake `sshush`; the smokes; the
fleet drill against the real-names loopback fixture (scratch sshd on 127.0.0.1 only); and the kill switch and
uninstall on scratch `.s161test-xxxx` labels. Live bootstrap / bootout / disable of the LaunchAgents is proven by the
ops-agent test suite with scratch labels.
