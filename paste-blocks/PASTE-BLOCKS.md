# Ops Centre S16 0.6.0: paste blocks

| block | where | what it does | tested |
|---|---|---|---|
| `block-botmachine.zsh` | BotMachine | checks the S16 release zip (`releases/ops-centre-s16-0.6.0.zip`) against its `.sha256` and `MANIFEST.sha256`, verifies the Ops.app signature, installs ops-web 0.6.0 + huddy-theme 0.1.0 + ops-core 0.6.0 into `~/.local/share/ops-centre/venv-s16`, links `~/.local/bin/ops-web`, copies `Ops.app` to `~/Applications`, runs `ops-web selftest` | live, in throwaway HOMEs, against the final zip |
| `block-airhub.zsh` | AirHub | the same, after copying the zip and its `.sha256` from BotMachine with `/usr/bin/scp botmachine:…` | structural only, never run |
| `block-drill-collector.zsh` | any Mac with the zip | **Drill 1**: on THIS Mac only, two scratch `sshd` on 127.0.0.1 with fake HOMEs stand in for AirHub and AlphaPro; ops-collector moves fake-airhub → fake-alphapro → back over real ssh + rsync (pre-move backup, measured downtime, 0600 scrubbed journal). You type the approval phrase it prints | live, in throwaway HOMEs, against the final zip (typed phrase, wrong phrase, `OPS_DRILL_YES=1`) |
| `block-drill-replica.zsh` | any Mac with the zip | **Drill 2**: adds a wikipedia-replica copy on fake-alphapro (checksum verified, secret files excluded), then removes it with its own typed approval (set aside, never deleted); the primary is fingerprinted before and after | live, in a throwaway HOME, against the final zip |
| `block-drill-rollback.zsh` | any Mac with the zip | **Kill-switch drill**: an injected failure at step 5 must roll the move back; a real link drop (the fake target's `sshd` is stopped mid-move) must leave the source running and placed, with a recovery card | live, in a throwaway HOME, against the final zip |
| `block-disable.zsh` | any Mac | boots out and removes only `net.secondbrain.ops-web`, the `venv-s16` folder, the `ops-web` link and `~/Applications/Ops.app` (only if it is the `net.secondbrain.ops-app` bundle) | live, in a throwaway HOME |
| `block-action-rename.zsh` | the Mac being renamed | **Rename** admin step after the ops-web Rename action is approved: `sudo /usr/sbin/scutil --set ComputerName / LocalHostName / HostName` from `OPS_NEW_NAME` (macOS asks for the password itself; nothing stores it) | structural; missing / unsafe name stops; `OPS_DRY_RUN=1` prints the exact line |
| `block-action-tb-ip.zsh` | the Mac whose bridge address changes | **Change IP** (Thunderbolt Bridge only): `sudo /usr/sbin/networksetup -setmanual "Thunderbolt Bridge" <OPS_TB_ADDRESS> <OPS_TB_MASK>`; LAN addresses stay a router step (DHCP reservation) | structural; missing / malformed address stops; `OPS_DRY_RUN=1` prints the line without the address |
| `block-action-add-computer.zsh` | the new Mac | **Add computer** after SSHush onboarding: installs ops-core 0.6.0 + ops-agent 0.6.0 from the zip into `~/.local/share/ops-centre/venv-s16-agent` and takes the first sample (the Mac stays observe-only until then) | live, in throwaway HOMEs, against the final zip (missing zip, missing Python, altered zip, dry run, install) |
| `block-action-remove-authkeys.zsh` | BotMachine | **Remove computer** key clean-up: hands it to `sshush authkeys remove <OPS_MACHINE> --approve` (SSHush shows its own plan and typed phrase) | structural; missing name stops; `OPS_DRY_RUN=1` prints the line |

Each block is a single `( set -e -o pipefail … )` subshell, so an error stops the block without closing your terminal.
Each one:

1. Runs `cd ~`, then the **pre-check**: the Thunderbolt Bridge (`bridge0`), Ollama `127.0.0.1:11434/api/version` and
   the current swap.
2. Finds Python 3.11 to 3.13; if it is missing, stops before anything is installed and says what to type:
   `brew install python@3.13` (or `uv python install 3.13`).
3. Stages in a new folder under `${TMPDIR:-/tmp}`, checks the zip's sha256 and every file in `MANIFEST.sha256`, and
   removes the staging folder afterwards. A missing or altered zip stops the block before anything is installed or run.
4. Starts nothing that stays. ops-web runs as a LaunchAgent (`net.secondbrain.ops-web`, `127.0.0.1:8090`) **only** when
   pasted with `OPS_LAUNCHAGENTS=1`; otherwise start it by hand with `~/.local/bin/ops-web`.

The three drill blocks install nothing: they build a temporary venv inside their staging folder (ops-core 0.6.0,
ops-agent 0.6.0, ops-collector 0.1.5 from the zip), start two scratch `sshd` on 127.0.0.1 with their own host keys, one
throwaway ops-act-style client key and pinned `known_hosts` (BatchMode, IdentitiesOnly, ConnectTimeout 3), run the
drill, then stop every scratch `sshd` and collector and delete the fleet, keys, fake HOMEs and venv. They never contact
another Mac, and no real AirHub / AlphaPro move is possible from them. Each typed approval is
`APPROVE MOVE ops-collector fake-alphapro <sha8>` (or `APPROVE ADD|REMOVE REPLICA wikipedia-replica fake-alphapro
<sha8>`); a wrong phrase is refused (exit 3) and everything is still removed. `OPS_DRILL_YES=1` accepts the printed
phrase for you; `OPS_DRILL_EXPORT=<file>` writes the Relocation card view (`ops-relocation-view/1`) there first.

Live relocation of `nuzehub-server` stays locked until S23 (needs David's explicit go); dry-run plans stay available.
For a finished move the real undo is `ops-agent relocate move-back --fleet <fleet> --role <role>` within the 7-day
frozen window (the kill-switch drill shows the automatic rollback paths).

ops-web 0.6.0 binds to loopback only; reaching it from another Mac (Tailscale Serve) is S9. Pages stay GET / HEAD.
GUI actions (drag a role chip to another machine card, or Rename / Change IP / Merge / Remove / Add from the actions
toolbar) use six CSRF-protected loopback-only `POST /api/actions/...` endpoints and always go Plan -> typed approval
(`APPROVE MOVE|RENAME|CHANGE-IP|MERGE|REMOVE|ADD ... <sha8>`, bound to the plan hash, 15 minutes) -> execute through the
relocation engine's 0600 scrubbed journal. They run against the fake fleet given with `ops-web --actions-fleet <dir>`;
real fleet ids are refused. Admin steps that need a password or another Mac are the four `block-action-*.zsh` blocks
above, pasted by David when ready.

To undo the ops-web install: paste `block-disable.zsh`.

The harness is `test-blocks.zsh <python with ops-core> <ops-centre-s16-0.6.0.zip>`. It checks the release zip (sha256,
MANIFEST, 6 wheels + 6 sdists, Ops.app signature after unzip, no tests / evidence / .git, no Work-SSD paths, no
private addresses), the structure of all ten blocks (shape, pre-check first, `${TMPDIR:-/tmp}` staging, no Work-SSD
or home-folder paths, ssh/scp only by host name to botmachine, launchctl only for `net.secondbrain.ops-web`, no secrets,
private addresses or `.local` names), runs `block-botmachine.zsh` (missing zip, missing Python, altered zip, full
install, reinstall), the drill blocks (missing zip, missing Python, missing sshd, altered zip, wrong typed phrase,
typed collector round trip, typed replica add + remove, kill-switch drill, `OPS_DRILL_YES=1`), the four action blocks
(missing-input stops, `OPS_DRY_RUN=1` lines, add-computer missing zip / Python, altered zip, dry run and live install)
and `block-disable.zsh` (twice) in throwaway HOMEs, then confirms launchd has no `net.secondbrain.ops-web` loaded, no scratch `sshd` is left
and that every staging folder was removed.
