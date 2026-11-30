# Ops Centre S24 0.11.0: HUDdy Slate (opt-in). CHANGES

- **Brief:** `Ops-Brief-S24-HUDdy-Slate.md`, sha256 `e8a09427…b571` (verified at the start, 6:56 AM ET Nov 30), Part A
  only (§1, §2, §3, §7). Approved by David on Nov 30: the cap was raised to 60% (no new step at 54%, stop at 55%), a
  six-hour plan, and Slate as an opt-in alternate with HUDdy the default until further notice.
- **Base:** S19 `v0.10.0` (`28929dd`), copied to `s24-huddy-slate-0.11.0/` with its git history; S19 evidence removed.
- **Run:** started 6:56 AM ET Nov 30. Interrupted once by infrastructure (~7:42 AM ET, during the web pixel-diff
  rerun) and resumed from `PROGRESS.md` at 7:43 AM ET; the interruption was not a fix round. Swap read 0.00M at every
  reading; weekly usage 40.7% at the start, under 54% at every step gate.
- **Progress log:** `work/ops-s24-huddy-slate/PROGRESS.md`. Everything ran on BotMachine only: throwaway HOMEs for the
  blocks, a demo state and frozen clock for the screenshots, loopback servers on checked-free ports (18961-18966, sshd
  18971; pytest uses OS-picked ports). No other Mac was contacted; NuzeHub and Second Brain trees, processes and ports
  were never touched, and no command ran inside the s7-nuzehub-1.1.0 tree other than the whole-tree integrity checker.
- **Untouched:** huddy-theme 0.1.0 (wheel `ce859a8d…`, sdist `b6ea4062…`, byte-identical in every earlier tree and
  release), the HUDdy Themes 1.1 repo, SSHush 1.1.2, every earlier tree and release file, S19 included.

| package | version | change |
|---|---|---|
| huddy-theme | **0.2.0** | **HUDdy Slate** (`slate`) as an opt-in palette: tokens, CSS (`css_slate()`), TCSS, ANSI / 256 / 16-colour maps, contrast checks for the §2 pairs, the selection rule (dark `#090e18` on accent `#78c8dc`). `PALETTES` / `NAMES` unchanged; Slate lives in `OPT_IN` / `ALL_PALETTES`. HUDdy and GitHub Dark outputs byte-identical to 0.1.0. New `huddy_theme.pack` generates HUDdy Themes 1.2 (32 files) |
| ops-core | 0.10.0 | unchanged (S19 files) |
| ops-agent | 0.10.0 | unchanged (S19 files); one test now expects the installed huddy-theme 0.2.0 |
| ops-collector | 0.10.0 | unchanged (S19 files) |
| ops-tui | **0.1.10** | `huddy-theme[tui]>=0.2,<0.3`; registers Slate; `--theme slate`; the Themes menu lists Slate only when it is the current or start theme. Default snapshots changed for the version text only |
| ops-web | **0.11.0** | `huddy-theme>=0.2,<0.3`; `?theme=slate` (stylesheet adds `css_slate()`; a Slate-only see-through approval sheet); the Slate toggle link shows only while Slate is on; `/partial` is theme-independent, as `ops.js` already fetched it (no `?theme=`), so its size is the same in every theme; `0.0.0.0` bind refused with a message naming 0.11.0 |
| Ops.app | **0.11.0** | View > Theme (HUDdy (default) / GitHub Dark / HUDdy Slate (opt-in)), session only, reloads both windows with `?theme=`; rebuilt, ad-hoc signed, arm64 |

**HUDdy Themes 1.2** (`huddy-themes-1.2.zip`, built by `source/tools/mkpack12.py` from a `git archive` of the 1.1 repo
plus `huddy_theme.pack.files()`): the 1.1 HUDdy files byte-identical to 1.1; Slate variants for Ghostty, btop, bpytop,
VS Code and Obsidian; new exporters for bat, delta, eza, lazygit, fzf, Atuin and yazi, each for HUDdy and Slate; 0
`#ffffff`; no date-first names; README / CHANGELOG / PALETTE 1.2 sections; `MANIFEST.sha256`; `CHANGES.md` ending GO;
the opt-in block `paste-blocks/huddy-themes-1.2.zsh` and its harness.

## Paste blocks

- **ops-centre (`paste-blocks/`, 29 blocks + `PASTE-BLOCKS.md`, `CHECKLIST.md`, `test-blocks.zsh`):** the S19 blocks
  for 0.11.0 (install into `venv-s24`, launchd, hostmap, opsact, smoke, deploy, research, kill, uninstall per Mac,
  fleet drill, GrokExchange), staging in `${TMPDIR:-/tmp}/ops-s24-ops-block.*`; the 0.11.0 install over 0.10.0 keeps
  `venv-s19` for rollback. Nothing in them changes a theme.
