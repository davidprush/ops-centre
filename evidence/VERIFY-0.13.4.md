# Ops Centre 0.13.4: what was checked here (2 Dec 2026, ET)

Branch release-0.13.4 from 8459b0b (0.13.3, untouched). Zip: ops-centre-s30-0.13.4.zip, sha256 4063c714ee5e53d04c2b448003845f115d01fe15f49185fc5f6e28755a96f489, built from the tree at commit 1d15151. Block sha256 84e303ba0127d06712942d33ec755be1d528179e162932a79aa22f9c2ba75893 (the same in the tree, the zip and the wrapper).

## Fixes
1. Dirlume version suffix: tiles_extra._VERSION accepts `-?(a|b|rc)N`; parametrized tests for a, b, rc, with and without the dash, from command output and from pipx metadata.
2. Time Machine writer: reads `tmutil destinationinfo -X` (no mount). `latestbackup` is called (never with -m) only for a destination whose MountPoint is already mounted; several mounted destinations use `-d ID`. Not mounted gives `not mounted`; no access or no Full Disk Access gives `no access`; no destination gives `no destination`. Test: latestbackup is never called when nothing is mounted; no argv can mount.
3. Launch Services: block runs `lsregister -f` after installing Ops Web.app, and `lsregister -u` before removing it on undo. The harness uses a stub lsregister that logs calls and checks both.
4. Ops Web.app is replaced only if its signature or tree hash differs from the zip's. The app is byte-identical to 0.13.3's (same cdhash, so no new Local Network prompt). ops-web and ops-collector are bumped to 0.13.4 so every Mac takes the normal upgrade path.

## Results
- Suite at a0ee649 (source and dist unchanged since): ruff clean, mypy --strict clean, pytest 88 + 347 + 238 + 103 + 38 + 348 = 1162 passed, 23 skipped, 0 failed.
- Block harness against the actual release zip (4063c714): 159 passed, 0 failed (logs/harness-run3.log).
- Scan: no IPs, MACs, keys, street addresses in the tree or the new commits; gitleaks_new 0; trufflehog 0 verified, 0 unverified; identity David P. Rush only; MIT on all licenses.

## Harness history, honestly
- run1: 6 failures, all faults in the test setup: a stale hub cache for the AlphaPro case; the lsregister stub bypassed by env -i (one real Launch Services registration of a sandbox path ran and was removed again with lsregister -u); the tmutil check matched the plan text; bind-refusal test regexes pinned to 0.13.3 (suite).
- run2 (against zip 2fb35d8a, since replaced): 158 passed, 1 failed. The old 0.13.1 ops-web from the earlier step was still polling the decoy on 8090 when the decoy was started, so the check that AlphaPro never reads its own 8090 saw requests. Harness fix: stop that old ops-web before the decoy starts. No block or source change.
- run3: 159 passed, 0 failed, against the final zip. Zip 2fb35d8a was never archived.

## Not verified here
- Real macOS TCC: that Ops Web appears in the Local Network list and prompts only once (BotMachine has no GUI; TCC is modelled).
- Real tmutil and Full Disk Access behaviour on AirHub.
- Drives and the tile writers on the real Macs; the writers cover the collector Mac (AirHub) only.
