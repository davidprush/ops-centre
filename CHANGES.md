# Ops Centre S18 0.9.0: Research card. CHANGES

- **Brief:** `Ops-Brief-S18-Research-Card.md`, sha256 `1a5f64cb…97f0` (verified at the start, 2:25 PM ET Nov 29).
- **Base:** S17 `v0.8.0` (`c500a1c`, verified GO by Brainstorm), copied to `s18-research-card-0.9.0/` with its git
  history; S17 evidence removed.
- **Run:** started 2:25 PM ET Nov 29. Interrupted once by infrastructure (~3:14 PM ET) and resumed from
  `PROGRESS.md`; the interruption was not a fix round. Swap read 0.00M at every reading; weekly usage 33.4% at the start,
  under 44% at every step / fix-round gate.
- **Progress log:** `work/ops-s18-research-card/PROGRESS.md`. Everything ran on BotMachine only: stub Ollama and webhook
  on throwaway loopback ports, a decoy vault, a stub `brain` CLI, scratch drop boxes, throwaway HOMEs for the paste
  blocks, loopback test servers on checked-free ports (18937, 18938, 18941, 18942; pytest uses OS-picked ports). No other
  Mac was contacted; the live Ollama (11434), LM Studio (1234) and GrokExchange were never touched; NuzeHub and Second
  Brain trees, processes and ports were never touched.
- **Untouched:** huddy-theme 0.1.0 (wheel `ce859a8d…` and sdist byte-identical), SSHush 1.1.2, every earlier tree and
  release file, S17 included.

| package | version | change |
|---|---|---|
| huddy-theme | 0.1.0 | unchanged, byte-identical to S8 |
| ops-core | 0.9.0 | `ops_core.status`: `grokbot-status/1` loader (usage, cap state, reset time in ET, staleness), the cap verdict (refused at 44% by default, hard stop at 45%, both configurable; `no new stages` / `hard stop` refuse; stale or missing status refuses), the drop-box root (default `/Users/Shared/GrokExchange`, `$OPS_EXCHANGE_ROOT` / config override for tests). `ops_core.research`: `ops-research-plan-1` schema; local, online and role plans with sha256 and a phrase bound to it (`CONFIRM LOCAL RESEARCH <sha8>`, `APPROVE ONLINE RESEARCH <sha8>`, `APPROVE RESEARCH ROLE <machine> <sha8>`); live Macs get preview-only plans (no phrase); request names never start with a date; 25 MB per attachment; notes cite through the existing shared `ops_core.cite` formatter (Cite); a scrubbed 0600 journal in a 0700 folder |
| ops-agent | 0.9.0 | `ops_agent.research`: local research (Wikipedia Library via the Second Brain CLI, NuzeHub feed items, the vault from `$SB_VAULT` / the Second Brain config, loopback-only model URL, free RAM >= model + 4 GB and the swap guard, `keep_alive` 0, one cited note), online request writer (question + file names only, attachments copied, then the webhook: key from the Keychain, never printed / logged / journaled; HTTP 200 = a run started; no key: request still written, wake reported skipped), arrival check in `from-bots/research/`. `ops-agent research {local,online,arrival}` (preview, then `OPS_TYPED` / `--typed`). Hidden test flags: `--ollama-url`, `--lmstudio-url`, `--keychain-service`, `ops-agent launchd --launchctl` |
| ops-collector | 0.9.0 | version only |
| ops-tui | 0.1.8 | dependency range only (no Research tab); snapshots changed for the version text only |
| ops-web | 0.9.0 | **Research card** in the tools band after Deploy (`#research`; existing cards not rearranged): per-Mac suitability table (free RAM, swap, Ollama, LM Studio only when up, models, research role), Grok Bot weekly usage and cap from the status file (ET), row selection (`?rrow=`, click / Enter; one selected tools-band row at a time), question / attach fields, Local preview, Grok Bot online preview, Assign research role; plan card with sources, model, checks and the typed phrase; jobs run in a background thread. Research verbs go through `POST /api/actions/{plan,approve,execute,cancel}` (Research off -> 503, refusals -> 409), CSRF + loopback gated (403). `--research-config <json>`. `0.0.0.0` bind refused with a message naming 0.9.0 |
| Ops.app | 0.9.0 | version only (rebuilt, ad-hoc signed, arm64) |

## Paste blocks (`paste-blocks/`, 28 blocks + `PASTE-BLOCKS.md`, `CHECKLIST.md`, `test-blocks.zsh`)

