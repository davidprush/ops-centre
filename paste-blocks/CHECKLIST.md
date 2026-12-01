# Ops Centre S24 0.11.0 - real-Mac install checklist

One Mac at a time. A block that prints `STOP` changed nothing: fix what it says and paste the same block again.
Blocks are in `paste-blocks/` (details: `PASTE-BLOCKS.md`).

## S25: collector ssh fix (AirHub, after F1 and S1)
- [ ] Swap shows 0.00M in the pre-check (it stops otherwise).
- [ ] Paste `wrapper-airhub-collector-ssh-0.12.1.zsh` (it fetches `block-airhub-collector-ssh-0.12.1.zsh` from BotMachine, checks its sha256 and runs it) -> type `APPROVE OPS-COLLECTOR 0.12.1 <sha8>` -> `ops-collector-ssh: PASS (0.12.1 running; this Mac ok via local; every Mac shows an honest state; F1/S1 files untouched)`
- [ ] Each other Mac shows an honest state on the dashboard (ok, or Host key untrusted / Key refused / Name unresolved / Unreachable / Forced cmd not run), never "health reply invalid".
- [ ] To go back: `export OPS_UNDO=1`, paste the wrapper again, type `APPROVE OPS-COLLECTOR UNDO 0.12.1` -> `ops-collector-ssh: UNDO PASS (...)`, then `unset OPS_UNDO`.

The sections below are the S24 checklist, unchanged.

## 0. Before you start
- [ ] SSHush 1.1.2 is installed on AirHub (`sshush --version`).
- [ ] `ops-centre-s24-0.11.0.zip` and `.sha256` are in `~` on each Mac (or BotMachine answers as `botmachine`).
- [ ] Swap is under 512 MB on the Mac you are on (the pre-check shows it).

## 1. AirHub
- [ ] `block-airhub-install.zsh` -> `Done: ops-collector and ops-web are installed here`
- [ ] `block-airhub-hostmap.zsh` -> fill the placeholders in `hostmap.json` and `real-fleet.toml` -> paste again -> `act-gated fleet folder written`
- [ ] `block-airhub-launchd.zsh` (dry run, read it) -> again with `OPS_LOAD=1` -> both labels `load ok`
- [ ] `block-airhub-smoke.zsh` -> `smoke: PASS (AirHub)`; open `~/Applications/Ops.app`

## 2. AlphaPro
- [ ] `block-alphapro-install.zsh` -> `Done: the ops-collector package is installed but not loaded`
- [ ] `block-alphapro-hostmap.zsh` -> fill -> paste again
- [ ] `block-alphapro-launchd.zsh` -> again with `OPS_LOAD=1` -> `net.secondbrain.ops-agent: load ok`
- [ ] `block-alphapro-smoke.zsh` -> `smoke: PASS (AlphaPro)`
- [ ] on AirHub: `block-alphapro-opsact.zsh` -> type the `APPROVE OPS-ACT alphapro ...` phrase -> `Undo: sshush undo apply ...` (paste again: no-op)

## 3. AirClient
- [ ] `block-airclient-install.zsh` -> `Done: agent only`
- [ ] `block-airclient-hostmap.zsh` -> fill -> paste again
- [ ] `block-airclient-launchd.zsh` -> again with `OPS_LOAD=1`
- [ ] `block-airclient-smoke.zsh` -> `smoke: PASS (AirClient)`
- [ ] on AirHub: `block-airclient-opsact.zsh` -> type the phrase -> undo printed (paste again: no-op)

## 4. Fleet drill (AirHub, optional, when you have 5 minutes)
- [ ] `block-fleet-drill.zsh` -> two typed approvals -> `fleet-drill: PASS (collector back on AirHub)`

## 5. Deploy (any of the three, when you want it; dry run first)
- [ ] `block-<mac>-deploy.zsh` -> read the inventory and the dry-run plan (nothing changed)
- [ ] paste again with `OPS_TYPED='<the phrase it printed>'` (settings: plus `OPS_ACK=<every id>`) -> `Done. To undo it: ...`
- [ ] Cleanup only as its own plan: `OPS_DEPLOY_KIND=brew-cleanup` (dry run, then its own phrase)
- [ ] Settings it cannot automate are listed on the Deploy card under "Manual only (never automated)": do those by hand

## 6. Research (any of the three, when you want it; preview first)
- [ ] Local: `OPS_QUESTION='<question>' block-<mac>-research.zsh` -> read the preview (sources, model, free RAM, swap) -> paste again with `OPS_TYPED='CONFIRM LOCAL RESEARCH <sha8>'` -> `Done: Research/<note>.md in the Second Brain vault`
- [ ] Online: `OPS_RESEARCH_KIND=online OPS_QUESTION='<question>'` (optional `OPS_ATTACH=<files>`) -> preview (usage and cap) -> paste again with `OPS_TYPED='APPROVE ONLINE RESEARCH <sha8>'` -> request in `to-bots/research/`, wake rang or skipped; the answer arrives in `from-bots/research/`

## 7. Grok Bot window (BotMachine, optional)
- [ ] `block-botmachine-grokexchange.zsh` -> `Done` (drop box root 0700, folders 0750; add `OPS_SET_WAKE_KEY=1` once to store the wake key from a hidden prompt)
- [ ] Start ops-web with `--grokbot-config ~/.config/ops-centre/grokbot.json`; in Ops.app open Window > Grok Bot (Shift+Cmd+G) or the page's "Grok Bot window" link

## If something goes wrong
- Stop the Ops Centre jobs on one Mac: `block-<mac>-kill.zsh` (apps untouched; `launchd` block with `OPS_LOAD=1` turns them back on).
- Undo an ops-act line: the `sshush undo apply <change>` the opsact block printed.
- Remove 0.11.0 from one Mac: `block-<mac>-uninstall.zsh` (settings and data kept; previous `ops-agent` link restored, e.g. back to 0.10.0).
- Undo a Deploy change: `block-<mac>-deploy.zsh` with `OPS_DEPLOY_UNDO=1 OPS_DEPLOY_KIND=<kind>` (dry run, then its phrase).
