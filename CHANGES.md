# Ops Centre S19 0.10.0: Grok Bot window. CHANGES

- **Brief:** `Ops-Brief-S19-Grok-Bot-Window.md`, sha256 `11420c49…1638` (verified at the start, 3:55 PM ET Nov 29),
  plus Brainstorm's additions A (`/partial` budget with a pixel-identical Models and fleet card) and B (`integrity.zsh`
  prunes `node_modules`).
- **Base:** S18 `v0.9.0` (`96e3785`), copied to `s19-grok-bot-window-0.10.0/` with its git history; S18 evidence removed.
- **Run:** started 3:55 PM ET Nov 29. Interrupted once by infrastructure (~4:40 PM ET) and resumed from `PROGRESS.md`
  at 4:44 PM ET; the interruption was not a fix round. Swap read 0.00M at every reading; weekly usage 37.1% at the
  start, under 44% at every step / fix-round gate.
- **Progress log:** `work/ops-s19-grok-bot-window/PROGRESS.md`. Everything ran on BotMachine only: scratch drop boxes,
  a stub `open`, a stub webhook on throwaway loopback ports, a Keychain service name that does not exist, throwaway HOMEs
  for the paste blocks, loopback test servers on checked-free ports (18947, 18951, 18952; pytest uses OS-picked ports).
  No other Mac was contacted; the live Ollama (11434), LM Studio (1234) and GrokExchange were never touched; NuzeHub and
  Second Brain trees, processes and ports were never touched, and no command ran inside the s7-nuzehub-1.1.0 tree
  other than the whole-tree integrity checker.
- **Untouched:** huddy-theme 0.1.0 (wheel `ce859a8d…` and sdist byte-identical), SSHush 1.1.2, every earlier tree and
  release file, S18 included.

| package | version | change |
|---|---|---|
| huddy-theme | 0.1.0 | unchanged, byte-identical to S8 |
| ops-core | 0.10.0 | compatible loader extension only: `ops_core.status` also reads `top_bots` (at most 6) and recent `pages` (`https://` only, at most 8), ET times, a 256 KB size limit, staleness after 3 h or without `written_at`; `weekly_usage_pct` and `cap_state` required. Existing fields and verdicts unchanged |
| ops-agent | 0.10.0 | version only |
| ops-collector | 0.10.0 | polls the status file through the loader: `ok` / `stale` / `unknown` (file unavailable) with a cached summary |
| ops-tui | 0.1.9 | dependency range only; snapshots changed for the version text only |
| ops-web | 0.10.0 | **Grok Bot window** at `/grokbot` (refresh fragment `/grokbot/partial`, `?gb=` row selection): status (usage, reset ET, cap state, roster with task and last activity, top bots, stage, Pages, age; honest "unavailable" / "stale"), drop box (upload to `to-bots/` and `to-bots/research/`, download from `from-bots/` and `from-bots/research/` to a chosen folder; 25 MB refused before copy (413); date-first names refused (409); folders 0750, files 0640, downloads 0600; the desktop folder, the Work drive, relative and missing folders refused; secrets redacted), Open Grok Bot (honest message when the app is missing), Page links in the default browser, Wake (on by default, Keychain key never printed, refused at the cap, no key = no call, can be turned off). Six `POST /grokbot/api/*` verbs, CSRF + loopback gated (403), GET / HEAD 405; window off -> 503. `--grokbot-config <json>`. A "Grok Bot window" link in the page header. `0.0.0.0` bind refused with a message naming 0.10.0. Addition A: the Models and fleet card markup is respelled for `/partial` (`ops_web.compact`) with the same rendering |
| Ops.app | 0.10.0 | a genuinely separate native window "Grok Bot · Ops Centre" with its own WKWebView on `/grokbot` (Window > Grok Bot, Shift+Cmd+G; links to `/grokbot` open it), same-origin only, file picker for uploads; rebuilt, ad-hoc signed, arm64 |

`docs/GROKBOT-WINDOW-CONTRACT.md` is the status-file and drop-box contract for Brainstorm (schema `grokbot-status/1`,
missing / stale rules, roster, bridge, 25 MB, names, download, transport, wake). Ops Centre changes no Brainstorm
routine and never writes the status file.

## Paste blocks (`paste-blocks/`, 29 blocks + `PASTE-BLOCKS.md`, `CHECKLIST.md`, `test-blocks.zsh`)

