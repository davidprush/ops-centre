# Ops Centre 0.13.6: what was checked here (3 Dec 2026, ET; BotMachine only, no other Mac contacted)

Branch release-0.13.6 from fbec252 (v0.13.5, which was not touched). Annotated tag v0.13.6, no remote. ops-web moves to 0.13.6 and ops-tui to 0.1.16. Every other package, Ops Web.app and all HUDdy files are byte-identical to 0.13.5.

## The four fixes
1. TUI Library tab: no "ago" when there is no age (not mounted, no access, no destination), with a test for each state.
2. The TUI Library tab shows the Dirlume tile and the Drives card, built from the same data as the web (`tiles.json` dirlume; `ops_web.view.drive_rows` over the fleet layout). Covered by tests and textual snapshots.
3. ops-web Host allowlist: only 127.0.0.1, localhost and [::1] are accepted, bare or with the bound port. Anything else, and a missing Host, gets 421.
4. The 16-colour menubar and status bar are #aaaaaa on #0000aa, 5.72:1, and a test computes the ratio.

## Results
- **Final suite:** run from a clean `git archive` (754 files; wheels built inside the archive) in a fresh Python 3.13 venv with the pinned [test] extras: pytest 8.4.2, syrupy 4.8.0, pytest-textual-snapshot 1.1.0, textual 8.2.8, mypy 2.4.1, ruff 0.17.6.
  - ruff clean; mypy --strict clean (105 files).
  - pytest: huddy-theme 88, ops-core 347, ops-agent 238 (16 skipped), ops-collector 111, ops-tui 59, ops-web 479 (7 skipped). Total **1322 passed, 23 skipped, 0 failed**.
  - The 23 skips are the known swap gate: the live relocation drills need host swap at 0.00 MB.
  - The suite was run on the evidence commit and then again on the tag `v0.13.6`. The tag only adds this file.
- **Harness** `test-blocks-s30-0.13.6.zsh` (sha256 8c8a1e9f59f1217dc3651aa901d3444a47b15573c6e52721c90e65c5699bd228): **222 passed, 0 failed**, run from the extracted release zip. It covers:
  - upgrade paths from 0.12.3, 0.13.0, 0.13.1, 0.13.2, 0.13.3, 0.13.4 and 0.13.5;
  - undo back to 0.13.5;
  - the Host check inside the block;
  - helper identity against the 0.13.5 zip.
- **Release zip** `ops-centre-s30-0.13.6.zip`: sha256 c2969e22843f7ddf10af4c9eed5f1a62b0440d804fbbc5bc9377ad6835a5f083, 6,795,228 bytes, 351 files plus MANIFEST.sha256. Every file in the zip except the MANIFEST is byte-identical to the tag. The zip leaves out tests, evidence/, .gitignore and RESUME-NOTES.md, as in every earlier release.
- **Block** `block-ops-0.13.6.zsh`: sha256 ce6aa48fbff3d24bd4b1c727a450c066c9bc8c731a8b8d7f8affc935039c5edb, 576 lines, no `!`.
- **Wrapper** `wrapper-ops-0.13.6.zsh`: sha256 2c8f63c48cf00ad9697be4b3f9012ab71e800c6268dc41f10b683c6bee48e6b6. It pins the block sha.
- **Scans:**
  - prepush_scan over fbec252..release-0.13.6: gitleaks_new 0; trufflehog 0 verified and 0 unverified across tree, history and new commits; no new IPs, MACs, tailnet names, home paths or key text; licenses 8/8 MIT, David P. Rush.
  - Release zip: gitleaks 1 finding, the known false positive `OPS_KEYCHAIN_SERVICE` in paste-blocks/test-blocks.zsh line 382, the same as 0.13.5. trufflehog 0/0.
- **Visual evidence:** in evidence/visual-0.13.6/ (INDEX.md, REVIEW.md).
  - Web: 56 page PNGs and 48 tile PNGs. 0 text below 4.5:1, 0 #ffffff, no horizontal scroll, spacing and alignment consistent.
  - TUI: 46 views, HUDdy and Slate.
  - The live Host checks gave 200 for allowed hosts and 421 for everything else.
- **Swap:** 1104.25 MB at every step baseline and every check (+0 MB). It never reached the +300 MB or 1536 MB halt lines.

## Findings (outside the four fixes)
- In 16 colours the body text inside panels renders #ffffff. The bars are fixed.
- In 256 colours the bars are 3.84:1.
- One scrollbar thumb glyph is 2.4 to 2.7:1.
- Ops.app was not launched. The "opsapp" captures are the ops-web page at 1280x800.

## Not verified here
- Real Macs: AirHub, AlphaPro and AirClient are fixtures in the harness.
- An `ssh -L` tunnel on a port other than 8090 now gets 421 by design. The mirror runs over an ssh forced command, so it is not affected.
