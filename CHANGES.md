# Ops Centre S25 0.12.1: the permanent collector ssh fix, fix round 2. CHANGES

- **Brief:** fix round 2 (the last) of 4:48 PM ET Dec 1, 2026, relayed by the coordinator: the O2 stale-ssh block passed
  on AirHub at about 4:40 PM ET and confirmed hypothesis A (a ControlMaster opened by an older collector, without the
  forced command, was being reused). Delivered as a new release: tree `s25-collector-ssh-0.12.1/`, zip
  `releases/ops-centre-s25-0.12.1.zip`, annotated tag `v0.12.1`, no remote. The `v0.12.0` tree, zip and tag and every
  earlier tree and release are unchanged.
- **Base:** `v0.12.0` (`9023d38`), cloned with its history. Progress log: `work/ops-s25-0.12.1/PROGRESS.md`. BotMachine
  only (fake fleets of scratch sshd on loopback, throwaway keys and HOMEs, a stand-in launchctl); no other Mac was
  contacted; NuzeHub and Second Brain untouched; no new `.s161test` launchd entries.

| package | version | change |
|---|---|---|
| ops-collector | **0.12.1** | own ControlPath `<control dir>/s25-%C` (fits the 100-character socket limit); legacy `cm-*` sockets are never reused and are closed at start with `ssh -O exit` (logged as a count, no names or addresses); its own `s25-*` masters are closed on a normal stop, including launchd's SIGTERM (`kickstart -k`), which used to skip the cleanup; a `no-forced-command` result still never falls back to another endpoint (now pinned by a test) |
| ops-core | **0.10.2** | version and `[test]` pins only |
| ops-agent | **0.10.2** | version and `[test]` pins only; `test_relocate_live.py` lines 119 and 129 expect `excluded_secret_files == 5` (known_hosts counts as a secret file) |
| ops-web | **0.12.1** | version and `[test]` pins only (test literals follow the version) |
| ops-tui | **0.1.12** | version and `[test]` pins only (21 snapshots differ in the version text only) |
| huddy-theme | 0.2.0 | unchanged (wheel and sdist byte-identical) |
| Ops.app | 0.11.0 | unchanged |

Every package with `[test]` extras pins `pytest==8.4.2`, `syrupy==4.8.0` and `pytest-textual-snapshot==1.1.0`. Pinning
changes the wheel metadata, so each of those packages got a patch version (web/core/agent/tui have no code change).