The S18 blocks for 0.10.0 (install into `venv-s19`, launchd, hostmap, opsact, smoke, deploy, research, kill, uninstall
per Mac, fleet drill) plus the optional, David-run **`block-botmachine-grokexchange.zsh`**: the same pre-check (`cd ~`
first, Thunderbolt Bridge, Ollama `/api/version` on loopback, swap) inside `( set -e -o pipefail … )`, staging in
`${TMPDIR:-/tmp}/ops-s19-block.*`; creates `/Users/Shared/GrokExchange` (or `OPS_EXCHANGE_ROOT`) with the root 0700
and `to-bots/`, `from-bots/` and their `research/` folders 0750, writes a 0600 `~/.config/ops-centre/grokbot.json`
unless it exists, and stores the wake key in the Keychain from a hidden prompt only with `OPS_SET_WAKE_KEY=1` (never
printed; otherwise skipped). The 0.10.0 install over a 0.9.0 install keeps `venv-s18` and its link for rollback.
Ollama stays the default; LM Studio is a silent fallback.

## Deviations

- **Log path:** `work/ops-s19-grok-bot-window/PROGRESS.md` (as Brainstorm asked; the brief names `work/ops-s19-grokbot/`).
- **Drop-box transport:** ops-web runs on BotMachine, where the drop box lives, so upload and download are local copies;
  the brief's "over ssh in production" is not implemented in 0.10.0 (noted in the contract).
- **Upload** is a direct CSRF-gated `POST` (no plan / typed phrase): it only writes into `to-bots/`.
- **Collector** reports `unknown` when the status file is unavailable (alongside `ok` / `stale`).
- **Web-view test not clean:** Grok Bot has no official web chat; its nearest official browser surface (X Chat on x.com)
  redirected Ops.app's web view to a sign-in page (4:41 PM ET). The window keeps items 1-4 and shows that result.
- **Addition A (Brainstorm):** only the Models and fleet card markup is trimmed for `/partial`: optional end tags,
  unquoted attributes, `<i>` for the status and bar spans (with CSS so they look the same), and dropping `scope`,
  `data-from` and `data-to`, which change nothing on screen. Titles (hover tooltips) are kept. Pixel diff against 0.9.0:
  0 differing pixels in both themes, cropped to the fleet and Models cards and on the full page outside the new header
  link and the footer version text.
- **Addition B (Brainstorm):** `work/ops-s18-research-card/integrity.zsh` (the current checker; the S15-S17 copies are
  older stage tools) now prunes `.git` and `node_modules` exactly like `setup.zsh`; its `fp` line is the only change.
- **Tests for the compacted markup:** existing ops-web tests that matched literal 0.9.0 markup were updated for the
  respelled attributes; a new test proves the compacted Models and fleet DOM equals the uncompacted one.

## Verification

- **Rounds:** one attempt (dev: mypy 0; ruff 11 line / import findings; 40 failures, all literal markup asserts and
  version-text TUI snapshots) and fix round 1 (dev: mypy 0, 911 passed / 0 failed / 0 skipped with
  `OPS_SSHUSH_PYTHON` set; ruff found 3 long lines, wrapped after; paste-block harness 507 / 0 against a candidate zip
  with the upgrade from the 0.9.0 zip). The final suite runs from a clean `git archive` of `v0.10.0` (wheels built
  there, fresh Python 3.13 venv with the `[test]` extras, `OPS_SSHUSH_PYTHON` set to an SSHush 1.1.2 python); its counts
  are in `PROGRESS.md` and the report.
- **New tests** (`test_grokbot_web.py`) fail on the 0.9.0 wheels (`evidence/new-tests-on-0.9.0.txt`) and pass on 0.10.0.
- **/partial** (limit 28,672 B), every card on, with / without the demo model list: at rest 26,606 / 23,574; Deploy row
  28,482 / 25,450; Deploy plan 27,774 / 24,742; Research row 27,271 / 24,239; local plan 27,454 / 24,422; online plan
  27,760 / 24,728; Deploy + Research + online plan 27,760 / 24,728; machine selected 26,594 / 23,562; Grok Bot window
  open after its actions 26,606 / 23,574. 0.9.0 measured up to 32,044. `evidence/partial-budget-*.log`.
- **Evidence** (`evidence/`): 1440x900 Grok Bot window screenshots in both themes (at rest, selected row + drop box,
  wake with no key, cap refusal) and the page top with the header link, Ops.app's Grok Bot window in both themes and its
  window list (two separate windows), 0 `#ffffff` px; selected row dark text on the accent; guards 403 / 405 on every
  verb; drop-box, open, wake and cap flows; bind refusal; Ops.app 0.10.0 codesign (ad-hoc, arm64), Grok Bot window FCP
  37-54 ms, main RSS ~100 MB; the pixel-diff proof in `evidence/pixel-diff/`.
- **launchd disabled map:** 48 entries before, 48 after; no new `.s161test-*` entries.

GO