- **huddy-themes-1.2.zsh:** `cd ~` and the pre-check inside `( set -e -o pipefail … )`, staging in
  `${TMPDIR:-/tmp}/ops-s24-ops-themes.*` (removed on exit), checks the zip's MANIFEST, installs theme files only
  (backups first), runs `bat cache --build`, prints the opt-in lines, and never changes the active theme; a missing zip
  stops with nothing changed.

## Deviations

- **delta, lazygit, Atuin and yazi are not installed on BotMachine:** their exporters are proven by parser round-trips
  (git config, YAML, TOML, plist) in the tests and `evidence/exporters/`; bat, eza and fzf were also run live.
- **Version text:** raw default-theme screenshots differ from 0.10.0 only in the version text (web footer 526 px, Grok
  Bot window header 763-764 px; TUI snapshots the same). With the version text rendered as 0.10.0 the diffs are 0 px.
- **Ops.app View > Theme** is not clicked in the tests (no accessibility access); it uses the same `?theme=` path the
  shots use.
- **Offline view:** ops-web's local offline view in Slate falls back to HUDdy; a stored `slate` in localStorage on a
  default page shows no highlighted toggle link (the link only appears while Slate is on).
- **`/partial` in a non-default theme:** 0.10.0 echoed `?theme=github-dark` into the Models-card links of a hand-made
  `/partial?theme=github-dark&drow=…` request (28,795 B, over the limit; `ops.js` never sends that request). 0.11.0
  renders `/partial` theme-independently (fix round 2), so the largest is 28,482 B in every theme.
- **Harness fixes folded into fix rounds:** the Themes 1.2 block harness (env, expected file list, pipefail capture,
  TMPDIR slash) in fix round 1; its text-rule check no longer spells the banned paths literally (fix round 2), so the
  ops zip's "zero Work-SSD paths" check passes.

## Verification

- **Rounds:** one attempt (ruff 3, mypy 0, 33 failures: version literals, one eza test, one link test, 21 snapshots),
  fix round 1 (ruff 0, mypy 0 in 95 files, 958 passed / 0 failed / 0 skipped) and fix round 2 (`/partial` theme
  independence + test; 962 passed / 0 failed / 0 skipped). The final suite runs from a clean `git archive` of `v0.11.0`
  (fresh Python 3.13 venv, `[test]` extras, `OPS_SSHUSH_PYTHON` set); its counts are in `PROGRESS.md` and the report.
- **New tests** (`test_slate_web.py`, `test_slate_pack.py`, the Slate TUI tests) fail on the 0.10.0 wheels
  (`evidence/new-tests-on-0.10.0.txt`) and pass on 0.11.0.
- **Default look, pixel-identical (1440x900 + full page):** web main page, selected card and Grok Bot window (and its
  selected row), HUDdy and GitHub Dark: 0 px with the version text masked (`evidence/web-pixel-diff/`); Ops.app main
  and Grok Bot windows, both themes: 0 px (`evidence/ops-app-default-diff/`); TUI: the 16 v0.10.0 snapshots pass
  against 0.1.10 with the version text masked (`evidence/tui/`).
- **Slate:** web and Ops.app at 1440x900 (main, selected card, Grok Bot window, selected row, see-through approval
  sheet), 0 `#ffffff`, dark text on the accent (829-840 dark px, 0 lighter than the accent); real Ghostty local and
  over ssh at 80x24, 120x40, 200x50 plus select / detail / menu: bg `#090e18` exact, body `#d9e5f1` (Δ1), accent
  `#79c8db` (Δ1), `#090e18` text on the accent, 0 `#ffffff`; TERM / TERM_PROGRAM / COLORTERM recorded (ssh: COLORTERM
  unset, `force_truecolor` gives truecolor).
- **/partial** (limit 28,672 B), every state, with / without the demo model list, HUDdy / GitHub Dark / Slate: largest
  28,482 / 25,450 B in each theme; Grok Bot window refresh 4,259-4,495 B (`evidence/partial-budget/`).
- **Ops.app:** codesign valid (ad-hoc, arm64), FCP 41-95 ms, main RSS ~101-106 MB.
- **Paste blocks:** ops harness 507 passed / 0 failed against a candidate zip (upgrade from the 0.10.0 zip); Themes
  1.2 harness 23 / 0 (fresh, upgrade from 1.1, rerun, missing zip, tampered zip, text rules).
- **launchd disabled map:** 48 entries before, 48 after; no new `.s161test-*` entries.

GO
