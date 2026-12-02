# Ops Centre S26 0.12.3 - paste blocks

## S26 (0.12.3): author metadata (AirHub, AlphaPro, AirClient: one block, one wrapper)

`block-ops-0.12.3.zsh` - **one universal block** for **AirHub, AlphaPro and AirClient**. It finds the Mac by its local
host name (any other Mac: `STOP ... Nothing changed.`, exit 2). Paste the short **wrapper** below on each of the three
Macs, one at a time: it runs the pre-check first (docked, Ollama, **STOP unless swap is 0.00M**), and only then copies the
block from BotMachine, checks its pinned sha256 and runs it with `/bin/zsh -f`. A Mac with swap in use is stopped before
anything is fetched.

It upgrades in place, from 0.12.1 or from 0.12.2 (it replaces what is installed, so either start works): **ops-core
0.10.3** and **ops-agent 0.10.4** in `venv-s24` on every Mac; on AirHub also **ops-web 0.12.3** and **ops-collector
0.12.2**; ops-tui 0.1.13, huddy-theme 0.2.1 and (on AlphaPro / AirClient) ops-web where they are already installed; and
**Ops.app 0.11.2** in `~/Applications` on every Mac. The only change is the package author metadata (David P. Rush) and the
Ops.app copyright string; the 0.12.2 offline-theme fix is carried over. AirHub must already run ops-collector 0.12.1 or
0.12.2 (the 0.12.1 collector wrapper; it stays in the `v0.12.1` tree and zip). An older collector (for example 0.10.0 on
AlphaPro) is left alone. Nothing else changes: no LaunchAgent is restarted, `~/.config/ops-centre` is not touched.

Wrapper (paste as is; no `!` anywhere, so zsh history expansion cannot touch it):

```zsh
( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: pre-check, $(TZ=America/New_York /bin/date '+%Y-%m-%d %H:%M ET')"
  TB=$( { /sbin/ifconfig bridge0 2>/dev/null || true; } | /usr/bin/awk '/status:/ {print $2}')
  if [[ $TB == active ]]; then print -r -- "docked: yes (Thunderbolt Bridge active)"; else print -r -- "docked: no (Thunderbolt Bridge ${TB:-absent}; fine for this step)"; fi
  OLLAMA=${OPS_OLLAMA_URL:-http://127.0.0.1:11434}
  if /usr/bin/curl -fsS -m 2 "$OLLAMA/api/version" >/dev/null 2>&1; then print -r -- "Ollama: answering"; else print -r -- "Ollama: not answering (fine for this step)"; fi
  if SWAPLINE=${OPS_TEST_SWAPUSAGE:-$(/usr/sbin/sysctl -n vm.swapusage)}; then :; else stop "reading swap (sysctl vm.swapusage) failed. Nothing changed."; fi
  SWAP=$(print -r -- "$SWAPLINE" | /usr/bin/awk '{v = $6; sub("M", "", v); print v}')
  print -r -- "swap: $SWAPLINE"
  [[ -n $SWAP ]] || stop "could not read swap use from: $SWAPLINE. Nothing changed."
  if /usr/bin/awk -v s="$SWAP" 'BEGIN {exit (s + 0 > 0) ? 0 : 1}'; then
    print -r -- "STOP: swap in use is ${SWAP}M (the limit for this step is 0.00M). Close something heavy or restart, then paste again. Nothing changed."
    exit 2
  fi
  N=block-ops-0.12.3.zsh
  WANT=b8a2cd3d40ed2f8a2e777c2aa14bae589b72cdf2d47a17f768582cbdc39e1701
  H=david@botmachine
  H=$H.local
  if D=$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/ops-s261-wrap.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$D"' EXIT
  if /usr/bin/scp -q "$H:/Users/Shared/GrokProjects/ops-centre/s26-author-0.12.3/paste-blocks/$N" "$D/$N"; then :; else stop "could not copy $N from BotMachine ($H). Nothing changed."; fi
  GOT=$(/usr/bin/shasum -a 256 "$D/$N" | /usr/bin/awk '{print $1}')
  if [[ $GOT == "$WANT" ]]; then :; else stop "$N does not match its sha256. Nothing changed."; fi
  /bin/zsh -f "$D/$N"
)
```