**Paste block:** `paste-blocks/block-airhub-collector-ssh-0.12.1.zsh`, run through the short fetch wrapper
`paste-blocks/wrapper-airhub-collector-ssh-0.12.1.zsh` (scp from `david@botmachine.local` into `${TMPDIR:-/tmp}`, sha256
pinned, then `zsh -f`). Upgrades from 0.12.0 (installed), 0.11.0 or 0.10.0; backup `venv-s24.before-s25.1` (the 0.12.0
block's `venv-s24.before-s25` is left alone, so both undo chains stay sane); typed approval `APPROVE OPS-COLLECTOR 0.12.1
<sha8>`; undo `OPS_UNDO=1` + `APPROVE OPS-COLLECTOR UNDO 0.12.1`. No `!` in the block or the wrapper (static test).
Every helper and launchctl step is checked and STOPs with what failed and how to restore. The old 0.12.0 block is not in
this tree (it stays in the `v0.12.0` tree and zip).

## Fix round 2 (scope items)

1. **ControlPath and legacy sockets:** see ops-collector above. Tests (`ops-collector/tests/test_collector_cm_s25.py`):
   a planted legacy `cm-*` master without the forced command is closed at start and the Mac reads ok over the other
   path; the same master is not reused even with the start-up close switched off; a start with no sockets is harmless
   (a non-socket `cm-*` file is left alone); SIGTERM closes the collector's own masters.
2. **No fallback on `no-forced-command`:** behaviour kept; pinned by a parametrized test (and a test that unreachable
   still moves on to the next endpoint).
3. **Block line 187 (cosmetic):** the 0.12.0 block has 166 lines and no Brainstorm notes about it are on disk, so the
   exact line could not be identified. **Assumption:** the cosmetic issues are in the block's check output: the log
   mode printed as `0o600` (now `600`), trailing blanks in the per-Mac table rows (now stripped) and the Ollama line
   printing its local address (now "Ollama: answering" / "not answering"). All three are fixed.
4. **STOP on helper / launchctl failure:** `launchctl kickstart -k` failure, no new cache within 90 s, and failures of
   mktemp, scp, cp, shasum, ditto, pip, mv, the version re-check and the check helper each print `STOP: ...` with the
   restore or undo instruction; no silent continue.
5. **`test_relocate_live.py` 119 / 129:** expect 5 excluded secret files.
6. **Fallback scp host:** `david@botmachine.local`, built as `BMH=david@botmachine` then `BMH=$BMH.local` (no literal
   `.local"`); the same in the wrapper.
7. **Test pins:** as above, in core, agent, collector, tui and web (huddy-theme has only dev extras).

----

## 0.12.0 (unchanged record of the 0.12.0 release)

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

### 0.12.0 fix rounds

- **Fix round 1:** `/partial` in connection states on the full demo measured up to 30,627 B (limit 28,672). A Mac in a
  connection state no longer renders empty metric bars, and the `conn:<mac>` alert is one short line (the per-endpoint
  detail stays on the card and in collector.log). After: largest 28,106 B in a connection state, 28,499 B overall (the
  ok state; S24 was 28,482 B).

### 0.12.0 verification (BotMachine)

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

0.12.0 verdict: GO

----

## 0.12.1 verification (BotMachine)

- **Final suite** from a clean `git archive` of `v0.12.1` (code commit `82d115d`; the commit after it changes this file
  only), wheels built in the archive, a fresh Python 3.13.18 venv with the `[test]` extras (pytest 8.4.2, syrupy 4.8.0,
  pytest-textual-snapshot 1.1.0), `OPS_SSHUSH_PYTHON` set (SSHush 1.1.2): ruff clean, mypy --strict clean (99 source
  files). huddy-theme 88 passed; ops-core 339 passed; ops-collector 45 passed (8 new in `test_collector_cm_s25.py`);
  ops-tui 36 passed; ops-agent 220 passed + 16 failed; ops-web 245 passed + 5 errors; 0 skipped.
- **Known environment gate (21):** the 16 ops-agent failures and 5 ops-web fixture errors are the relocation live tests,
  which need the target's swap at 0 MB (the relocation guard: "plan has failing requirement checks" / swap "not met").
  BotMachine swap is 461.44M. It is the same set of tests as in the 0.12.0 final run; not bypassed. The two
  `test_relocate_live.py` assertions changed by scope item 5 (lines 119 and 129) sit in two of these gated tests, so they
  stop at the swap check before reaching the new `== 5`.
- **Paste block:** `test-blocks.zsh --s25` against the 0.12.1 zip: 62 passed / 0 failed (static checks including no `!`
  in the block or the wrapper and the wrapper pinned to the block's sha256; wrong Mac; swap STOP; missing / altered
  zip; wrong phrase; launchctl failure STOPs on upgrade and rerun; the legacy `cm-*` master reproduced on 0.12.0 as a
  forced-command miss and closed by 0.12.1 at start ("closed at start: 1"); upgrade from 0.12.0, 0.11.0 and 0.10.0;
  rerun; undo to each; upgrade again; the wrapper with the right and an altered block; no address, endpoint name or key
  text in any output; staging removed; launchd map unchanged).
- **Secrets:** gitleaks finds the same 7 (files) / 16 (history) pre-existing test decoys as the 0.12.0 tree, none in
  0.12.1 changes; trufflehog 0.

GO
