# Ops Centre S3 0.1.2: paste blocks

| block | where | what it does | tested |
|---|---|---|---|
| `block-botmachine.zsh` | BotMachine | installs huddy-theme 0.1.0, ops-core 0.1.1, ops-agent 0.1.2, ops-collector and ops-tui 0.1.0 from `/Users/Shared/GrokProjects/ops-centre/s3-0.1.2/dist`; links `~/.local/bin/ops`, `ops-agent`, `ops-collector`; writes `~/.config/ops-centre/agent.toml` if missing | live, in throwaway HOMEs |
| `block-airhub.zsh` | AirHub | copies ops-core 0.1.1 and ops-agent 0.1.2 from BotMachine with `/usr/bin/scp botmachine:…`, installs the agent | structural only, never run |
| `block-alphapro.zsh` | AlphaPro | same as AirHub | structural only, never run |
| `block-airclient.zsh` | AirClient | same as AirHub | structural only, never run |
| `block-mediaserver.zsh` | MediaServer | same, for an observe-only member | structural only, never run |
| `block-disable.zsh` | any of them | boots out and removes only `net.secondbrain.ops-agent` / `net.secondbrain.ops-collector`, the `venv-s3` folder and the links | structural only, never run |

Each block is a single `( set -e -o pipefail … )` subshell, so an error stops the block without closing your terminal. Each one:

1. Runs `cd ~`, then the **pre-check**: the Thunderbolt Bridge (`bridge0`), Ollama `127.0.0.1:11434/api/version` and the current swap.
2. Finds Python 3.11 to 3.13. If it is missing, the block stops before anything is installed and says what to type: `brew install python@3.13` (or `uv python install 3.13`).
3. Stages in a new folder under `${TMPDIR:-/tmp}` and checks the `.sha256` of each wheel. A missing wheel stops the block before anything is installed.
4. Installs into `~/.local/share/ops-centre/venv-s3`, prints the versions, one agent sample summary and the `act` refusal.
5. Loads LaunchAgents **only** when pasted with `OPS_LAUNCHAGENTS=1`. No block installs an ssh key; the member blocks print the `ops-read` `authorized_keys` line for you to add yourself.

To undo: paste `block-disable.zsh`.

The harness is `test-blocks.zsh <python with ops-core> <s3-0.1.2 dist folder>`. It checks the structure of all six blocks (shape, pre-check first, `${TMPDIR:-/tmp}` staging, no Work-SSD or home-folder paths, ssh/scp only by host name to botmachine, no `authorized_keys` writes, launchctl only for our two labels, no secrets, private addresses or `.local` names) and runs only the BotMachine block: missing wheel, missing Python and a full install, each in a throwaway HOME, then confirms launchd has neither label loaded.
