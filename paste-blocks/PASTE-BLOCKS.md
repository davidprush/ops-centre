# Ops Centre S25 0.12.1 - paste blocks

## S25 (0.12.1): the permanent collector ssh fix (AirHub, one block, one wrapper)

`block-airhub-collector-ssh-0.12.1.zsh` - for **AirHub** only (the engine Mac named by `this` in `real-fleet.toml`; the
block itself names no Mac). Paste the short **wrapper** below: it copies the block from BotMachine, checks its sha256
and runs it, so the long block never goes through the clipboard. It upgrades the running collector in place in
`venv-s24` from ops-collector **0.12.0** (the installed S25 state), 0.11.0 or 0.10.0 to **ops-collector 0.12.1, ops-web
0.12.1, ops-agent 0.10.2, ops-core 0.10.2** (plus huddy-theme 0.2.0, which ops-web needs), after F1 and S1:
`collector-ssh_config` (with the S1 loopback map), `collector-known_hosts`, `collector.toml`, `real-fleet.toml` and
`~/.ssh/authorized_keys` are read, never written (their hashes are compared before and after).

Wrapper (paste as is; no `!` anywhere, so zsh history expansion cannot touch it):

```zsh
( set -e -o pipefail
  cd ~
  N=block-airhub-collector-ssh-0.12.1.zsh
  WANT=baa03cdcacb7a146e98fa2d0ef9e564124538aac1cf496f5c809f68c51c278ad
  H=david@botmachine
  H=$H.local
  if D=$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/ops-s25-wrap.XXXXXX"); then :; else print -r -- "STOP: could not make a staging folder (mktemp). Nothing changed."; exit 1; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s25-collector-ssh-0.12.1/paste-blocks/$N" "$D/$N"; then :; else print -r -- "STOP: could not copy $N from BotMachine ($H). Nothing changed."; exit 1; fi
  GOT=$(/usr/bin/shasum -a 256 "$D/$N" | /usr/bin/awk '{print $1}')
  if [[ $GOT == "$WANT" ]]; then :; else print -r -- "STOP: $N does not match its sha256. Nothing changed."; exit 1; fi
  /bin/zsh -f "$D/$N"
)
```

It stages in `${TMPDIR:-/tmp}/ops-s25-wrap.*` (removed when it ends) and fetches from `david@botmachine.local`. If the
copy fails: `STOP: could not copy ... Nothing changed.`; if the sha256 differs: `STOP: ... does not match its sha256.
Nothing changed.`

What the block does:

- `( set -e -o pipefail`, `cd ~`, then the pre-check: docked (Thunderbolt Bridge), Ollama answering or not (no address
  printed), and **STOP unless swap in use is 0.00M**. Then the Mac check (`STOP: this block is for the engine Mac named
  in real-fleet.toml, and this Mac is not it. Nothing changed.`).
- Staging is `${TMPDIR:-/tmp}/ops-s25-block.*`, removed when the block ends. Nothing goes to `~/Desktop` or the Work SSD.
- The release zip comes from `~/Downloads` (or `OPS_ZIP=<path>`), else from BotMachine (`scp
  david@botmachine.local:.../releases/ops-centre-s25-0.12.1.zip` and its `.sha256`); the zip sha256 and MANIFEST are
  checked.
- **Typed approval:** `APPROVE OPS-COLLECTOR 0.12.1 <first 8 of the zip sha256>` (or `OPS_TYPED=...`). A wrong phrase
  changes nothing. Then `venv-s24` is copied to **`venv-s24.before-s25.1`** (the 0.12.0 block's `venv-s24.before-s25`
  is left exactly as it is, so its own undo chain stays intact), the five wheels are installed offline (`pip --no-index
  --no-deps`, then `pip check`, then the installed version is re-read; on any failure the copy is moved back and the
  block STOPs saying so, or prints the two commands to restore by hand), the collector LaunchAgent is restarted
  (`launchctl kickstart -k gui/<uid>/net.secondbrain.ops-collector`, the only label touched) and the block waits up to
  90 s for a new `fleet.json`, then prints each Mac's honest state (no addresses), collector.log's line count and mode
  (`600`), and how many stale `cm-*` connections the new collector closed at start.
- **Every helper and launchctl step is checked:** a failed `mktemp`, `scp`, `cp`, `shasum`, `ditto`, `pip`, `mv`, the
  check helper or `launchctl kickstart` prints `STOP: <what failed> ...` with what was changed and how to undo or restore
  (for example `STOP: launchctl kickstart -k of net.secondbrain.ops-collector failed (exit 5). Undo: paste again with
  OPS_UNDO=1 ...`). Nothing continues silently.
