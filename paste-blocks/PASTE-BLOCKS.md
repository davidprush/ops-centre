# Ops Centre S13 0.3.0: paste blocks

| block | where | what it does | tested |
|---|---|---|---|
| `block-botmachine.zsh` | BotMachine | checks the S13 release zip (`releases/ops-centre-s13-0.3.0.zip`) against its `.sha256` and `MANIFEST.sha256`, verifies the Ops.app signature, installs ops-web 0.3.0 + huddy-theme 0.1.0 + ops-core 0.3.0 into `~/.local/share/ops-centre/venv-s13`, links `~/.local/bin/ops-web`, copies `Ops.app` to `~/Applications`, runs `ops-web selftest` | live, in throwaway HOMEs, against the final zip |
| `block-airhub.zsh` | AirHub | the same, after copying the zip and its `.sha256` from BotMachine with `/usr/bin/scp botmachine:…` | structural only, never run |
| `block-disable.zsh` | any Mac | boots out and removes only `net.secondbrain.ops-web`, the `venv-s13` folder, the `ops-web` link and `~/Applications/Ops.app` (only if it is the `net.secondbrain.ops-app` bundle) | live, in a throwaway HOME |

Each block is a single `( set -e -o pipefail … )` subshell, so an error stops the block without closing your terminal.
Each one:

1. Runs `cd ~`, then the **pre-check**: the Thunderbolt Bridge (`bridge0`), Ollama `127.0.0.1:11434/api/version` and
   the current swap.
2. Finds Python 3.11 to 3.13; if it is missing, stops before anything is installed and says what to type:
   `brew install python@3.13` (or `uv python install 3.13`).
3. Stages in a new folder under `${TMPDIR:-/tmp}`, checks the zip's sha256 and every file in `MANIFEST.sha256`, and
   removes the staging folder afterwards. A missing or altered zip stops the block before anything is installed.
4. Starts nothing. ops-web runs as a LaunchAgent (`net.secondbrain.ops-web`, `127.0.0.1:8090`) **only** when pasted
   with `OPS_LAUNCHAGENTS=1`; otherwise start it by hand with `~/.local/bin/ops-web`.

ops-web is read-only (GET / HEAD only) and binds to loopback; reaching it from another Mac (Tailscale Serve) is S9.
The Models card is read-only too: "Use on this Mac", "Pull model" and "Unload" only show a plan (the size / RAM /
swap check, the approval phrase and the `ops-agent models ...` command to type). Nothing runs from the page.
The Relocation Pipeline card is read-only as well: it shows recorded **dry-run** moves from the loopback fake fleet
(`ops-agent relocate ...`); real Macs are refused and nothing moves from the page.

To undo: paste `block-disable.zsh`.

The harness is `test-blocks.zsh <python with ops-core> <ops-centre-s13-0.3.0.zip>`. It checks the release zip (sha256,
MANIFEST, 6 wheels + 6 sdists, Ops.app signature after unzip, no tests / evidence / .git, no Work-SSD paths, no
private addresses), the structure of all three blocks (shape, pre-check first, `${TMPDIR:-/tmp}` staging, no Work-SSD
or home-folder paths, ssh/scp only by host name to botmachine, launchctl only for `net.secondbrain.ops-web`, no secrets,
private addresses or `.local` names) and runs `block-botmachine.zsh` (missing zip, missing Python, altered zip, full
install, reinstall) and `block-disable.zsh` (twice) in throwaway HOMEs, then confirms launchd has no
`net.secondbrain.ops-web` loaded and that every staging folder was removed.