It stages in `${TMPDIR:-/tmp}/ops-s261-wrap.*` (removed when it ends) and fetches from `david@botmachine.local`.

What the block does:

- `( set -e -o pipefail`, `cd ~`, the same pre-check again, then the Mac check (AirHub / AlphaPro / AirClient).
- Staging is `${TMPDIR:-/tmp}/ops-s261-block.*`, removed when the block ends. Nothing goes to `~/Desktop` or the Work SSD.
- The zip comes from `~/Downloads/ops-centre-s26-0.12.3.zip` (or `OPS_ZIP`), else from BotMachine by scp
  (`david@botmachine.local:.../releases/ops-centre-s26-0.12.3.zip` and its `.sha256`); the zip sha256, MANIFEST and the
  Ops.app signature are checked before anything changes.
- **Ops.app must be closed** (`STOP: Ops.app is open. Quit it (Cmd+Q), then paste again. Nothing changed.`).
- **Typed approval:** `APPROVE OPS 0.12.3 <first 8 of the zip sha256>` (or `OPS_TYPED=...`). A wrong phrase changes
  nothing. Then `venv-s24` is copied to `venv-s24.before-s26.1` and Ops.app to
  `~/.local/share/ops-centre/Ops.app.before-s26.1`; only the packages whose version differs are installed (offline,
  `--no-index --no-deps`, then `pip check`); Ops.app 0.11.2 replaces the old one. Any failure puts both back and STOPs.
- **Check:** `~/.local/bin/ops-agent --version` is 0.10.4 in a clean zsh (the forced-command path), `ops-agent local-view
  --theme slate` renders with the Slate colours, the installed ops-agent metadata names David P. Rush, Ops.app 0.11.2
  passes `codesign --verify`; on AirHub ops-web 0.12.3 is installed and, if ops-web is answering, its `/healthz` version is
  shown (an older running ops-web gets a restart hint).
- **Rerun:** already 0.12.3: nothing is installed; the checks run again. Safe to paste twice.
- **Undo:** quit Ops.app, `export OPS_UNDO=1`, paste the wrapper, type `APPROVE OPS 0.12.3 UNDO`, then `unset OPS_UNDO`:
  both backups go back.
- Last line: `ops-0.12.3: PASS on <mac> (ops-agent 0.10.4[, ops-web 0.12.3], Ops.app 0.11.2; open Ops.app for the
  Ghostty / Slate check)` or `ops-0.12.3: UNDO PASS (...)`.

Tested on BotMachine with `test-blocks.zsh --s26 <python 3.13> ops-centre-s26-0.12.3.zip ops-centre-s25-0.12.2.zip
ops-centre-s25-0.12.1.zip ops-centre-s24-0.11.0.zip` (`test-blocks-s26-0.12.3.zsh`): static rules for the block and the
wrapper (syntax, opener, no `!`, no Desktop / Work SSD, pre-check before any staging or fetch, pinned sha256, `/bin/zsh -f`);
throwaway HOMEs as AirHub on 0.12.1, AirHub on 0.12.2, AirHub on 0.11.0 (collector too old: STOP), AlphaPro on 0.11.0 and
AirClient on 0.12.1; the stops (another Mac, BotMachine itself, live and stubbed swap, missing and altered zip, wrong or no
phrase, undo with no backup, a leftover backup); upgrade, rerun, undo (byte-identical Ops.app back), upgrade again; the
wrapper with swap 0.00M, swap 461.44M (STOP before the fetch) and an altered block; no address or key text in any output;
staging removed; launchd map and BotMachine's own Ops.app unchanged.

The 0.12.2 block, wrapper and harness stay in the `v0.12.2` tree and zip, and the 0.12.1 collector block (`block-airhub-collector-ssh-0.12.1.zsh`),
its wrapper and `test-blocks-s25.zsh` stay in the `v0.12.1` tree and zip (not changed).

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
