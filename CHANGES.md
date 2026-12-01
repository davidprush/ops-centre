# Ops Centre S25 0.12.0: the permanent collector ssh fix. CHANGES

- **Brief:** the S25 assignment of 2:21 PM ET Dec 1, 2026 (approved by David at 2:20 PM ET Dec 1, verified in the
  coordinator's transcript). Read first: `Ops-Health-Reply-Invalid-Diagnosis-1.0.4.md` and the F1 / S1 blocks
  (`block-airhub-fix.zsh`, `block-airhub-self.zsh`). Budget: 1 attempt + at most 2 fix rounds.
- **Base:** S24 `v0.11.0` (`80395ad`), cloned to `s25-collector-ssh-0.12.0/` with its git history (no remote); S24
  evidence replaced by S25 evidence.
- **Run:** started 2:24 PM ET Dec 1. Progress log: `work/ops-s25-collector-ssh/PROGRESS.md`. BotMachine only: fake fleets
  of scratch sshd on 127.0.0.1 with throwaway keys (ports from 18991 after a free check), throwaway HOMEs, a stand-in
  launchctl for the block. No other Mac was contacted; NuzeHub and Second Brain untouched; nothing ran inside
  s7-nuzehub-1.1.0 except the whole-tree integrity checker; no new `.s161test` launchd entries.
- **Untouched:** huddy-theme 0.2.0 (wheel and sdist byte-identical), Ops.app 0.11.0, every earlier tree and release
  (HUDdy Themes 1.3 / 1.3.1 included).

| package | version | change |
|---|---|---|
| ops-core | **0.10.1** | new `ops_core.sshtrust`: the strict ssh option set (`IdentitiesOnly=yes`, `IdentityAgent=none`, `StrictHostKeyChecking=yes`, own `UserKnownHostsFile`, `GlobalKnownHostsFile=/dev/null`, `HostKeyAlias=ops-<mac>`, `BatchMode`, no password / keyboard-interactive, no forwarding, `ProxyCommand=none`, `UpdateHostKeys=no`), honest failure classification (host key / key refused / no DNS / unreachable / closed), SSHush pin reading, host-key pin files (0600 in a 0700 folder) and the config safety check |
| ops-agent | **0.10.1** | act engine (`relocact.ActSshDriver`): the same pins, `HostKeyAlias` and strict options with `-F /dev/null`; an untrusted host key stops with "host key not trusted ...; nothing was sent" and every failure is labelled honestly |
| ops-collector | **0.12.0** | reads `real-fleet.toml` (`ops-real-fleet/1`); never uses `~/.ssh/config`, the agent or general keys: every call is `ssh -F <own config>` with the ops-read identity only and the strict set; honours F1/S1's `collector-ssh_config` and `collector-known_hosts`, else generates both from the SSHush pins; AirHub reads itself locally (`ops-agent read-only`, no ssh); honest states `hostkey-untrusted`, `key-refused`, `no-dns`, `unreachable`, `no-forced-command` with a `conn:<mac>` alert each (no more generic "health reply invalid"; an invalid health report says "not ops-health/1 JSON"); rotating `~/Library/Logs/ops-centre/collector.log` (0600, size rotation, scrubbed of key text, endpoint names and addresses) |
| ops-web | **0.12.0** | chips for the five states (Host key untrusted, Key refused, Name unresolved, Unreachable, Forced cmd not run); a Mac in a connection state shows its state and reason without empty metric bars; the AirHub link chip shows "Local". Default look unchanged apart from the new state text |
| ops-tui | **0.1.11** | labels HOST KEY, KEY REFUSED, NO DNS, NO AGENT (unreachable stays NO LINK). Snapshots changed for the version text only (the alerts dialog also shows the new health text) |
| huddy-theme | 0.2.0 | unchanged |
| Ops.app | 0.11.0 | unchanged |

**Paste block:** `paste-blocks/block-airhub-collector-ssh-0.12.0.zsh` (AirHub; upgrade from 0.10.0 / 0.11.0 in place in
`venv-s24` with a `venv-s24.before-s25` copy, typed approval, rerun-safe, `OPS_UNDO=1` with its own phrase; F1/S1 files
read, never written). Harness: `paste-blocks/test-blocks-s25.zsh` (`test-blocks.zsh --s25 ...`).

## Fix rounds

- **Fix round 1:** `/partial` in connection states on the full demo measured up to 30,627 B (limit 28,672). A Mac in a
  connection state no longer renders empty metric bars, and the `conn:<mac>` alert is one short line (the per-endpoint
  detail stays on the card and in collector.log). After: largest 28,106 B in a connection state, 28,499 B overall (the
  ok state; S24 was 28,482 B).

## Verification (BotMachine)

- **Fake fleet** (`source/tools/s25fleet.py`, scratch sshd on 127.0.0.1, throwaway keys, `PerSourcePenalties no`):
  every state proven end to end by `ops-collector/tests/test_collector_ssh_s25.py`: ok, `hostkey-untrusted` (wrong host
  key; no pin), `key-refused`, `no-dns`, `unreachable`, `no-forced-command` (a login without the forced command, where
  `/usr/bin/sample` style output and exit 255 are not mistaken for a connection failure); the AirHub-local cycle; F1/S1
  files honoured; generation from the SSHush pins; a poisoned `~/.ssh/config` and `SSH_AUTH_SOCK` in a throwaway HOME
  ignored (the general key accepted only by a marker command is never used); log rotation with a no-secrets / no-address
  grep. Act engine strictness: `ops-agent/tests/test_act_strict_s25.py`. Note: ssh expands `~` from the password
  database, not `$HOME`, so the poisoned-HOME test proves the collector never reads it and always passes `-F`.
- **Default look:** 0.11.0 vs 0.12.0 on the S24 web fixture, version text normalised: `/`, `/partial`, themes and
  select identical except the one new health text; `ops.css`, `/grokbot`, `/grokbot/partial` byte-identical
  (`evidence/default-look/`). TUI: 21 snapshots differ in the version text only, plus the new health text in the
  alerts dialog (`evidence/tui/`).
- **/partial** (limit 28,672 B), full demo, every state, with and without the model list: largest 28,499 B (ok),
  28,106 B in a connection state; Grok Bot window 4,492 B (`evidence/partial-budget/`).
- **Paste block:** `test-blocks.zsh --s25` against the candidate zip: 33 passed / 0 failed (upgrade from the 0.10.0 /
  0.11.0 install, rerun, undo, re-upgrade, stops, no addresses, launchd map unchanged).
- **Relocation live tests:** 16 tests and 5 fixture errors need the target swap at 0 MB (the relocation guard);
  BotMachine swap is 469.44M, and the unchanged S24 v0.11.0 code fails the same tests today. Environmental, reported as
  a deviation; every other test passes.

GO
