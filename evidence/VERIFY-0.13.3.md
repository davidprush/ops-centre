# VERIFY 0.13.3 (Dec 2, 2026, ET)

Tree `s30-localnet-0.13.3` (branch release-0.13.3 from e6454ae, author David P. Rush, no remote, nothing pushed).

## What was run (BotMachine, nothing on the three Macs)

- Final suite from a clean `git archive` of the tree head, wheels built there, fresh Python 3.13 venv from the built wheels:
  ruff clean; `mypy --strict` clean (105 source files); pytest: huddy-theme 88, ops-core 347, ops-agent 238 (+16 skipped),
  ops-collector 80, ops-tui 38, ops-web 348 (+7 skipped) = 1139 passed, 0 failed, 23 skipped (the live relocation drills skip while
  host swap is above 0.00M).
- Block harness `test-blocks-s30-0.13.3.zsh`: 147 passed, 0 failed (run 9). It covers AirHub (0.12.3, 0.12.1, 0.13.0 hotfixed,
  collector too old), AlphaPro (0.12.3 and the failed 0.13.1 mirror), AirClient (0.12.3; 0.13.2 to 0.13.3 with a model of macOS Local
  Network privacy: allowed after the click, nobody allows, Terminal cannot reach AirHub either, re-paste, blocked later with its own
  approval phrase, undo), the wrapper, and hygiene (no key text, no link-local or other addresses, nothing left in the real launchd).
- Prepush scan and the archive: see the final report.

## Harness history (honest)

Runs 1 to 8 had failures that were test-set-up faults, each fixed in the harness or fixtures, never by loosening a check:
the fixture cache script ran from a snapshot without `source/tools` (AirHub page showed no data); the fixture collector setup
failed against the older installed collector (now tolerated); and the AirClient cases met a mirror cache left by the 0.13.2 step
that ran just before (now each blocked case starts from a mirror that never worked, as on David's AirClient).

## Not verified here

- Whether real macOS attributes the helper's child python to Ops Web.app (ad-hoc signed, `AssociatedBundleIdentifiers`) and lists it
  under Local Network. BotMachine has no GUI session; the harness models the rule (a bare command-line python is never asked, a
  program started through a named app is asked once). AirClient is the test. A TCC entry cannot be pre-granted and the block does not try.
- The Time Machine and Dirlume writers on the real AirHub (Full Disk Access may be needed for `tmutil latestbackup`).
- Drives on the real Macs (AirHub Work and Models, AlphaPro SMB Work).
- Tile writers cover only the Mac that runs the collector (AirHub).