The S17 blocks for 0.9.0 (install into `venv-s18`, launchd, hostmap, opsact, smoke, deploy, kill, uninstall per Mac,
fleet drill) plus **`block-<mac>-research.zsh`** for AirHub, AlphaPro and AirClient, which David runs himself: the same
pre-check (`cd ~` first, Thunderbolt Bridge, Ollama `/api/version` on loopback, swap) inside `( set -e -o pipefail … )`,
staging in `${TMPDIR:-/tmp}/ops-s18-block.*`; `OPS_QUESTION` required; local (default) or `OPS_RESEARCH_KIND=online`;
first paste previews and prints the phrase, writes nothing; `OPS_TYPED='<phrase>'` runs exactly the previewed plan; a
wrong phrase writes nothing. The 0.9.0 install over a 0.8.0 install keeps `venv-s17` and its link for rollback.

## Deviations

- **Log path:** `work/ops-s18-research-card/PROGRESS.md` (as Brainstorm asked; the brief names `work/ops-s18-research/`).
- **Hidden test flags:** `--ollama-url` / `--lmstudio-url` (research local) so tests and the block harness never probe
  the live 11434 / 1234 ports; `--keychain-service`; `ops-agent launchd --launchctl` (a stand-in launchctl) and the
  `OPS_LAUNCHCTL` / `OPS_OLLAMA_URL` block variables, so the kill / uninstall tests record enable / disable in scratch
  and launchd's disabled map never grows. The ops-agent live launchd test uses the same stand-in for enable / disable.
- **Import-test exception:** the ops-core personal-path scan ignores the shared drop-box root `/Users/Shared/GrokExchange`
  (the brief's default).
- **One selected tools-band row at a time:** selecting a Research row clears a Deploy / Keys row selection (and vice
  versa) to keep `/partial` within budget; the look of each card is unchanged.
- **/partial with a populated Models card (pre-existing):** the budget (< 30,720 B with >= 2,048 B headroom) holds in
  the S17 measurement condition (every tools-band card on, no model inventory): largest 28,300 B, headroom 2,420 B.
  With the demo model inventory loaded, 0.8.0 already measured 29,215 B at rest / 31,091 B with a Deploy row open; 0.9.0
  measures 30,168 B at rest / 31,301 B with a Research plan open / 32,044 B with a Deploy row open. The Research card
  adds ~930-950 B at rest. Not recovered in S18 (that markup belongs to the Models / fleet cards, outside this scope).
- **Webhook evidence:** ops-web reads the key only from the Keychain, so the live demo shows "wake skipped (no key)";
  the HTTP 200 path is proven by pytest and by a direct `write_request` call with a made-up key against the stub.
- **Upgrade test:** the 0.8.0 install block's Ollama pre-check has a fixed `127.0.0.1:11434`; the harness runs a scratch
  copy with only that URL pointed at a dead port.

## Verification

- **Rounds:** one attempt (dev: ruff 0, mypy 0, 871 passed / 0 failed / 0 skipped with `OPS_SSHUSH_PYTHON` set;
  evidence; paste-block harness 489 / 0 against a candidate zip with the upgrade from the 0.8.0 zip), fix round 1 (ruff
  import order in a test, a mypy narrowing in `research_card`; no behaviour change). The final suite runs from a clean
  `git archive` of `v0.9.0` (wheels built there, fresh Python 3.13 venv with the `[test]` extras, `OPS_SSHUSH_PYTHON`
  set to an SSHush 1.1.2 python); its counts are in `PROGRESS.md` and the report.
- **New tests** (`test_core_research.py`, `test_research.py`, `test_research_web.py`) fail on the 0.8.0 wheels
  (`evidence/new-tests-on-0.8.0.txt`) and pass on 0.9.0.
- **Evidence** (`evidence/`): 1440x900 screenshots in both themes (card at rest, selected row + local preview, online
  approval preview, top of page) and Ops.app in both themes, 0 `#ffffff` px; selected row dark text on the accent;
  guards 403 x5 / 405 on every Research verb; local, online, cap, role and webhook flows; bind refusal; Ops.app 0.9.0
  codesign (ad-hoc, arm64), FCP 85 ms, main RSS ~101 MB; `/partial` budgets.
- **launchd disabled map:** 48 entries before, 48 after (byte-identical); no new `.s161test-*` entries.

GO