- **Rerun:** already 0.12.1: nothing is installed, the collector is restarted and checked again. Safe to paste twice.
- **Undo:** `export OPS_UNDO=1`, paste the wrapper (or the block), type `APPROVE OPS-COLLECTOR UNDO 0.12.1`, then
  `unset OPS_UNDO`: `venv-s24.before-s25.1` goes back to `venv-s24` (normally ops-collector 0.12.0) and only the
  collector restarts. F1/S1 files untouched. After that, the 0.12.0 block's own undo (`venv-s24.before-s25`) still works.
- Expected last lines:
  - upgrade or rerun: `ops-collector-ssh: PASS (0.12.1 running; this Mac ok via local; every Mac shows an honest state; F1/S1 files untouched)`
  - undo: `ops-collector-ssh: UNDO PASS (back to ops-collector 0.12.0; F1/S1 files untouched; collector restarted)` (the
    version is whatever was installed before 0.12.1)
  - anything else ends in `STOP: ...` (says what changed, usually nothing) or `ops-collector-ssh: CHECK (...)`
    (installed; read what it says).

Tested on BotMachine with `test-blocks.zsh --s25 <python 3.13> ops-centre-s25-0.12.1.zip ops-centre-s25-0.12.0.zip
ops-centre-s24-0.11.0.zip ops-centre-s19-0.10.0.zip` (`test-blocks-s25.zsh`): throwaway HOMEs set up as the engine Mac
on 0.12.0 (with the 0.12.0 block's backup), 0.11.0 and 0.10.0 after F1 + S1, a loopback fake fleet (scratch sshd on
127.0.0.1, throwaway keys, ports from 18991 after a free check), a stand-in launchctl that runs one collector cycle (and
one that fails); static checks (no `!` in the block or the wrapper, no literal `.local"`, the wrapper pinned to the
block's sha256), wrong Mac, swap, missing / altered zip, wrong phrase, launchctl failure, the stale `cm-*` master
reproduced on 0.12.0 and closed by 0.12.1, upgrade, rerun, undo, upgrade again, the wrapper (scp replaced by a local
copy) with the right and an altered block, no address or key text in any output, staging removed, launchd map
unchanged.

The 0.12.0 block is in the `v0.12.0` tree and zip (superseded by this one, not changed).

The other blocks below are the S24 0.11.0 blocks, unchanged; they install from `ops-centre-s24-0.11.0.zip`.

----

**S24 (0.11.0, HUDdy Slate):** ops-web 0.11.0, ops-tui 0.1.10 and Ops.app 0.11.0 gain the opt-in HUDdy Slate theme (huddy-theme 0.2.0); ops-core, ops-agent and ops-collector are the unchanged 0.10.0 wheels. **HUDdy stays the default**: installing or upgrading changes no theme. Slate shows only when you pick it (`?theme=slate`, Ops.app View > Theme > HUDdy Slate, or `ops --theme slate`). The blocks are the S19 blocks with the new names and versions; working files go in `${TMPDIR:-/tmp}/ops-s24-ops-block.*`.

Each block is one `( set -e -o pipefail ... )` subshell: paste it whole into zsh on the Mac its name says. Every block
starts with `cd ~` and the same pre-check (Thunderbolt Bridge: an undocked Mac stops unless you paste with
`OPS_UNDOCKED_OK=1` to go over Wi-Fi, except the kill and uninstall blocks, which never wait; Ollama `/api/version` on this Mac's loopback (`OPS_OLLAMA_URL` overrides it), which only the local Research block needs; swap: 512 MB or more warns, 1024 MB or more stops), then refuses to run on the wrong Mac (`STOP: this block is for AirHub but this Mac is ...`).
Nothing is written to the Work SSD; staging is a `${TMPDIR:-/tmp}/ops-s24-ops-block.*` folder that
is removed when the block ends. A block that stops has changed nothing. Order and checkboxes: `CHECKLIST.md`.

The release is `ops-centre-s24-0.11.0.zip` (+ `.sha256`): put both in `~` (or set `OPS_ZIP=<path>`); if neither is
there the install block copies them from BotMachine by host name (`/usr/bin/scp botmachine:...releases/`).

| Block | Paste on | What it does |
|---|---|---|
| `block-<mac>-install.zsh` | that Mac | Checks the zip sha256 and MANIFEST, Python 3.11-3.13, the Ops.app signature and any existing `~/.config/ops-centre/agent.toml` (stops if it names another host); installs into `~/.local/share/ops-centre/venv-s24` and links `~/.local/bin/ops-agent` (the path SSHush 1.1.2's forced command runs), copies the collector role and `opsvc`, copies Ops.app to `~/Applications`, then proves `~/.local/bin/ops-agent --version` = 0.10.0 in a clean `zsh -f` with `PATH=/usr/bin:/bin:/usr/sbin:/sbin`. AirHub: core + agent + collector + web (+ huddy-theme); AlphaPro: core + agent + collector (installed, not loaded; the drill can move it there); AirClient: core + agent. Starts nothing. `OPS_DRY_RUN=1` checks and installs nothing. Pasting again upgrades in place (the previous venv comes back if pip fails). Over a 0.10.0 install it leaves `venv-s19` in place and remembers its link, so the uninstall block rolls back to 0.10.0. |
| `block-<mac>-launchd.zsh` | that Mac | First paste: dry run that prints the plist(s) and the exact `launchctl` lines. `OPS_LOAD=1`: writes (`plutil -lint`) and bootstraps `net.secondbrain.ops-agent` (every Mac) and, on AirHub, `net.secondbrain.ops-collector` running `ops-collector run --real-fleet`. Only those labels are ever touched. |
| `block-<mac>-hostmap.zsh` | that Mac | First paste writes `~/.config/ops-centre/hostmap.json` (and on AirHub `real-fleet.toml`) as 0600 templates with `<PLACEHOLDERS>` and stops. Fill them from your network notes (Thunderbolt addresses and Wi-Fi names live only in these files; they are never printed or copied), paste again: validates the map and, on AirHub, builds the 0700 act-gated fleet folder `~/.config/ops-centre/fleet-act` (AlphaPro: Thunderbolt then Wi-Fi; AirClient: Wi-Fi only, it has no direct Thunderbolt path to AirHub; BotMachine and MediaServer are never fleet members). |
| `block-airhub-opsact.zsh` | AirHub | AirHub runs the engine in-process: only re-checks the forced-command path. |
| `block-alphapro-opsact.zsh`, `block-airclient-opsact.zsh` | AirHub | `sshush mesh ops-act --to <mac> --command act --json` preview, read by `ops-agent opsact-check`: no-op (already applied) stops with nothing to approve; `agent_present: false` stops (install on that Mac first); a new line or a 1.1.1 bare-name migration prints `APPROVE OPS-ACT <mac> <16 hex>`: type it exactly (or `OPS_TYPED=...`) and SSHush applies it and prints `sshush undo apply <change>`. A wrong phrase changes nothing. Pasting again reports the no-op. |
| `block-<mac>-smoke.zsh` | that Mac | Forced-command path, `ops-agent sample --json` and `health --json`, the offline local view Ops.app falls back to, LaunchAgent status; AirHub also ops-web `/healthz` (or the exact line to start it on the collector cache: `~/.local/bin/ops-web serve --state-dir "$HOME/Library/Application Support/ops-centre/collector"`), the collector's first sample per Mac (`ops-collector status`) and the act fleet status. Changes nothing. |
| `block-fleet-drill.zsh` | AirHub | Collector drill over ops-act: plan AirHub -> AlphaPro, typed `APPROVE MOVE ops-collector alphapro <sha8>`, pre-move backup, move, 7-day freeze of the AirHub copy; then the separate typed `APPROVE MOVE BACK ops-collector airhub <sha8>` brings it back. Wrong phrase: exit 3, nothing moves. `OPS_DRILL_YES=1` types the printed phrases for you. Needs install + launchd + hostmap on all three, and `block-alphapro-opsact.zsh`, first. |
| `block-<mac>-deploy.zsh` | that Mac (you run it yourself) | Deploy card on the real Mac, dry run first, always. `OPS_DEPLOY_KIND` = `brew-make`, `brew-install` (default), `brew-cleanup`, `settings` or `themes`; `OPS_PROFILE` picks a profile in `~/.config/ops-centre/deploy/profiles` (the examples `Brewfile.core`, `Brewfile.alphapro` and `settings-core.toml` are written there on the first paste, never overwritten). First paste: read-only inventory, the dry-run plan (Homebrew: `brew bundle check`/`cleanup` without `--force`; themes: hash diff) and its phrase (`APPROVE BREW INSTALL <mac> <n> <sha8>` and so on); nothing changes and the plan is saved 0600. Paste again with `OPS_TYPED='<phrase>'` to apply exactly that saved plan (live output, undo record first); settings also need `OPS_ACK=<every item id>`, one ack per item, no shortcut. If the Mac changed since the dry run it stops. `OPS_DEPLOY_UNDO=1` dry-runs the Undo of the last applied plan of that kind, then applies it with its own `APPROVE UNDO ...` phrase. Cleanup is always its own plan. Rerun when everything matches: `Nothing to do`. MediaServer is observe-only: no Deploy block. |
| `block-<mac>-research.zsh` | that Mac (you run it yourself) | Research, preview first, always; `OPS_QUESTION='<question>'` is required. `OPS_RESEARCH_KIND=local` (default): the Wikipedia Library through the Second Brain CLI (`brain`, or `OPS_BRAIN`) plus NuzeHub feed items (`OPS_FEEDS`), answered by a local model on this Mac's loopback Ollama (`OPS_MODEL`, default the largest that fits in free RAM with 4 GB to spare and the swap guard; LM Studio only as a silent fallback), `keep_alive` 0, written as one cited Markdown note in the Second Brain vault (`$SB_VAULT` or the Second Brain config; `OPS_VAULT` overrides). Nothing leaves the Macs. First paste prints the preview and `CONFIRM LOCAL RESEARCH <sha8>`; paste again with `OPS_TYPED='<phrase>'` to run exactly that plan. `OPS_RESEARCH_KIND=online`: a Grok Bot request (the question and attached file names only; `OPS_ATTACH=a.pdf,b.md`, 25 MB each) in `<drop box>/to-bots/research/` (default `/Users/Shared/GrokExchange`, or `OPS_EXCHANGE_ROOT`), refused when `grokbot-status.json` says `no new stages` / `hard stop` or weekly usage is at or above 44%; then the research webhook (key read from the Keychain, never printed; no key: the file is still written and the wake is reported skipped; `OPS_WAKE=0` skips it). The answer arrives in `from-bots/research/`. First paste: preview and `APPROVE ONLINE RESEARCH <sha8>`. A wrong or missing phrase writes nothing. No xAI API, cookies or undocumented endpoints. |
| `block-botmachine-grokexchange.zsh` | BotMachine (optional, you run it) | S19 (unchanged in S24): creates the GrokExchange drop box for the Grok Bot window: `/Users/Shared/GrokExchange` (or `OPS_EXCHANGE_ROOT`) with `to-bots/`, `from-bots/` and their `research/` folders; the root 0700 (only this account can enter; Jackson has no access), the folders 0750. Writes `~/.config/ops-centre/grokbot.json` (0600, `exchange_root` only) unless it exists, and prints the status-file path (`grokbot-status.json`, written by Brainstorm's routine through the BotMachine bridge) and the `ops-web serve ... --grokbot-config` flag. `OPS_SET_WAKE_KEY=1` stores the routine webhook key in the Keychain (service `ops-centre-grokbot-webhook`) from a hidden prompt; it is never printed. Without it the key step is skipped and Wake says the key is missing. Safe to paste again. |
| `block-<mac>-kill.zsh` | that Mac | Kill switch (`ops-agent launchd kill`, the S16.1 form, unchanged in S24, of `ops-agent disable` that also covers the collector on AirHub): boots out and disables only the Ops Centre LaunchAgent(s); they stay off across logins until `block-<mac>-launchd.zsh` with `OPS_LOAD=1`. Apps and every other job are untouched. |
| `block-<mac>-uninstall.zsh` | that Mac | Rollback: boots out and removes the Ops Centre LaunchAgent(s) and plists, `venv-s24`, its links and Ops.app; puts back the previous `~/.local/bin/ops-agent` link if the install replaced one. Keeps `~/.config/ops-centre`, `~/.ops-relocate` and all collector data. Safe to paste twice. |

The S16 0.6.0 blocks (BotMachine install, scratch drills, S15 actions) stay in `ops-centre-s16-0.6.0.zip`; they are not
repeated here. `OPS_LAUNCHCTL` (kill, uninstall and launchd blocks) is for the test harness only: a stand-in launchctl.

## Tested on BotMachine

`test-blocks.zsh <python with ops-core> ops-centre-s24-0.11.0.zip [ops-centre-s19-0.10.0.zip]` runs every block's structural
checks and then runs the blocks live in throwaway HOMEs on BotMachine only (never another host): the wrong-Mac, swap,
missing-zip, missing-Python, altered-zip, dry-run and wrong-host stops; all three installs (a fresh install, a rerun, and
an upgrade from the 0.10.0 zip with rollback); the launchd dry runs; host maps filled with documentation-range values; the
ops-act blocks against a fake `sshush`; the smokes; the Research blocks against a stub Ollama and webhook on throwaway
loopback ports with a decoy vault, a stub `brain` and a scratch drop box (local preview, wrong phrase, confirm and the
cited note; online cap refusals at 44% and `no new stages`, preview, wrong phrase, approve, and the request written with
the wake skipped for want of a Keychain key); the Deploy block with the offline stub `brew`/`defaults`/`killall`; the fleet
drill against the real-names loopback fixture (scratch sshd on 127.0.0.1 only); the BotMachine GrokExchange block on a scratch root in a throwaway HOME (modes 0700 / 0750, the 0600 config, rerun keeps both, the key step skipped); and the kill switch and uninstall on
scratch `.s161test-xxxx` labels through a stand-in launchctl, so launchd's disabled map is byte-identical before and
after. Every Ollama pre-check and model probe points at a dead throwaway port, never the live Ollama or LM Studio. Live
bootstrap / bootout of the LaunchAgents is proven by the ops-agent test suite with scratch labels.
